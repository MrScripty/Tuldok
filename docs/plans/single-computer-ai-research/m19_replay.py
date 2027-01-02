"""Measure full numerical scans on the retained, trusted M17 CPU checkpoints."""
from concurrent.futures import ThreadPoolExecutor
from importlib import util
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

import m15_drift as m15
from m13_drift import direct, check, require
from m16_replay import control, locate
from m17_drift import total
from tuldok_project import inside, inside_weights, integrity, v1


def trial(name, left, right, readers, mode):
    saved = name == 'saved'
    reference = direct(left, right, 'numpy')
    expected = total(reference)
    roots = left.parent.parent, right.parent.parent
    refs = ['recipes/local', 'recipes/decoder']
    if saved:
        rows = locate(roots, refs)
        require([row['run_id'] for row in rows] == [m15.LOCAL, m15.FULL], 'Unexpected producers.')
    a = inside.Product(left.parent.name, left.parent)
    b = inside.Product(right.parent.name, right.parent)

    def scan(f):
        if saved:
            with patch.object(inside_weights, 'scan_weights', f):
                return v1.compare_saved_weights(roots[0], refs[0], m15.FILE, refs[1], m15.FILE, engine='numpy')
        return f(a, path=left.name, other=b, other_path=right.name, engine='numpy')

    def mapped(method, workers):
        def read(x, y):
            with patch.object(m15, 'ThreadPoolExecutor', lambda _: ThreadPoolExecutor(workers)):
                return m15.parallel(x, y, method)

        if saved:
            values, origins = control(roots, refs, m15.FILE, read)
        else:
            values, origins = read(left, right), None
        return values, total(values), origins

    methods = {k: lambda f=f: scan(f) for k, f in readers.items()}
    for method in ('mapped', 'blocks'):
        for count in (2, 4):
            methods[f'{method}{count}'] = lambda m=method, c=count: mapped(m, c)
    keys = list(methods)
    orders = [[keys[(j+i) % 6] for j in (0, 1, 5, 2, 4, 3)] for i in range(6)] * 2
    if mode == 'reverse':
        orders.reverse()
    if mode == 'baseline':
        orders = []
    original = scan(readers['prior'])
    require(original['coverage']['complete'], name)
    results = []
    for order in [keys, *orders]:
        times = {}
        for key in order:
            integrity._files.close()
            start = perf_counter_ns(), process_time_ns()
            answer = methods[key]()
            times[key] = [perf_counter_ns()-start[0], process_time_ns()-start[1]]
            if key in readers:
                require(answer == original, f'Different full report for {name}.')
                combined = answer['total']
                values = {r['array']: {k: v for k, v in r.items() if k != 'array'} for r in answer['tensors']}
                if saved:
                    require(answer['saved_products'] == dict(candidate=rows[0], baseline=rows[1]), 'Origins')
            else:
                values, combined, origins = answer
                if saved:
                    require(origins == rows, 'Direct origins')
            check(values, reference)
            check({'total': combined}, {'total': expected})
        results.append(times)
    times = results[1:] or results
    medians = {k: [median(row[k][i] for row in times)/1e6 for i in (0, 1)] for k in keys}
    return dict(task=name, mode=mode, tensors=len(reference), total=expected, median_ms=medians,
                warmup_ns=results[0], rounds_ns=results[1:])


if __name__ == '__main__':
    archive, previous, mode = sys.argv[1:]
    require(mode in ('baseline', 'forward', 'reverse'), 'Choose an order.')
    tasks = m15.tasks(Path(archive)/'checkpoint-lineage-2026-12-29/outputs',
                      Path(archive)/'checkpoint-restart-2026-12-30')
    tasks.append(('saved', *tasks[0][1:]))
    spec = util.spec_from_file_location('tuldok_project.m19_prior', previous)
    old = util.module_from_spec(spec)
    spec.loader.exec_module(old)
    scans = dict(prior=old.scan_weights, candidate=inside_weights.scan_weights)
    for task in (reversed(tasks) if mode == 'reverse' else tasks):
        print(json.dumps(trial(*task, scans, mode), allow_nan=False), flush=True)
