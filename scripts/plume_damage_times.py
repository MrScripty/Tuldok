"""Check and summarize CPU plume recoveries with the newest save damaged."""
import argparse
from itertools import permutations
import json
import math
from pathlib import Path
import re
from statistics import median

from scripts.benchmark_restarts import ENGINES, base

PLAN = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'


def summarize(rows):
    reference = base.read(PLAN / 'b33-restarts.json')['plume-world']['rounds'][0]
    expected = [(i, name) for i, order in enumerate([ENGINES, *permutations(ENGINES)]) for name in order]
    base.require([(r['round'], r['engine']) for r in rows] == expected, 'Wrong trial order.')
    selected = {}
    runs = {engine: [] for engine in ENGINES}
    for row in rows:
        engine = row['engine']
        known = reference[engine]
        base.require(type(row['round']) is int and row['damaged'] == known['rejected_damage']
                     and row['resumed'] == known['resumed'] and row['final'] == known['final'],
                     'Different damage, trajectory or final state.')
        review = row['review']
        base.require(isinstance(review, list) and len(review) == 2 and review[0] == [602, 'invalid', None]
                     and isinstance(review[1], list) and len(review[1]) == 3 and review[1][:2] == [600, 'verified'],
                     'Expected rejection at 602 and verification at 600.')
        identity = review[1][2]
        base.require(isinstance(identity, str) and re.fullmatch('[a-f0-9]{64}', identity)
                     and selected.setdefault(engine, identity) == identity, 'Missing or changed selection.')
        marks = [row['approved'], row['ready'], row['restored'], *row['times']]
        base.require(len(marks) == 6 and all(type(t) in (int, float) and math.isfinite(t) for t in marks)
                     and all(a < b for a, b in zip([0, *marks], marks)), 'Invalid recovery timings.')
        if row['round']:
            runs[engine].append(dict(review=marks[0], setup=marks[1] - marks[0], restore=marks[2] - marks[1],
                                     catch_up=marks[4] - marks[2], new_update=marks[5] - marks[4], total=marks[5]))
    medians = {name: {key: median(r[key] for r in group) for key in group[0]} for name, group in runs.items()}
    totals = {name: [r['total'] for r in group] for name, group in runs.items()}
    paired = {name: median(a - b for a, b in zip(totals['tuldok'], values, strict=True))
              for name, values in totals.items() if name != 'tuldok'}
    return dict(medians=medians, ranges={k: [min(v), max(v)] for k, v in totals.items()},
                paired_difference=paired, ratio=medians['tuldok']['total'] / min(medians[k]['total'] for k in paired))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trials', nargs='?', type=Path, default=PLAN / 'b68-times.jsonl')
    print(json.dumps(summarize([json.loads(line) for line in parser.parse_args().trials.read_text().splitlines()]),
                     indent=2))
