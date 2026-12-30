"""B49. Time a live diagnosis with and without a ready-made producer index."""
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

import b43_replay as b


def launch(*args):
    return subprocess.check_output([sys.executable, *args], timeout=60)


def combined(folder, metrics):
    first, *others = metrics
    extra = [arg for key in others for arg in ('--also-metric', key)]
    report = json.loads(launch('-m', 'tuldok_project', 'cases', folder, 'validation',
                               '--subject', 'baseline', '--metric', first, '--limit', '5',
                               *extra, '--json'))
    pages = {first: report, **report.get('additional', {})}
    rows = {m: [(r['case'], r['value']) for r in page['rows']] for m, page in pages.items()}
    shared = {item['case']: item['positions'] for item in report.get('shared_cases', [])}
    return sorted(r['run'] for r in report['lineage']), rows, shared


def measure(study, projects, out):
    folder = projects/study/'project'
    metrics = {m['id']: m.get('better') for m in b.read(folder/'benchmarks/validation.json')['metrics']}
    ready = out/(study + '.index')
    b.index(folder, ready)
    snapshot = b.read(ready)
    expected = None
    routes = ('fresh', 'prepared', 'cli')
    for i, order in enumerate([routes, *permutations(routes)]):
        sequence = ('setup', *order) if i % 2 else (*order, 'setup')
        for method in sequence:
            target = ready if method == 'prepared' else out/f'{study}-{i}-{method}.index'
            if method != 'prepared':
                assert not target.exists()
            start = perf_counter_ns()
            if method == 'cli':
                result = combined(folder, metrics)
            else:
                raw = launch(__file__, method, folder, target, json.dumps(metrics))
                if method != 'setup':
                    runs, rows = json.loads(raw)
                    result = runs, rows, b.overlap(rows)
            if method != 'setup':
                answer = json.dumps(result, sort_keys=True)
            ms = (perf_counter_ns() - start)/1e6
            if method != 'cli':
                assert b.read(target) == snapshot
            if method != 'setup':
                if expected is None:
                    expected = answer
                    (out/(study + '.answer')).write_text(answer)
                assert answer == expected, (study, method, i)
            print(study, i, method, ms, sep=',', flush=True)
    final = out/(study + '.final')
    b.index(folder, final)
    assert b.read(final) == snapshot


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Verification requires assertions. Run without -O.')
    if sys.argv[1] in ('fresh', 'setup', 'prepared'):
        _, route, project, path, keys = sys.argv
        if route != 'prepared':
            b.index(Path(project), Path(path))
        if route != 'setup':
            print(json.dumps(b.direct(Path(path), json.loads(keys))))
    else:
        source, output = map(Path, sys.argv[1:])
        output.mkdir()
        print('study,round,method,ms', flush=True)
        for name in ('byte-decoder', 'character-flow', 'plume-world'):
            measure(name, source, output)
