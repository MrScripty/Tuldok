"""Summarize a completed decoder cost.json or one archived G38 cost record."""
import json
from pathlib import Path
from statistics import median
import sys

PHASES = ('mlp', 'logits', 'backward', 'update', 'summary')


def summarize(cost):
    pairs = cost['paired_ns']
    steps = cost['sampled_steps']
    interval = cost['every']
    if (interval not in (1, 5) or len(pairs) != 50 or steps != list(range(interval, 51, interval))
            or steps != [row['step'] for row in cost['snapshot_times']]
            or any(len(pair) != 2 or min(pair) <= 0 for pair in pairs)):
        raise ValueError('Expected all timed pairs and samples.')
    wall, thread, shares = [], [], []
    for record in cost['snapshot_times']:
        phases = record['phases']
        if set(phases) != set(PHASES):
            raise ValueError('Incomplete phases.')
        elapsed = [phases[p]['wall_ns'] for p in PHASES]
        cpu = [phases[p]['thread_ns'] for p in PHASES]
        if min(cpu) < 0 or min(elapsed) <= 0 or sum(elapsed) > pairs[record['step'] - 1][1]:
            raise ValueError('Invalid time.')
        wall.append(elapsed)
        thread.append(cpu)
        shares.append([t / sum(elapsed) for t in elapsed])
    bare, monitored = zip(*pairs)
    diff = [b - a for a, b in pairs]
    sampled = [diff[i - 1] for i in steps]
    for label, values in [('wall', wall), ('thread', thread)]:
        print(label, 'ms', [round(median(group) / 1e6, 4) for group in zip(*values)],
              'median sum', round(median(map(sum, values)) / 1e6, 4))
    for label, group in [('bare first', shares[::2]), ('monitored first', shares[1::2])]:
        print(label, 'median shares', [round(median(col), 4) for col in zip(*group)])
    print('ratio', round(median(monitored) / median(bare), 4),
          'total %', round(100 * (sum(monitored) / sum(bare) - 1), 3))
    print('ms all, sampled, sampled bare first and monitored first',
          [round(median(ds) / 1e6, 4) for ds in (diff, sampled, sampled[::2], sampled[1::2])])


if __name__ == '__main__':
    for path in sys.argv[1:]:
        print(Path(path).name)
        summarize(json.loads(Path(path).read_bytes()))
