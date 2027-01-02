"""Reproduce B106 on disposable copies of the trusted B42 exports."""
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys
import tempfile
from time import perf_counter_ns
from unittest.mock import patch

from b71_replay import direct, encode, fault, recover
from b95_replay import previous
from tuldok_project import integrity, saved_products, v1


def race(root, pin, products, group, module, client):
    cache = module._files
    cache.close()
    for row in products:
        run = row['run_id']
        if row['reference'].startswith(group):
            break
        assert module.tree_digest(root/run) == row['content_sha256']
    target = min((root/run).iterdir())
    info = target.stat()
    stamp = module._identity(info)
    assert info.st_size and cache.known(target, stamp) is None
    original = module.ReadAhead.__call__
    changed = []

    def edit(instance):
        original(instance)
        if not changed:
            assert cache.known(target, stamp) is not None
            with target.open('r+b') as stream:
                first = stream.read(1)
                stream.seek(0)
                stream.write(bytes([first[0] ^ 1]))
            os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns))
            assert stamp != module._identity(target.stat())
            changed.append(first)

    with patch.object(module.ReadAhead, '__call__', edit):
        result = client.diagnose_saved_products(root, expect=pin)
    assert changed
    fresh = client.diagnose_saved_products(root, expect=pin)
    first, second = [next(r['tree'] for r in report['products'] if r['run_id'] == run)
                     for report in (result, fresh)]
    blocked = [sum(r['inputs'] == 'incomplete' for r in report['products']) for report in (result, fresh)]
    assert second == 'changed' and not fresh['complete']
    assert blocked[1] == (8 if group == 'datasets/' else 0)
    recover(target, changed[0])
    return dict(file=target.name, during=first, complete=result['complete'], fresh=second, blocked=blocked)


def compare(root, products, old, reverse):
    fits = [r['run_id'] for r in products if r['reference'].startswith('recipes/')]
    (root/fits[1]).rename(root.parent/'missing')
    changed = fault(root, fits[0])
    cache, _, client = old
    methods = dict(before=lambda: client.diagnose_saved_products(root)['products'],
                   after=lambda: v1.diagnose_saved_products(root)['products'],
                   serial=lambda: direct(root, False), parallel=lambda: direct(root, True))
    expected = encode(direct(root, False))
    times = {key: [] for key in methods}
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    for order in [orders[0], *orders]:
        for key in order:
            cache._files.close()
            integrity._files.close()
            start = perf_counter_ns()
            actual = encode(methods[key]())
            times[key].append(perf_counter_ns()-start)
            assert actual == expected, key
    recover(*changed)
    (root.parent/'missing').rename(root/fits[1])
    return dict(ns=times, answer=sha256(expected).hexdigest(),
                ms={key: round(median(values[1:])/1e6, 3) for key, values in times.items()})


def run(source, old, reverse):
    pin = sha256((source/'products.json').read_bytes()).hexdigest()
    inventory = saved_products.verify(source)
    products = inventory['products']
    with tempfile.TemporaryDirectory() as scratch:
        root = shutil.copytree(source, Path(scratch)/'sample', symlinks=True)
        clean = v1.diagnose_saved_products(root, expect=pin)
        assert clean['complete']
        cases = {}
        for group in ('benchmarks/', 'datasets/'):
            before = race(root, pin, products, group, old[0], old[2])
            after = race(root, pin, products, group, integrity, v1)
            cases[group] = dict(before=before, after=after)
            assert before['complete'] and before['during'] == 'verified'
            assert not after['complete'] and after['during'] != 'verified'
            assert after['blocked'][0] == after['blocked'][1]
            assert clean == v1.diagnose_saved_products(root, expect=pin)
        timings = compare(root, products, old, reverse)
        assert clean == v1.diagnose_saved_products(root, expect=pin)
        return dict(inventory=pin, races=cases, **timings)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    prior, archive = map(Path, sys.argv[1:])
    old = previous(prior)
    projects = ['byte-decoder', 'character-flow', 'plume-world']
    for reverse in (False, True):
        for key in (reversed(projects) if reverse else projects):
            row = run(archive/key/'lineage', old, reverse)
            print(json.dumps(dict(project=key, reverse=reverse, **row)), flush=True)
