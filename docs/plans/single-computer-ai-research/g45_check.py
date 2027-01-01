"""Recalculate G45 from recorded samples with Python 3.12. No torch or compiler needed."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

import g40_check

ORDER = ('original1a', 'batch1a', 'batch1b', 'original1b',
         'original5a', 'batch5a', 'batch5b', 'original5b')


def collect(root):
    def read(name):
        return json.loads((root / f'{name}.json').read_bytes())

    return dict(readers=[read(f'reader{i}') for i in range(1, 4)],
                training={key: dict(state='succeeded', cost=read(key), memory_report=read(key + '-report'))
                          for key in ORDER})


def check(data):
    g40 = json.loads(Path(__file__).with_name('g40-sessions.json').read_bytes())['sessions']
    assert len(data['readers']) == 3
    for i, rows in enumerate(data['readers'], 1):
        assert len(rows) == 100 and all(len(row) == 2 for row in rows)
        assert all(len(pair) == 2 and min(pair) > 0 for row in rows for pair in row)
        for j, clock in enumerate(('wall', 'thread')):
            old, new = [[row[k][j] / 1e6 for row in rows] for k in (0, 1)]
            ratio = median(new) / median(old)
            ratios = [b / a for a, b in zip(old, new, strict=True)]
            print(f'Reader {i} {clock} ms {median(old):.4f} to {median(new):.4f}, '
                  f'saved {1 - ratio:.2%}, median paired ratio {median(ratios):.4f}, '
                  f'faster {sum(r < 1 for r in ratios)}/100, flagged {ratio > .75}')

    assert tuple(data['training']) == ORDER
    for key, run in data['training'].items():
        print(key)
        fifth = key[-2] == '5'
        baseline = g40['rehearsalfifth' if fifth else 'rehearsalevery']
        assert run['memory_report'] == baseline['memory_report']
        assert run['cost']['torch'] == '2.14.0+cpu' and run['cost']['peak_allocated_bytes'] is None
        g40_check.check(run, 5 if fifth else 1, False)
        if fifth:
            pairs = run['cost']['paired_ns']
            delta = [(b - a) / 1e6 for a, b in pairs]
            sampled = sum(delta[4::5])
            print(f'Total paired ms for sampled {sampled:.2f}, unsampled {sum(delta) - sampled:.2f}')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions.')
    path = Path(__file__).with_name('g45-measurements.json')
    if len(sys.argv) == 2:
        data = collect(Path(sys.argv[1]))
        check(data)
        with path.open('x') as output:
            output.write(json.dumps(data, separators=(',', ':'), allow_nan=False) + '\n')
    elif len(sys.argv) == 1:
        check(json.loads(path.read_bytes()))
    else:
        raise SystemExit('Supply only the directory of new measurements or no arguments for replay.')
    print('Measurements SHA-256', sha256(path.read_bytes()).hexdigest())
