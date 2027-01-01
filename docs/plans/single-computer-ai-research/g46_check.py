"""Verify the G46 recorded pairs and replay prior decoder timing reports."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from statistics import median
import sys

from g38_summary import pair_groups, summarize

HERE = Path(__file__).parent
ORDER = ('monitor5a', 'bare5a', 'bare5b', 'monitor5b', 'monitor1a', 'bare1a', 'bare1b', 'monitor1b')


def check_groups(cost):
    pairs = cost['paired_ns']
    first, second = zip(*pairs, strict=True)
    every = cost['every']
    with redirect_stdout(StringIO()) as text:
        summarize(cost)
    diff, selected, rest = pair_groups(cost)
    assert selected == [b - a for a, b in pairs[every - 1::every]]
    assert sum(selected) == sum(second[every - 1::every]) - sum(first[every - 1::every])
    assert sum(selected) + sum(rest) == sum(second) - sum(first) == sum(diff)
    assert len(rest) == 50 - len(selected)
    for group in [selected, rest]:
        if group:
            assert f'({len(group)}) {sum(group) / 1e6:+.3f} ms' in text.getvalue()
    return first, second, diff, selected, rest


def check(root, prior):
    def read(path):
        return json.loads(path.read_bytes())

    g40 = read(HERE / 'g40-sessions.json')['sessions']
    records = [read(HERE / f'g38-rehearsal{key}.json') for key in ('every', 'fifth')]
    records.extend(row['cost'] for row in g40.values())
    if prior:
        records.extend(row['cost'] for row in read(prior)['training'].values())
    for cost in records:
        check_groups(cost)
    print('Prior records checked', len(records))

    path = HERE / 'g46-sessions.json'
    if root:
        rows = {}
        for name in ORDER:
            memory = root / name / 'memory.json'
            rows[name] = dict(cost=read(root / name / 'cost.json'),
                              memory=read(memory) if memory.exists() else None)
    else:
        rows = read(path)
    assert tuple(rows) == ORDER
    for name, row in rows.items():
        cost = row['cost']
        control = name.startswith('bare')
        every = int(name[-2])
        assert cost['every'] == every and cost['updates'] == 56 and cost['parameters'] == 1803648
        assert cost['torch'] == '2.14.0+cpu' and cost['peak_allocated_bytes'] is None
        assert cost.get('bare_pair', False) is control
        if control:
            assert row['memory'] is None and not cost['snapshot_times'] and not cost['sampled_steps']
        else:
            reference = g40['rehearsalevery' if every == 1 else 'rehearsalfifth']
            assert row['memory'] == reference['memory_report']
            assert set(cost) == set(reference['cost'])
        first, second, diff, selected, rest = check_groups(cost)
        total = (sum(second) - sum(first)) / sum(first)
        ratio = median(second) / median(first)
        delta = median(diff) / 1e6
        if control:
            flag = abs(total) > .05 if every == 5 else abs(delta) > 2 or not 1/1.15 <= ratio <= 1.15
        else:
            flag = total > .05 if every == 5 else delta > 2 or ratio > 1.15
        print(f'{name} {total:+.3%} ratio {ratio:.4f} median ms {delta:+.3f} '
              f'sums ms {sum(selected)/1e6:+.3f} {sum(rest)/1e6:+.3f} flagged {flag}')
    if root:
        with path.open('x') as out:
            out.write(json.dumps(rows, separators=(',', ':'), allow_nan=False) + '\n')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) > 3:
        raise SystemExit('Enable assertions. Pass a new run directory and optionally the G45 JSON.')
    check(Path(sys.argv[1]) if len(sys.argv) >= 2 else None, Path(sys.argv[2]) if len(sys.argv) == 3 else None)
