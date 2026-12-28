"""Sensitivity of the nominal 95% crossed interval to sample size and variance structure."""
import random

import numpy as np

from tuldok_project import study_runs, uncertainty


def verify_first(effects, endpoints):
    """Check the vectorized calculation against a complete public analysis of the first panel."""
    def panel(side, seed, values):
        name = f'{side}-{seed}'
        fit = dict(seed=seed, continued=False, design_sha256=side, run=name)
        evidence = dict(fit=fit, training_runs=[name])
        rows = {(f'case-{i:03d}', ()): (float(value), None) for i, value in enumerate(values)}
        return study_runs.Panel(evidence, rows)

    pairs = [(panel('a', i, np.zeros_like(row)), panel('b', i, row)) for i, row in enumerate(effects)]
    study = study_runs.Study(dict(cases=dict(count=effects.shape[1])), pairs)
    interval = uncertainty.analyse(study, unit='fit-case')['interval']
    np.testing.assert_allclose(endpoints, [interval['low'], interval['high']], rtol=0, atol=1e-12)


def frequencies(draws, size):
    indices = (draws * size).astype(int)
    return np.stack([np.bincount(row, minlength=size) for row in indices]) / size


def measure(fits, cases):
    rng = random.Random(20261119)
    # Each row represents one bootstrap draw. The tool resets the stream for each new study.
    draws = np.array([[rng.random() for _ in range(fits + cases)] for _ in range(2000)])
    rows = frequencies(draws[:, :fits], fits)
    columns = frequencies(draws[:, fits:], cases)
    weights = (rows[:, :, None] * columns[:, None, :]).reshape(len(draws), -1)
    generator = np.random.default_rng(20261227)
    counts = dict(seed=0, case=0, additive=0, cell=0)
    for batch in range(20):
        seed = generator.normal(size=(100, fits, 1))
        case = generator.normal(size=(100, 1, cases))
        cell = generator.normal(size=(100, fits, cases))
        for name, values in zip(counts, (seed, case, seed + case, cell), strict=True):
            panels = np.broadcast_to(values, cell.shape)
            means = panels.reshape(len(panels), -1) @ weights.T
            low, high = np.quantile(means, [.025, .975], axis=1)
            if batch == 0:
                verify_first(panels[0], [low[0], high[0]])
            counts[name] += int(np.count_nonzero((low <= 0) & (high >= 0)))
    print(fits, cases, counts)


if __name__ == '__main__':
    measure(4, 400)
    measure(32, 50)
