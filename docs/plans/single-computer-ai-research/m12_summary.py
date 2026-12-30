"""Check the full M12 comparison schedule and summarize paired elapsed times."""
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
import sys

METHODS = ('torch', 'numpy', 'scan', 'live')


def summarize(records):
    expected = [(i, m) for i, order in enumerate([METHODS, *permutations(METHODS)]) for m in order]
    for name in ('byte-decoder/model.safetensors', 'character-flow/ema.safetensors',
                 'character-flow/raw.safetensors', 'raw-vs-ema', 'plume-world/model.safetensors'):
        record, *rows = [r for r in records if r['task'] == name]
        if bool(record['changed']) != (name == 'raw-vs-ema'):
            raise ValueError('Wrong control.')
        if ([(r['round'], r['method']) for r in rows] != expected
                or not all(math.isfinite(r['seconds']) and r['seconds'] > 0 for r in rows)):
            raise ValueError('Missing or invalid observation.')
        times = {m: [r['seconds']*1000 for r in rows if r['round'] and r['method'] == m] for m in METHODS}
        medians = {m: median(v) for m, v in times.items()}
        control = min(('torch', 'numpy'), key=medians.get)
        wins = sum(t < b for t, b in zip(times['live'], times[control], strict=True))
        print(name, record['tensors'], len(record['changed']), record['parameters'],
              *(round(medians[m], 3) for m in METHODS), control, wins, round(medians['live']/medians[control], 4))
    if len(records) != 5*(1 + len(expected)):
        raise ValueError('Additional records.')


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('m12-times.jsonl')
    summarize([json.loads(line) for line in path.read_text().splitlines()])
