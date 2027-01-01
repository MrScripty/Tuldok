"""Time B73 on the trusted B42 and W19 fixtures. Use a fresh output file and assertions."""
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from tuldok_project import integrity, v1


def encode(subjects, products, repeated, shared, scores, fits, files, digests, roles):
    return json.dumps([subjects, products, repeated, shared, scores, fits, files, digests, roles],
                      sort_keys=True, separators=(',', ':')).encode()


def api(copies, name, file):
    options = {}
    if len(copies) == 2:
        options.update(against=copies[1][0], expect_against=copies[1][1])
    result = v1.audit_saved_benchmark(copies[0][0], name, expect=copies[0][1], fit_file=file, **options)
    return encode(result['subjects'], result['products'], result['repeated_evaluations'], result['shared_fits'],
                  result['matching_evaluation_trees'], result['matching_fit_trees'], result['matching_fit_files'],
                  result['fit_digests'], result['roles'])


def groups(mapping):
    same = defaultdict(list)
    for key, value in mapping.items():
        same[value].append(key)
    return sorted(sorted(keys) for keys in same.values() if len(keys) > 1)


def answer(subjects, products, digests):
    scores = [r['evaluation'] for r in subjects.values()]
    by_score = {r['evaluation']: r['fit'] for r in subjects.values()}
    repeated = sorted(k for k, n in Counter(scores).items() if n > 1)
    shared = sorted(k for k, n in Counter(by_score.values()).items() if n > 1)
    matches = [groups({k: products[k]['content_sha256'] for k in keys}) for keys in (by_score, digests)]
    roles = []
    for stage in ('evaluation', 'fit'):
        selected = {key: products[row[stage]]['inputs'] for key, row in subjects.items()}
        for role in sorted(set().union(*selected.values()) - {'{recipe}'}):
            missing = sorted(key for key, edges in selected.items() if role not in edges)
            choices = defaultdict(list)
            for key, edges in selected.items():
                if role in edges:
                    edge = edges[role]
                    choices[products[edge['run_id']]['content_sha256'], edge['output']].append(key)
            variants = [dict(content_sha256=digest, output=output, members=members)
                        for (digest, output), members in choices.items()]
            roles.append(dict(stage=stage, name=role, missing=missing, variants=variants))
    return encode(subjects, products, repeated, shared, *matches, groups(digests), digests, roles)


def control(copies, name, file, mode):
    subjects, products, digests, inventories = {}, {}, {}, {}
    for index, (root, pin) in enumerate(copies, 1):
        if mode == 'traces':
            trace = v1.verify_saved_benchmark_inputs(root, name, expect=pin)
            rows = {p['run_id']: p for p in trace['products']}
            scores = trace['roots']
        else:
            raw = (root/'products.json').read_bytes()
            assert hashlib.sha256(raw).hexdigest() == pin
            inv = json.loads(raw)
            rows = {p['run_id']: dict(p, inputs=inv['inputs'][p['run_id']]) for p in inv['products']}
            members = set(rows) | {'products.json'}
            assert set(os.listdir(root)) == members
            inventories[root] = raw, members
            scores = [k for k, p in rows.items() if p['reference'] == 'benchmarks/'+name]
        fits = set()
        for key in scores:
            fit = rows[key]['inputs']['{recipe}']['run_id']
            fits.add(fit)
            subjects[str(index)+'/'+rows[key]['subject']] = dict(evaluation=key, fit=fit)
        if mode == 'traces':
            selected = v1.verify_saved_files(root, [(fit, file) for fit in sorted(fits)])
            digests.update({p['run_id']: p['files'][file] for p in selected['products']})
        else:
            pending = list(scores)
            seen = set()
            while pending:
                k = pending.pop()
                if k not in seen:
                    seen.add(k)
                    pending.extend(edge['run_id'] for edge in rows[k]['inputs'].values())
            assert seen == rows.keys()
            ahead = integrity.ReadAhead([root/k for k in rows]) if mode == 'parallel' else None
            for k, row in rows.items():
                def record(path, value, run=k):
                    if path == file:
                        digests[run] = value.hex()
                value = integrity.tree_digest(root/k, ahead=ahead, on_entry=record if k in fits else None)
                assert value == row['content_sha256']
            assert fits <= digests.keys()
        products.update(rows)
    for root, (raw, members) in inventories.items():
        assert (root/'products.json').read_bytes() == raw and set(os.listdir(root)) == members
    return answer(subjects, products, digests)


def measure(paths, name, file):
    copies = [(p, hashlib.sha256((p/'products.json').read_bytes()).hexdigest()) for p in paths]
    expected = control(copies, name, file, 'serial')
    subjects, products, *_, digests, roles = json.loads(expected)
    for label, row in subjects.items():
        key = row['fit']
        path = paths[int(label.split('/')[0])-1]/key/file
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digests[key]
    times = {k: [] for k in ('api', 'traces', 'serial', 'parallel')}
    for order in itertools.chain([tuple(times)], itertools.permutations(times)):
        for mode in order:
            integrity._files.close()
            start = perf_counter_ns()
            actual = api(copies, name, file) if mode == 'api' else control(copies, name, file, mode)
            elapsed = perf_counter_ns() - start
            assert actual == expected
            times[mode].append(elapsed)
    print(name, {key: round(median(values[1:])/1e6, 3) for key, values in times.items()}, flush=True)
    return dict(benchmark=name, fit_file=file, subjects=len(subjects), products=len(products),
                pins=[pin for _, pin in copies], answer=hashlib.sha256(expected).hexdigest(), elapsed_ns=times)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    archive, jepa, output = map(Path, sys.argv[1:])
    with output.open('x') as stream:
        for study, benchmark, file in [('byte-decoder', 'span-validation', 'model'),
                                       ('character-flow', 'chars-validation', 'ema'),
                                       ('plume-world', 'plume-validation', 'model'),
                                       ('jepa', 'test', 'probe')]:
            paths = [jepa/'w19-study', jepa/'w19-replay'] if study == 'jepa' else [archive/study/'lineage']
            print(json.dumps(measure(paths, benchmark, file+'.safetensors')), file=stream, flush=True)
