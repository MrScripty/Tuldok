"""Summarize a completed decoder cost.json or one archived G38 cost record."""
import json
from pathlib import Path
from statistics import median
import sys

PHASES = ('mlp', 'logits', 'backward', 'update', 'summary')


def pair_groups(cost):
    """Split signed fit-2 minus fit-1 times at the scheduled positions."""
    pairs = cost['paired_ns']
    interval = cost['every']
    bare_pair = cost.get('bare_pair', False)
    if (type(bare_pair) is not bool or type(interval) is not int or interval not in (1, 5)
            or not isinstance(pairs, list) or len(pairs) != 50):
        raise ValueError('Expected 50 pairs, a supported cadence and a boolean control flag.')
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2 or any(type(t) is not int or t <= 0 for t in pair):
            raise ValueError('Expected two positive integer times per pair.')
    scheduled = list(range(interval, 51, interval))
    expected = [] if bare_pair else scheduled
    records = cost['snapshot_times']
    if (cost['sampled_steps'] != expected or any(type(s) is not int for s in cost['sampled_steps'])
            or not isinstance(records, list) or len(records) != len(expected)
            or any(not isinstance(row, dict) or type(row.get('step')) is not int or row['step'] != step
                   for row, step in zip(records, expected, strict=True))):
        raise ValueError('Memory samples disagree with the cadence or control.')
    diff = [b - a for a, b in pairs]
    return diff, [diff[i - 1] for i in scheduled], [d for i, d in enumerate(diff, 1) if i % interval]


def summarize(cost):
    diff, selected, other = pair_groups(cost)
    pairs = cost['paired_ns']
    bare_pair = cost.get('bare_pair', False)
    wall, thread, shares = [], [], []
    for record in cost['snapshot_times']:
        phases = record['phases']
        if set(phases) != set(PHASES):
            raise ValueError('Incomplete phases.')
        elapsed = [phases[p]['wall_ns'] for p in PHASES]
        cpu = [phases[p]['thread_ns'] for p in PHASES]
        if (any(type(t) is not int for t in elapsed + cpu) or min(cpu) < 0 or min(elapsed) <= 0
                or sum(elapsed) > pairs[record['step'] - 1][1]):
            raise ValueError('Invalid time.')
        wall.append(elapsed)
        thread.append(cpu)
        shares.append([t / sum(elapsed) for t in elapsed])
    first, second = zip(*pairs)
    if bare_pair:
        print('Two bare fits. Signed differences measure timing variation without snapshots.')
        labels = 'scheduled positions', 'other positions'
        order = 'ms all, scheduled, scheduled fit 1 first and fit 2 first'
    else:
        labels = 'sampled', 'unsampled'
        order = 'ms all, sampled, sampled bare first and monitored first'
        for label, values in [('wall', wall), ('thread', thread)]:
            print(label, 'ms', [round(median(group) / 1e6, 4) for group in zip(*values)],
                  'median sum', round(median(map(sum, values)) / 1e6, 4))
        for label, group in [('bare first', shares[::2]), ('monitored first', shares[1::2])]:
            print(label, 'median shares', [round(median(col), 4) for col in zip(*group)])
    print('ratio', round(median(second) / median(first), 4),
          'total %', round(100 * (sum(second) / sum(first) - 1), 3))
    print(order, [round(median(ds) / 1e6, 4) for ds in (diff, selected, selected[::2], selected[1::2])])
    step, gap = max(enumerate(diff, 1), key=lambda item: abs(item[1]))
    print(f'Largest gap at timed step {step}, second minus first {gap / 1e6:+.3f} ms')
    for label, group in zip(labels, (selected, other), strict=True):
        if group:
            print(f'Sum of paired differences, {label} ({len(group)}) {sum(group) / 1e6:+.3f} ms')


if __name__ == '__main__':
    for path in sys.argv[1:]:
        print(path)
        summarize(json.loads(Path(path).read_bytes()))
