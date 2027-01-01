"""Repeat B71 on private copies, including a large multi-generation study."""
import hashlib
from importlib import util
import itertools
import json
import os
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
from time import perf_counter_ns

from b71_replay import direct, encode, fault, recover
from tuldok_project import integrity, saved_products, v1


def observe(root, expected, original, mode):
    candidate = saved_products._tree_conditions
    methods = ['main', 'candidate', 'direct', 'parallel']
    if mode == 'single':
        methods = methods[:2]
    orders = list(itertools.permutations(methods))
    if mode == 'single':
        orders *= 6
    if mode == 'reverse':
        orders.reverse()
    samples = {key: [] for key in methods}
    try:
        for order in [methods, *orders]:
            for key in order:
                saved_products._tree_conditions = original if key == 'main' else candidate
                integrity._files.close()
                start = perf_counter_ns()
                if key in ('direct', 'parallel'):
                    answer = direct(root, key == 'parallel')
                else:
                    answer = v1.diagnose_saved_products(root)['products']
                raw = encode(answer)
                samples[key].append(perf_counter_ns()-start)
                assert raw == expected
    finally:
        saved_products._tree_conditions = candidate
    return samples


def exercise(source, original, mode):
    inventory = saved_products.verify(source)
    fits = [r['run_id'] for r in inventory['products'] if r['reference'].startswith('recipes/')]
    datasets = [r['run_id'] for r in inventory['products'] if r['reference'].startswith('datasets/')]
    pilot = len(inventory['products']) == 9
    assert (len(fits), len(datasets)) == ((4, 1) if pilot else (96, 0))
    with tempfile.TemporaryDirectory() as scratch:
        root = shutil.copytree(source, Path(scratch)/'test', symlinks=True)
        clean = v1.diagnose_saved_products(root)
        assert clean['complete'] and encode(clean['products']) == encode(direct(root, False))
        moved = root.parent/'missing'
        (root/fits[1]).rename(moved)
        change = fault(root, fits[0])
        report = v1.diagnose_saved_products(root)
        rows = report['products']
        damaged = {r['run_id']: r['tree'] for r in rows if r['tree'] != 'verified'}
        assert damaged == {fits[0]: 'changed', fits[1]: 'missing'}
        blocked = [r for r in rows if r['inputs'] != 'verified']
        assert len(blocked) == (2 if pilot else 24) and all(r['tree'] == 'verified' for r in blocked)
        expected = encode(direct(root, False))
        assert expected == encode(rows)
        times = observe(root, expected, original, mode)
        recover(*change)
        moved.rename(root/fits[1])
        if pilot:
            change = fault(root, datasets[0])
            shared = v1.diagnose_saved_products(root)
            assert encode(shared['products']) == encode(direct(root, False))
            assert sum(r['inputs'] == 'incomplete' for r in shared['products']) == 8
            recover(*change)
        assert clean == v1.diagnose_saved_products(root) and inventory == saved_products.verify(root)
        return dict(times_ns=times, blocked=len(blocked), answer_sha256=hashlib.sha256(expected).hexdigest(),
                    inventory_sha256=hashlib.sha256((root/'products.json').read_bytes()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required.')
    prior, archive, steering, output = map(Path, sys.argv[1:5])
    mode = sys.argv[5]
    assert mode in ('forward', 'reverse', 'single')
    spec = util.spec_from_file_location('tuldok_project.previous', prior)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    projects = [(p, archive/p/'lineage') for p in ('byte-decoder', 'character-flow', 'plume-world')]
    projects.append(('steering', steering))
    if mode == 'reverse':
        projects.reverse()
    with output.open('x') as target:
        for name, source in projects:
            result = exercise(source, module._tree_conditions, mode)
            print(json.dumps(dict(project=name, cpus=sorted(os.sched_getaffinity(0)), **result)), file=target, flush=True)
            print(name, {k: round(statistics.median(v[1:])/1e6, 3) for k, v in result['times_ns'].items()}, flush=True)
