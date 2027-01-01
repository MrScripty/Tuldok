"""B97. Use only trusted archives. Damage temporary copies, never the supplied study."""
from hashlib import sha256
from importlib import util
from itertools import permutations
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from b71_replay import direct, encode, fault, recover
from b93_replay import PINS
from tuldok_project import integrity, v1

STEERING = '74501e9542fa43297ca531c9305df5ccb8467a1e1a3c1319eae47a6c9a733c19'


def measure(root, expected, previous, reverse):
    def api():
        return v1.diagnose_saved_products(root)['products']

    methods = dict(prior=api, candidate=api, serial=lambda: direct(root, False), shared=lambda: direct(root, True))
    orders = list(permutations(methods))
    if reverse:
        orders.reverse()
    times = {key: [] for key in methods}
    default = integrity._files
    prior = previous._FileDigests()
    try:
        for order in [orders[0], *orders]:
            for method in order:
                cache = integrity._files = prior if method == 'prior' else default
                cache.close()
                cpu = process_time_ns()
                start = perf_counter_ns()
                result = encode(methods[method]())
                elapsed = perf_counter_ns()-start
                times[method].append([elapsed, process_time_ns()-cpu])
                assert result == expected
                if method == 'prior':
                    assert cache.db is not None
                else:
                    assert cache.db is None
    finally:
        integrity._files = default
        prior.close()
        default.close()
    return times


def exercise(name, source, pin, previous, reverse):
    assert sha256((source/'products.json').read_bytes()).hexdigest() == pin
    with TemporaryDirectory() as scratch:
        root = shutil.copytree(source, Path(scratch)/'study', symlinks=True)
        clean = v1.diagnose_saved_products(root)
        assert clean['complete'] and encode(clean['products']) == encode(direct(root, False))
        fits = [r['run_id'] for r in clean['products'] if r['reference'].startswith('recipes/')]
        assert len(fits) == (120 if name == 'steering' else 4)
        moved = root.parent/'missing'
        (root/fits[1]).rename(moved)
        changed = fault(root, fits[0])
        report = v1.diagnose_saved_products(root)
        rows = report['products']
        damaged = {r['run_id']: r['tree'] for r in rows if r['tree'] != 'verified'}
        assert damaged == {fits[0]: 'changed', fits[1]: 'missing'}
        blocked = [r for r in rows if r['inputs'] != 'verified']
        assert blocked and all(r['tree'] == 'verified' for r in blocked)
        expected = encode(direct(root, False))
        assert expected == encode(rows)
        times = measure(root, expected, previous, reverse)
        recover(*changed)
        moved.rename(root/fits[1])
        assert clean == v1.diagnose_saved_products(root)
        return dict(name=name, reverse=reverse, blocked=len(blocked), runs=len(rows),
                    answer=sha256(expected).hexdigest(), times_ns=times)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Use assertions to check answers.')
    original, archive, steering = map(Path, sys.argv[1:])
    spec = util.spec_from_file_location('tuldok_project.original', original)
    old = util.module_from_spec(spec)
    spec.loader.exec_module(old)
    projects = [(key, archive/key/'lineage', pin) for key, pin in PINS.items()]
    projects.append(('steering', steering, STEERING))
    for reverse in (False, True):
        for item in reversed(projects) if reverse else projects:
            print(json.dumps(exercise(*item, old, reverse)), flush=True)
