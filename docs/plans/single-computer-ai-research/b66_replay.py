"""Measure lookup and verification on trusted B57 directories. See b66-trace-lookup.md."""
import importlib.util
import itertools
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from b57_replay import direct, encode, load
from tuldok_project import integrity, v1


def evaluations(inventory):
    return [row['run_id'] for row in inventory['products'] if row['reference'].startswith('benchmarks/')]


def control(root, parallel):
    path = root / 'products.json'
    raw = path.read_bytes()
    inventory = json.loads(raw)
    by_id = {row['run_id']: row for row in inventory['products']}
    selected = {}

    def trace(run):
        if run in selected:
            return
        edges = inventory['inputs'][run]
        selected[run] = dict(by_id[run], inputs=edges)
        for edge in edges.values():
            trace(edge['run_id'])

    for run in evaluations(inventory):
        trace(run)
    order = list(selected)
    for start in range(0, len(order), 16):
        group = order[start:start + 16]
        ahead = integrity.ReadAhead([root / run for run in group]) if parallel else None
        for run in group:
            if integrity.tree_digest(root / run, ahead=ahead) != by_id[run]['content_sha256']:
                raise ValueError(f'Changed tree {run}')
    if path.read_bytes() != raw:
        raise ValueError('Changed inventory')
    return encode(selected.values())


def pressure():
    return {key: Path('/proc/pressure', key).read_text().splitlines()[0] for key in ('cpu', 'io')}


def measure(root, previous, reverse):
    ids = evaluations(load(root))
    assert len(ids) == (72 if root.name == 'jepa' else 4)
    expected = encode(direct(root, ids, False))
    old = previous.verify_inputs_many
    new = v1.verify_saved_inputs_many
    assert old(root, ids) == new(root, ids)

    def report(reader):
        return encode(reader(root, evaluations(load(root)))['products'])

    methods = dict(prior=lambda: report(old), current=lambda: report(new),
                   serial=lambda: control(root, False), parallel=lambda: control(root, True))
    orders = list(itertools.permutations(methods))
    if reverse:
        orders.reverse()
    times = {phase: {key: [] for key in methods} for phase in ('first', 'repeat')}
    start_pressure = pressure()
    for order in [orders[0], *orders]:
        for key in order:
            integrity._files.close()
            for phase in times:
                start = perf_counter_ns()
                actual = methods[key]()
                elapsed = perf_counter_ns() - start
                assert actual == expected, (root.name, key, phase)
                times[phase][key].append(elapsed)
    for phase, series in times.items():
        print(root.name, phase, {k: round(median(v[1:])/1e6, 3) for k, v in series.items()}, flush=True)
    return dict(before=start_pressure, after=pressure(), times=times)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without Python optimization.')
    old, source, output = map(Path, sys.argv[1:])
    spec = importlib.util.spec_from_file_location('tuldok_project._old', old/'tuldok_project/saved_products.py')
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    studies = ['byte-decoder', 'character-flow', 'plume-world', 'jepa']
    with output.open('x') as stream:
        for reverse in (False, True):
            for name in (reversed(studies) if reverse else studies):
                record = dict(reverse=reverse, study=name, **measure(source/name, previous, reverse))
                print(json.dumps(record, separators=(',', ':')), file=stream, flush=True)
