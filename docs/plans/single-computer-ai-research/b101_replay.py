"""Check paired effect rankings on two trusted local studies against per-trip costs."""
import json
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1


TASKS = dict(shift=(720601, [('near', 'reverse'), ('equal_near', 'equal_reverse')]),
             priority=(720701, [('order_near', 'close_near'), ('order_reverse', 'close_reverse')]))


def check(change, trips, cases, follow):
    before, after = change['before'], change['after']
    ordinary, fast = [trips[speed, before]-trips[speed, after] for speed in ('base', 'fast')]
    diff = fast-ordinary
    report = change['paired_subset']['difference']
    ranking = report['ranking']
    np.testing.assert_allclose(report['by_seed'], diff.mean(axis=1), atol=1e-12, rtol=0)

    def worst(values):
        means = values.mean(axis=0)
        return sorted(np.flatnonzero(means < 0), key=lambda i: (means[i], cases[i]))

    losses = worst(diff)
    original = [cases[i] for i in worst(ordinary)[:5]]
    assert original == [r['case'] for r in change['ranking']['regressions']]
    assert len(losses) == ranking['regressed_cases']
    assert int((diff < 0).all(axis=0).sum()) == ranking['unanimous_regressions']
    assert int((diff < 0).any(axis=0).sum()) == ranking['seed_disagreement']['worse_on_any_seed']
    for i, row in zip(losses[:5], ranking['regressions'], strict=True):
        assert row['case'] == cases[i] and row['paired_case'] == cases[i].replace('base-', 'fast-')
        v = diff[:, i]
        assert (row['worse'], row['tied'], row['better']) == ((v < 0).sum(), (v == 0).sum(), (v > 0).sum())
        assert abs(row['mean']-v.mean()) < 1e-12
    if follow is None:
        follow = losses[:5]
    ranks = {i: k+1 for k, i in enumerate(losses)}
    for i, row in zip(follow, ranking['case_details'], strict=True):
        assert row['case'] == cases[i] and row['regression_rank'] == ranks.get(i)
        assert row['paired_case'] == cases[i].replace('base-', 'fast-')
        for key, matrix in zip(('baseline', 'candidate', 'by_seed'), (ordinary, fast, diff), strict=True):
            np.testing.assert_allclose(row[key], matrix[:, i], atol=1e-12, rtol=0)
    largest = losses[0]
    summary = dict(pair=[before, after], ordinary=original, decline=[cases[i] for i in losses[:5]],
                   losses=len(losses), worst_ordinary=float(ordinary[:, largest].mean()),
                   worst_fast=float(fast[:, largest].mean()), worst_count=int((diff[:, largest] < 0).sum()),
                   mean=float(diff.mean()), omit_worst=float(np.delete(diff, largest, axis=1).mean()),
                   mixed=int(((diff < 0).any(axis=0) & (diff > 0).any(axis=0)).sum()))
    return follow, summary


def fast_start(data):
    """Exploratory reconstruction for the largest loss in both shift comparisons."""
    def read(key):
        return data['fast-720601-'+key][100]

    state = data['base-720601-states'][100].copy()
    state[1] *= 1.5
    np.testing.assert_array_equal(state, read('states'))
    assert read('short_offer') == 0
    paths = []
    for name, expected in [('intact', 'deep'), ('cheap', 'short')]:
        commands = read(name).astype(np.float32)
        np.testing.assert_array_equal(commands, read(expected+'_actions'))
        x, v = state
        path = []
        for command in commands:
            v = .9*v+.045*command
            x = x+v
            path.append(x*x+.4*(v*v)+.002*(command*command))
        # Saved costs use a float32 torch reduction.
        assert abs(sum(map(float, path))-float(read(expected+'_cost'))) < 1e-7
        paths.append(np.array(path, dtype=float))
    gap = paths[0]-paths[1]
    assert 0 < gap[:2].sum() <= .00075 and gap[:2].sum() == read('short_gap')
    assert gap[:4].sum() < 0 and gap.sum() < 0
    assert read('near_extended') and not read('reverse_extended') and not read('equal_reverse_extended')
    assert read('intact')[0] != 0 and read('cheap')[0] == 0
    for key in ('near', 'reverse', 'equal_near', 'equal_reverse'):
        source = 'deep' if read(key+'_extended') else 'short'
        assert read(key+'_cost') == read(source+'_cost')
        np.testing.assert_array_equal(read(key+'_actions'), read(source+'_actions'))
    return float(gap[:2].sum()), float(gap[:4].sum()), bool(read('equal_near_extended'))


def verify(work, archive, logs, name, copy, start, pairs):
    folder = archive/('Steering '+name)
    pin, = [line.split()[0] for line in (folder/'input-pins.sha256').read_text().splitlines()
            if line.split()[1] == copy+'-scores/products.json']
    scores = folder/(copy+'-scores')
    metrics = [metric for pair in pairs for metric in pair]
    result = v1.compare_saved_seed_metrics(
        work/name/'project', scores, name, metrics, arms=['signal', 'clock'], paired_change='within-arm',
        metric_pairs=pairs, case_subset=dict(prefix='base-', count=2048, paired_prefix='fast-'),
        expect_inventory=pin, reading_limit=393216, limit=5, follow=True)
    suffix = f'-{name}-{copy}.json'
    assert result == json.loads((logs/('after'+suffix)).read_bytes())
    assert [r['seed'] for r in result['runs']] == list(range(301, 325))
    panels = range(start, start+4)
    cases = [f'base-{p}-{i}' for p in panels for i in range(512)]
    trips = {(s, m): [] for s in ('base', 'fast') for m in metrics}
    runs, fits, checks = [], [], []
    for r in result['runs']:
        arm = r['arms']['clock']
        assert arm['subject'] == f"timing-clock-{r['seed']}"
        run = arm['run_id']
        runs.append(run)
        fits.append(result['fit_inputs']['by_evaluation'][run]['run_id'])
        with np.load(scores/run/'episodes.npz', allow_pickle=False) as data:
            if name == 'shift':
                checks.append(fast_start(data))
            for (speed, metric), arrays in trips.items():
                arrays.append(np.concatenate([data[f'{speed}-{p}-{metric}_cost'] for p in panels]))
    trips = {key: np.array(rows, dtype=np.longdouble) for key, rows in trips.items()}
    follow, summaries = None, []
    for pair, change in zip(pairs, result['paired_changes'], strict=True):
        assert pair == (change['before'], change['after']) and change['better'] == 'lower'
        follow, summary = check(change, trips, cases, follow)
        summaries.append(summary)
        del change['paired_subset']['difference']['ranking']
    assert result == json.loads((logs/('before'+suffix)).read_bytes())
    if checks:
        assert all(row['decline'][0] == 'base-720601-100' for row in summaries)
        short, deep, extended = zip(*checks, strict=True)
        summaries[0]['exploratory'] = dict(two=[min(short), max(short)], four=[min(deep), max(deep)],
                                           matched_extensions=sum(extended))
    return runs, fits, summaries


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    work, archive, logs = map(Path, sys.argv[1:])
    results = {}
    for name, (start, pairs) in TASKS.items():
        a, b = [verify(work, archive, logs, name, c, start, pairs) for c in ('study', 'replay')]
        assert len(set(a[0]+b[0])) == 48 and a[1:] == b[1:] and len(set(a[1])) == 24
        results[name] = a[2]
    print(json.dumps(results, indent=2, allow_nan=False))
