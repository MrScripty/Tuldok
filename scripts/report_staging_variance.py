"""Check B40 worker logs and summarize the variation across complete six-pair blocks."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

from scripts.benchmark_staging_variance import schedule


def compact(source):
    with source.open() as stream:
        header, payload = json.loads(next(stream)), json.loads(next(stream))
        blocks = []
        for line in stream:
            record = json.loads(line)
            rows = record.pop('trials')
            order = [(i, side) for i in range(1, 7)
                     for side in (('before', 'after') if i % 2 else ('after', 'before'))]
            if [(r['pair'], r['engine']) for r in rows] != order:
                raise ValueError('Incomplete or out-of-order worker pair.')
            blocks.append(dict(record, wall=[r['wall'] for r in rows]))
    return dict(header=header, payload=payload, blocks=blocks)


def summarize(data):
    if data['header']['before'] == data['header']['after']:
        raise ValueError('There is no candidate reader.')
    groups = {}
    for row, expected in zip(data['blocks'], schedule(), strict=True):
        keys = row['round'], row['cores'], row['same']
        if keys != expected:
            raise ValueError('The round, affinity or control order changed.')
        times = row['wall']
        if len(times) != 12 or not all(type(t) in (float, int) and 0 < t < math.inf for t in times):
            raise ValueError('A timing is invalid or missing.')
        # Consecutive pair orders are AB, BA, AB, BA, AB, BA.
        first, second = times[0::4], times[1::4]
        fourth, third = times[3::4], times[2::4]
        a, b = median(first + fourth), median(second + third)
        cell = groups.setdefault((row['cores'], row['same']), [])
        cell.append((b / a, (b - a) * 1e6, median(second) / median(first), median(third) / median(fourth)))
    results = {}
    for (cores, same), group in groups.items():
        ratios, differences, ab, ba = zip(*group)
        ordered = sorted(ratios)
        results[f"{cores}-{'control' if same else 'candidate'}"] = dict(
            ratio=median(ratios), interval=[ordered[9], ordered[20]], difference_us=median(differences),
            above_limit=sum(r > 1.05 for r in ratios), halves=[median(ratios[:15]), median(ratios[15:])],
            orders=[median(ab), median(ba)])
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    record = compact(args.source)
    record['results'] = summarize(record)
    print(json.dumps(record['results'], indent=2))
    with args.destination.open('x') as stream:
        print('{', file=stream)
        for key in ('header', 'payload', 'results'):
            print(f'  "{key}": {json.dumps(record[key], indent=2)},', file=stream)
        print('  "blocks": [', file=stream)
        print(',\n'.join('    ' + json.dumps(block) for block in record['blocks']), file=stream)
        print('  ]\n}', file=stream)
