"""Audit the W48 intervention and score the same families across the crossed fits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from verify import products, read, require
from verify_readouts import JEPA, check_model, check_training, panel
from prepare_readouts import crossings


def check_stream(fit, seed, stream, order, arm, quick):
    steps = 8 if quick else {'direct': 698, 'jepa': 687}[arm]
    common = 8 if quick else 687
    expected = dict(seed=seed, stream=stream, order=order, objective=arm, steps=steps-2,
                    width=16, conditioned=True, paired_steps=common, batch=8)
    require(fit['config'] == expected and fit['steps'] == steps, 'Unexpected recipe settings')
    torch.manual_seed(seed)
    initial = b''.join(p.detach().numpy().tobytes() for p in JEPA(16).parameters())
    require(sha256(initial).hexdigest() == fit['initial_sha256'], 'Unexpected initialization')
    rng = torch.Generator().manual_seed(stream + 1)
    # Two futures, 41 starting windows in each. Reconstruct all draws in one call.
    indices = torch.randint((4 if quick else 96)*2*41, (steps, 8), generator=rng)
    rows = [row.tobytes() for row in indices.numpy().astype('<i8')]
    if order == 'reverse':
        rows = rows[common-1::-1] + rows[common:]
    for key, expected_rows in [('windows', rows), ('prefix', rows[:common]), ('sorted_batches', sorted(rows))]:
        require(sha256(b''.join(expected_rows)).hexdigest() == fit[key+'_sha256'], 'Unexpected '+key)


def check_equal(runs, name, previous, old):
    left = load_file(runs['recipes/'+name, '']/'probe.safetensors')
    right = load_file(previous['recipes/'+old, '']/'probe.safetensors')
    require(left.keys() == right.keys(), 'Different tensor inventory')
    for key in left:
        torch.testing.assert_close(left[key], right[key], rtol=0, atol=0, msg=f'{name} {key}')
    with (np.load(runs['benchmarks/test', name]/'fields.npz') as a,
          np.load(previous['benchmarks/test', old]/'fields.npz') as b):
        require(set(a.files) == set(b.files), 'Different forecast inventory')
        for key in a.files:
            np.testing.assert_array_equal(a[key], b[key])


def family_scores(output, domain, ids):
    values = {(v['case'], v['group']['future'], v['group']['method']): v['value']
              for v in read(output/'results.json')['values'] if v['metric'] == domain}
    return {method: np.array([[values[f'scene-{i}', future, method] for future in ('continue', 'turn')]
                              for i in ids]).mean(axis=1) for method in ('magnitude', 'density')}


def contrasts(counts, low, high):
    effects = {}
    for order in ('original', 'reverse'):
        a, b, c, d = (counts[i, j, order] for i in (low, high) for j in (low, high))
        init = [c-a, d-b]
        stream = [b-a, d-c]
        effects[order] = dict(initialization=init, stream=stream, interaction=d-c-b+a,
                              initialization_pass=min(init) >= 30, stream_pass=min(stream) >= 30)
    differences = [counts[i, j, 'reverse']-counts[i, j, 'original'] for i in (low, high) for j in (low, high)]
    effects.update(order=differences, large_order_change=any(abs(d) >= 30 for d in differences))
    return effects


@torch.no_grad()
def verify(directory, quick, original=None, study=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    historical = products(original) if original else None
    previous = products(study) if study else None
    require(len(runs) == 33, 'Expected 16 paired-arm trainings and evaluations plus data')
    data = runs['datasets/plumes', '']
    check_training(data, quick)
    calibration_ids = range(10000000, 10000002) if quick else range(7000000, 7000032)
    tests = range(11000000, 11000004) if quick else range(8000000, 8000064)
    calibration = panel(data, 'validation', calibration_ids, 'ordinary')
    cases = {k: panel(data, 'test', tests, k) for k in ('ordinary', 'sharp')}
    report = dict(quick=quick, cells=[])
    counts = {domain: {} for domain in cases}
    for seed, stream, order in crossings(quick):
        cell = dict(seed=seed, stream=stream, order=order)
        scores = {}
        for arm in ('direct', 'jepa'):
            name = f'{arm}-s{seed}-w{stream}-{order}'
            recipe = runs['recipes/'+name, '']
            output = runs['benchmarks/test', name]
            check_stream(read(recipe/'fit.json'), seed, stream, order, arm, quick)
            require(read(output/'results.json')['subject'] == name, 'Wrong result subject')
            cell[arm] = check_model(recipe, output, calibration, cases, calibration_ids, tests)
            scores[arm] = {domain: family_scores(output, domain, tests) for domain in cases}
            if historical and seed == stream and order == 'original':
                check_equal(runs, name, historical, f'{arm}-s{seed}')
            if previous:
                check_equal(runs, name, previous, name)
        for domain in cases:
            gaps = {m: scores['jepa'][domain][m] - scores['direct'][domain][m] for m in ('magnitude', 'density')}
            mask = (gaps['magnitude'] < 0) & (gaps['density'] > 0)
            count = int(mask.sum())
            counts[domain][seed, stream, order] = count
            cell[domain] = dict(count=count, families=np.array(tests)[mask].tolist(),
                                gaps={m: float(v.mean()) for m, v in gaps.items()})
        report['cells'].append(cell)
    if not quick:
        require([counts['sharp'][i, i, 'original'] for i in (227, 233)] == [5, 63], 'W47 mismatch')
        report['effects'] = {d: contrasts(counts[d], 227, 233) for d in cases}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--original', type=Path, help='compare original diagonal with matching W19 export')
    parser.add_argument('--study', type=Path, help='require identical tensors and forecasts on replay')
    args = parser.parse_args()
    print(json.dumps(verify(**vars(args)), allow_nan=False, indent=2))
