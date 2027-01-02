"""Recover complementary omissions on disposable copies of trusted B42 and R14 exports."""
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from b93_replay import PINS
from b100_replay import files, refused, size
from tuldok_project import integrity, saved_products, v1

R14 = '43377798f210af6601da26c77830efb1e1bf27831bc53ad603fd048c4d12de1e'


def direct(a, b, dest, pin, *, rsync=False):
    # Both prepared clients know these layouts and that the files are regular.
    raw = (a/'products.json').read_bytes()
    assert sha256(raw).hexdigest() == pin and (b/'products.json').read_bytes() == raw
    doc = json.loads(raw)
    rows = sorted(doc['products'], key=lambda r: not r['reference'].startswith('datasets/'))
    names = {'products.json', *(r['run_id'] for r in rows)}
    assert set(os.listdir(a)) == set(os.listdir(b)) == names
    dest.mkdir(mode=0o700)
    if rsync:
        for origin in (a, b):
            subprocess.run(['rsync', '-r', '--ignore-existing', '--exclude=/products.json',
                            str(origin)+'/', str(dest)+'/'], check=True)
    else:
        with saved_products._transfers() as submit:
            for row in rows:
                seen = set()
                for origin in (a, b):
                    for path, _, leaves, fd in os.fwalk(origin/row['run_id']):
                        rel = Path(path).relative_to(origin)
                        (dest/rel).mkdir(exist_ok=True)
                        for name in leaves:
                            key = rel/name
                            if key not in seen:
                                seen.add(key)
                                submit(fd, name, dest/key, os.stat(name, dir_fd=fd).st_size)
    ahead = integrity.ReadAhead([dest/r['run_id'] for r in rows])
    for row in rows:
        assert integrity.tree_digest(dest/row['run_id'], ahead=ahead) == row['content_sha256']
    assert set(os.listdir(dest)) == names - {'products.json'}
    for origin in (a, b):
        assert set(os.listdir(origin)) == names and (origin/'products.json').read_bytes() == raw
    (dest/'products.json').write_bytes(raw)
    return doc


def trial(source, pin, work, order):
    assert sha256((source/'products.json').read_bytes()).hexdigest() == pin
    original = saved_products.verify(source)
    expected = files(source)
    a, b = [shutil.copytree(source, work/name) for name in ('primary', 'peer')]
    dest = work/'result'
    runs = [r['run_id'] for r in original['products']]
    trace = None
    if order == 'large':
        fit = next(r['run_id'] for r in original['products'] if r['reference'] == 'recipes/local')
    else:
        trace = v1.verify_saved_inputs_many(source, runs)
        score = next(r['run_id'] for r in original['products'] if r['reference'].startswith('benchmarks/'))
        fit = original['inputs'][score]['{recipe}']['run_id']
    weights = sorted((a/fit).glob('*.safetensors'))[0].relative_to(a)
    state = sorted((b/fit).rglob('state'))[0].relative_to(b)
    (a/weights).unlink()
    (b/state).unlink()
    before = files(a), files(b)
    options = dict(recover_from=b, expect_inventory=pin)
    refused(lambda: v1.restore_products(a, work/'default', **options), work/'default')
    shutil.rmtree(work/'default')
    options['fill_missing_files'] = True
    if trace:
        intact, selected = work/'intact', work/'selected'
        subset = v1.select_saved_products(source, intact, runs=[score], with_inputs=True)
        assert subset == v1.select_saved_products(a, selected, runs=[score], with_inputs=True, **options)
        assert files(intact) == files(selected)
        assert v1.verify_saved_inputs(selected, score) == v1.verify_saved_inputs(source, score)
    methods = dict(tuldok=lambda: v1.restore_products(a, dest, **options),
                   python=lambda: direct(a, b, dest, pin),
                   rsync=lambda: direct(a, b, dest, pin, rsync=True))
    schedule = list(permutations(methods)) if trace else []
    if order == 'reverse':
        schedule.reverse()
    records = []
    for sequence in [tuple(methods), *schedule]:
        times = {}
        for method in sequence:
            integrity._files.close()
            start = perf_counter_ns()
            observed = methods[method]()
            times[method] = perf_counter_ns() - start
            assert observed == original and files(dest) == expected
            if trace:
                assert v1.verify_saved_inputs_many(dest, runs) == trace
            shutil.rmtree(dest)
        records.append(times)
    assert (files(a), files(b)) == before
    walks = []
    digest = integrity.tree_digest

    def count(path, *args, **kwargs):
        walks.append(Path(path))
        return digest(path, *args, **kwargs)

    integrity._files.close()
    with patch.object(integrity, 'tree_digest', count):
        assert methods['tuldok']() == original
    assert sorted(walks) == sorted(dest/run for run in runs)
    assert files(dest) == expected
    (b/weights).unlink()
    broken = work/'missing'
    refused(lambda: v1.restore_products(a, broken, **options), broken)
    return dict(order=order, pin=pin, fit=fit, weights=str(weights), state=str(state),
                bytes=size(source), filled_bytes=(source/weights).stat().st_size,
                source_walks=0, output_walks=len(walks), observations_ns=records)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    base = Path(sys.argv[1])
    for order in ('forward', 'reverse', 'large'):
        studies = {'local': R14} if order == 'large' else PINS
        for name in reversed(studies) if order == 'reverse' else studies:
            source = (base/'checkpoint-lineage-2026-12-29/outputs' if order == 'large'
                      else base/'case-regressions-2026-12-29'/name/'lineage')
            with TemporaryDirectory() as tmp:
                report = trial(source, studies[name], Path(tmp), order)
                print(json.dumps(dict(study=name, **report)), flush=True)
