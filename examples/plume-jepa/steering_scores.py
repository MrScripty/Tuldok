"""Exchange background and steering contributions within matched frozen fit pairs."""
import csv
from pathlib import Path
import sys

import numpy as np


def gradient(field):
    return np.hypot(*[(np.roll(field, 1, axis)-np.roll(field, -1, axis))/2 for axis in (-1, -2)])


def relative(field, truth):
    denom = np.linalg.norm(truth, axis=(-2, -1))
    if not (np.isfinite(field).all() and np.isfinite(denom).all() and (denom > 0).all()):
        raise ValueError('Expected finite predictions and a nonzero target for every future.')
    return np.linalg.norm(field-truth, axis=(-2, -1))/denom


def exchange(pair, truth, route, split):
    """Return DD, DJ, JD, JJ errors. First letter supplies background, second supplies response."""
    if (pair.shape != (2, *truth.shape) or truth.ndim != 4 or truth.shape[1:] != (3, 24, 24)
            or route not in ('density', 'learned', 'via_density') or split not in ('neutral', 'midpoint')):
        raise ValueError('Use matched forecasts with two commands and a neutral future.')
    full = pair[:, :, :2]
    base = pair[:, :, 2:] if split == 'neutral' else full.mean(2, keepdims=True)
    response = full-base
    mixed = np.stack([full[0], base[0]+response[1], base[1]+response[0], full[1]])
    neutral = pair[:, :, 2]
    if route == 'via_density':
        mixed, neutral = gradient(mixed), gradient(neutral)
    if route != 'density':
        truth = gradient(truth)
    return relative(mixed, truth[:, :2]), relative(neutral, truth[:, 2])


def effects(means, neutral, route):
    # Positive gains always favor the expected winner, including when it loses.
    sign = 1 if route == 'learned' else -1
    loser, response, background, winner = means if sign == 1 else means[::-1]
    return dict(direct=means[0], jepa=means[3], neutral_direct=neutral[0], neutral_jepa=neutral[1],
                neutral_gap=sign*(neutral[0]-neutral[1]), gap=loser-winner,
                response_first=loser-response, response_last=background-winner,
                background_first=loser-background, background_last=response-winner,
                interaction=response+background-loser-winner)


def margin(row, component):
    return min(row['gap'], row[component+'_first']-row['gap']/2, row[component+'_last']-row['gap']/2)


def summarize(rows):
    if len(rows) < 2:
        raise ValueError('At least two independent pairs are required for omissions.')

    def average(held):
        return {key: np.mean([row[key] for row in held]) for key in rows[0]}

    mean = average(rows)
    result = dict(mean)
    for part in ('response', 'background'):
        result[part+'_passes'] = int(margin(mean, part) > 0)
        result[part+'_omissions_passing'] = sum(int(margin(average(rows[:i]+rows[i+1:]), part) > 0)
                                                for i in range(len(rows)))
    return result


def score(fields, output):
    fits, summary, arrays = [], [], {}
    with np.load(fields, allow_pickle=False) as data:
        np.testing.assert_array_equal(data['ids'], np.arange(93_000_000, 93_000_064))
        arrays['ids'] = data['ids']
        for cohort, n in [('six', 6), ('twelve', 12)]:
            seeds = arrays[cohort] = data[cohort]
            if seeds.shape != (n,) or len(set(seeds)) != n:
                raise ValueError('Incomplete or repeated fit pairs.')
            for width in ('sharp', 'ordinary'):
                truth = data[width]
                if truth.shape != (64, 3, 24, 24):
                    raise ValueError('Incomplete family panel.')
                for route in ('learned', 'via_density', 'density'):
                    field = 'magnitude' if route == 'learned' else 'density'
                    for split in ('neutral', 'midpoint'):
                        key = dict(cohort=cohort, width=width, route=route, split=split)
                        rows, panels, controls = [], [], []
                        for seed in seeds:
                            pair = np.stack([data[f'{width}/{cohort}/{seed}/{arm}/{field}']
                                             for arm in ('direct', 'jepa')])
                            errors, control = exchange(pair, truth, route, split)
                            panels.append(errors)
                            controls.append(control)
                            values = effects(errors.mean(-1).mean(-1), control.mean(-1), route)
                            rows.append(values)
                            fits.append(dict(**key, seed=int(seed), **values))
                        prefix = f'{cohort}/{width}/{route}'
                        arrays[prefix+'/'+split] = np.stack(panels)
                        arrays[prefix+'/control'] = np.stack(controls)
                        summary.append(dict(**key, **summarize(rows)))
    np.savez(output/'errors.npz', **arrays)
    for name, table in [('fits', fits), ('summary', summary)]:
        with (output/f'{name}.csv').open('x', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)


if __name__ == '__main__':
    score(Path(sys.argv[1]), Path(sys.argv[2]))
