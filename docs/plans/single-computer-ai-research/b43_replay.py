"""Time fresh CLI readers against a direct indexed lookup on restored B38 panels."""
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns


def read(path):
    return json.loads(path.read_bytes())


def index(folder, target):
    import psycopg
    from psycopg import sql

    schema = sql.Identifier('project_' + read(folder/'tuldok.json')['id'])
    with psycopg.connect(os.environ['TULDOK_DATABASE_URL']) as db:
        rows = db.execute(sql.SQL("""SELECT p.run_id, p.reference, p.subject, p.current,
                         r.inputs, p.directory, p.content_sha256 FROM {}.products p
                         JOIN {}.runs r ON r.id = p.run_id""").format(schema, schema))
        target.write_text(json.dumps({run: row for run, *row in rows}))


def rank(values, metrics):
    return {key: sorted([(r['case'], r['value']) for r in values if r['metric'] == key],
                        key=lambda item: (item[1] if better == 'higher' else -item[1], item[0]))[:5]
            for key, better in metrics.items()}


def direct(path, metrics):
    from tuldok_project import integrity

    products = read(path)
    run, = [k for k, row in products.items() if row[:3] == ['benchmarks/validation', 'baseline', True]]
    pending, seen = [run], set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        _, _, current, inputs, directory, digest = products[key]
        assert current and integrity.tree_digest(directory) == digest
        pending.extend(edge['run_id'] for edge in inputs.values())
    raw = read(Path(products[run][4])/'results.json')
    assert raw['subject'] == 'baseline' and len(seen) == 3
    assert all(not r.get('group') for r in raw['values'])
    return sorted(seen), rank(raw['values'], metrics)


def overlap(rows):
    cases = sorted({k for page in rows.values() for k, _ in page})
    found = {}
    for case in cases:
        positions = {metric: n for metric, page in rows.items()
                     for n, (key, _) in enumerate(page, 1) if key == case}
        if len(positions) > 1:
            found[case] = positions
    return found


def measure(study, original, updated, projects, out):
    folder = projects/study/'project'
    metrics = {m['id']: m.get('better') for m in read(folder/'benchmarks/validation.json')['metrics']}
    first, *others = metrics
    saved = out/(study + '.index')
    index(folder, saved)

    def launch(root, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, *args], cwd=root, env=dict(os.environ, PYTHONPATH=str(root)), timeout=60))

    def cases(root, key, *extra, limit=5):
        return launch(root, '-m', 'tuldok_project', 'cases', folder, 'validation', '--subject', 'baseline',
                      '--metric', key, '--limit', str(limit), *extra, '--json')

    def sample(route):
        start = perf_counter_ns()
        if route == 'direct':
            runs, rows = launch(original, Path(__file__).resolve(), 'direct', saved, json.dumps(metrics))
            shared = overlap(rows)
        else:
            if route == 'all':
                columns = [s for m in others for s in ('--show-metric', m)]
                result = cases(original, first, *columns, limit=50)
                assert result['total'] == len(result['rows'])
                values = [dict(case=r['case'], metric=m, value=(r if m == first else r['readings'][m])['value'])
                          for r in result['rows'] for m in metrics]
                rows = rank(values, metrics)
                shared = overlap(rows)
            else:
                if route == 'separate':
                    pages = {key: cases(original, key) for key in metrics}
                else:
                    extra = [s for m in others for s in ('--also-metric', m)]
                    result = cases(updated, first, *extra)
                    pages = {first: result, **result.pop('additional', {})}
                    shared = {item['case']: item['positions'] for item in result.pop('shared_cases', [])}
                result = pages[first]
                rows = {m: [(r['case'], r['value']) for r in page['rows']] for m, page in pages.items()}
                if route == 'separate':
                    shared = overlap(rows)
            runs = sorted(r['run'] for r in result['lineage'])
        answer = json.dumps([runs, rows, shared], sort_keys=True)
        elapsed = (perf_counter_ns() - start)/1e6
        if route in ('combined', 'separate'):
            if route == 'separate' and not reference:
                reference.update(pages)
            assert pages == reference
        return answer, elapsed

    reference = {}
    expected = None
    routes = ['direct', 'separate'] + (['combined'] if updated else [])
    orders = [routes + ['all']]
    if updated:
        for i, order in enumerate(permutations(routes)):
            row = list(order)
            row.insert([0, 1, 3, 0, 2, 3][i], 'all')
            orders.append(row)
    for i, order in enumerate(orders):
        for method in order:
            answer, ms = sample(method)
            if expected is None:
                expected = answer
                (out/(study + '.answer')).write_text(answer)
            assert answer == expected, (study, method, answer, expected)
            print(study, i, method, ms, sep=',', flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'direct':
        print(json.dumps(direct(Path(sys.argv[2]), json.loads(sys.argv[3]))))
    else:
        old, new, source, output = map(Path, sys.argv[1:])
        for name in ('byte-decoder', 'character-flow', 'plume-world'):
            measure(name, old, new if new.is_dir() else None, source, output)
