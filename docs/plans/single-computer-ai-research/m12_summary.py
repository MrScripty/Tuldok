"""Validate complete balanced M12 timing records and summarize both comparisons."""
import csv
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
import sys

METHODS = [('torch', 'numpy', 'scan', 'live'), ('torch32', 'numpy32', 'chunks', 'live')]
TASKS = ('byte-decoder/model.safetensors', 'character-flow/ema.safetensors', 'character-flow/raw.safetensors',
         'raw-vs-ema', 'plume-world/model.safetensors')
COLUMNS = ['task', 'round', *METHODS[0], *METHODS[1][:3], 'live_repeat']


def unpack(path, methods):
    records = [json.loads(line) for line in Path(path).read_text().splitlines()]
    expected = [(task, i, m) for task in TASKS for i, order in enumerate([methods, *permutations(methods)])
                for m in order]
    rows = [r for r in records if 'round' in r]
    if [(r['task'], r['round'], r['method']) for r in rows] != expected:
        raise ValueError('Incomplete or reordered launches.')
    return {(r['task'], r['round'], r['method']): r['seconds'] for r in rows}


def compact(paths):
    logs = [unpack(path, methods) for path, methods in zip(paths, METHODS, strict=True)]
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(COLUMNS)
    for task in TASKS:
        for i in range(25):
            writer.writerow([task, i, *(log[task, i, m] for log, methods in zip(logs, METHODS) for m in methods)])


def summarize(path):
    with path.open() as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if reader.fieldnames != COLUMNS or ([(r['task'], int(r['round'])) for r in rows]
                                       != [(task, i) for task in TASKS for i in range(25)]):
        raise ValueError('Unexpected tasks or rounds.')
    for row in rows:
        if None in row or not all(math.isfinite(float(row[k])) and float(row[k]) > 0 for k in COLUMNS[2:]):
            raise ValueError('Invalid timing.')
    for columns in (COLUMNS[2:6], COLUMNS[6:]):
        print(*columns, 'fastest_direct', 'live_wins', 'ratio')
        for task in TASKS:
            times = {m: [float(r[m])*1000 for r in rows if r['task'] == task and int(r['round'])] for m in columns}
            medians = {m: median(v) for m, v in times.items()}
            control = min(columns[:2] if 'scan' in columns else columns[:3], key=medians.get)
            live = columns[-1]
            wins = sum(t < b for t, b in zip(times[live], times[control], strict=True))
            print(task, *(round(medians[m], 3) for m in columns), control, wins, round(medians[live]/medians[control], 4))


if __name__ == '__main__':
    if len(sys.argv) == 1:
        summarize(Path(__file__).with_name('m12-times.csv'))
    else:
        compact(sys.argv[1:])
