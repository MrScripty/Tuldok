import json
import statistics
import sys
from pathlib import Path
from time import perf_counter_ns
from tuldok_project import integrity, saved_products, v1

projects = ('byte-decoder', 'character-flow', 'plume-world')


def load(root):
    return json.loads((root / 'products.json').read_bytes())


def direct(root, run, whole=False):
    inventory = saved_products.verify(root) if whole else load(root)
    products = {row['run_id']: row for row in inventory['products']}
    traced = {}

    def follow(key):
        if key in traced:
            return
        row = products[key]
        if not whole and integrity.tree_digest(root/key) != row['content_sha256']:
            raise ValueError('Changed run ' + key)
        edges = inventory['inputs'][key]
        traced[key] = dict(row, inputs=edges)
        for edge in edges.values():
            follow(edge['run_id'])

    follow(run)
    if not whole and load(root) != inventory:
        raise ValueError('Changed inventory')
    return list(traced.values())


def encode(products):
    return json.dumps(sorted(products, key=lambda r: r['run_id']), sort_keys=True)


def measure(root, candidate):
    run = next(r['run_id'] for r in load(root)['products'] if r['subject'])
    expected = encode(direct(root, run))
    methods = {'whole': lambda: direct(root, run, True), 'direct': lambda: direct(root, run)}
    if candidate:
        methods['trace'] = lambda: v1.verify_saved_inputs(root, run)['products']
    rounds = []
    names = list(methods)
    for i in range(10):
        times = {}
        for name in names:
            integrity._files.close()
            start = perf_counter_ns()
            result = encode(methods[name]())
            times[name] = (perf_counter_ns()-start)/1e6
            assert result == expected
        names = names[1:]+names[:1]
        if i:
            rounds.append(times)
    print(root.name, {k: statistics.median(r[k] for r in rounds) for k in names}, flush=True)
    return rounds


if __name__ == '__main__':
    if not __debug__ or sys.argv[2] not in ('before', 'after'):
        raise RuntimeError('Use assertions, clones directory and before or after')
    results = {p: measure(Path(sys.argv[1])/p, sys.argv[2] == 'after') for p in projects}
    with open(sys.argv[2]+'.json', 'x') as stream:
        json.dump(results, stream, indent=2)
        stream.write('\n')
