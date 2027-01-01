"""Check both exports and compare paired observations with the standard library."""
import json
from pathlib import Path
from statistics import mean, median
import sys

METHODS = ('short', 'rank', 'close', 'deep')


def orders(number, reverse):
    for offset in range(8):
        i = (number+offset) % len(METHODS)
        row = METHODS[i:]+METHODS[:i]
        yield row[::-1] if reverse else row


def contrast(values):
    omissions = [median(values[:i]+values[i+1:]) for i in range(len(values))]
    return dict(median=median(values), faster=sum(v < 1 for v in values),
                omit=[min(omissions), max(omissions)], ratios=values)


def clock(records, index, fraction):
    groups = []
    for name in sorted(records):
        rows = []
        for panel in records[name]['panels']:
            for r in panel['times']:
                assert all(len(r[k]) == 2 and type(r[k][index]) is int and r[k][index] > 0 for k in METHODS)
                rows.append({k: r[k][index] for k in METHODS})
        groups.append(rows)
    totals = {k: sum(r[k] for rows in groups for r in rows) for k in METHODS}
    times = {k: median(median(r[k] for r in rows) for rows in groups)/1e6 for k in METHODS}
    pairs = [('close', 'deep'), ('rank', 'short'), ('close', 'rank'),
             ('deep', 'short'), ('close', 'short')]
    ratios = {a+'/'+b: contrast([median(r[a]/r[b] for r in rows) for rows in groups]) for a, b in pairs}
    extra = totals['deep']-totals['short']
    mixture = totals['short'] + fraction*extra
    return dict(ms=times, contrasts=ratios, total_ns=totals, close_over_mixture=totals['close']/mixture,
                extra_share=(totals['close']-totals['short'])/extra if extra > 0 else None)


def compare(first, second):
    assert first['pin'] != second['pin'] and first['torch'] == second['torch']
    assert first['reverse'] is False and second['reverse'] is True
    a, b = first['records'], second['records']
    assert set(a) == set(b) == {f'timing-clock-{s}' for s in range(301, 325)}
    assert len({r['fit'] for r in a.values()}) == 24
    assert len({r['run'] for t in (a, b) for r in t.values()}) == 48
    work = {k: [0, 0] for k in METHODS}
    gains = {'close': [], 'deep': []}
    for name in sorted(a):
        assert a[name]['fit'] == b[name]['fit']
        panels = a[name]['panels']
        for n, p, q in zip(range(719301, 719305), panels, b[name]['panels'], strict=True):
            assert p['number'] == q['number'] == n
            assert all(p[k] == q[k] for k in ('digest', 'costs', 'work'))
            assert p['costs']['short'] == p['costs']['rank'] and p['work']['short'] == p['work']['rank']
            for reverse, panel in enumerate((p, q)):
                assert [tuple(row) for row in panel['times']] == list(orders(n, reverse))
            for k in METHODS:
                for i in (0, 1):
                    work[k][i] += p['work'][k][i]
        for k in gains:
            gains[k].append(mean(p['costs']['short']-p['costs'][k] for p in panels))
    assert work['short'] == [4392, 2139534] and work['deep'] == [5416, 2480574]
    assert work['close'] == [5202, 2222340]
    shares = [(c-s)/(d-s) for c, s, d in zip(work['close'], work['short'], work['deep'], strict=True)]
    fraction = mean(gains['close'])/mean(gains['deep'])
    assert 0 < fraction < 1
    clocks = {order+'_'+clock_name: clock(table, i, fraction)
              for order, table in [('forward', a), ('reverse', b)]
              for i, clock_name in enumerate(('elapsed', 'thread'))}
    ratios = [row['contrasts']['close/deep'] for row in clocks.values()]
    return dict(work=work, extra_shares=shares, gains=gains, fraction=fraction, clocks=clocks,
                cheaper=all(r['median'] <= .90 and r['faster'] >= 20 for r in ratios),
                efficient=all(r['close_over_mixture'] <= .95 for r in clocks.values()))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit('Enable assertions and pass a session pair or two reports.')
    data = [json.loads(Path(p).read_bytes()) for p in sys.argv[1:]]
    print(json.dumps(compare(*(data[0] if len(data) == 1 else data)), indent=2, allow_nan=False))
