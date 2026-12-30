"""Verify the signed-gradient experiment offline using an independent least-squares solve."""
import argparse
import json
import math
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project.uncertainty import paired_t_margin
from verify import JEPA, products, read, require

SEEDS = (203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281, 293)


def close(actual, expected):
    actual = np.asarray(actual)
    require(np.shape(actual) == np.shape(expected) and np.isfinite(actual).all(), 'Bad shape or nonfinite values.')
    np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-9, equal_nan=False)


def gradient(x):
    a = np.pad(x, ((0, 0), (1, 1), (1, 1)), mode='wrap')
    return (a[:, 1:-1, 2:] - a[:, 1:-1, :-2])/2, (a[:, 2:, 1:-1] - a[:, :-2, 1:-1])/2


def features(model, panel, width):
    images = panel[width].reshape(-1, 2, 24, 24)
    commands = panel['actions'].reshape(-1, 8, 24, 24, 2)
    hidden = model(torch.from_numpy(images[:, 0]), torch.from_numpy(commands), True)
    return hidden.permute(0, 2, 3, 1).numpy().astype('f8'), images[:, 1].astype('f8')


def solve(x, density):
    """Use an augmented design matrix with one unpenalized intercept column."""
    dx, dy = gradient(density)
    targets = np.stack([density, np.hypot(dx, dy), dx, dy], axis=-1).reshape(-1, 4)
    design = np.column_stack((x.reshape(-1, 16), np.ones(len(targets))))
    return np.linalg.lstsq(np.vstack([design, 0.1*np.eye(16, 17)]),
                           np.vstack([targets, np.zeros((16, 4))]), rcond=None)[0]


def check_subject(recipe, output, subject, calibration, panel, *, score_field=False):
    state = load_file(recipe/'probe.safetensors')
    np.testing.assert_array_equal(state['calibration'].numpy(), calibration['ids'])
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    coefficients = solve(*features(model, calibration, 'ordinary'))
    expected, scores = {}, {}
    with np.load(output/'fields.npz') as saved:
        np.testing.assert_array_equal(saved['ids'], panel['ids'])
        for i, name in enumerate(('density', 'magnitude', 'dx', 'dy')):
            source = state if i < 2 else saved
            close(source[name], coefficients[:-1, i])
            close(source[name+'_bias'], coefficients[-1, i])
        for width in ('ordinary', 'sharp'):
            x, density = features(model, panel, width)
            truth = np.hypot(*gradient(density))
            close(saved[width+'_truth'], truth)
            rho, raw, dx, dy = np.moveaxis(x @ coefficients[:-1] + coefficients[-1], -1, 0)
            extra = ('field', rho) if score_field else ('clipped', np.maximum(raw, 0))
            for method, forecast in [('raw', raw), extra,
                                     ('components', np.hypot(dx, dy)), ('density', np.hypot(*gradient(rho)))]:
                metric = width+'_'+method
                close(saved[metric], forecast)
                target = density if method == 'field' else truth
                errors = np.sqrt(((forecast-target)**2).sum((1, 2))/(target**2).sum((1, 2)))
                scores[metric] = float(errors.reshape(-1, 2).mean(1).mean())
                for scene, values in zip(panel['ids'], errors.reshape(-1, 2), strict=True):
                    for future, value in zip(('continue', 'turn'), values, strict=True):
                        expected[f'scene-{scene}', metric, future] = value
    result = read(output/'results.json')
    benchmark = 'test' if score_field else 'fronts'
    require(result['subject'] == subject and result['benchmark'] == benchmark, 'Unexpected result identity.')
    for row in result['values']:
        key = row['case'], row['metric'], row['group']['future']
        require(key in expected and set(row['group']) == {'future'}, 'Unexpected or repeated observation.')
        reference = expected.pop(key)
        close(row['value'], reference)
        if score_field:
            require(abs(row['value']-reference) <= 1e-8, 'Teacher study absolute error exceeds tolerance.')
    require(not expected, 'Missing observations.')
    return scores


@torch.no_grad()
def verify(directory, quick):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    seeds = (307, 311) if quick else SEEDS
    require(len(runs) == 2 + 4*len(seeds), 'Choose the full export for this profile.')
    parent, new = runs['datasets/plumes', ''], runs['datasets/fronts', '']
    old, fresh = [read(folder/'scenes.json') for folder in (parent, new)]
    hashes = [h for record in (old, fresh) for group in record.values() for h in group.values()]
    require(len(hashes) == len(set(hashes)) == (22 if quick else 448), 'Missing or repeated initial fields.')
    with np.load(parent/'validation.npz') as calibration, np.load(new/'test.npz') as panel:
        ids = np.arange(13_000_000, 13_000_004) if quick else np.arange(12_000_000, 12_000_096)
        np.testing.assert_array_equal(ids, panel['ids'])
        np.testing.assert_array_equal(calibration['ids'], np.arange(10_000_000, 10_000_002) if quick
                                      else np.arange(7_000_000, 7_000_032))
        require(all(set(fresh[w]) == set(map(str, ids)) for w in ('sharp', 'ordinary'))
                and not any(set(map(str, ids)).intersection(w) for w in old.values()), 'Unexpected families.')
        results = []
        for seed in seeds:
            reports, scores = [], {}
            for arm in ('direct', 'jepa'):
                name = f'{arm}-s{seed}'
                recipe = runs['recipes/'+name, '']
                fit = read(recipe/'fit.json')
                require(fit['config']['seed'] == seed and fit['config']['objective'] == arm, 'Unexpected fit.')
                train_steps = 8 if quick else (698 if arm == 'direct' else 687)
                require(fit['steps'] == train_steps and fit['config']['paired_steps'] == (8 if quick else 687),
                        'Unexpected number of updates.')
                reports.append(fit)
                scores[arm] = check_subject(recipe, runs['benchmarks/fronts', name], name, calibration, panel)
            for key in ('initial_sha256', 'prefix_sha256'):
                require(reports[0][key] == reports[1][key], 'Unpaired fits.')
            results.append(dict(seed=seed, **scores))
    summaries = {}
    for metric in results[0]['direct']:
        gaps = [pair['jepa'][metric]-pair['direct'][metric] for pair in results]
        summaries[metric] = dict(direct=statistics.mean(r['direct'][metric] for r in results),
                                 jepa=statistics.mean(r['jepa'][metric] for r in results),
                                 gap=statistics.mean(gaps), direct_wins=sum(x > 0 for x in gaps))
        if metric == 'sharp_components' and not quick:
            margin = paired_t_margin(statistics.stdev(gaps)/math.sqrt(len(gaps)), len(gaps))
            summaries[metric]['interval95'] = [statistics.mean(gaps)-margin, statistics.mean(gaps)+margin]
    return dict(quick=quick, pairs=results, summary=summaries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.quick), indent=2, allow_nan=False))
