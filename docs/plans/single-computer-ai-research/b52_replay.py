"""Time repeated notebook reads on B38 and S3, with private projects and output."""
from contextlib import ExitStack
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

import b43_replay as b


def direct(path, metrics):
    runs, rows = b.direct(path, metrics)
    products = b.read(path)
    directory, = [row[4] for row in products.values() if row[:3] == ['benchmarks/validation', 'baseline', True]]
    predictions = Path(directory)/'predictions.json'
    data = b.read(predictions) if predictions.exists() else []
    traces = {}
    for metric, ranked in rows.items():
        case, score = ranked[0]
        trace = [dict(step=r['step'], target=r['target'], prediction=r['prediction'], value=r.get(metric))
                 for r in data if r['case'] == case]
        trace.sort(key=lambda r: r['step'])
        assert not trace or trace[-1]['value'] == score
        traces[metric] = trace
    return runs, rows, b.overlap(rows), traces


def managed(folder, metrics):
    from tuldok_project import v1
    first, *others = metrics
    page = v1.case_readings(folder, 'validation', 'baseline', first, also_metrics=others or None, limit=5)
    pages = {first: page, **page.get('additional', {})}
    rows = {k: [(r['case'], r['value']) for r in p['rows']] for k, p in pages.items()}
    overlap = {r['case']: r['positions'] for r in page.get('shared_cases', [])}
    return sorted(r['run'] for r in page['lineage']), rows, overlap, {k: p['trace'] for k, p in pages.items()}


def worker(method, path, project):
    folder, index = Path(project), Path(path)
    metrics = {r['id']: r.get('better') for r in b.read(folder/'benchmarks/validation.json')['metrics']}
    for _ in sys.stdin:
        start = perf_counter_ns()
        if method in ('old', 'new'):
            result = managed(folder, metrics)
        else:
            if method == 'refresh':
                b.index(folder, index)
            result = direct(index, metrics)
        ms = (perf_counter_ns()-start)/1e6
        print(json.dumps((ms, result), allow_nan=False), flush=True)


def measure(old, new, project, out, *, driver=__file__):
    out.mkdir()
    ready = out/'ready.index'
    b.index(project, ready)
    snapshot = b.read(ready)
    study = project.parent.name
    with ExitStack() as stack:
        workers = {}
        for method in ('old', 'new', 'prepared', 'refresh'):
            root = old if method == 'old' else new
            index = out/'live.index' if method == 'refresh' else ready
            workers[method] = stack.enter_context(subprocess.Popen(
                [sys.executable, Path(driver).resolve(), method, index, project], cwd=root,
                env=dict(os.environ, PYTHONPATH=str(root)), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
        expected = None
        for i, order in enumerate([tuple(workers), *permutations(workers)]):
            for method in order:
                child = workers[method]
                child.stdin.write('read\n')
                child.stdin.flush()
                ms, answer = json.loads(child.stdout.readline())
                if expected is None:
                    expected = answer
                    (out/'answer.json').write_text(json.dumps(answer))
                assert answer == expected, (study, i, method)
                if method == 'refresh':
                    assert b.read(out/'live.index') == snapshot
                print(study, i, method, ms, sep=',', flush=True)
        for child in workers.values():
            child.stdin.close()
            assert child.wait(timeout=10) == 0
    b.index(project, out/'end.index')
    assert b.read(out/'end.index') == snapshot


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    if len(sys.argv) == 4:
        worker(*sys.argv[1:])
    else:
        measure(*map(Path, sys.argv[1:]))
