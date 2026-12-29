"""Rebuild the W17/W19 affine probes and verify the transfer experiment."""
import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS
from verify_constraints import JEPA, close, design, gradient, panel, products, require
from verify_motion import cases, displaced, loss, motions

SCALE = {'direct': 41/192, 'jepa': 7/24}
METHODS = ('raw', 'along', 'across', 'back')


def reconstruct(state, calibration, test):
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    x, _ = design(model, calibration, False)
    augmented = np.vstack([x, .1*np.eye(16, 17)])
    held, _ = design(model, test, False)
    for name, target in [('density', calibration[2]), ('magnitude', gradient(calibration[2]))]:
        weights = np.linalg.lstsq(augmented, np.r_[target.ravel(), np.zeros(16)], rcond=None)[0]
        close(weights[:-1], state[name].numpy())
        close(weights[-1], state[name+'_bias'].item())
        yield (held @ weights).reshape(test[2].shape)


@torch.no_grad()
def verify(six, twelve, output):
    saved = products(output)
    test = cases(78_000_000, 128)['sharp']
    truth = test[2]
    target = gradient(truth)
    vectors = motions(test[1])
    vectors.update(raw=np.zeros_like(vectors['along']), back=-vectors['along'])
    rows = {}
    with (saved['steps/transfer', '']/'transfer.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            key = (row['cohort'], row['arm'], int(row['seed']), row['method'], int(row['family']), int(row['future']))
            require(key not in rows, 'Repeated prediction.')
            rows[key] = [float(row[k]) for k in ('density', 'derived', 'learned')]
    results = {}
    for cohort, root, dataset, split, start in [('six', six, 'panel', 'train', 4_000_000),
                                                  ('twelve', twelve, 'plumes', 'validation', 7_000_000)]:
        runs = products(root)
        ids = range(start, start+32)
        calibration = panel(runs['datasets/'+dataset, ''], split, ids, 'ordinary')
        for seed in COHORTS[cohort]:
            for arm, scale in SCALE.items():
                state = load_file(runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                np.testing.assert_array_equal(state['calibration'].numpy(), ids)
                field, learned = reconstruct(state, calibration, test)
                for method in METHODS:
                    prefix = cohort, arm, seed, method
                    p = displaced(field, vectors[method], scale)
                    q = displaced(learned, vectors[method], scale)
                    expected = np.sqrt(np.column_stack([loss(p, truth), loss(gradient(p), target), loss(q, target)]))
                    actual = np.array([rows.pop((*prefix, i, j)) for i in range(78_000_000, 78_000_128) for j in (0, 1)])
                    close(actual, expected)
                    results[prefix] = actual.mean(axis=0)
    require(not rows, 'Unexpected test rows.')
    return results


def describe(name, v):
    half = {6: 2.5705818356363155, 12: 2.20098516009164}[len(v)]*stdev(v)/len(v)**.5
    print(name, mean(v), mean(v)-half, mean(v)+half, 'positive', int(sum(v > 0)))


def summarize(results):
    for cohort, seeds in COHORTS.items():
        print(cohort)
        groups = {}
        for arm in SCALE:
            for method in METHODS:
                data = np.stack([results[cohort, arm, s, method] for s in seeds])
                groups[arm, method] = data
                print(arm, method, data.mean(0))
            for method in ('raw', 'across', 'back'):
                describe(arm+' '+method+' minus along', (groups[arm, method]-groups[arm, 'along'])[:, 0])
        swings = {}
        for method in ('raw', 'along'):
            delta = groups['jepa', method]-groups['direct', method]
            for label, values in zip(('density', 'derived', 'learned'), delta.T, strict=True):
                describe(method+' '+label, values)
            swings[method] = delta[:, 1]-delta[:, 2]
            describe('swing '+method, swings[method])
        describe('swing reduction', swings['raw']-swings['along'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('six', 'twelve', 'output', 'means'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    results = verify(args.six, args.twelve, args.output)
    with args.means.open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow('cohort arm seed method density derived learned'.split())
        for pair, scores in results.items():
            writer.writerow([*pair, *scores])
    summarize(results)
