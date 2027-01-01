"""Compare verified seed diagnoses using only trusted B42 bundles and disposable copies."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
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
from b72_replay import answer, control, historical
from tuldok_project import integrity, v1


def overlap(project, root, task, metric):
    """The trusted fixtures each have a shared dataset, four fits and four scores."""
    name, kind, arms = task
    ref = 'benchmarks/' + name
    raw = (root/'products.json').read_bytes()
    inventory = json.loads(raw)
    rows = {p['run_id']: p for p in inventory['products']}
    assert len(rows) == 9 and set(os.listdir(root)) == rows.keys() | {'products.json'}
    dataset, = [k for k, p in rows.items() if p['reference'].startswith('datasets/')]
    inputs = inventory['inputs']

    def verify(key):
        if integrity.tree_digest(root/key, ahead=lambda: None) != rows[key]['content_sha256']:
            raise ValueError(key)

    with ThreadPoolExecutor(1) as worker:
        job = worker.submit(verify, dataset)
        commit, = {r['commit'] for r in rows.values()}
        scores = {r['subject']: k for k, r in rows.items() if r['reference'] == ref}
        fits = {k: inputs[v]['{recipe}']['run_id'] for k, v in scores.items()}
        assert set(fits.values()) | set(scores.values()) | {dataset} == rows.keys()
        docs = historical(project, commit, ['tuldok', ref] + [rows[k]['reference'] for k in fits.values()])
        assert docs['tuldok']['id'] == inventory['project_id']
        benchmark = docs[ref]
        for key in rows:
            for edge in inputs[key].values():
                assert edge['reference'] == rows[edge['run_id']]['reference']
        specs = {m['id']: m['better'] for m in benchmark['metrics'] if m['id'] == metric}
        labels = {}
        for subject in benchmark['subjects']:
            key, recipe = subject['name'], subject['recipe']
            fit = fits[key]
            assert rows[fit]['reference'] == recipe
            run = docs[recipe]['run']
            assert run['inputs'].keys() == inputs[fit].keys()
            assert {edge['run_id'] for edge in inputs[fit].values()} == {dataset}
            settings = run['settings']
            value = settings[arms[0]]
            assert type(value) is {'integer': int, 'boolean': bool}[kind]
            labels[key] = settings['seed'], json.dumps(value)
            verify(fit)
        assert labels.keys() == scores.keys()
        ranked = direct(root, name, specs, labels, arms)
        job.result()
    assert raw == (root/'products.json').read_bytes()
    return answer(ranked, rows.values())


def check_damage(root, methods, expected):
    for prefix in ('datasets/', 'recipes/', 'benchmarks/'):
        key = next(r['run_id'] for r in load(root/'products.json')['products'] if r['reference'].startswith(prefix))
        payload = max((p for p in (root/key).rglob('*') if p.is_file()), key=lambda p: p.stat().st_size)
        assert payload.resolve().is_relative_to(root) and payload.stat().st_nlink == 1
        with payload.open('r+b') as stream:
            original = stream.read(1)
            try:
                stream.seek(0)
                stream.write(bytes([original[0] ^ 1]))
                stream.flush()
                for label, method in methods.items():
                    integrity._files.close()
                    try:
                        method()
                    except (ValueError, OSError, v1.Error, previous.Error) as exc:
                        if prefix != 'benchmarks/':
                            assert key in str(exc)
                    else:
                        raise AssertionError(f'{label} accepted damaged {prefix}')
            finally:
                stream.seek(0)
                stream.write(original)
        for method in methods.values():
            assert method() == expected


def study(archive, work, key, metric, reverse):
    from before.tuldok_project import integrity as older, v1 as previous
    start = perf_counter_ns()
    checkout, root = work/key, work/(key+'-export')
    subprocess.run(['git', 'clone', '-q', archive/key/'study.bundle', checkout], check=True)
    project = checkout/'project'
    shutil.copytree(archive/key/'lineage', root)
    setup = perf_counter_ns()-start
    task = TASKS[key]
    name, kind, arms = task

    def report(api):
        return api.compare_saved_seed_metrics(project, root, name, [metric], arms=arms, arm_type=kind,
                                              limit=200, verify_inputs=True)

    def api_answer(api):
        result = report(api)
        return answer(compact(result['runs'], result['metrics']), result['verified_inputs']['products'])

    original = report(previous)
    assert original == report(v1)
    methods = dict(previous=lambda: api_answer(previous), candidate=lambda: api_answer(v1),
                   direct=lambda: control(project, root, task, metric, key == 'byte-decoder'),
                   concurrent=lambda: overlap(project, root, task, metric))
    expected = methods['direct']()
    digest = sha256(expected).hexdigest()
    earlier = Path(__file__).with_name('b76-b72.jsonl').read_text().splitlines()
    assert digest == next(r['answer_sha256'] for r in map(json.loads, earlier) if r['study'] == key)
    check_damage(root, methods, expected)
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    times = {k: [] for k in methods}
    for order in [tuple(methods), *orders]:
        for label in order:
            integrity._files.close()
            older._files.close()
            start = perf_counter_ns()
            result = methods[label]()
            elapsed = perf_counter_ns()-start
            assert result == expected
            times[label].append(elapsed)
    print(key, reverse, {k: round(median(v[1:])/1e6, 3) for k, v in times.items()}, flush=True)
    return dict(study=key, reverse=reverse, setup_ns=setup, elapsed_ns=times,
                report_sha256=sha256(encoded(original)).hexdigest(), answer_sha256=digest)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    before, archive, output = map(Path, sys.argv[1:])
    sys.path.insert(0, str(before.parent))
    from before.tuldok_project import v1 as previous
    assert Path(previous.__file__).is_relative_to(before.resolve())
    tasks = [('byte-decoder', 'nll'), ('character-flow', 'energy'), ('plume-world', 'endpoint')]
    with output.open('x') as stream:
        for reverse in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                for key, metric in reversed(tasks) if reverse else tasks:
                    row = study(archive, Path(tmp), key, metric, reverse)
                    print(json.dumps(row, separators=(',', ':')), file=stream, flush=True)
