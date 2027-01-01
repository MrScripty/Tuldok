"""Time the complete B93 validation question on trusted, stationary B42 archives."""
from hashlib import sha256
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from tuldok_project import integrity, v1

PINS = {
    'byte-decoder': '7a43bf6e3c2239783affe466c1373babd4f51306c38c9b1dc7a7178a62dfda72',
    'character-flow': '6c68a9cb771d69a15912a693718b3f7c9c4643397a5250200fe603eeef269d22',
    'plume-world': '1f71c882b3d934a4b4a4c5bc54b5cddd708237e6b4e4a285259b4b5a36723683',
}


def inventory(root, pin):
    raw = (root/'products.json').read_bytes()
    assert sha256(raw).hexdigest() == pin
    return json.loads(raw)


def discover(repo, data):
    # B42 has exactly one validation, two variants, one varying field and one commit.
    ref, = {r['reference'] for r in data['products'] if r['reference'].startswith('benchmarks/')}
    commit, = {r['commit'] for r in data['products']}
    files = ['design.json', f'project/{ref}.json', *['project/'+r['reference']+'.json'
             for r in data['products'] if r['reference'].startswith('recipes/')]]
    request = ''.join(f'{commit}:{name}\n' for name in files)
    blob = subprocess.check_output(['git', '-C', repo, 'cat-file', '--batch'], input=request.encode())
    docs = []
    for _ in files:
        header, rest = blob.split(b'\n', 1)
        size = int(header.split()[-1])
        docs.append(json.loads(rest[:size]))
        blob = rest[size+1:]
    design, bench, *recipes = docs
    assert ref == 'benchmarks/'+design['name']+'-validation'
    arms = [a['name'] for a in design['arms']]
    metric = design['metric']
    better, = [r['better'] for r in bench['metrics'] if r['id'] == metric]
    setting, = design['arms'][1]['settings']
    by_name = {r['title']: r['run']['settings'] for r in recipes}
    def label(seed, arm):
        value = by_name[f"{design['name']}-{arm}-s{seed}"][setting]
        return value if isinstance(value, str) else json.dumps(value)
    groups = []
    for seed in design['seeds']:
        names = [f"{design['name']}-{arm}-s{seed}" for arm in arms]
        assert all(by_name[n]['seed'] == seed for n in names)
        groups.append((seed, names))
    labels, = {tuple(label(seed, arm) for arm in arms) for seed in design['seeds']}
    kind = {int: 'integer', bool: 'boolean'}[type(design['arms'][1]['settings'][setting])]
    return ref, metric, better, groups, (setting, *labels), kind


def encode(runs, metric, better, effects, mean, count, worst):
    return json.dumps([runs, metric, better, effects, mean, count, worst], allow_nan=False,
                      separators=(',', ':')).encode()


def direct(root, pin, data, selection):
    ref, metric, better, groups, _, _ = selection
    scores = {r['subject']: r for r in data['products'] if r['reference'] == ref}
    by_id = {r['run_id']: r for r in data['products']}
    other = {k: v for k, v in by_id.items() if v['reference'] != ref}
    ahead = integrity.ReadAhead([root/k for k in other])
    for run, item in other.items():
        assert integrity.tree_digest(root/run, ahead=ahead) == item['content_sha256']
    runs, deltas = [], []
    for seed, names in groups:
        readers, ids = [], []
        for name in names:
            row = scores[name]
            run = row['run_id']
            fit = data['inputs'][run]['{recipe}']['run_id']
            assert other[fit]['reference'] == 'recipes/'+name
            ids.append([run, fit])
            body = integrity.verified_files(root/run, row['content_sha256'], ['results.json'], limit=64 << 20)
            values = json.loads(body['results.json'])['values']
            readers.append({v['case']: v['value'] for v in values if v['metric'] == metric})
        left, right = readers
        assert left.keys() == right.keys()
        deltas.append({case: right[case]-left[case] for case in left})
        runs.append([seed, ids])
    effects = [math.fsum(d.values())/len(d) for d in deltas]
    changes = {case: math.fsum(d[case] for d in deltas)/len(deltas) for case in deltas[0]}
    sign = 1 if better == 'lower' else -1
    worse = sorted([k for k in changes if sign*changes[k] > 0], key=lambda k: (-sign*changes[k], k))
    assert sha256((root/'products.json').read_bytes()).hexdigest() == pin
    return encode(runs, metric, better, effects, math.fsum(effects)/len(effects),
                  len(worse), [(k, changes[k]) for k in worse[:5]])


def compact(report):
    paired = report['fit_inputs']['by_evaluation']
    runs = []
    for pair in report['runs']:
        ids = [r['run_id'] for r in pair['arms'].values()]
        runs.append([pair['seed'], [[run, paired[run]['run_id']] for run in ids]])
    row, = report['comparisons']
    return encode(runs, report['metric'], report['better'], row['by_seed'], row['mean'],
                  row['regressed_cases'], [(r['case'], r['mean']) for r in row['regressions']])


def trial(repo, root, pin, reverse):
    ready = discover(repo, inventory(root, pin))

    def explicit():
        ref, metric, _, _, arms, kind = discover(repo, inventory(root, pin))
        return compact(v1.compare_saved_seeds(repo/'project', root, ref, metric, arms=arms, arm_type=kind,
                                              limit=5, expect_inventory=pin))

    def python():
        data = inventory(root, pin)
        return direct(root, pin, data, discover(repo, data))

    def matrix():
        return compact(v1.compare_saved_matrix(repo/'project', root, 'design.json', limit=5, expect_inventory=pin))

    methods = dict(matrix=matrix, explicit=explicit, python=python,
                   prepared=lambda: direct(root, pin, inventory(root, pin), ready))
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    answer = python()
    times = {key: [] for key in methods}
    for order in [orders[0], *orders]:
        for k in order:
            integrity._files.close()
            start = perf_counter_ns()
            actual = methods[k]()
            times[k].append(perf_counter_ns()-start)
            assert actual == answer, (k, answer, actual)
    return dict(answer=sha256(answer).hexdigest(), ns=times,
                medians_ms={k: round(median(v[1:])/1e6, 3) for k, v in times.items()})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required for verification.')
    archive, clones = map(Path, sys.argv[1:])
    for reverse in (False, True):
        for key in (reversed(PINS) if reverse else PINS):
            report = trial(clones/key, archive/key/'lineage', PINS[key], reverse)
            print(json.dumps(dict(key=key, reverse=reverse, **report)), flush=True)
