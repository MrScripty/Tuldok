"""B38. Compare same-case columns on the three local B37 validation projects."""
import argparse
import hashlib
from itertools import permutations
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

from scripts import benchmark_research as b
from tuldok_project import v1


# Intentionally small, independent oracle for complete, ungrouped B37 panels.
DIRECT = """
import hashlib, json, pathlib, sys
raw = pathlib.Path(sys.argv[1]).read_bytes()
if hashlib.sha256(raw).hexdigest() != sys.argv[2]:
    raise ValueError('File changed')
metrics, runs = json.loads(sys.argv[3])
values = {}
for row in json.loads(raw)['values']:
    item = values.setdefault(row['case'], {})
    if row.get('group') or row['metric'] in item or row['value'] is None:
        raise ValueError('Expected complete ungrouped readings')
    item[row['metric']] = row['value']
order = sorted(values, key=lambda case: (-values[case][metrics[0]], case))
print(json.dumps([runs, [[case, '', *[values[case][k] for k in metrics]] for case in order[:5]]]))
"""


def launch(root, *args):
    return json.loads(subprocess.check_output([sys.executable, *args], cwd=root,
                      env=dict(os.environ, PYTHONPATH=str(root), CUDA_VISIBLE_DEVICES=''),
                      timeout=90, stdin=subprocess.DEVNULL))


def measure(original, folder):
    def cli(root, command, *args):
        return launch(root, '-m', 'tuldok_project', command, project, *args, '--json')

    project = folder/'project'
    metrics = [m['id'] for m in b.read(project/'benchmarks/validation.json')['metrics']]
    key, *extras = metrics
    args = ('validation', '--subject', 'baseline')
    selection = ('--metric', key, '--limit', '5')
    columns = [word for name in extras for word in ('--show-metric', name)]
    products = cli(original, 'products')
    history = cli(original, 'runs')
    runs = sorted(p['run_id'] for p in products)
    evaluation, = [p for p in products if p['reference'] == b.TARGET]
    path = Path(evaluation['directory'])/'results.json'
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    inputs = json.dumps([metrics, runs])
    expected = launch(folder, '-I', '-c', DIRECT, path, digest, inputs)
    b.require(len(runs) == 3 and len(expected[1]) == 5, 'Expected three producers and five rankings.')
    primary = cli(original, 'cases', *args, *selection)
    combined = cli(b.ROOT, 'cases', *args, *selection, *columns)
    api = v1.case_readings(project, 'validation', 'baseline', key, show_metrics=extras or None, limit=5)
    b.require(combined == api, 'CLI and Python disagree.')
    stripped = json.loads(json.dumps(combined))
    stripped.pop('shown_metrics', None)
    for row in stripped['rows']:
        row.pop('readings', None)
    b.require(stripped == primary, 'Original ranking, trace or lineage changed.')

    def read(route):
        start = time.perf_counter()
        if route == 'direct':
            result = launch(folder, '-I', '-c', DIRECT, path, digest, inputs)
        else:
            extra = columns if route == 'combined' else []
            page = cli(original if route == 'original' else b.ROOT, 'cases', *args, *selection, *extra)
            if route == 'original' and extras:
                held = cli(original, 'values', *args, '--limit', '200')
                b.require(held['total'] == len(held['values']), 'Truncated control.')
                lookup = {(r['case'], r['group'], r['metric']): r for r in held['values']}
                for row in page['rows']:
                    row['readings'] = {k: lookup[row['case'], row['group'], k] for k in extras}
            result = [sorted(item['run'] for item in page['lineage']),
                      [[row['case'], row['group'], row['value'], *[row['readings'][k]['value'] for k in extras]]
                       for row in page['rows']]]
        elapsed = (time.perf_counter() - start) * 1000
        b.require(result == expected, f'{route} mismatched the independent readings or producers.')
        return elapsed

    routes = ['original', 'combined', 'direct']
    warmup = {route: read(route) for route in routes}
    rounds = []
    for order in permutations(routes):
        times = {route: read(route) for route in order}
        print(folder.name, times, flush=True)
        rounds.append(times)
    b.require(history == cli(original, 'runs') and products == cli(original, 'products'), 'Run history changed.')
    return dict(metrics=metrics, warmup=warmup, rounds=rounds,
                median_ms={key: median(r[key] for r in rounds) for key in routes})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path, help='Clean source at ef1c07a9')
    parser.add_argument('projects', type=Path, help='Parent of the recovered B37 projects')
    parser.add_argument('output', type=Path)
    options = parser.parse_args()
    summary = {}
    for study in b.STUDIES:
        summary[study] = measure(options.original.resolve(), options.projects.resolve()/study)
        b.write(options.output, summary)
