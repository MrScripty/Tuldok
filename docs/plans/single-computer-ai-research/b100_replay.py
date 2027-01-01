"""B100 · Trusted B42 archives only. All edits happen on disposable copies."""
import hashlib
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from b71_replay import fault
from b87_replay import STUDIES
from b93_replay import PINS
from b98_replay import copy_files
from tuldok_project import integrity, saved_products, v1


def direct(primary, patch, target, pin, score, mixed):
    """Prepared reader for these trusted ordinary trees and acyclic graphs."""
    raw, extra = [(d/'products.json').read_bytes() for d in (primary, patch)]
    assert hashlib.sha256(raw).hexdigest() == pin
    full, other = map(json.loads, (raw, extra))
    rows = {r['run_id']: r for r in full['products']}
    left, right = set(os.listdir(primary)), set(os.listdir(patch))
    assert full['project_id'] == other['project_id'] and full['format'] == other['format']
    for row in other['products']:
        key = row['run_id']
        assert row == rows[key] and full['inputs'][key] == other['inputs'][key]
    selected = [score]
    for key in selected:
        for edge in full['inputs'][key].values():
            if edge['run_id'] not in selected:
                selected.append(edge['run_id'])
    subset = {k: rows[k] for k in selected}
    full['products'] = list(subset.values())
    full['inputs'] = {k: full['inputs'][k] for k in selected}

    def source(key):
        if key in right and (key not in left or
                integrity.tree_digest(primary/key, ahead=integrity.ReadAhead(())) != rows[key]['content_sha256']):
            return patch
        return primary

    target.mkdir(mode=0o700)
    if mixed:
        copy_files(subset, source, target, mixed=True)
    else:
        for key in subset:
            shutil.copytree(source(key)/key, target/key, copy_function=shutil.copyfile)
    for key in subset:
        assert integrity.tree_digest(target/key) == rows[key]['content_sha256']
    assert set(os.listdir(primary)) == left and set(os.listdir(patch)) == right
    assert raw == (primary/'products.json').read_bytes() and extra == (patch/'products.json').read_bytes()
    (target/'products.json').write_text(json.dumps(full, indent=2)+'\n')
    return full


def files(root):
    listing = {}
    for p in root.rglob('*'):
        if p.is_dir():
            listing[str(p.relative_to(root))] = None
        else:
            with p.open('rb') as stream:
                listing[str(p.relative_to(root))] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return listing


def size(root):
    return sum(p.stat().st_size for p in root.rglob('*') if p.is_file())


def refused(operation, dest):
    try:
        operation()
    except v1.Error:
        assert not (dest/'products.json').exists()
    else:
        raise AssertionError('Expected refusal')


def measure(study, source, work, order):
    pin = PINS[study]
    doc = saved_products.verify(source)
    assert hashlib.sha256((source/'products.json').read_bytes()).hexdigest() == pin
    score = next(row['run_id'] for row in doc['products'] if row['subject'])
    fit = doc['inputs'][score]['{recipe}']['run_id']
    missing = next(row['run_id'] for row in doc['products'] if row['reference'].startswith('recipes/')
                   and row['run_id'] != fit)
    primary = shutil.copytree(source, work/'primary')
    fault(primary, fit)
    (primary/missing).rename(work/'removed')
    one, both, whole, target, clean = (work/k for k in ('one', 'both', 'whole', 'target', 'clean'))
    v1.select_saved_products(source, one, runs=[fit])
    v1.select_saved_products(source, both, runs=[fit, missing])
    expected = v1.select_saved_products(source, clean, runs=[score], with_inputs=True)
    assert len(expected['products']) == 3
    reference = files(clean)
    trace = v1.verify_saved_inputs(source, score)
    original = [files(d) for d in (primary, one, both)]

    def select():
        return v1.select_saved_products(primary, target, runs=[score], with_inputs=True,
                                        recover_from=both, expect_inventory=pin)

    def stages():
        v1.restore_products(primary, whole, recover_from=both, expect_inventory=pin)
        return v1.select_saved_products(whole, target, runs=[score], with_inputs=True)

    def check(result):
        integrity._files.close()
        assert result == expected == saved_products.verify(target)
        assert files(target) == reference and v1.verify_saved_inputs(target, score) == trace
        shutil.rmtree(target)

    refused(lambda: v1.restore_products(primary, whole, recover_from=one, expect_inventory=pin), whole)
    refused(lambda: v1.select_saved_products(primary, target, runs=[score], with_inputs=True), target)
    command = [sys.executable, '-m', 'tuldok_project', 'select-products', primary, '--save-to', target,
               '--run', score, '--with-inputs', '--recover-from', one, '--expect-inventory', pin, '--json']
    check(json.loads(subprocess.check_output(command, env=dict(os.environ, TULDOK_DATABASE_URL='unavailable'))))
    print(json.dumps(dict(study=study, order=order, selected_bytes=size(clean), full_bytes=size(source),
                          one_fit_bytes=size(one), pin=pin, score=score)), flush=True)
    methods = dict(selected=select, stages=stages,
                   serial=lambda: direct(primary, both, target, pin, score, False),
                   mixed=lambda: direct(primary, both, target, pin, score, True))
    keys = list(methods)
    if order == 'reverse':
        keys.reverse()
    for i, sequence in enumerate([keys, *permutations(keys)]):
        for method in sequence:
            integrity._files.close()
            start = perf_counter_ns()
            result = methods[method]()
            elapsed = perf_counter_ns()-start
            check(result)
            if whole.exists():
                assert method == 'stages' and saved_products.verify(whole) == doc
                shutil.rmtree(whole)
            print(json.dumps(dict(study=study, order=order, method=method, round=i, ns=elapsed)), flush=True)
    assert original == [files(d) for d in (primary, one, both)]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3 or sys.argv[2] not in ('forward', 'reverse'):
        raise SystemExit('Enable assertions and supply ARCHIVE and forward|reverse.')
    for project, _ in STUDIES if sys.argv[2] == 'forward' else reversed(STUDIES):
        with TemporaryDirectory() as tmp:
            measure(project, Path(sys.argv[1])/project/'lineage', Path(tmp), sys.argv[2])
