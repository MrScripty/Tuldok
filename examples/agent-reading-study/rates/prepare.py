"""Build the A21 prompts from independently timed rounds and the published summaries."""
import json
from pathlib import Path
from statistics import median
import sys

DATA = Path(__file__).resolve().parents[3] / 'docs/plans/single-computer-ai-research'
TASK = """Interpret three scheduled rounds of a training efficiency benchmark. Return only one JSON object with these six keys.
Use "yes", "no" or "unknown" for each of the first four keys.
efficient: is the median Tuldok rate divided by the median direct rate at least 0.90?
consistent: did every round individually reach 0.90 of its direct rate?
faster: is the Tuldok median training rate strictly higher than direct?
earlier: is Tuldok median time to first result strictly shorter than direct?
measured: integer number of rounds having both rates.
misses: array of one-based indices of measured rounds strictly below 0.90, in ascending order.
Use unknown for unavailable comparisons. A null rate makes the median ratio unavailable. One observed miss suffices to refute consistency. Rate ratios are Tuldok over direct. The first result includes data preparation, training and evaluation. Do not infer first-result speed from training throughput.
"""


def record(unit, direct, tuldok, first):
    ratios = [None if b is None else b/a for a, b in zip(direct, tuldok, strict=True)]
    ratio = None if None in ratios else median(tuldok)/median(direct)
    misses = [i for i, r in enumerate(ratios, 1) if r is not None and r < .9]
    return dict(unit=unit, direct=direct, tuldok=tuldok, ratio=ratio, passed=None if ratio is None else ratio >= .9,
                rounds=ratios, below_target=misses, first_median_seconds=dict(direct=first[0], tuldok=first[1]))


def observed(filename, unit):
    data = json.loads((DATA / filename).read_bytes())
    rows = data['trials']
    if len(rows) != 9 or any(r['identity'] != rows[0]['identity'] or r['gpu']['stop'] is not None for r in rows):
        raise ValueError('Require nine matching completed trials')
    rates, first = {}, {}
    for engine in ('direct', 'tuldok', 'dvc'):
        rates[engine], times = [], []
        for i in range(0, 9, 3):
            row, = [r for r in rows[i:i+3] if r['engine'] == engine]
            fit = row['fit']
            rates[engine].append(fit['timed_'+unit]/fit['seconds'])
            request, = [r for r in row['requests'] if r['task'] == 'first']
            times.append(request['seconds'])
        first[engine] = median(times)
    result = record(unit+'_per_second', rates['direct'], rates['tuldok'], [first['direct'], first['tuldok']])
    summary = data['summary']
    if (rates != summary[result['unit']] or first != summary['timings']['first']['seconds'] or
            any(result[k] != summary[k] for k in ('ratio', 'passed', 'rounds', 'below_target'))):
        raise ValueError('Work or time disagrees with the recorded comparison')
    return result


def cases():
    yield 'plume', observed('b7-transport.json', 'windows')
    yield 'image', observed('b8-images.json', 'images')
    yield 'decoder', observed('b9-decoder.json', 'tokens')
    yield 'boundary', record('examples_per_second', [10]*3, [9]*3, [4, 4])
    yield 'medians', record('examples_per_second', [100, 200, 400], [90, 160, 380], [8, 6])
    yield 'missing', record('examples_per_second', [10]*3, [11, None, 8], [11, None])


def checks(row):
    ratio, times = row['ratio'], row['first_median_seconds']
    complete = ratio is not None
    return {'ratio >= 0.90': row['passed'],
            'all rounds >= 0.90': False if row['below_target'] else (True if complete else None),
            'ratio > 1': ratio > 1 if complete else None,
            'first tuldok < direct': times['tuldok'] < times['direct'] if None not in times.values() else None}


def prompts():
    for name, data in cases():
        for style, row in [('summary', data), ('checks', dict(data, checks=checks(data)))]:
            yield dict(item=name, style=style, prompt=TASK+json.dumps(row, separators=(',', ':'), allow_nan=False))


if __name__ == '__main__':
    with Path(sys.argv[1]).open('x') as out:
        json.dump(list(prompts()), out, indent=2)
