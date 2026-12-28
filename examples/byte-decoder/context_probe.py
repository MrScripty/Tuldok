"""Switch attention masks on verified final weights. Score the same validation bytes on CPU."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from statistics import mean
from zipfile import BadZipFile, ZipFile

import numpy as np
from safetensors import SafetensorError
from safetensors.torch import load
import torch

from tuldok_project import builds, integrity, matrix, study_runs
from tuldok_project.errors import ProjectError

from diagnose import losses, read, require
from model import Decoder


def switch(model, rows, window, expected):
    """The first window is a negative control. Both masks allow exactly the same keys there."""
    require(0 < window < rows.shape[1] - 1, 'Need validation positions beyond the local window.')
    original = model.window
    require(original in (0, window), 'Unexpected original attention window.')
    baseline = losses(model, rows)
    error = max(abs(a - b) for a, b in zip(baseline.mean(1).tolist(), expected, strict=True))
    require(error <= 1e-5, 'Could not reproduce the original validation case losses.')
    try:
        model.window = window if original == 0 else 0
        changed = losses(model, rows)
    finally:
        model.window = original
    delta = changed - baseline
    prefix = delta[:, :window].abs().max().item()
    require(prefix <= 1e-5, 'Changing the mask affected the unchanged prefix.')
    return dict(replay_max_error=error, prefix_max_error=prefix, changes=delta[:, window:].mean(1).tolist(),
                original=baseline[:, window:].mean().item(), switched=changed[:, window:].mean().item())


def capture(root):
    """Resolve one matrix and the exact producers of every score under the project lock."""
    with builds.opened(root / 'project') as project:
        report = matrix.run(project, read(root / 'design.json'), report=True)
        require(report['complete'] and report['target'] == 'benchmarks/span-validation'
                and report['metric'] == 'nll' and report['control'] == 'full'
                and set(report['comparisons']) == {'local'}, 'Build a complete span validation matrix first.')
        data, = builds.products(project, 'datasets/python')
        dataset = builds.inspection_product(project, data['run_id'])
        fits, pairs = {}, []
        for seed in report['seeds']:
            pair = []
            for arm in ('full', 'local'):
                name = f'span-{arm}-s{seed}'
                run = report['fits'][name]['run']
                evaluation = report['runs'][name]
                row = builds.run_details(project, run)
                scored = builds.run_details(project, evaluation)['inputs']
                require(row['inputs']['data']['run_id'] == scored['data']['run_id'] == dataset['id']
                        and row['inputs']['data']['output'] == 'train' and scored['data']['output'] == 'validation'
                        and scored['{recipe}']['run_id'] == run, 'Fit and validation inputs differ.')
                fits[seed, arm] = builds.inspection_product(project, run), json.loads(row['settings'])
                pair.append(evaluation)
            pairs.append(pair)
        study = study_runs.read(project, 'nll', pairs)
    return report, dataset, fits, study


def contents(product, name, limit):
    require(product['current'] and product['commit'] and not product['scratch'] and not product['adopted'],
            'Use intact committed products from the current study.')
    return integrity.verified_files(product['directory'], product['content_sha256'], [name], limit=limit)[name]


def panel(data):
    raw = contents(data, 'validation.npz', 1 << 20)
    with ZipFile(BytesIO(raw)) as archive:
        require(len(archive.infolist()) == 2 and sum(f.file_size for f in archive.infolist()) <= 1 << 20,
                'Unexpected validation archive.')
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        cases, rows = arrays['ids'], arrays['data']
    require(cases.shape == (32,) and cases.dtype.kind == 'U' and len(set(cases.tolist())) == 32
            and rows.dtype == np.uint8 and rows.shape in ((32, 129), (32, 513)), 'Unexpected validation windows.')
    return cases.tolist(), torch.from_numpy(rows.astype(np.int64))


def analyze(root):
    report, dataset, fits, study = capture(root)
    cases, rows = panel(dataset)
    arms = {'full': [], 'local': []}
    for seed, pair in zip(report['seeds'], study.pairs, strict=True):
        cfg = fits[seed, 'full'][1]
        window = cfg['context'] // 4
        require(cfg['seed'] == seed and cfg['window'] == 0 and cfg['context'] in (128, 512)
                and (cfg['width'], cfg['layers'], cfg['heads']) in ((96, 3, 3), (512, 16, 8))
                and fits[seed, 'local'][1] == dict(cfg, window=window), 'Expected matched byte decoder settings.')
        for arm, observed in zip(arms, pair, strict=True):
            product, settings = fits[seed, arm]
            require(observed.rows.keys() == {(c, ()) for c in cases}, 'Mismatched validation IDs.')
            expected = [observed.rows[case, ()][0] for case in cases]
            with torch.device('meta'):
                model = Decoder(settings)
            weights = load(bytes(contents(product, 'model.safetensors', 256 << 20)))
            require(all(w.dtype == torch.float32 and w.isfinite().all() for w in weights.values()),
                    'Expected finite FP32 weights.')
            model.load_state_dict(weights, assign=True)
            result = switch(model, rows, window, expected)
            arms[arm].append(dict(result, seed=seed, fit=product['id'], content_sha256=product['content_sha256'],
                                  evaluation=observed.evidence['run'], difference=mean(result['changes'])))
            del model, weights
    summaries = {}
    for arm, records in arms.items():
        changes = [mean(column) for column in zip(*(r['changes'] for r in records), strict=True)]
        worse = sorted(((d, c) for d, c in zip(changes, cases, strict=True) if d > 0), key=lambda p: (-p[0], p[1]))
        summaries[arm] = dict(fits=records, difference=mean(changes), worse=len(worse),
                              largest=[dict(case=c, difference=d) for d, c in worse[:5]])
    return dict(format='decoder_context_probe_v1', matrix=report['matrix'], data=dataset['id'], cases=cases,
                window=window, predictions=rows.shape[1] - 1, arms=summaries, units='nats per byte',
                contrast='switched minus original, after the first window',
                interpretation='Descriptive mask changes on fixed weights and validation bytes. '
                               'Information can still pass through multiple layers.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    try:
        print(json.dumps(analyze(args.root), indent=2, allow_nan=False))
    except (BadZipFile, KeyError, ValueError, OSError, RuntimeError, SafetensorError, ProjectError) as error:
        parser.error(str(error))
