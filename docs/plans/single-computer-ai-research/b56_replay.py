"""Follow the first five cases across outcomes on the ungrouped B38 and S3 projects."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from b43_replay import index, read
from b52_replay import measure


def direct(path, metrics):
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
    data = read(root/'results.json')
    assert data['subject'] == 'baseline' and len(seen) == 3 and all(not r.get('group') for r in data['values'])
    ranks = {}
    for key, better in metrics.items():
        rows = sorted((r for r in data['values'] if r['metric'] == key),
                      key=lambda r: (r['value'] if better == 'higher' else -r['value'], r['case']))
        ranks[key] = {r['case']: [i, len(rows), r['value']] for i, r in enumerate(rows, 1)}
    selected = list(ranks[next(iter(metrics))])[:5]
    series = {case: [] for case in selected}
    if (root/'predictions.json').exists():
        for r in read(root/'predictions.json'):
            if r['case'] in series:
                series[r['case']].append(r)
    answer = []
    for case, trace in series.items():
        trace.sort(key=lambda r: r['step'])
        cells = {}
        for key in metrics:
            points = [dict(step=r['step'], target=r['target'], prediction=r['prediction'], value=r.get(key))
                      for r in trace]
            assert not points or points[-1]['value'] == ranks[key][case][-1]
            cells[key] = [*ranks[key][case], points]
        answer.append([case, cells])
    assert len(answer) == 5
    return sorted(seen), answer


def managed(folder, metrics, follow):
    from tuldok_project import v1
    first, *others = metrics
    args = folder, 'validation', 'baseline', first
    if follow:
        page = v1.case_readings(*args, follow=True, show_metrics=others or None, limit=5)
        answer = []
        for row in page['rows']:
            cells = {first: row, **row.get('readings', {})}
            answer.append([row['case'], {k: [c['position'], c['total'], c['value'], c['trace']]
                                         for k, c in cells.items()}])
    else:
        def lookup(**kwargs):
            p = v1.case_readings(*args, also_metrics=others or None, limit=50, **kwargs)
            return {first: p, **p.get('additional', {})}

        pages = lookup()
        page = pages[first]
        assert all(p['total'] == len(p['rows']) for p in pages.values())
        positions = {key: {r['case']: [i, p['total'], r['value']] for i, r in enumerate(p['rows'], 1)}
                     for key, p in pages.items()}
        absent = all((p['reason'] or '').startswith('No readable predictions.json') for p in pages.values())
        answer = []
        for row in page['rows'][:5]:
            case = row['case']
            traces = pages if absent or all(p['selected'] == case for p in pages.values()) else lookup(case=case)
            assert all(p['lineage'] == page['lineage'] for p in traces.values())
            answer.append([case, {k: [*positions[k][case], traces[k]['trace']] for k in metrics}])
    return sorted(r['run'] for r in page['lineage']), answer


def worker(method, path, project):
    folder, saved = Path(project), Path(path)
    metrics = {m['id']: m.get('better') for m in read(folder/'benchmarks/validation.json')['metrics']}
    for _ in sys.stdin:
        start = perf_counter_ns()
        if method in ('old', 'new'):
            result = managed(folder, metrics, method == 'new')
        else:
            if method == 'refresh':
                index(folder, saved)
            result = direct(saved, metrics)
        ms = (perf_counter_ns()-start)/1e6
        print(json.dumps((ms, result), allow_nan=False), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    if len(sys.argv) == 4:
        worker(*sys.argv[1:])
    else:
        measure(*map(Path, sys.argv[1:]), driver=__file__)
