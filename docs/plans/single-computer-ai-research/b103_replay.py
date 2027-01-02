"""B103. Trusted B42 validation exports only. Run with the checkout on PYTHONPATH."""
from hashlib import sha256
import importlib.util
from itertools import permutations
import json
import math
from pathlib import Path
import sys
from time import perf_counter_ns

from b96_replay import compact, encode
from b93_replay import PINS, discover, inventory
from tuldok_project import integrity, v1


def direct(root, pin, data, selection):
    ref, metric, better, groups, _, _ = selection
    scores = {r['subject']: r for r in data['products'] if r['reference'] == ref}
    other = {r['run_id']: r for r in data['products'] if r['reference'] != ref}
    ahead = integrity.ReadAhead([root/k for k in other])
    for run, item in other.items():
        assert integrity.tree_digest(root/run, ahead=ahead) == item['content_sha256']
    runs, pairs, deltas = [], [], []
    for seed, subjects in groups:
        readers, ids = [], []
        for name in subjects:
            row = scores[name]
            run = row['run_id']
            fit = data['inputs'][run]['{recipe}']['run_id']
            assert other[fit]['reference'] == 'recipes/'+name
            ids.append([run, fit])
            body = integrity.verified_files(root/run, row['content_sha256'], ['results.json'], limit=64 << 20)
            values = [r for r in json.loads(body['results.json'])['values'] if r['metric'] == metric]
            readings = {r['case']: float(r['value']) for r in values}
            assert len(readings) == len(values)
            readers.append(readings)
        left, right = readers
        assert left.keys() == right.keys()
        pairs.append(readers)
        deltas.append({case: right[case]-left[case] for case in left})
        runs.append([seed, ids])
    changes = {case: math.fsum(d[case] for d in deltas)/len(deltas) for case in deltas[0]}
    sign = 1 if better == 'lower' else -1
    worse = sorted([k for k in changes if sign*changes[k] > 0], key=lambda k: (-sign*changes[k], k))
    ranks = {case: rank for rank, case in enumerate(worse, 1)}
    hidden = [(-max(sign*d[c] for d in deltas), c) for c in changes if sign*changes[c] <= 0]
    names = worse[:5]
    if hidden and min(hidden)[0] < 0:
        names.append(min(hidden)[1])
    details = [dict(case=c, mean=changes[c], regression_rank=ranks.get(c), by_seed=[d[c] for d in deltas],
                    baseline=[a[c] for a, b in pairs], candidate=[b[c] for a, b in pairs])
               for c in names]
    assert sha256((root/'products.json').read_bytes()).hexdigest() == pin
    mean = math.fsum(math.fsum(d.values())/len(d) for d in deltas)/len(deltas)
    return encode(runs, metric, better, mean, details)


def trial(repo, root, pin, old, reverse):
    prepared = discover(repo, inventory(root, pin))
    args = repo/'project', root, 'design.json'

    def matrix():
        report = v1.compare_saved_matrix(*args, follow=True, limit=5, expect_inventory=pin)
        row, = report['comparisons']
        if detail := row.get('hidden_case_detail'):
            row['case_details'].append(detail)
        return compact(report)

    def prior():
        report = old.compare_saved_matrix(*args, follow=True, limit=5, expect_inventory=pin)
        row, = report['comparisons']
        if extra := row['seed_disagreement']['largest_hidden_loss']:
            other = old.compare_saved_matrix(*args, case_ids=[extra['case']], limit=5, expect_inventory=pin)
            row['case_details'].extend(other['comparisons'][0]['case_details'])
        return compact(report)

    def python():
        data = inventory(root, pin)
        return direct(root, pin, data, discover(repo, data))

    methods = dict(matrix=matrix, prior=prior, python=python,
                   prepared=lambda: direct(root, pin, inventory(root, pin), prepared))
    answer = python()
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    times = {key: [] for key in methods}
    from prior_project import integrity as previous
    for order in [orders[0], *orders]:
        for key in order:
            integrity._files.close()
            previous._files.close()
            start = perf_counter_ns()
            result = methods[key]()
            times[key].append(perf_counter_ns()-start)
            assert result == answer, key
    return dict(project=repo.name, reverse=reverse, answer=sha256(answer).hexdigest(), times=times)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to compare answers.')
    prior, archive, clones = map(Path, sys.argv[1:])
    spec = importlib.util.spec_from_file_location('prior_project', prior/'tuldok_project/__init__.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    from prior_project import v1 as old
    for reverse in (False, True):
        for name in (reversed(PINS) if reverse else PINS):
            print(json.dumps(trial(clones/name, archive/name/'lineage', PINS[name], old, reverse)), flush=True)
