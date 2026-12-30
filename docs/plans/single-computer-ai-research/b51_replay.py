"""Compare verified case lookup on the three B38 studies and the S3 pilot (ungrouped, numeric)."""
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

from b43_replay import index, read


def direct(path, metrics, case):
    from tuldok_project import integrity

    products = read(path)
    run, = [k for k, row in products.items() if row[:3] == ['benchmarks/validation', 'baseline', True]]
    pending, seen = [run], set()
    while pending:
        key = pending.pop()
        if key not in seen:
            _, _, current, inputs, directory, digest = products[key]
            assert current and integrity.tree_digest(directory) == digest
            seen.add(key)
            pending.extend(edge['run_id'] for edge in inputs.values())
    root = Path(products[run][4])
    values = read(root/'results.json')
    assert values['subject'] == 'baseline' and len(seen) == 3
    rows = values['values']
    assert all(not row.get('group') for row in rows)
    predictions = root/'predictions.json'
    series = [r for r in read(predictions) if r['case'] == case] if predictions.exists() else []
    result = {}
    for name, direction in metrics.items():
        ordered = sorted((r for r in rows if r['metric'] == name),
                         key=lambda r: (r['value'] if direction == 'higher' else -r['value'], r['case']))
        (rank, row), = [(i, r) for i, r in enumerate(ordered, 1) if r['case'] == case]
        trace = [dict(step=r['step'], target=r['target'], prediction=r['prediction'], value=r.get(name))
                 for r in sorted(series, key=lambda r: r['step'])]
        assert not trace or trace[-1]['value'] == row['value']
        result[name] = [rank, len(ordered), row['value'], trace]
    return sorted(seen), result


def cli(root, project, metrics, case, locate):
    calls = size = 0

    def pages(keys, *args):
        nonlocal calls, size
        first, *rest = keys
        raw = subprocess.check_output([
            sys.executable, '-m', 'tuldok_project', 'cases', project, 'validation', '--subject', 'baseline',
            '--metric', first, *(arg for k in rest for arg in ['--also-metric', k]), '--limit', '50', '--json', *args
        ], cwd=root, env=dict(os.environ, PYTHONPATH=str(root)), timeout=60)
        size += len(raw)
        calls += 1
        page = json.loads(raw)
        return {first: page, **page.get('additional', {})}

    reports = pages(metrics, *(['--case', case] if locate else []))
    runs = sorted(r['run'] for r in reports[next(iter(metrics))]['lineage'])
    needed, answer = {}, {}
    for key, page in reports.items():
        assert sorted(r['run'] for r in page['lineage']) == runs
        (offset, row), = [(i, r) for i, r in enumerate(page['rows'], page['offset']) if r['case'] == case]
        assert not row['group']
        answer[key] = [offset+1, page['total'], row['value'], page['trace']]
        if page['selected'] != case:
            assert not locate
            if not (page['reason'] or '').startswith('No readable predictions.json'):
                needed.setdefault(offset, []).append(key)
    for offset, keys in needed.items():
        for key, page in pages(keys, '--offset', str(offset)).items():
            assert page['selected'] == case and sorted(r['run'] for r in page['lineage']) == runs
            answer[key][-1] = page['trace']
    return [runs, answer], calls, size


def measure(old, new, projects, output):
    output.mkdir()
    print('study,round,method,ms,calls,stdout_bytes', flush=True)
    for folder in sorted(projects.iterdir()):
        study, project = folder.name, folder/'project'
        metrics = {r['id']: r.get('better') for r in read(project/'benchmarks/validation.json')['metrics']}
        ready = output/(study + '.index')
        index(project, ready)
        snapshot = read(ready)
        run, = [r for r in snapshot.values() if r[:3] == ['benchmarks/validation', 'baseline', True]]
        values = read(Path(run[4])/'results.json')['values']
        first = next(iter(metrics))
        assert metrics[first] == 'lower'
        case = min((-r['value'], r['case']) for r in values if r['metric'] == first)[1]
        expected = None
        methods = ['old', 'new', 'prepared', 'fresh']
        for i in range(9):
            start = (i-1) % 4
            for method in methods[start:] + methods[:start]:
                path = ready if method == 'prepared' else output/f'{study}-{i}.index'
                begin = perf_counter_ns()
                if method in ('new', 'old'):
                    answer, calls, size = cli(new if method == 'new' else old, project, metrics, case, method == 'new')
                else:
                    raw = subprocess.check_output([sys.executable, __file__, method, project, path,
                                                   json.dumps(metrics), case], timeout=60)
                    answer, calls, size = json.loads(raw), 1, len(raw)
                ms = (perf_counter_ns()-begin)/1e6
                if method == 'fresh':
                    assert read(path) == snapshot
                if expected is None:
                    expected = answer
                    (output/(study+'.answer')).write_text(json.dumps([case, answer]))
                assert answer == expected, (study, method, i)
                print(study, i, method, ms, calls, size, sep=',', flush=True)
        final = output/(study + '.final')
        index(project, final)
        assert read(final) == snapshot


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    if sys.argv[1] in ('fresh', 'prepared'):
        _, mode, project, path, keys, case = sys.argv
        if mode == 'fresh':
            index(Path(project), Path(path))
        print(json.dumps(direct(Path(path), json.loads(keys), case)))
    else:
        measure(*map(Path, sys.argv[1:]))
