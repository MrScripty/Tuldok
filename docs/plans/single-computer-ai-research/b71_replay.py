"""Replay B71 with trusted complete nine-run archives. Change temporary copies only."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
from time import perf_counter_ns

from tuldok_project import integrity, saved_products, v1


def direct(root, parallel):
    raw = (root/'products.json').read_bytes()
    inventory = json.loads(raw)
    rows = {row['run_id']: row for row in inventory['products']}
    members = set(os.listdir(root))
    ahead = integrity.ReadAhead([root/key for key in rows if key in members]) if parallel else None
    states = {}
    for key, row in rows.items():
        if key not in members:
            states[key] = 'missing'
        else:
            actual = integrity.tree_digest(root/key, ahead=ahead)
            states[key] = 'verified' if row['content_sha256'] == actual else 'changed'

    # The trusted inputs here are complete acyclic graphs, even when a tree is missing.
    checked = {}

    def trace(key):
        if key not in checked:
            upstream = {edge['run_id'] for edge in inventory['inputs'][key].values()}
            blocked = sorted(parent for parent in upstream if not trace(parent))
            checked[key] = dict(tree=states[key], inputs='incomplete' if blocked else 'verified',
                                run_id=key, subject=rows[key]['subject'], reference=rows[key]['reference'],
                                blocked_by=blocked)
        return states[key] == 'verified' and not checked[key]['blocked_by']

    for key in rows:
        trace(key)
    assert raw == (root/'products.json').read_bytes() and members == set(os.listdir(root))
    return list(checked.values())


def encode(rows):
    return json.dumps(sorted(rows, key=lambda row: row['run_id']), sort_keys=True).encode()


def timing(root, expected):
    methods = dict(api=lambda: v1.diagnose_saved_products(root)['products'],
                   direct=lambda: direct(root, False), parallel=lambda: direct(root, True))
    times = {key: [] for key in methods}
    for order in [tuple(methods), *list(itertools.permutations(methods))*4]:
        for key in order:
            integrity._files.close()
            start = perf_counter_ns()
            actual = encode(methods[key]())
            elapsed = perf_counter_ns() - start
            assert actual == expected
            times[key].append(elapsed)
    return times


def fault(root, key):
    payload = max((p for p in (root/key).rglob('*') if p.is_file()), key=lambda p: p.stat().st_size)
    with payload.open('rb') as stream:
        original = stream.read(1)
    with payload.open('r+b') as stream:
        stream.write(bytes([original[0] ^ 1]))
    return payload, original


def recover(payload, original):
    with payload.open('r+b') as stream:
        stream.write(original)


def exercise(source):
    inventory = saved_products.verify(source)
    recipes = [row['run_id'] for row in inventory['products'] if row['reference'].startswith('recipes/')]
    dataset, = [row['run_id'] for row in inventory['products'] if row['reference'].startswith('datasets/')]
    assert len(recipes) == 4 and len(inventory['products']) == 9
    with tempfile.TemporaryDirectory() as scratch:
        root = shutil.copytree(source, Path(scratch)/'test', symlinks=True)
        clean = v1.diagnose_saved_products(root)
        assert clean['complete'] and encode(clean['products']) == encode(direct(root, False))
        moved = root.parent/'absent'
        (root/recipes[1]).rename(moved)
        change = fault(root, recipes[0])
        report = v1.diagnose_saved_products(root)
        states = {row['run_id']: row['tree'] for row in report['products'] if row['tree'] != 'verified'}
        blocked = [r for r in report['products'] if r['inputs'] != 'verified']
        assert not report['complete'] and states == {recipes[0]: 'changed', recipes[1]: 'missing'}
        assert len(blocked) == 2 and all(r['subject'] and r['tree'] == 'verified' for r in blocked)
        assert sorted(r['blocked_by'][0] for r in blocked) == sorted(recipes[:2])
        answer = encode(direct(root, False))
        times = timing(root, answer)
        recover(*change)
        moved.rename(root/recipes[1])
        change = fault(root, dataset)
        shared = v1.diagnose_saved_products(root)
        assert not shared['complete'] and encode(shared['products']) == encode(direct(root, False))
        assert sum(row['inputs'] == 'incomplete' for row in shared['products']) == 8
        recover(*change)
        assert clean == v1.diagnose_saved_products(root) and inventory == saved_products.verify(root)
        return dict(times_ns=times, answer_sha256=hashlib.sha256(answer).hexdigest(),
                    inventory_sha256=hashlib.sha256((root/'products.json').read_bytes()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required.')
    archive, output = map(Path, sys.argv[1:])
    results = {}
    for study in ('byte-decoder', 'character-flow', 'plume-world'):
        result = results[study] = exercise(archive/study/'lineage')
        print(study, {key: statistics.median(ns[1:])/1e6 for key, ns in result['times_ns'].items()}, flush=True)
    with output.open('x') as stream:
        json.dump(results, stream, separators=(',', ':'))
        stream.write('\n')
