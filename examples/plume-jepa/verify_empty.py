"""Check the empty intervention from saved models, preserving training seeds as units."""
import argparse
import csv
import hashlib
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS
from tuldok_project.uncertainty import paired_t_margin
from verify import JEPA, products, read, require
from verify_readouts import gradient, simulate

COLUMNS = ('empty', 'interaction', 'raw', 'matched', 'shifted', 'next')
REGIONS = ('front', 'core', 'background')
PANELS = [('prior', 81_000_000, .5), ('ordinary', 82_000_000, 1.), ('sharp', 82_000_000, .5)]


def check(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-8, equal_nan=False)


def regions(y):
    g = gradient(y.reshape(-1, 24, 24)).reshape(y.shape)
    high = (g/g.max((2, 3), keepdims=True)).max(1) >= .5
    dense = (y/y.max((2, 3), keepdims=True)).max(1) >= .25
    return np.where(high, 0, np.where(dense, 1, 2))


def reference(pred, zero, truth, masks):
    # Construct corrected pairs in field units, then measure their differences.
    offset = zero-zero.mean(1, keepdims=True)
    other = np.concatenate([offset[1:], offset[:1]])
    moved = np.tile(offset, (1, 1, 2, 2))[:, :, 12:36, 12:36]
    pairs = [pred, pred-offset, pred-moved, pred-other]
    errors = [np.diff(pair-truth, axis=1)[:, 0]/2 for pair in pairs]
    z = np.diff(zero, axis=1)[:, 0]/2
    terms = [z*z, 2*z*errors[0], *(e*e for e in errors)]
    energy = np.linalg.norm(truth.reshape(len(truth), -1), axis=1)**2/2
    results = np.stack([[np.where(masks == i, field, 0.).sum((1, 2))/energy
                         for field in terms] for i in range(3)], axis=-1).transpose(1, 2, 0)
    check(results[:, :, 2]-results[:, :, 3], results[:, :, 1]-results[:, :, 0])
    check(results.sum(1), np.stack([f.sum((1, 2))/energy for f in terms], 1))
    for pair in pairs[1:]:
        check(pair.mean(1), pred.mean(1))
    return results


def scores(folder):
    records = {}
    with (products(folder)['steps/empty', '']/'empty.csv').open() as stream:
        for row in csv.DictReader(stream):
            key = row['cohort'], int(row['seed']), row['arm'], row['panel'], int(row['family']), row['region']
            require(key not in records, 'Repeated observation.')
            records[key] = [float(row[k]) for k in COLUMNS]
    return records


def check_sources(source):
    seen = set()
    for runs in source.values():
        for (name, _), folder in runs.items():
            if name.startswith('datasets/'):
                data = read(folder/'scenes.json')
                for key in ('initial_sha256', 'ordinary', 'sharp'):
                    seen.update(data.get(key, {}).values())
    require(seen, 'No source scenes.')
    return seen


@torch.no_grad()
def verify(six, twelve, folder):
    source = {'six': products(six), 'twelve': products(twelve)}
    seen = check_sources(source)
    data = scores(folder)
    result = {}
    for panel, start, width in PANELS:
        ids = range(start, start+128)
        frames, commands = simulate(ids, width)
        for initial in frames[:, 0, 0]:
            digest = hashlib.sha256(initial.tobytes()).hexdigest()
            require(digest not in seen, 'Repeated initial field.')
            seen.add(digest)
        x = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24))
        u = torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2))
        truth = frames[:, :, 16].astype('f8')
        masks = regions(truth)
        for cohort, seeds in COHORTS.items():
            for seed in seeds:
                for arm in ('direct', 'jepa'):
                    state = load_file(source[cohort][f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                    net = JEPA(16).eval()
                    net.load_state_dict({k: state[k] for k in net.state_dict()})
                    pairs = []
                    for field in (x, torch.zeros_like(x)):
                        h = net(field, u, True).numpy().astype('f8')
                        y = np.einsum('nchw,c->nhw', h, state['density'].numpy()) + state['density_bias'].item()
                        pairs.append(y.reshape(truth.shape))
                    key = cohort, seed, arm, panel
                    verified = reference(*pairs, truth, masks)
                    observed = np.array([[data.pop((*key, i, r)) for r in REGIONS] for i in ids])
                    check(observed, verified)
                    result[key] = observed.mean(0)
    require(not data, 'Unexpected observation.')
    return result


def summarize(data, path, prior):
    earlier = {}
    if prior:
        with prior.open() as stream:
            for r in csv.DictReader(stream):
                if r['panel'] == 'sharp' and float(r['cut']) == .5:
                    earlier[r['cohort'], int(r['seed'])] = [float(r[k+'_raw']) for k in REGIONS]
    rows, passed = [], []
    for panel, _, _ in PANELS:
        for cohort, seeds in COHORTS.items():
            values = []
            for seed in seeds:
                arms = [data[cohort, seed, arm, panel] for arm in ('direct', 'jepa')]
                if prior and panel == 'prior':
                    check(arms[1][:, 2]-arms[0][:, 2], earlier.pop((cohort, seed)))
                values.append(arms)
            cube = np.array(values)
            for k, region in enumerate((*REGIONS, 'whole')):
                direct, jepa = (cube[:, :, k] if k < 3 else cube.sum(2)).transpose(1, 0, 2)
                print(panel, cohort, region)
                for i, seed in enumerate(seeds):
                    row = dict(panel=panel, cohort=cohort, region=region, seed=seed)
                    for arm, scores in [('direct', direct), ('jepa', jepa)]:
                        row.update({arm+'_'+name: v for name, v in zip(COLUMNS, scores[i], strict=True)})
                    rows.append(row)
                for name, scores in [('direct', direct), ('jepa', jepa)]:
                    print(name, np.round(scores.mean(0), 7))
                raw = jepa[:, 2]-direct[:, 2]
                adjusted = jepa[:, 3]-direct[:, 3]
                effects = dict(raw=raw, matched=adjusted, direct=direct[:, 2]-direct[:, 3],
                               jepa=jepa[:, 2]-jepa[:, 3], shifted=jepa[:, 4]-jepa[:, 3],
                               other=jepa[:, 5]-jepa[:, 3], removed=raw-adjusted)
                for name, effect in effects.items():
                    m = statistics.mean(effect)
                    half = paired_t_margin(statistics.stdev(effect)/len(effect)**.5, len(effect))
                    print(f'{name:8} {m: .7f} [{m-half: .7f}, {m+half: .7f}] {sum(effect>0)}')
                    if panel == 'sharp' and region == 'background' and name in ('jepa', 'shifted', 'other', 'removed'):
                        passed.append(m > half)
    require(not earlier, 'Unexpected earlier seed.')
    print('Joint criterion', len(passed) == 8 and all(passed))
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('six', 'twelve', 'output', 'means'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--prior', type=Path, help='also compare W44 raw gaps against its seed CSV')
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    summarize(verify(args.six, args.twelve, args.output), args.means, args.prior)
