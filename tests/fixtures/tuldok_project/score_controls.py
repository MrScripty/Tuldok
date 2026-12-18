"""Expose the exact inputs consumed by this controlled copy experiment."""
import argparse
import json
from pathlib import Path
import time

parser = argparse.ArgumentParser()
for item in ('subject', 'name', 'data', 'out', 'settings', 'benchmark'):
    parser.add_argument('--' + item, required=True)
args = parser.parse_args()
out = Path(args.out)
settings = json.loads(Path(args.settings).read_text())
numbers = json.loads(Path(args.data).read_text())['numbers']
controls = {'argument': args.subject, 'settings': settings}
(out / 'controls.json').write_text(json.dumps(controls))
prediction = len(args.subject) + settings['seed'] % 2
values = []
for index, number in enumerate(numbers):
    started = time.perf_counter()
    error = abs(number - prediction)
    values.append({'case': f'case-{index}', 'metric': 'error', 'value': error})
    values.append({'case': f'case-{index}', 'metric': 'seconds', 'value': time.perf_counter() - started})
(out / 'values.json').write_text(json.dumps({
    'format': 'tuldok_results_v1', 'benchmark': args.benchmark, 'subject': args.name,
    'commit': '', 'produced': time.strftime('%Y-%m-%d', time.gmtime()), 'values': values}))
