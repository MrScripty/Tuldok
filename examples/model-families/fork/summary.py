"""Summarize matched costs and paired timing orders after replay.py checks."""
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

from tuldok_project import v1

METHODS = ('short', 'deep', 'complete')
PANELS = range(721001, 721005)


def contrast(base, complete, changed):
    gain = base-complete
    assert gain.shape == (24, 4, 512)
    fits = gain.mean(axis=(1, 2))
    panels = gain.mean(axis=(0, 2))
    worst = np.unravel_index(gain.argmin(), gain.shape)
    return dict(mean=float(gain.mean()), better=int(sum(fits > 0)), worse=int(sum(fits < 0)),
                per_fit=fits.tolist(), per_panel=panels.tolist(),
                omit_fit=((fits.sum()-fits)/23).tolist(), omit_panel=((panels.sum()-panels)/3).tolist(),
                changes=int(changed.sum()), helped=int((gain > 0).sum()), harmed=int((gain < 0).sum()),
                worst_loss=float(max(0, -gain.min())),
                worst_case='%d/%d-%d' % (401+worst[0], 721001+worst[1], worst[2]) if gain.min() < 0 else None,
                passes=bool(min(fits) >= 0 and min(panels) > 0 and fits.sum() > max(fits)))


def read(folder, mode, pin, *, batched):
    scores = folder/'scores'
    info = v1.verify_saved_benchmark_inputs(scores, 'fork', expect=pin)
    filename = ('batched-' if batched else '')+mode+'.json'
    timing = json.loads((folder/filename).read_bytes())
    checked = json.loads((folder/'check.json').read_bytes())
    assert timing['inventory'] == checked['inventory'] == pin and timing['mode'] == mode
    direction = 1 if mode == 'forward' else -1
    records = timing['records']
    assert list(map(int, records)) == list(range(401, 425))[::direction]
    assert set(info['roots']) == {r['run'] for r in records.values()}
    times, work = [], []
    costs, skips = [], []
    for k in sorted(records):
        row = records[k]
        assert checked['records'][k] == dict(row, panels={})
        assert list(map(int, row['panels'])) == list(PANELS)[::direction]
        with np.load(scores/row['run']/'episodes.npz', allow_pickle=False) as data:
            for n in PANELS:
                orders = row['panels'][str(n)]
                assert list(map(tuple, orders)) == list(permutations(METHODS))[::direction]
                times.append([[median(o[m][i] for o in orders) for i in (0, 1)] for m in METHODS])
                sizes = [data[f'{n}-{m}_work'] for m in METHODS]
                work.append([[len(s), s.sum()] for s in sizes])
                costs.append([data[f'{n}-{m}'] for m in METHODS])
                skips.append([data[f'{n}-{m}_skip'] for m in METHODS])
    assert v1.verify_saved_benchmark_inputs(scores, 'fork', expect=pin) == info
    durations = np.array(times)
    assert np.isfinite(durations).all() and durations.min() > 0

    def arrange(values):
        return np.array(values).transpose(1, 0, 2).reshape(3, 24, 4, 512)

    totals = np.sum(work, axis=0)
    if batched:
        totals[:2, 0] -= 30*len(work)  # checked per batch in batching.py
    return checked, arrange(costs), arrange(skips), totals, durations.sum(axis=0)/1e6


def summarize(first, second):
    ids, costs, skips, work, a = first
    other, replay, choices, counts, b = second
    assert len({r['run'] for copy in (ids, other) for r in copy['records'].values()}) == 48
    assert [ids['records'][k]['fit'] for k in sorted(ids['records'])] == [
        other['records'][k]['fit'] for k in sorted(other['records'])]
    for x, y in ((costs, replay), (skips, choices), (work, counts)):
        np.testing.assert_array_equal(x, y, strict=True)
    return dict(methods=METHODS, cost=costs.mean(axis=(1, 2, 3)).tolist(), work=work.tolist(),
                times_ms=[a.tolist(), b.tolist()],
                saves_ten_percent=all(bool((t[2] <= .9*t[:2]).all()) for t in (a, b)),
                contrasts={m: contrast(costs[i], costs[2], skips[i] != skips[2])
                           for i, m in enumerate(METHODS[:2])})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    directory, first, second, strategy = sys.argv[1:]
    assert strategy in ('original', 'batched')
    batched = strategy == 'batched'
    print(json.dumps(summarize(read(Path(directory)/'study', 'forward', first, batched=batched),
                               read(Path(directory)/'replay', 'reverse', second, batched=batched)), indent=2, allow_nan=False))
