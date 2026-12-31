"""Compare the bounded recovery reader against complete trusted child traces in R21, R45 and R46."""
import argparse
import json
from pathlib import Path

from tuldok_project import continuation


def read(path):
    return json.loads(path.read_bytes())


def log(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def check(root, name, saved, parent, child):
    runs = root / 'tuldok' / 'products'
    before, = runs.glob(f'*/runs/{parent}/output')
    after, = runs.glob(f'*/runs/{child}/output')
    last = log(before/'training/metrics.jsonl')[-1]['step']
    metrics = log(after/'training/metrics.jsonl')
    trace = log(after/'trace.jsonl')
    if [r['step'] for r in metrics] != [r['step'] for r in trace] or last < saved:
        raise ValueError(f'{name} needs a known gap and a dense log.')
    first = continuation.Progress(after, 0, saved, last).first_logged()
    result = dict(study=name, child=child, saved=saved, last=last)
    for boundary, step, point in zip(('checkpoint', 'parent'), (saved, last), first, strict=True):
        metric = next(row for row in metrics if row['step'] > step)
        expected = dict(step=metric['step'], log_seconds=metric['time'])
        if point != expected or point['step'] != step + 1:
            raise ValueError(f'{name} differs at {boundary}.')
        result['first_logged_after_' + boundary] = point
    return result


def measured(root, name):
    report = read(root/'report.json')
    parent, child = report['effective']['attempts']
    return check(root, name, report['times']['saved'], parent['run'], child['run'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('r21', 'r45', 'r46'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    cases = [measured(args.r21/name, name) for name in ('byte-decoder', 'character-flow', 'plume-world')]
    for name in ('ordinary', 'late', 'early'):
        item = read(args.r45/(name + '.json'))
        cases.append(check(args.r45/name, name, item['saved'], item['selection']['run'], item['child']))
    cases.append(measured(args.r46, 'fresh plume'))
    print(json.dumps(cases, indent=2, allow_nan=False))
