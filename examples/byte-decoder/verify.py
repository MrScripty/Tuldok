"""Check each matrix score and sample. Optionally require equality with a direct PyTorch control."""
import argparse
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.numpy import load_file
import torch

from tuldok_project import builds, integrity, matrix, v1

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from evaluate import load_model  # noqa: E402
from model import generate  # noqa: E402


def read(path):
    return json.loads(path.read_bytes())


def trace(segments):
    """Count retained steps once and compare every complete discarded row."""
    rows = []
    repeated = {}
    total = sum(count for _, count in segments)
    for index, (directory, count) in enumerate(segments):
        with (directory / 'trace.jsonl').open('rb') as stream:
            first = len(rows)
            for offset, line in enumerate(stream):
                if not line.endswith(b'\n'):
                    if offset >= count and index < len(segments) - 1:
                        break
                    raise ValueError('Incomplete decoder trace.')
                row = json.loads(line)
                step = first + offset + 1
                if type(row['step']) is not int or row['step'] != step or step > total:
                    raise ValueError('Expected consecutive decoder updates.')
                if step in repeated and repeated[step] != line:
                    raise ValueError('Repeated decoder update changed after recovery.')
                if offset < count:
                    rows.append(row)
                else:
                    repeated[step] = line
            if len(rows) != first + count:
                raise ValueError('Incomplete decoder trace.')
    return rows


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def sample_evidence(rows, packed, seed, batch, context):
    """Replay the packed block permutation independently of the training iterator."""
    if (type(batch) is not int or batch < 1 or type(context) is not int or context not in (128, 512)
            or len(packed) % 4 or len(packed) < 4 * batch * context):
        raise ValueError('Check the packed byte pairs, batch size and context length.')
    blocks = len(packed) // (4 * context)
    data = memoryview(packed)
    sampled = hashlib.sha256()
    position = 0
    for row in rows:
        offsets = row['offsets']
        if type(offsets) is not list or len(offsets) != batch:
            raise ValueError(f'Wrong number of decoder offsets at step {row["step"]}.')
        for offset in offsets:
            epoch, index = divmod(position, blocks)
            if index == 0:
                raw = hashlib.sha256(f'{seed}/{epoch}'.encode()).digest()
                stride = int.from_bytes(raw[:8], 'little') % blocks
                while math.gcd(stride, blocks) != 1:
                    stride += 1
                block = int.from_bytes(raw[8:16], 'little') % blocks
            if type(offset) is not int or offset != block * context:
                raise ValueError(f'Wrong decoder offset for seed {seed} at step {row["step"]}, sample {position}.')
            sampled.update(data[4 * offset:4 * (offset + context)])
            block = (block + stride) % blocks
            position += 1
    return dict(seed=seed, batch=batch, context=context, contexts=position,
                offsets_sha256=digest([r['offsets'] for r in rows]), sampled_pairs_sha256=sampled.hexdigest())


def check_links(dataset, name, run, training, validation, test):
    def edge(split):
        return dict(run_id=dataset, reference='datasets/python', output=split)

    fit = dict(run_id=run, reference='recipes/' + name, output=None)
    if training != {'data': edge('train')}:
        raise ValueError(f'Wrong training data for {name}.')
    for split, observed in [('validation', validation), ('test', test)]:
        if observed != {'data': edge(split), '{recipe}': fit}:
            raise ValueError(f'Wrong fit or data for {name} on {split}.')


def capture(root):
    """Resolve the matrix, all data links and attempt directories in one project read."""
    with builds.opened(root / 'project') as project:
        report = matrix.run(project, read(root / 'design.json'), finalist='local', report=True)
        if not report['complete']:
            raise ValueError('The paired comparison is incomplete.')
        products = builds.products(project)
        paths = {p['run_id']: Path(p['directory']) for p in products}
        dataset, = [p['run_id'] for p in products if p['reference'] == 'datasets/python']
        data = builds.inspection_product(project, dataset)
        argv = builds.run_details(project, dataset)['argv']
        length = int(argv[-1]) if argv[-2] == '--length' else 128
        histories = {}
        for name, fit in report['fits'].items():
            run = fit['run']
            validation = report['validation']['runs'][name]
            test = report['runs'][name]
            check_links(dataset, name, run, builds.run_details(project, run)['inputs'],
                        builds.run_details(project, validation)['inputs'], builds.run_details(project, test)['inputs'])
            if 'recovery' in fit:
                histories[name] = []
                for attempt in fit['recovery']['attempts']:
                    row = builds.run_details(project, attempt['run'])
                    histories[name].append((Path(row['directory']) / 'output', attempt['steps'] + attempt['warmup_steps']))
    return report, paths, data, length, histories


def data_files(data):
    # Score and sample the exact bytes captured during the digest check.
    names = ['train.bin', 'validation.npz', 'test.npz']
    return integrity.verified_files(data['directory'], data['content_sha256'], names, limit=132 << 20,
                                    total_limit=136 << 20)


def training(path, rows):
    schedule = [(r['offsets'], r['lr']) for r in rows]
    tensors = load_file(path / 'model.safetensors')
    if not tensors or not all(np.isfinite(t).all() for t in tensors.values()):
        raise ValueError('Missing or nonfinite trained weights.')
    weights = {name: (list(t.shape), str(t.dtype), hashlib.sha256(t).hexdigest()) for name, t in tensors.items()}
    return dict(updates=len(rows), trace=digest(rows), schedule=digest(schedule), weights=digest(weights))


def paired_training(report, paths, histories, packed, length):
    results, segments, sampling = {}, {}, {}
    for arm, plan in report['plans'].items():
        count = plan['steps'] + plan['training']['warmup_steps']
        for seed in report['seeds']:
            name = f'span-{arm}-s{seed}'
            fit = report['fits'][name]
            path = paths[fit['run']]
            segments[name] = histories.get(name, [(path, count)])
            rows = trace(segments[name])
            window = fit['window']
            if window['context_length'] != length:
                raise ValueError('Training context differs from the packed evaluation length.')
            sampling[name] = sample_evidence(rows, packed, seed, window['batch_size'], length)
            results[name] = training(path, rows)
            if results[name]['updates'] != count:
                raise ValueError('Decoder update count differs from the matrix.')
    for seed in report['seeds']:
        if results[f'span-full-s{seed}']['schedule'] != results[f'span-local-s{seed}']['schedule']:
            raise ValueError('Training offsets or learning rates differ across paired arms.')
    return results, segments, sampling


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
def verify_panel(paths, data, report, split, length):
    with np.load(BytesIO(data[split + '.npz']), allow_pickle=False) as panel:
        rows, ids = panel['data'], panel['ids'].tolist()
    if (length not in (128, 512) or rows.dtype != np.uint8 or rows.shape != (32, length + 1)
            or len(ids) != 32 or not all(isinstance(k, str) and k for k in ids) or len(set(ids)) != 32):
        raise ValueError(f'Expected 32 distinct windows of {length} predictions.')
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
            losses.append(log_z - gold)
        observed = [r['value'] for r in saved]
        losses = np.stack(losses)
        means = losses.mean(axis=1)
        np.testing.assert_allclose(observed, means, rtol=0, atol=1e-5, equal_nan=False)
        completion = generate(model, b'def count(items):\n    ', 32, 23)
        if completion.hex() != read(evaluation / 'sample.json')['hex']:
            raise ValueError('Completion changed.')
        scores[name] = dict(mean=float(np.mean(observed)), rows=len(ids), generated=len(completion),
                            completion_sha256=hashlib.sha256(completion).hexdigest(),
                            values_sha256=digest(saved), predictions=length,
                            max_error=float(np.max(np.abs(np.subtract(observed, means)))))
        if length > 128:
            scores[name].update(first_128=float(losses[:, :128].mean()), remaining=float(losses[:, 128:].mean()))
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
    report, paths, product, length, histories = capture(root)
    dataset = product['id']
    data = data_files(product)
    packed = data['train.bin']
    trained, segments, sampling = paired_training(report, paths, histories, packed, length)
    panels = {split: hashlib.sha256(data[split + '.npz']).hexdigest() for split in ('validation', 'test')}
    result = dict(matrix=report['matrix'], training=trained, packed_sha256=hashlib.sha256(packed).hexdigest(),
                  packed_pairs=len(packed) // 4, panel_sha256=panels, sampling=sampling,
                  runs=[dataset, *[f['run'] for f in report['fits'].values()],
                        *report['validation']['runs'].values(), *report['runs'].values()],
                  validation=verify_panel(paths, data, report['validation'], 'validation', length),
                  test=verify_panel(paths, data, report, 'test', length))
    if weights:
        result['weights'] = inspect_weights(root / 'project', report)
    if direct:
        name = 'span-full-s17'
        result['control'] = control(direct, paths[report['fits'][name]['run']], segments[name])
        evaluation = paths[report['validation']['runs'][name]]
        result['control'].update(same_sample=read(evaluation / 'sample.json') == read(direct / 'sample.json'),
                                 same_values=read(evaluation / 'results.json')['values'] ==
                                 read(direct / 'results.json')['values'])
    return result


def check_replay(original, current):
    required = ('panel_sha256', 'packed_pairs', 'sampling')
    if any(key not in doc for doc in (original, current) for key in required):
        raise ValueError('Missing decoder input evidence. Rerun verify.py on both retained studies.')
    for key in ('matrix', 'packed_sha256', 'training', 'validation', 'test', *required):
        if original[key] != current[key]:
            raise ValueError(f'Decoder replay differs in {key}.')
    count = 1 + 3 * len(current['training'])
    if (any(len(doc['runs']) != count for doc in (original, current))
            or len(set(original['runs'] + current['runs'])) != 2 * count):
        raise ValueError('Replay needs distinct data, training and evaluation runs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--direct', type=Path)
    parser.add_argument('--replay-of', type=Path, help='require an exact match to a previous verification JSON file')
    parser.add_argument('--weights', action='store_true', help='compare all learned tensors on the first seed')
    args = parser.parse_args()
    checked = verify(args.root, args.direct, weights=args.weights)
    if args.replay_of:
        check_replay(read(args.replay_of), checked)
        checked['matched_replay'] = True
    print(json.dumps(checked, indent=2, allow_nan=False))
    if 'control' in checked:
        c = checked['control']
        if (any(c['differences'].values()) or c['byte_identical'] != c['tensors']
                or not c['same_sample'] or not c['same_values']):
            raise SystemExit('Direct and managed training differ. See control.')
