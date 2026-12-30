"""B50. Compare fresh case commands with and without an open SQL reader."""
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

import psycopg
from psycopg import sql

import b43_replay as b


def study(name, old, new, projects, out):
    folder = projects/name/'project'
    metrics = {m['id']: m.get('better') for m in b.read(folder/'benchmarks/validation.json')['metrics']}
    args = [word for i, key in enumerate(metrics) for word in ('--also-metric' if i else '--metric', key)]
    saved = out/(name + '.index')
    b.index(folder, saved)

    def invoke(root, *command):
        return subprocess.check_output([sys.executable, *command], cwd=root, env=dict(os.environ, PYTHONPATH=str(root)),
                                       stderr=subprocess.PIPE, timeout=40)

    def cases(root):
        return json.loads(invoke(root, '-m', 'tuldok_project', 'cases', folder, 'validation', '--subject',
                                 'baseline', *args, '--limit', '5', '--json'))

    reference = cases(old)
    schema = sql.Identifier('project_' + b.read(folder/'tuldok.json')['id'])
    with psycopg.connect(os.environ['TULDOK_DATABASE_URL']) as db:
        db.execute(sql.SQL('SELECT id FROM {}.runs LIMIT 1').format(schema))
        for label, root in [('old', old), ('new', new)]:
            start = perf_counter_ns()
            try:
                result = cases(root)
            except subprocess.CalledProcessError as error:
                (out/(name + '.error')).write_bytes(error.stderr)
                if label != 'old' or b'lock timeout' not in error.stderr:
                    raise
                status = 'timeout'
            else:
                assert result == reference
                status = 'ok'
            print(name, status, label, (perf_counter_ns() - start)/1e6, sep=',', flush=True)
    routes = ['direct', 'old', 'new']
    expected = None
    for i, order in enumerate([routes, *permutations(routes)]):
        for method in order:
            start = perf_counter_ns()
            if method == 'direct':
                runs, rows = json.loads(invoke(old, b.__file__, 'direct', saved, json.dumps(metrics)))
                shared = b.overlap(rows)
            else:
                result = cases(old if method == 'old' else new)
                runs = sorted(item['run'] for item in result['lineage'])
                pages = {next(iter(metrics)): result, **result.get('additional', {})}
                rows = {key: [(r['case'], r['value']) for r in page['rows']] for key, page in pages.items()}
                shared = {item['case']: item['positions'] for item in result.get('shared_cases', [])}
            answer = json.dumps([runs, rows, shared], sort_keys=True)
            elapsed = (perf_counter_ns() - start)/1e6
            if method != 'direct':
                assert result == reference
            if expected is None:
                expected = answer
                (out/(name + '.answer')).write_text(answer)
            assert expected == answer
            print(name, i, method, elapsed, sep=',', flush=True)
    final = out/(name + '.final')
    b.index(folder, final)
    assert b.read(saved) == b.read(final)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    original, updated, source, output = (Path(arg).resolve() for arg in sys.argv[1:])
    output.mkdir()
    print('study,round_or_lock_result,method,ms', flush=True)
    for project in ('byte-decoder', 'character-flow', 'plume-world'):
        study(project, original, updated, source, output)
