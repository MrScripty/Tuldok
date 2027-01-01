"""Recalculate G44 on the recorded CPU samples. No training environment required."""
import json
from pathlib import Path
from statistics import median

import g40_check


def ratios(rows):
    columns = list(zip(*rows, strict=True))
    for original in columns[:-1]:
        paired = [new/old for new, old in zip(columns[-1], original, strict=True)]
        print(f'{median(columns[-1])/median(original):.4f} ratio of medians, '
              f'{median(paired):.4f} median paired ratio, {sum(x < 1 for x in paired)} quicker')


def main():
    data = json.loads(Path(__file__).with_name('g44-measurements.json').read_bytes())
    for name, count in [('readers', 100), ('controls', 120)]:
        assert len(data[name]) == 3
        for number, sample in enumerate(data[name], 1):
            print(name, number)
            if name == 'readers':
                assert len(sample) == count and all(len(pair) == 2 and min(pair) > 0 for pair in sample)
                ratios(sample)
            else:
                rows = sample['paired_ns']
                assert len(rows) == count and all(len(row) == 3 for row in rows)
                assert all(len(pair) == 2 and min(pair) > 0 for row in rows for pair in row)
                for i, clock in enumerate(('wall', 'thread')):
                    print(clock)
                    ratios([[pair[i] for pair in row] for row in rows])
                print('Current and peak Python bytes', sample['live_and_peak_bytes'])
    for name in ['old1', 'new1', 'new2', 'old2', 'old5', 'new5']:
        print(name)
        g40_check.check(data['training'][name], 5 if name.endswith('5') else 1, False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions.')
    main()
