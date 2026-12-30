"""Compare offline verification on trusted, stable exports. See b57-shared-inputs.md."""
import importlib.util
import itertools
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter_ns

from tuldok_project import integrity, v1


def load(root):
    return json.loads((root / 'products.json').read_bytes())


def direct(root, runs, parallel):
    inventory = load(root)
    by_id = {row['run_id']: row for row in inventory['products']}
    selected = {}

    def follow(run):
        if run in selected:
            return
        edges = inventory['inputs'][run]
        selected[run] = dict(by_id[run], inputs=edges)
        for edge in edges.values():
            follow(edge['run_id'])

    for run in runs:
        follow(run)
    order = list(selected)
    for start in range(0, len(order), 16):
        batch = order[start:start + 16]
        ahead = integrity.ReadAhead([root / run for run in batch]) if parallel else None
        for run in batch:
            if integrity.tree_digest(root / run, ahead=ahead) != selected[run]['content_sha256']:
                raise ValueError('Changed tree ' + run)
    if inventory != load(root):
        raise ValueError('Inventory changed')
    return list(selected.values())


def separate(original, root, runs):
    union = {}
    for run in runs:
        for row in original.verify_inputs(root, run)['products']:
            union[row['run_id']] = row
    return list(union.values())


def encode(rows):
    return json.dumps(sorted(rows, key=lambda r: r['run_id']), sort_keys=True).encode()


def measure(original, root):
    runs = [r['run_id'] for r in load(root)['products'] if r['subject']]
    assert len(runs) == (72 if root.name == 'jepa' else 4)
    expected = encode(direct(root, runs, False))
    methods = dict(single=lambda: separate(original, root, runs),
                   batch=lambda: v1.verify_saved_inputs_many(root, runs)['products'],
                   direct=lambda: direct(root, runs, False),
                   parallel=lambda: direct(root, runs, True))
    times = {name: [] for name in methods}
    for order in [tuple(methods), *itertools.permutations(methods)]:
        for name in order:
            integrity._files.close()
            start = perf_counter_ns()
            actual = encode(methods[name]())
            times[name].append(perf_counter_ns() - start)
            assert actual == expected
    print(root.name, {key: statistics.median(ns[1:]) / 1e6 for key, ns in times.items()}, flush=True)
    return times


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required.')
    old, source, output = map(Path, sys.argv[1:])
    spec = importlib.util.spec_from_file_location('tuldok_project._original', old / 'tuldok_project/saved_products.py')
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    studies = ('byte-decoder', 'character-flow', 'plume-world', 'jepa')
    results = {study: measure(previous, source / study) for study in studies}
    with output.open('x') as stream:
        json.dump(results, stream, separators=(',', ':'))
        stream.write('\n')
