"""B58 matched-seed checks on four trusted, complete historical exports."""
from collections import defaultdict
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from tuldok_project import integrity, v1


TASKS = {
    'byte-decoder': ('span-validation', 'integer', ('window', '0', '32')),
    'character-flow': ('chars-validation', 'boolean', ('gated', 'false', 'true')),
    'plume-world': ('plume-validation', 'boolean', ('scatter', 'false', 'true')),
    'jepa': ('test', 'string', ('objective', 'direct', 'jepa')),
}


def load(path):
    return json.loads(path.read_bytes())


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def roster(project, doc, field):
    result = {}
    for entry in doc['subjects']:
        settings = load(project / (entry['recipe'] + '.json'))['run']['settings']
        arm = settings[field]
        label = arm if isinstance(arm, str) else json.dumps(arm)
        result[entry['name']] = settings['seed'], label
    return result


def full(report):
    return report['comparisons'][0]


def compact(runs, panels):
    ids = [(row['seed'], {arm: item['run_id'] for arm, item in row['arms'].items()}) for row in runs]
    return encoded((ids, [(p['metric'], full(p)['regressions'], full(p)['unanimous_regressions'],
                           full(p).get('primary_overlap')) for p in panels]))


def separate(reports):
    """The original API reports every mean loss at limit 200 for these panels."""
    primary = None
    for report in reports:
        row = full(report)
        lost = {r['case'] for r in row['regressions']}
        assert len(lost) == row['regressed_cases']
        strict = {r['case'] for r in row['regressions'] if r['worse'] == len(report['runs'])}
        row['unanimous_regressions'] = len(strict)
        if primary is None:
            primary = lost, strict
        else:
            missing = len(primary[0] - lost)
            ties = row['case']['tied']
            # On these data, either all remaining cases tied or none tied.
            assert not missing or ties in (0, report['cases'] - len(lost))
            row['primary_overlap'] = dict(worse=len(primary[0] & lost), better=0 if ties else missing,
                                          tied=missing if ties else 0, unanimous_both=len(primary[1] & strict))
    return compact(reports[0]['runs'], reports)


def direct(root, benchmark, specs, assignments, arms):
    """The control trusts prepared labels and complete numeric fixtures. Verify all selected trees."""
    manifest = root / 'products.json'
    inventory = load(manifest)
    ids, scores = {}, {}
    for row in inventory['products']:
        if row['reference'] != 'benchmarks/' + benchmark:
            continue
        seed, arm = assignments[row['subject']]
        ids.setdefault(seed, {})[arm] = row['run_id']
        data = integrity.verified_files(root / row['run_id'], row['content_sha256'], ['results.json'], limit=64 << 20)
        table = scores[seed, arm] = {metric: {} for metric in specs}
        for value in json.loads(data['results.json'])['values']:
            if value['metric'] in specs:
                key = value['case'], tuple(sorted(value.get('group', {}).items()))
                table[value['metric']][key] = value['value']
    outputs = []
    for metric, better in specs.items():
        changes = defaultdict(list)
        for seed in sorted(ids):
            base, treatment = [scores[seed, arm][metric] for arm in arms[1:]]
            assert base.keys() == treatment.keys()
            by_case = defaultdict(list)
            for key in base:
                by_case[key[0]].append(treatment[key] - base[key])
            for case, values in by_case.items():
                changes[case].append(math.fsum(values) / len(values))
        sign = 1 if better == 'lower' else -1
        means = {case: math.fsum(values)/len(values) for case, values in changes.items()}
        rows = []
        for case, delta in means.items():
            if delta * sign > 0:
                diffs = changes[case]
                rows.append(dict(case=case, mean=delta, worse=sum(x*sign > 0 for x in diffs),
                                 better=sum(x*sign < 0 for x in diffs), tied=diffs.count(0)))
        rows.sort(key=lambda r: (-sign*r['mean'], r['case']))
        strict = {r['case'] for r in rows if r['worse'] == len(ids)}
        overlap = None
        if not outputs:
            primary, unanimous = [r['case'] for r in rows], strict
        else:
            shared = [means[key] * sign for key in primary]
            overlap = dict(worse=sum(v > 0 for v in shared), better=sum(v < 0 for v in shared),
                           tied=shared.count(0), unanimous_both=len(strict & unanimous))
        outputs.append((metric, rows, len(strict), overlap))
    assert inventory == load(manifest)
    return encoded((sorted(ids.items()), outputs))


def check(api, old, project, root, task):
    name, kind, arms = task
    doc = load(project / 'benchmarks' / (name + '.json'))
    specs = {m['id']: m['better'] for m in doc['metrics'] if m.get('better') in ('higher', 'lower')}
    assignments = roster(project, doc, arms[0])
    args = dict(arm_type=kind, arms=arms)
    metrics = list(specs)

    def serial():
        return [old.compare_saved_seeds(project, root, name, key, limit=200, **args) for key in metrics]

    def combined():
        report = api.compare_saved_seed_metrics(project, root, name, metrics, limit=200, **args)
        return compact(report['runs'], report['metrics'])

    reference = serial()
    for _ in metrics:
        report = api.compare_saved_seed_metrics(project, root, name, metrics, limit=200, **args)
        answer = direct(root, name, {m: specs[m] for m in metrics}, assignments, arms)
        assert compact(report['runs'], report['metrics']) == answer
        limited = api.compare_saved_seed_metrics(project, root, name, metrics, limit=1, **args)
        for small, panel in zip(limited['metrics'], report['metrics'], strict=True):
            row = full(panel)
            assert full(small) == dict(row, regressions=row['regressions'][:1])
            row.pop('primary_overlap', None)
            row.pop('unanimous_regressions')
            common = {k: v for k, v in report.items() if k != 'metrics'}
            assert dict(common, format='tuldok_saved_seeds_v1', **panel) == reference[list(specs).index(panel['metric'])]
        metrics.append(metrics.pop(0))

    expected = direct(root, name, specs, assignments, arms)
    methods = dict(serial=lambda: separate(serial()), combined=combined,
                   direct=lambda: direct(root, name, specs, assignments, arms))
    times = {method: [] for method in methods}
    for order in [tuple(methods), *list(permutations(methods))*4]:
        for method in order:
            start = perf_counter_ns()
            result = methods[method]()
            times[method].append(perf_counter_ns() - start)
            assert result == expected
    print(project.parent.name, [median(ts[1:])/1e6 for ts in times.values()], flush=True)
    return times


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled.')
    before, source, out = map(Path, sys.argv[1:])
    sys.path.insert(0, str(before.parent))
    from old.tuldok_project import v1 as previous
    assert Path(previous.__file__).is_relative_to(before)
    results = {key: check(v1, previous, source / key / 'project', source / (key + '-saved'), task)
               for key, task in TASKS.items()}
    with out.open('x') as stream:
        print(json.dumps(results, separators=(',', ':')), file=stream)
