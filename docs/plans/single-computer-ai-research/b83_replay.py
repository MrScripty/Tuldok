"""Follow matched cases in the trusted B42, W19 and F10 exports. Run with assertions enabled."""
from collections import defaultdict
from hashlib import sha256
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from b58_replay import TASKS, encoded, load, roster
from tuldok_project import integrity, v1


def mean(values):
    return math.fsum(values)/len(values)


def read(root, name, labels, metrics):
    """Control for trusted one-file score layouts with prepared directions and arm labels."""
    inventory = load(root/'products.json')
    runs, scores = {}, {}
    for item in inventory['products']:
        if item['reference'] != 'benchmarks/'+name:
            continue
        seed, arm = labels[item['subject']]
        run = item['run_id']
        runs.setdefault(seed, {})[arm] = run
        body = integrity.verified_files(root/run, item['content_sha256'], ['results.json'], limit=64 << 20)
        for row in json.loads(body['results.json'])['values']:
            if row['metric'] in metrics:
                group = tuple(sorted(row.get('group', {}).items()))
                scores[seed, arm, row['metric'], row['case'], group] = row['value']
    assert inventory == load(root/'products.json')
    return sorted(runs.items()), scores


def independent(runs, scores, arms, metrics, selected):
    """Order each outcome without using Tuldok's rankings. Align by labels before taking means."""
    _, base, candidate = arms
    groups = defaultdict(list)
    for seed, arm, key, case, group in scores:
        if arm == base:
            groups[key, case, seed].append(group)
    panels = []
    for key, better in metrics.items():
        rows = {}
        for case in {case for m, case, seed in groups if m == key}:
            left, right, gaps = [], [], []
            for seed, _ in runs:
                keys = groups[key, case, seed]
                a, b = [[scores[seed, arm, key, case, group] for group in keys] for arm in (base, candidate)]
                left.append(mean(a))
                right.append(mean(b))
                gaps.append(mean([y-x for x, y in zip(a, b, strict=True)]))
            rows[case] = dict(case=case, baseline=left, candidate=right, by_seed=gaps, mean=mean(gaps),
                              regression_rank=None)
        sign = 1 if better == 'lower' else -1
        ordered = sorted((case for case in rows if sign*rows[case]['mean'] > 0),
                         key=lambda case: (-sign*rows[case]['mean'], case))
        for rank, case in enumerate(ordered, 1):
            rows[case]['regression_rank'] = rank
        if selected is None:
            selected = ordered[:5]
        panels.append((key, [rows[k] for k in selected]))
    return encoded((runs, panels))


def answer(report):
    runs = [(r['seed'], {a: v['run_id'] for a, v in r['arms'].items()}) for r in report['runs']]
    return encoded((runs, [(m['metric'], m['comparisons'][0]['case_details']) for m in report['metrics']]))


def separate(old, project, root, name, metrics, options, selected):
    report = old.compare_saved_seed_metrics(project, root, name, list(metrics), limit=200, **options)
    if selected is None:
        selected = [r['case'] for r in report['metrics'][0]['comparisons'][0]['regressions'][:5]]
    _, base, candidate = options['arms']
    first, *also = metrics
    cases = defaultdict(list)
    for run in report['runs']:
        pair = old.compare_saved_cases(project, root, name, run['arms'][candidate]['subject'],
                                       run['arms'][base]['subject'], first, limit=200, also=also)
        for panel in pair['metrics'] if also else [pair]:
            assert panel['complete'] and not panel['omitted']
            for row in panel['rows']:
                if row['case'] in selected:
                    cases[panel['metric'], row['case']].append(row)
    for panel in report['metrics']:
        comparison = panel['comparisons'][0]
        ranks = {r['case']: i for i, r in enumerate(comparison['regressions'], 1)}
        details = comparison['case_details'] = []
        for case in selected:
            rows = cases[panel['metric'], case]
            assert len(rows) == len(report['runs'])  # one reading per seed in the timed pilots
            changes = [r['difference'] for r in rows]
            details.append(dict(case=case, baseline=[r['baseline'] for r in rows],
                                candidate=[r['candidate'] for r in rows], by_seed=changes,
                                mean=mean(changes), regression_rank=ranks.get(case)))
    return answer(report)


def compare(key, task, project, root, previous=None, reverse=False):
    name, kind, arms = task
    doc = load(project/'benchmarks'/(name+'.json'))
    metrics = {m['id']: m['better'] for m in doc['metrics'] if m.get('better') in ('lower', 'higher')}
    labels = roster(project, doc, arms[0])
    options = dict(arms=arms, arm_type=kind)
    runs, scores = read(root, name, labels, metrics)
    ids = sorted({case for _, _, _, case, _ in scores})

    def checked(order, selected, limit=5):
        mode = dict(follow=True) if selected is None else dict(case_ids=selected)
        return v1.compare_saved_seed_metrics(project, root, name, list(order), **options, **mode, limit=limit)

    if not reverse:
        for index in range(0, len(ids), 200):
            selected = ids[index:index+200]
            actual = checked(metrics, selected, limit=1)
            assert answer(actual) == independent(runs, scores, arms, metrics, selected)
        for primary in metrics:
            order = {primary: metrics[primary], **metrics}
            actual = checked(order, None)
            assert answer(actual) == independent(runs, scores, arms, order, None)
        print(key, len(metrics), len(ids), len(runs), 'checked', flush=True)
    if previous is None:
        return

    old, old_integrity = previous
    selected = ids[:5] if key == 'plume-world' else None
    methods = dict(previous=lambda: separate(old, project, root, name, metrics, options, selected),
                   combined=lambda: answer(checked(metrics, selected)),
                   direct=lambda: independent(*read(root, name, labels, metrics), arms, metrics, selected))
    expected = independent(runs, scores, arms, metrics, selected)
    assert len(json.loads(expected)[1][0][1]) == 5
    times = {k: [] for k in methods}
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    for order in [tuple(methods), *(orders*2)]:
        for label in order:
            integrity._files.close()
            old_integrity._files.close()
            start = perf_counter_ns()
            result = methods[label]()
            times[label].append(perf_counter_ns()-start)
            assert result == expected, (key, label)
    print(key, reverse, {k: round(median(v[1:])/1e6, 3) for k, v in times.items()}, flush=True)
    return dict(study=key, reverse=reverse, elapsed_ns=times, answer_sha256=sha256(expected).hexdigest())


def main(source, feedback, output):
    sys.path.insert(0, str(source))
    from before.tuldok_project import v1 as old, integrity as old_integrity
    assert Path(old.__file__).is_relative_to(source/'before')
    previous = old, old_integrity
    with output.open('x') as target:
        for reverse in (False, True):
            for key in reversed(TASKS) if reverse else TASKS:
                if key == 'jepa' and reverse:
                    continue
                result = compare(key, TASKS[key], source/key/'project', source/(key+'-saved'),
                                 None if key == 'jepa' else previous, reverse)
                if result:
                    print(json.dumps(result), file=target, flush=True)
    for copy in ('study', 'replay'):
        root = feedback/copy
        compare(copy, ('feedback', 'string', ('signal', 'constant', 'clock')),
                root/'workspace/project', root/'outputs')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify evidence.')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
