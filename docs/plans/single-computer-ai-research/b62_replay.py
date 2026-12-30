"""Read the trusted timeline exports in B62. No database or training code."""
import itertools
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter_ns

from tuldok_project import integrity, v1

METRICS = ['field_forecast', 'raw_forecast', 'field_pooled', 'raw_pooled']


def direct(directory, names, steps, average, limit):
    def inventory():
        return json.loads((directory/'products.json').read_bytes())

    original = inventory()
    subjects = {}
    for name in names:
        row, = [r for r in original['products'] if r['subject'] == name and r['reference'] == 'benchmarks/test']
        files = integrity.verified_files(directory/row['run_id'], row['content_sha256'],
                                         ['results.json'], limit=64*1024**2)
        scores = {}
        for result in json.loads(bytes(files['results.json']))['values']:
            case, labels = result['case'], result['group']
            key = result['metric'], case, labels['future'], str(labels['update'])
            assert key not in scores
            scores[key] = result['value']
        subjects[name] = row['run_id'], scores
    assert inventory() == original

    candidate, baseline = [subjects[name][1] for name in names]
    assert candidate.keys() == baseline.keys()
    ids = sorted({k[1] for k in candidate})
    assert len(ids) == (4 if len(steps) == 4 else 64)
    assert len(candidate) == len(ids)*len(steps)*len(METRICS)*2
    groups = [''] if average else ['future=continue', 'future=turn']
    keys = list(itertools.product(ids, groups))
    reports = []
    for metric in METRICS:
        def series(scores, case, group, step):
            if group:
                return scores[metric, case, group.split('=')[1], step]
            return (scores[metric, case, 'continue', step] + scores[metric, case, 'turn', step])/2

        values = {}
        for case, group in keys:
            pairs = []
            for step in steps:
                a, b = (series(s, case, group, step) for s in (candidate, baseline))
                pairs.append(dict(level=step, candidate=a, baseline=b, difference=a-b))
            values[case, group] = pairs

        summaries = []
        for i, step in enumerate(steps):
            deltas = [rows[i]['difference'] for rows in values.values()]
            persistent = sum(all(p['difference'] > 0 for p in rows[i:]) for rows in values.values())
            summaries.append(dict(level=step, regressed=sum(x > 0 for x in deltas), improved=sum(x < 0 for x in deltas),
                                  tied=deltas.count(0), persistent=persistent))
        ordered = sorted(keys, key=lambda key: -values[key][-1]['difference'])
        rows = [dict(case=k[0], group=k[1], trace=values[k]) for k in ordered[:limit]]
        reports.append(dict(metric=metric, better='lower', complete=True, cases=len(ids), pairs=len(keys),
                            levels=summaries, rows=rows, omitted=len(keys)-len(rows)))
    return [subjects[n][0] for n in names], reports


def run(root, quick, average, timing):
    directory = root/'outputs'
    names = ['jepa-s307-t311', 'jepa-s307-t307'] if quick else ['jepa-s97-t71', 'jepa-s97-t97']
    steps = ['0', '2', '4', '8'] if quick else ['0', '8', '32', '64', '128', '256', '512', '687']

    def read(metrics, limit):
        report = v1.compare_saved_cases(root/'workspace/project', directory, 'test', *names, metrics[0],
                                        trace_over=['update', *steps], limit=limit, also=metrics[1:],
                                        average_over=['future', 'continue', 'turn'] if average else None)
        return [report[k]['run_id'] for k in ('candidate', 'baseline')], report['metrics']

    def separate():
        singles = [read([metric], 5) for metric in METRICS]
        assert all(ids == singles[0][0] for ids, _ in singles)
        return singles[0][0], [rows[0] for _, rows in singles]

    def encode(data):
        return json.dumps(data, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()

    full = direct(directory, names, steps, average, 200)
    assert encode(read(METRICS, 200)) == encode(full)
    if not timing:
        return full[1]
    methods = dict(batch=lambda: read(METRICS, 5), separate=separate,
                   direct=lambda: direct(directory, names, steps, average, 5))
    times = {k: [] for k in methods}
    answer = encode(methods['direct']())
    for order in [tuple(methods), *list(itertools.permutations(methods))*2]:
        for name in order:
            integrity._files.close()
            start = perf_counter_ns()
            value = encode(methods[name]())
            times[name].append(perf_counter_ns()-start)
            assert value == answer
    print(root.parent.name, average, {k: round(statistics.median(v[1:])/1e6, 3) for k, v in times.items()}, flush=True)
    return times


if __name__ == '__main__':
    source, destination = map(Path, sys.argv[1:])
    for average in (False, True):
        study = run(source/'six/study', False, average, False)
        assert study == run(source/'six/replay', False, average, False)
    samples = {label: {mode: run(source/label/'study', label == 'quick', mode == 'mean', True)
                       for mode in ('separate_futures', 'mean')} for label in ('quick', 'six')}
    with destination.open('x') as f:
        json.dump(samples, f, indent=2)
        f.write('\n')
