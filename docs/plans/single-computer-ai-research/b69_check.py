"""Compare B69 summaries to the original and updated S6 validation products."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import sys

from tuldok_project import v1


def read(path):
    return json.loads(path.read_bytes())


def check(ok, where):
    if not ok:
        raise ValueError(f'Unexpected comparison at {where}')


def expected(left, right, metric):
    # The S6 evaluator records all 48 steps, even when response is undefined.
    check([x['step'] for x in left] == [x['step'] for x in right] == list(range(1, 49)), 'sampling')
    points = []
    for a, b in zip(left, right, strict=True):
        check(a['target'] == b['target'], 'target')
        if a.get(metric) is not None and b.get(metric) is not None:
            points.append(dict(step=a['step'], value=a[metric], baseline=b[metric], difference=a[metric]-b[metric]))
    ordered = sorted(points, key=lambda p: p['difference'])
    losses = [p for p in ordered if p['difference'] > 0]
    first = min(losses, key=lambda p: p['step'], default=None)
    worst = next((p for p in losses if p['difference'] == losses[-1]['difference']), None)
    best = ordered[0] if ordered[0]['difference'] < 0 else None
    return dict(first_worse=first, largest_worse=worst, largest_better=best, matched=len(points), total=48,
                excluded=dict(subject_only=0, baseline_only=0, target_mismatch=0, missing_value=48-len(points),
                              overflow=0))


def verify(folder, before, after):
    def index(path):
        return {(r['reference'], r['subject']): r for r in read(path)}

    original, current = index(before), index(after)
    benchmark = 'benchmarks/plume-validation'
    check(current.keys() == original.keys(), 'product set')
    series, runs, counts = {}, {}, Counter()
    for key, item in current.items():
        previous = original[key]
        if key[0] != benchmark:
            check(previous['run_id'] == item['run_id'], key)
            continue
        directory = Path(item['directory'])
        scores = read(directory / 'results.json')['values']
        check(scores == read(Path(previous['directory']) / 'results.json')['values'], key)
        check(len(scores) == 72 and item['run_id'] != previous['run_id'], key)
        rows = read(directory / 'predictions.json')
        series[key[1]] = {case: [r for r in rows if r['case'] == case] for case in {r['case'] for r in scores}}
        runs[key[1]] = item['run_id']
    metrics = ('endpoint', 'average', 'teacher', 'mass', 'response', 'persistence')
    example = None
    with v1.Project(folder) as project:
        for seed in [17, 29]:
            for a, b in permutations([f'plume-{rule}-s{seed}' for rule in ('gather', 'scatter')]):
                check(len(series[a]) == 12 and series[a].keys() == series[b].keys(), a)
                for case, left in series[a].items():
                    for metric in metrics:
                        page = project.compare('plume-validation', a, b, metric, case=case, case_group='')
                        control = page['comparison']
                        check(page['lineage'][0]['run'] == runs[a] and control['lineage'][0]['run'] == runs[b]
                              and page['selected'] == case and page['selected_group'] == '', (case, metric))
                        changes = control['trace_changes']
                        check(changes == expected(left, series[b][case], metric), (a, b, case, metric))
                        counts['reports'] += 1
                        counts['matched'] += changes['matched']
                        counts['missing'] += changes['excluded']['missing_value']
                        counts['both_directions'] += bool(changes['first_worse'] and changes['largest_better'])
                        if (a, case, metric) == ('plume-gather-s17', 'validation-scene-50', 'endpoint'):
                            example = changes
    check(counts['reports'] == 288 and example, 'coverage')
    return dict(runs=runs, counts=counts, example=example)


if __name__ == '__main__':
    print(json.dumps(verify(*map(Path, sys.argv[1:])), indent=2, allow_nan=False))
