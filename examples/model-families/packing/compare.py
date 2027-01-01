"""Recompute F21 work, timing and per-fit contrasts with the Python standard library."""
import json
from pathlib import Path
from statistics import mean, median
import sys

METHODS = ('dense2', 'dense4', 'select4', 'pack2', 'pack4')
PAIRS = [('dense4', 'dense2'), ('select4', 'dense4'), ('pack4', 'select4'),
         ('pack4', 'dense4'), ('pack4', 'dense2'), ('pack4', 'pack2'), ('pack2', 'dense2')]


def contrast(ratios):
    omissions = [median(ratios[:i]+ratios[i+1:]) for i in range(len(ratios))]
    return dict(median=median(ratios), faster=sum(v < 1 for v in ratios),
                omit=[min(omissions), max(omissions)], ratios=ratios)


def clock(records, index):
    times = {}
    for name in sorted(records):
        rounds = []
        for panel in records[name]['panels']:
            slots = list(zip(*(list(r) for r in panel['times']), strict=True))
            assert len(slots) == 5 and all(sorted(slot) == sorted(METHODS) for slot in slots)
            for row in panel['times']:
                assert set(row) == set(METHODS)
                assert all(len(ns) == 2 and all(type(v) is int and v > 0 for v in ns) for ns in row.values())
                rounds.append({k: ns[index] for k, ns in row.items()})
        assert len(rounds) == 20
        times[name] = rounds
    levels = {k: median(median(r[k] for r in runs) for runs in times.values())/1e6 for k in METHODS}
    contrasts = {a+'/'+b: contrast([median(r[a]/r[b] for r in runs) for runs in times.values()])
                 for a, b in PAIRS}
    return dict(ms=levels, contrasts=contrasts)


def compare(forward, reverse):
    assert forward['reverse'] is False and reverse['reverse'] is True
    assert forward['pin'] != reverse['pin']
    assert forward['torch'] == reverse['torch'] == '2.14.0+cpu'
    a, b = forward['records'], reverse['records']
    assert set(a) == set(b) == {f'timing-clock-{s}' for s in range(301, 325)}
    assert len({r[k] for table in (a, b) for r in table.values() for k in ('fit', 'run')}) == 96
    work = {k: [0, 0] for k in METHODS}
    gains = []
    for name in sorted(a):
        assert len(a[name]['panels']) == len(b[name]['panels']) == 4
        gains.append(mean(p['gain'] for p in a[name]['panels'])*1e6)
        for p, q in zip(a[name]['panels'], b[name]['panels'], strict=True):
            for field in ('work', 'digest', 'gain'):
                assert p[field] == q[field]
            for first, second in zip(p['times'], q['times'], strict=True):
                assert list(first) == list(reversed(second))
            for method in METHODS:
                for i in (0, 1):
                    work[method][i] += p['work'][method][i]
    assert work['dense2'] == [7032, 7032*512] and work['dense4'] == [12924, 12924*512]
    clocks = {label: clock(table, i) for order, table in [('forward', a), ('reverse', b)]
              for i, label in enumerate((order+'_elapsed', order+'_thread'))}

    def ratios(key):
        return [row['contrasts'][key] for row in clocks.values()]

    return dict(work=work, gain=mean(gains), wins=sum(g > 0 for g in gains), clocks=clocks,
                prefer=all(r['median'] <= .85 and r['faster'] >= 20 for r in ratios('pack4/dense4')),
                competitive={k: all(r['median'] <= 1.10 for r in ratios(k))
                             for k in ('dense4/dense2', 'pack4/dense2', 'pack4/pack2')})


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit('Enable assertions and pass the session pair or both reports.')
    data = [json.loads(Path(p).read_bytes()) for p in sys.argv[1:]]
    print(json.dumps(compare(*(data[0] if len(data) == 1 else data)), indent=2, allow_nan=False))
