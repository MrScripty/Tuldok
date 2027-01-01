"""Check both exports and compare paired observations with the standard library."""
import json
from pathlib import Path
from statistics import mean, median
import sys

METHODS = ('short', 'rank', 'close', 'deep')
GROUPS = ('deep', 'group', 'close')


def orders(number, reverse, methods=METHODS):
    for offset in range(2*len(methods)):
        i = (number+offset) % len(methods)
        row = methods[i:]+methods[:i]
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


def groups(primary, sessions):
    """Compare the exploratory policy with both measured policies on the same panels."""
    main = compare(*primary)
    clocks = {}
    for label, original, session in zip(('forward', 'reverse'), primary, sessions, strict=True):
        assert all(session[k] == original[k] for k in ('pin', 'reverse', 'torch'))
        assert set(session['records']) == set(original['records'])
        work = [0, 0]
        gains, ratios, digests = [], {}, []
        for name in sorted(original['records']):
            before, now = original['records'][name], session['records'][name]
            assert all(before[k] == now[k] for k in ('run', 'fit'))
            changes = []
            for p, q in zip(before['panels'], now['panels'], strict=True):
                assert p['number'] == q['number']
                assert [tuple(row) for row in q['times']] == list(orders(p['number'], session['reverse'], GROUPS))
                for k in ('close', 'deep'):
                    assert all(p[f][k] == q[f][k] for f in ('costs', 'work'))
                calls, rows = q['work']['group']
                assert calls == p['work']['close'][0] and p['work']['close'][1] <= rows <= p['work']['deep'][1]
                work[0] += calls
                work[1] += rows
                digests.append(q['digest'])
                changes.append(p['costs']['short']-q['costs']['group'])
            gains.append(mean(changes))
            times = [row for p in now['panels'] for row in p['times']]
            for i, clock_name in enumerate(('elapsed', 'thread')):
                assert all(len(t[k]) == 2 and type(t[k][i]) is int and t[k][i] > 0 for t in times for k in GROUPS)
                for k in ('deep', 'close'):
                    key = clock_name+'_group/'+k
                    ratios.setdefault(key, []).append(median(t['group'][i]/t[k][i] for t in times))
        clocks[label] = {key: contrast(values) for key, values in ratios.items()}
        if label == 'forward':
            reference = (digests, work, gains)
        else:
            assert (digests, work, gains) == reference

    comparisons = {}
    for name, baseline in main['gains'].items():
        differences = [a-b for a, b in zip(gains, baseline, strict=True)]
        comparisons[name] = dict(wins=sum(d > 0 for d in differences), ties=differences.count(0),
                                 losses=sum(d < 0 for d in differences), mean=mean(differences))
    return dict(work=work, gains=gains, retained=mean(gains)/mean(main['gains']['deep']),
                comparisons=comparisons, clocks=clocks)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit('Enable assertions and pass the primary pair, both pairs or two primary reports.')
    data = [json.loads(Path(p).read_bytes()) for p in sys.argv[1:]]
    if len(data) == 2 and isinstance(data[0], list):
        result = groups(*data)
    else:
        result = compare(*(data[0] if len(data) == 1 else data))
    print(json.dumps(result, indent=2, allow_nan=False))
