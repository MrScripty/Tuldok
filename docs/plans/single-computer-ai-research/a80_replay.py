"""A80. Check three trusted offline archives against the earlier two reads."""
from hashlib import sha256
from importlib import util
import json
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from tuldok_project import integrity, saved_products, v1

PINS = {
    'jepa': ('bbe7b3c9d93fd999f3f48092c73352d1554f704ba581036e6bf5ca6c699e1af6',
             '502cd16d7b88182848fc7113686ffe0e6d8b17ec97f674afe5b16bf5d1d62ea9'),
    'parts': ('834dd3b5225108990f0f0b8c3231d6c371c2867cfac3a3b3e225bf3d7cd22992',
              '97c3d68800d474eb75d6353b7274373c4acf287e4861caee43286568ac02088b'),
    'grid': ('7999b47d20b1d3f2b87b6b08835d0753dfea1726090c3e3912e12395013d3213',
             '0e7a99921a174d231609b3989218b964376a68c647094c4322e31bc7bf43a36a'),
}


def read(api, task, project, root, **options):
    if task == 'jepa':
        return api.compare_saved_conditions(project, root, 'test', 'sharp', arms=['objective', 'direct', 'jepa'],
                                            change=['method', 'magnitude', 'density'],
                                            split=['future', 'continue', 'turn'], **options)
    if task == 'parts':
        return api.compare_saved_switches(project, root, 'test', 'sharp_field', arms=['objective', 'center', 'jepa'],
                                          factors=['encoder_seed', 'predictor_seed'], anchor=97,
                                          average_over=['future', 'continue', 'turn'], majority='increase', **options)
    return api.compare_saved_grid(project, root, 'sources', 'late', arms=['signal', 'constant', 'clock'],
                                  factors=['init', 'starts', 'seed'], **options)


def check_readouts(root, result):
    assert len(result['pairs']) == 12
    for i, pair in enumerate(result['pairs']):
        values = {}
        for arm in ('candidate', 'baseline'):
            doc = json.loads((root/pair[arm]['run_id']/'results.json').read_bytes())
            scores = {(r['case'], r['group']['method'], r['group']['future']): r['value']
                      for r in doc['values'] if r['metric'] == 'sharp'}
            assert len(scores) == 256
            values[arm] = scores
        a, b = values['candidate'], values['baseline']
        assert a.keys() == b.keys()
        for group in [result['pooled'], *result['levels']]:
            gaps = []
            for label, method in [('before', 'magnitude'), ('after', 'density')]:
                deltas = [a[k]-b[k] for k in a if k[1] == method and group['level'] in (None, k[2])]
                assert len(deltas) == (128 if group['level'] is None else 64)
                gaps.append(mean(deltas))
                assert abs(group[label]['by_seed'][i]-gaps[-1]) < 1e-12
            assert abs(group['change']['by_seed'][i]-(gaps[1]-gaps[0])) < 1e-12


def separate(task, project, root, pin):
    report = read(old, task, project, root)
    trace = old.verify_saved_benchmark_inputs(root, report['benchmark'].removeprefix('benchmarks/'), expect=pin)
    trace['inventory_sha256'] = pin
    rows = {r['run_id']: r for r in trace['products']}
    fits = {}
    for run in trace['roots']:
        parent = rows[rows[run]['inputs']['{recipe}']['run_id']]
        fits[run] = {k: parent[k] for k in saved_products.FIELDS}
    assert len({r['content_sha256'] for r in fits.values()}) == len(fits)
    return dict(report, verified_inputs=trace, fit_inputs=dict(by_evaluation=fits, identical_fit_trees=[]))


def encode(answer):
    return json.dumps(answer, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()


def measure(task, project, root, reverse):
    pin = PINS[task][int(reverse)]

    def combined():
        return read(v1, task, project, root, expect_inventory=pin)

    with (patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture,
          patch.object(saved_products, '_verify_run', wraps=saved_products._verify_run) as verify):
        result = combined()
    trace = result['verified_inputs']
    fit_ids = {row['run_id'] for row in result['fit_inputs']['by_evaluation'].values()}
    scores = sorted(trace['roots'])
    dependencies = sorted(row['run_id'] for row in trace['products'] if row['run_id'] not in scores)
    assert sorted(Path(c.args[0]).name for c in capture.call_args_list) == scores
    assert sorted(c.args[1]['run_id'] for c in verify.call_args_list) == dependencies
    assert len(fit_ids) == len(scores) and not result['fit_lineage_verified']
    if task == 'jepa':
        check_readouts(root, result)
    expected = encode(result)
    methods = dict(separate=lambda: separate(task, project, root, pin), combined=combined)
    observations = {name: [] for name in methods}
    for i in [0, *range(6)]:
        for key in reversed(methods) if (i+reverse) % 2 else methods:
            integrity._files.close()
            old_integrity._files.close()
            cpu = process_time_ns()
            start = perf_counter_ns()
            answer = encode(methods[key]())
            observations[key].append([perf_counter_ns()-start, process_time_ns()-cpu])
            assert answer == expected
    for key in ('verified_inputs', 'fit_inputs'):
        del result[key]
    assert result == read(v1, task, project, root)
    for item in result['pairs' if task == 'jepa' else 'cells']:
        for arm in ('baseline', 'candidate'):
            item[arm] = item[arm]['subject']
    return dict(task=task, replay=reverse, evaluations=len(scores), dependencies=len(dependencies),
                report_sha256=sha256(expected).hexdigest(), effects_sha256=sha256(encode(result)).hexdigest(),
                times_ns=observations)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    prior, clones, jepa, parts, grid = map(Path, sys.argv[1:])
    spec = util.spec_from_file_location('prior_project', prior/'tuldok_project/__init__.py')
    module = util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    from prior_project import integrity as old_integrity, v1 as old
    hashes = {}
    for replay, copy in enumerate(('study', 'replay')):
        tasks = dict(jepa=jepa/copy/'linked', parts=parts/copy/'outputs', grid=grid/copy/'outputs')
        for key in reversed(tasks) if replay else tasks:
            row = measure(key, clones/key/'project', tasks[key], bool(replay))
            assert hashes.setdefault(key, row['effects_sha256']) == row['effects_sha256']
            print(json.dumps(row), flush=True)
