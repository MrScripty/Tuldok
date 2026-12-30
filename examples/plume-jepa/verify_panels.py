"""Recompute all panel scores from the two teacher exports using augmented least squares."""
import argparse
from contextlib import ExitStack
import csv
from itertools import product
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS, WIDTHS
from verify import JEPA, error, products, read, require
from verify_components import features, gradient, solve

ARMS = ('direct', 'jepa', 'radial', 'center')
METRICS = ('field', 'raw', 'components', 'density')


def check_scores(observed, model, calibration, panels, historical, own):
    weights = [solve(*features(model, panel, 'ordinary')) for panel in calibration]
    recorded = {}
    for item in read(historical/'results.json')['values']:
        key = item['metric'], item['case'], item['group']['future']
        require(key not in recorded, 'Repeated historical row.')
        recorded[key] = item['value']
    for t, panel in enumerate(panels):
        for w, width in enumerate(WIDTHS):
            x, density = features(model, panel, width)
            truth = np.hypot(*gradient(density))
            for c, coef in enumerate(weights):
                rho, raw, dx, dy = np.moveaxis(x @ coef[:-1]+coef[-1], -1, 0)
                expected = [error(rho, density), error(raw, truth), error(np.hypot(dx, dy), truth),
                            error(np.hypot(*gradient(rho)), truth)]
                np.testing.assert_allclose(observed[c, t, w], np.array(expected).reshape(4, 64, 2),
                                           atol=1e-8, rtol=0, equal_nan=False)
                if t == c == own:
                    for m, metric in enumerate(METRICS):
                        original = [[recorded.pop((width+'_'+metric, f'scene-{scene}', future))
                                     for future in ('continue', 'turn')] for scene in panel['ids']]
                        np.testing.assert_allclose(observed[c, t, w, m], original, atol=1e-8, rtol=0, equal_nan=False)
    require(not recorded, 'Unmatched historical rows.')


def check_effects(folder, data):
    failures = {}
    for filename, count in [('cells', 64), ('omissions', 864), ('effects', 48)]:
        seen = set()
        with (folder/(filename+'.csv')).open() as stream:
            for row in csv.DictReader(stream):
                w, m = WIDTHS.index(row['width']), METRICS.index(row['metric'])
                if filename == 'cells':
                    i, j, k = [tuple(COHORTS).index(row[f]) for f in ('fits', 'calibration', 'test')]
                    observed = data[row['fits']][:, :, j, k, w, m]
                    for a, arm in enumerate(ARMS):
                        np.testing.assert_allclose(float(row[arm]), 100*observed[:, a].mean(), atol=1e-9, rtol=0)
                    key = w, m, i, j, k
                else:
                    key = w, m, row['arm'], row['factor'], row.get('cohort'), row.get('omitted')
                    require(row['arm'] in ('center', 'radial'), 'Unexpected arm.')
                    check_effect(row, data, w, m)
                    if filename == 'omissions':
                        require(row['cohort'] in COHORTS, 'Unexpected omitted cohort.')
                        failures[key[:4]] = failures.get(key[:4], 0) + (row['dominant'] == 'False')
                    else:
                        require(failures[key[:4]] == int(row['failed_omissions']), 'Wrong omission count.')
                require(key not in seen, 'Repeated summary.')
                seen.add(key)
        require(len(seen) == count, 'Unexpected summary size.')


def check_effect(row, data, w, m):
    axis = ('fits', 'calibration', 'test').index(row['factor'])
    cube = []
    for cohort, seeds in COHORTS.items():
        values = data[cohort]
        if cohort == row.get('cohort'):
            values = np.delete(values, seeds.index(int(row['omitted'])), axis=0)
        paired = values[:, 1] - values[:, ARMS.index(row['arm'])]
        cube.append(100*paired[:, :, :, w, m].mean((0, 3, 4)))
    # Each factor moves first or last twice in six orders, and after either single switch once.
    delta = np.array(cube)
    shift = delta[1, 1, 1] - delta[0, 0, 0]
    changes = (np.take(delta, 1, axis) - np.take(delta, 0, axis)).ravel()
    effect = changes @ np.array([2, 1, 1, 2])/6
    expected = [shift, effect, min(changes), max(changes)]
    observed = [float(row[k]) for k in ('contrast', 'contribution', 'smallest', 'largest')]
    np.testing.assert_allclose(observed, expected, atol=1e-9, rtol=0)
    require(row['dominant'] == str(shift > 0 and effect > shift/2 and min(changes) > 0), 'Bad decision.')


@torch.no_grad()
def verify(output, six, twelve):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(output)
    sources = [products(directory) for directory in (six, twelve)]
    with ExitStack() as stack:
        arrays = stack.enter_context(np.load(runs['steps/cross', '']/'errors.npz'))
        data = dict(arrays)
        require(tuple(data['arms']) == ARMS and tuple(data['metrics']) == METRICS, 'Unexpected score axes.')
        calibration, panels = [[stack.enter_context(np.load(source['datasets/plumes', '']/(split+'.npz')))
                                for source in sources] for split in ('validation', 'test')]
        for f, (cohort, seeds) in enumerate(COHORTS.items()):
            np.testing.assert_array_equal(data[cohort+'_seeds'], seeds)
            for i, j in product(range(len(seeds)), range(len(ARMS))):
                name = f'{ARMS[j]}-s{seeds[i]}'
                state = load_file(sources[f]['recipes/'+name, '']/'probe.safetensors')
                model = JEPA(16).eval()
                model.load_state_dict({key: state[key] for key in model.state_dict()})
                check_scores(data[cohort][i, j], model, calibration, panels, sources[f]['benchmarks/test', name], f)
        check_effects(runs['steps/effects', ''], data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('output', 'six', 'twelve'):
        parser.add_argument(key, type=Path)
    verify(**vars(parser.parse_args()))
