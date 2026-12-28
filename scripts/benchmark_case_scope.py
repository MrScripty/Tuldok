"""Replay paired Python comparisons on two checkouts and the same private quick projects."""

import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch


STUDIES = {'byte-decoder': 32, 'character-flow': 10, 'plume-world': 12}


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def inventory(project):
    runs = project.call('runs', limit=500)['runs']
    lookup = {(run['reference'], run['subject']): run['id'] for run in runs}
    require(len(runs) == len(lookup) == 9, 'expected one dataset, four fits and four evaluations')
    return lookup


def worker(root, checkout):
    from tuldok_project import builds, v1
    require(Path(builds.__file__).resolve().parent == checkout / 'tuldok_project', 'wrong checkout')
    design = json.loads((root / 'design.json').read_text())
    benchmark = f"benchmarks/{design['name']}-validation"

    def read(seed):
        left, right = (f"{design['name']}-{arm['name']}-s{seed}" for arm in design['arms'])
        start = perf_counter()
        page = project.compare(benchmark, right, left, design['metric'], rank='regression')
        elapsed = perf_counter() - start
        require(len(page['rows']) == page['total'] == STUDIES[root.name], 'partial response')
        require(page['comparison']['counts']['missing'] == 0, 'missing pairs')
        for name, side in [(right, page), (left, page['comparison'])]:
            require(side['lineage'][0]['run'] == runs[benchmark, name], 'wrong evaluation')
            require(runs['recipes/' + name, ''] in {x['run'] for x in side['lineage']}, 'wrong fit')
        digest = hashlib.sha256(json.dumps(page, sort_keys=True, allow_nan=False).encode()).hexdigest()
        require(pages.setdefault(str(seed), digest) == digest, 'response changed')
        return elapsed

    counts = []
    pages = {}
    original = builds.Inspection.product_problem

    def counted(inspection, product):
        checked.append((product['reference'], product['subject']))
        return original(inspection, product)

    with v1.Project(root / 'project') as probe:
        runs = inventory(probe)
    with v1.Project(root / 'project') as project:
        first = read(17)
        warm = [read(seed) for seed in [29, 17] * 6]
        with patch.object(builds.Inspection, 'product_problem', counted):
            for seed in [17, 29]:
                checked = []
                read(seed)
                counts.append(len(checked))
        require(inventory(project) == runs, 'run inventory changed')
    return dict(first=first, warm=warm, checks=counts, pages=pages, runs=sorted(runs.values()))


def measure(root, before, after):
    observations = []
    identity = None
    for index in range(6):
        order = ['before', 'after'][::(-1 if index % 2 else 1)]
        round_data = dict(order=order)
        for version in order:
            checkout = before if version == 'before' else after
            raw = subprocess.check_output([sys.executable, __file__, '--worker', root, checkout],
                                          env=dict(os.environ, PYTHONPATH=str(checkout)))
            result = json.loads(raw)
            current = {key: result.pop(key) for key in ['runs', 'pages']}
            if identity is None:
                identity = current
            require(current == identity, 'different responses or producers across workers')
            require(result['checks'] == ([9, 9] if version == 'before' else [5, 5]), 'unexpected checks')
            round_data[version] = result
        observations.append(round_data)
    return dict(**identity, rounds=observations, summary=summarize(observations))


def summarize(rounds):
    summary = {}
    for version in ['before', 'after']:
        first = median(row[version]['first'] for row in rounds)
        warm = median(median(row[version]['warm']) for row in rounds)
        summary[version] = dict(first=first, warm=warm)
    summary['ratio'] = {key: summary['after'][key] / summary['before'][key] for key in ['first', 'warm']}
    return summary


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('usage: benchmark_case_scope.py PROJECTS BEFORE_CHECKOUT AFTER_CHECKOUT')
    if sys.argv[1] == '--worker':
        print(json.dumps(worker(Path(sys.argv[2]), Path(sys.argv[3]))))
    else:
        projects, before, after = (Path(arg).resolve() for arg in sys.argv[1:])
        studies = {key: measure(projects / key, before, after) for key in STUDIES}
        print(json.dumps(dict(unit='seconds', studies=studies), allow_nan=False))
