"""Recover only trusted B42 fixtures. Damage or remove files only inside temporary copies."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
from time import perf_counter_ns

from b71_replay import fault, recover
from tuldok_project import integrity, saved_products, v1


def direct(primary, peer, target, pin, parallel):
    """Specialized control for ordinary trees with correct nine-run and two-run metadata."""
    raw, other = [(path/'products.json').read_bytes() for path in (primary, peer)]
    assert hashlib.sha256(raw).hexdigest() == pin
    full, partial = map(json.loads, (raw, other))
    assert full['project_id'] == partial['project_id'] and full['format'] == partial['format']
    left, right = (set(path.iterdir()) for path in (primary, peer))
    rows = {r['run_id']: r for r in full['products']}
    supplied = {r['run_id']: r for r in partial['products']}
    for run, row in supplied.items():
        assert rows[run] == row and full['inputs'][run] == partial['inputs'][run]

    def source(run):
        if run in supplied and (primary/run not in left or
                integrity.tree_digest(primary/run, ahead=integrity.ReadAhead(()) if parallel == 'runs' else None)
                != rows[run]['content_sha256']):
            return peer
        return primary

    def copy_one(run):
        shutil.copytree(source(run)/run, target/run, copy_function=shutil.copyfile)
        assert integrity.tree_digest(target/run, ahead=integrity.ReadAhead(())) == rows[run]['content_sha256']

    target.mkdir(mode=0o700)
    if callable(parallel):
        parallel(rows, source, target)
    elif parallel == 'runs':
        order = sorted(rows, key=lambda k: not rows[k]['reference'].startswith('datasets/'))
        with ThreadPoolExecutor(4) as workers:
            list(workers.map(copy_one, order))
    else:
        for run in rows:
            shutil.copytree(source(run)/run, target/run)
    ahead = integrity.ReadAhead([target/run for run in rows]) if parallel else None
    for run, row in rows.items():
        assert integrity.tree_digest(target/run, ahead=ahead) == row['content_sha256']
    assert left == set(primary.iterdir()) and right == set(peer.iterdir())
    assert raw == (primary/'products.json').read_bytes() and other == (peer/'products.json').read_bytes()
    (target/'products.json').write_bytes(raw)
    return full


def measure(original, pin, base):
    full = saved_products.verify(original)
    primary = shutil.copytree(original, base/'partial', symlinks=True)
    fits = [r['run_id'] for r in full['products'] if r['reference'].startswith('recipes/')]
    dataset, = [r['run_id'] for r in full['products'] if r['reference'].startswith('datasets/')]
    benchmark, = {r['reference'].split('/')[1] for r in full['products'] if r['subject']}
    assert len(fits) == 4 and len(full['products']) == 9
    reference = v1.verify_saved_benchmark_inputs(original, benchmark, expect=pin)
    assert len(reference['roots']) == 4
    peer, target = base/'patch', base/'new'
    v1.select_saved_products(original, peer, runs=fits[:2])
    fault(primary, fits[0])
    (primary/fits[1]).rename(base/'removed')
    transfer = sum(p.stat().st_size for p in peer.rglob('*') if p.is_file())
    methods = dict(tuldok=lambda: v1.restore_products(primary, target, recover_from=peer, expect_inventory=pin),
                   sequential=lambda: direct(primary, peer, target, pin, False),
                   parallel=lambda: direct(primary, peer, target, pin, True))
    if len(sys.argv) == 4:
        methods['concurrent'] = lambda: direct(primary, peer, target, pin, 'runs')
    rounds = []
    for order in [tuple(methods), *list(itertools.permutations(methods))*(2 if len(methods) == 3 else 1)]:
        times = {}
        for method in order:
            integrity._files.close()
            start = perf_counter_ns()
            answer = methods[method]()
            times[method] = perf_counter_ns() - start
            assert answer == full
            integrity._files.close()
            assert saved_products.verify(target) == full
            assert v1.verify_saved_benchmark_inputs(target, benchmark, expect=pin) == reference
            shutil.rmtree(target)
        rounds.append(times)

    def refused():
        try:
            methods['tuldok']()
        except v1.Error:
            assert not (target/'products.json').exists()
            if target.exists():
                shutil.rmtree(target)
        else:
            raise AssertionError('Published broken export')

    change = fault(peer, fits[1])
    refused()
    recover(*change)
    (peer/fits[1]).rename(base/'missing')
    refused()
    (base/'missing').rename(peer/fits[1])
    fault(primary, dataset)
    refused()
    v1.select_saved_products(original, base/'extended', runs=[*fits[:2], dataset])
    assert v1.restore_products(primary, target, recover_from=base/'extended', expect_inventory=pin) == full
    assert v1.verify_saved_benchmark_inputs(target, benchmark, expect=pin) == reference
    return dict(inventory=pin, patch_bytes=transfer, warmup_ns=rounds[0], rounds_ns=rounds[1:],
                median_ms={k: statistics.median(r[k] for r in rounds[1:])/1e6 for k in methods})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ['forward'], ['reverse']):
        raise SystemExit('Expected ARCHIVE OUTPUT [forward|reverse]')
    archive, output = map(Path, sys.argv[1:3])
    records = json.loads(Path(__file__).with_name('b71-times.json').read_bytes())
    results = {}
    names = ('byte-decoder', 'character-flow', 'plume-world')
    for study in reversed(names) if sys.argv[3:] == ['reverse'] else names:
        with tempfile.TemporaryDirectory() as work:
            results[study] = measure(archive/study/'lineage', records[study]['inventory_sha256'], Path(work))
        print(study, results[study]['median_ms'], flush=True)
    with output.open('x') as stream:
        json.dump(results, stream, indent=2)
        stream.write('\n')
