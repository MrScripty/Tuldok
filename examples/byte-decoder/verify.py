"""Check each matrix score and sample. Optionally require equality with a direct PyTorch control."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.numpy import load_file
import torch

from tuldok_project import v1

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from evaluate import load_model  # noqa: E402
from model import generate  # noqa: E402


def read(path):
    return json.loads(path.read_bytes())


def trace(segments):
    """Take only the retained prefix of each interrupted command."""
    rows = []
    for index, (directory, count) in enumerate(segments):
        with (directory / 'trace.jsonl').open('rb') as stream:
            for _ in range(count):
                line = stream.readline()
                if not line.endswith(b'\n'):
                    raise ValueError('Incomplete decoder trace.')
                row = json.loads(line)
                if type(row['step']) is not int or row['step'] != len(rows) + 1:
                    raise ValueError('Expected consecutive decoder updates.')
                rows.append(row)
            if index == len(segments)-1 and stream.read(1):
                raise ValueError('Unexpected extra decoder updates.')
    return rows


def control(direct, managed, segments=None):
    a, b = [load_file(path / 'model.safetensors') for path in (direct, managed)]
    if a.keys() != b.keys():
        raise ValueError('Different learned parameter sets.')
    if any(a[k].shape != b[k].shape or a[k].dtype != b[k].dtype for k in a):
        raise ValueError('Different tensor shapes or precisions.')
    left = [json.loads(line) for line in (direct / 'trace.jsonl').read_bytes().splitlines()]
    right = trace(segments or [(managed, len(left))])
    if len(left) != len(right) or not left:
        raise ValueError('The number of updates differs.')
    diff = {k: sum(x[k] != y[k] for x, y in zip(left, right, strict=True)) for k in left[0]}
    return dict(updates=len(left), differences=diff, tensors=len(a),
                byte_identical=sum(a[k].tobytes() == b[k].tobytes() for k in a),
                unequal_values=sum(int(np.count_nonzero(a[k] != b[k])) for k in a),
                max_absolute_delta=max(float(abs(a[k] - b[k]).max()) for k in a))


@torch.inference_mode()
def verify_panel(paths, data, report, split):
    with np.load(data / (split + '.npz')) as panel:
        rows, ids = panel['data'], panel['ids'].tolist()
    if len(set(ids)) != 32 or rows.shape != (32, 129):
        raise ValueError('Expected 32 distinct windows of 128 predictions.')
    scores = {}
    for name, fit in report['fits'].items():
        evaluation = paths[report['runs'][name]]
        model = load_model(paths[fit['run']] / 'model.safetensors')
        saved = read(evaluation / 'results.json')['values']
        if [r['case'] for r in saved] != ids or any(r['metric'] != 'nll' for r in saved):
            raise ValueError('Case or metric mismatch.')
        # Score with independent log-sum-exp and float64 accumulation, one sequence at a time.
        losses = []
        for row in rows:
            logits = model(torch.tensor(row[None, :-1], dtype=torch.long))[0].double().numpy()
            log_z = np.logaddexp.reduce(logits, axis=1)
            gold = logits[np.arange(len(logits)), row[1:]]
            losses.append(float(np.mean(log_z - gold)))
        observed = [r['value'] for r in saved]
        np.testing.assert_allclose(observed, losses, rtol=0, atol=1e-5)
        completion = generate(model, b'def count(items):\n    ', 32, 23)
        if completion.hex() != read(evaluation / 'sample.json')['hex']:
            raise ValueError('Completion changed.')
        scores[name] = dict(mean=float(np.mean(observed)), rows=len(ids), generated=len(completion),
                            completion_sha256=hashlib.sha256(completion).hexdigest(),
                            max_error=float(np.max(np.abs(np.subtract(observed, losses)))))
    return scores


def inspect_weights(project, report):
    """Use the frozen fit IDs behind the first pair. Never infer a model match from partial coverage."""
    pair = report['comparisons']['local']['pairs'][0]
    filename = 'model.safetensors'
    with v1.Project(project) as client:
        comparison = client.call('weights_compare', run=pair['baseline']['fit']['run'], path=filename,
                                 other_run=pair['candidate']['fit']['run'], other_path=filename)
    if not comparison['coverage']['complete'] or comparison['total']['nonfinite']:
        raise ValueError('Incomplete or non-finite parameter comparison.')
    ranked = sorted(comparison['tensors'], key=lambda row: -row['difference_norm'])
    return dict(total=comparison['total'], coverage=comparison['coverage'], source=comparison['source'],
                largest_l2=ranked[:5])


def verify(root, direct=None, *, weights=False):
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    project = root / 'project'
    report = v1.matrix(project, read(root / 'design.json'), finalist='local', report=True)
    if not report['complete']:
        raise ValueError('The paired comparison is incomplete.')
    with v1.Project(project) as client:
        products = client.call('products')['products']
        segments = []
        if direct:
            fit = report['fits']['span-full-s17']
            for attempt in fit.get('recovery', {}).get('attempts', []):
                run = client.call('run', run=attempt['run'])
                segments.append((Path(run['directory']) / 'output', attempt['steps'] + attempt['warmup_steps']))
    paths = {p['run_id']: Path(p['directory']) for p in products}
    data, = [paths[p['run_id']] for p in products if p['reference'] == 'datasets/python']
    result = dict(matrix=report['matrix'], validation=verify_panel(paths, data, report['validation'], 'validation'),
                  test=verify_panel(paths, data, report, 'test'))
    if weights:
        result['weights'] = inspect_weights(project, report)
    if direct:
        name = 'span-full-s17'
        result['control'] = control(direct, paths[report['fits'][name]['run']], segments)
        evaluation = paths[report['validation']['runs'][name]]
        result['control'].update(same_sample=read(evaluation / 'sample.json') == read(direct / 'sample.json'),
                                 same_values=read(evaluation / 'results.json')['values'] ==
                                 read(direct / 'results.json')['values'])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--direct', type=Path)
    parser.add_argument('--weights', action='store_true', help='compare all learned tensors on the first seed')
    args = parser.parse_args()
    checked = verify(args.root, args.direct, weights=args.weights)
    print(json.dumps(checked, indent=2, allow_nan=False))
    if 'control' in checked:
        c = checked['control']
        if (any(c['differences'].values()) or c['byte_identical'] != c['tensors']
                or not c['same_sample'] or not c['same_values']):
            raise SystemExit('Direct and managed training differ. See control.')
