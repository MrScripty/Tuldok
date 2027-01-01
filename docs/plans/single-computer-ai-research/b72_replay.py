"""B72. Use the three trusted B42 pilots with their original Git bundles and complete lineage exports."""
import hashlib
from io import BytesIO
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns

from b58_replay import TASKS, compact, direct, encoded, load
from tuldok_project import integrity, v1


def historical(project, commit, paths):
    # The three trusted fixtures use inline settings in ordinary files under project/.
    query = ''.join(f'{commit}:project/{name}.json\n' for name in paths)
    reader = BytesIO(subprocess.check_output(['git', '-C', project, 'cat-file', '--batch'], input=query.encode()))
    result = {}
    for path in paths:
        _, kind, size = reader.readline().split()
        assert kind == b'blob'
        result[path] = json.loads(reader.read(int(size)))
        assert reader.read(1) == b'\n'
    return result


def answer(scores, products):
    return encoded((json.loads(scores), sorted((p['run_id'], p['commit'], p['content_sha256']) for p in products)))


def control(project, root, task, metric, parallel):
    name, kind, arms = task
    reference = 'benchmarks/' + name
    raw = (root/'products.json').read_bytes()
    inventory = json.loads(raw)
    products = {r['run_id']: r for r in inventory['products']}
    assert set(os.listdir(root)) == products.keys() | {'products.json'}
    (commit,) = {r['commit'] for r in products.values()}
    rows = {r['subject']: r for r in products.values() if r['reference'] == reference}
    recipes = {s: inventory['inputs'][r['run_id']]['{recipe}'] for s, r in rows.items()}
    docs = historical(project, commit, ['tuldok', reference] + [edge['reference'] for edge in recipes.values()])
    assert docs['tuldok']['id'] == inventory['project_id']
    benchmark = docs[reference]
    specs = {m['id']: m['better'] for m in benchmark['metrics'] if m['id'] == metric}
    assignments = {}
    for subject in benchmark['subjects']:
        key, recipe = subject['name'], subject['recipe']
        fit = products[recipes[key]['run_id']]
        assert fit['reference'] == recipe == recipes[key]['reference']
        run = docs[recipe]['run']
        assert run['inputs'].keys() == inventory['inputs'][fit['run_id']].keys()
        settings = run['settings']
        value = settings[arms[0]]
        assert type(value) is {'integer': int, 'boolean': bool}[kind]
        assignments[key] = settings['seed'], json.dumps(value)
    assert assignments.keys() == rows.keys()
    # B58 reads and verifies evaluation trees. Walk the rest of the graph exactly once.
    pending = [r['run_id'] for r in rows.values()]
    seen = set(pending)
    inputs = []
    while pending:
        for edge in inventory['inputs'][pending.pop()].values():
            key = edge['run_id']
            assert products[key]['reference'] == edge['reference']
            if key not in seen:
                seen.add(key)
                pending.append(key)
                inputs.append(key)
    assert seen == products.keys()
    ahead = integrity.ReadAhead([root/key for key in inputs]) if parallel else None
    for key in inputs:
        if integrity.tree_digest(root/key, ahead=ahead) != products[key]['content_sha256']:
            raise ValueError(key)
    scores = direct(root, name, specs, assignments, arms)
    assert raw == (root/'products.json').read_bytes()
    return answer(scores, products.values())


def study(source, scratch, key, metric):
    start = perf_counter_ns()
    checkout, root = scratch/key, scratch/(key+'-export')
    subprocess.run(['git', 'clone', '-q', source/key/'study.bundle', checkout], check=True)
    project = checkout/'project'
    shutil.copytree(source/key/'lineage', root)
    setup = perf_counter_ns() - start
    task = TASKS[key]
    name, kind, arms = task

    def compare(combined):
        options = dict(verify_inputs=True) if combined else {}
        report = v1.compare_saved_seed_metrics(project, root, name, [metric], arms=arms, arm_type=kind,
                                               limit=200, **options)
        trace = report['verified_inputs'] if combined else v1.verify_saved_benchmark_inputs(root, name)
        return answer(compact(report['runs'], report['metrics']), trace['products'])

    methods = dict(separate=lambda: compare(False), combined=lambda: compare(True),
                   direct=lambda: control(project, root, task, metric, False),
                   parallel=lambda: control(project, root, task, metric, True))
    expected = methods['direct']()
    assert len(json.loads(expected)[1]) == 9
    products = load(root/'products.json')['products']
    for prefix in ('recipes/', 'datasets/'):
        run = next(r['run_id'] for r in products if r['reference'].startswith(prefix))
        payload = max((p for p in (root/run).rglob('*') if p.is_file()), key=lambda p: p.stat().st_size)
        assert payload.resolve().is_relative_to(root) and payload.stat().st_nlink == 1
        with payload.open('r+b') as stream:
            byte = stream.read(1)
            try:
                stream.seek(0)
                stream.write(bytes([byte[0] ^ 1]))
                stream.flush()
                for label, method in methods.items():
                    integrity._files.close()
                    try:
                        method()
                    except (ValueError, v1.Error) as exc:
                        assert run in str(exc)
                    else:
                        raise ValueError(f'{label} missed {run}')
            finally:
                stream.seek(0)
                stream.write(byte)
        assert all(method() == expected for method in methods.values())

    times = {label: [] for label in methods}
    for order in [tuple(methods), *permutations(methods)]:
        for label in order:
            integrity._files.close()
            start = perf_counter_ns()
            actual = methods[label]()
            elapsed = perf_counter_ns() - start
            assert actual == expected
            times[label].append(elapsed)
    print(key, {k: round(median(v[1:])/1e6, 3) for k, v in times.items()}, flush=True)
    return dict(study=key, metric=metric, setup_ns=setup, answer_sha256=hashlib.sha256(expected).hexdigest(),
                elapsed_ns=times)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    with tempfile.TemporaryDirectory() as tmp, Path(sys.argv[2]).open('x') as output:
        for name, metric in [('byte-decoder', 'nll'), ('character-flow', 'energy'), ('plume-world', 'endpoint')]:
            print(json.dumps(study(Path(sys.argv[1]), Path(tmp), name, metric)), file=output, flush=True)
