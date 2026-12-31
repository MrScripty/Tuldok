"""Verify plume recovery evidence and report paired fresh-process timings."""
import argparse
from itertools import permutations
import json
from math import isfinite
from pathlib import Path
from statistics import median

from scripts.benchmark_restarts import ENGINES, base, check_progress

PLAN = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'
PHASES = ('launch', 'torch', 'trainer', 'setup', 'engine', 'restore', 'first_update', 'caught_up', 'first_new_update')


def phases(row, reference):
    result = row['comparison']
    check_progress(result, 602)
    for key in ('interrupted', 'resumed', 'final', 'rejected_damage'):
        base.require(result[key] == reference[key], f'Wrong {key} evidence.')
    stamps = row['stamps']
    base.require(set(stamps) == set(PHASES), 'Missing or extra phase.')
    for name in PHASES:
        pair = stamps[name]
        base.require(len(pair) == 2 and all(type(t) in (int, float) and isfinite(t) for t in pair),
                     'Expected finite elapsed and CPU seconds.')
    elapsed = {}
    for index, clock in enumerate(('wall', 'cpu')):
        previous = 0
        parts = elapsed[clock] = {}
        for name in PHASES:
            current = stamps[name][index]
            base.require(current > previous, f'Unordered {clock} stamps.')
            parts[name] = current - previous
            previous = current
        parts['total'] = previous
        parts['import_setup_share'] = (stamps['setup'][index] - stamps['launch'][index]) / previous
    base.require(result['restore'] == elapsed['wall']['restore']
                 and all(result[name] == stamps[name][0] for name in PHASES[-3:]), 'Timing mismatch.')
    return elapsed


def summarize(rows):
    reference = base.read(PLAN / 'b33-restarts.json')['plume-world']['rounds'][0]
    orders = [ENGINES, *permutations(ENGINES)]
    expected = [(i, engine) for i, order in enumerate(orders) for engine in order]
    base.require([(row['round'], row['engine']) for row in rows] == expected, 'Unexpected launch sequence.')
    measured = {engine: [] for engine in ENGINES}
    for row in rows:
        engine = row['engine']
        times = phases(row, reference[engine])
        if row['round']:
            measured[engine].append(times)
    report = {}
    for clock in ('wall', 'cpu'):
        medians = {engine: {key: median(run[clock][key] for run in runs) for key in runs[0][clock]}
                   for engine, runs in measured.items()}
        paired = {engine: median(a[clock]['total'] - b[clock]['total']
                                 for a, b in zip(measured['tuldok'], runs, strict=True))
                  for engine, runs in measured.items() if engine != 'tuldok'}
        ratio = medians['tuldok']['total'] / min(medians[engine]['total'] for engine in paired)
        report[clock] = dict(medians=medians, paired_difference=paired, ratio=ratio)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trials', nargs='?', type=Path, default=PLAN / 'b67-times.jsonl')
    records = parser.parse_args().trials.read_text().splitlines()
    print(json.dumps(summarize([json.loads(line) for line in records]), indent=2))
