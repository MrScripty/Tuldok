"""Measure rsync transfer and pinned Tuldok diagnosis on disposable copies of the B90 exports."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter_ns

from tuldok_project import integrity, v1

METHODS = dict(quick=[], whole=['--checksum', '--whole-file'], delta=['--checksum', '--no-whole-file'])


def diagnosis(directory, pin):
    integrity._files.close()
    return v1.diagnose_saved_products(directory, expect=pin)


def transfer(source, basis, destination, pin, method, extra=()):
    destination.mkdir(mode=0o700)
    command = ['rsync', '--recursive', '--times', '--stats', '--no-human-readable',
               '--copy-dest='+str(basis), *METHODS[method], *extra, '--', str(source)+'/', str(destination)+'/']
    integrity._files.close()
    start = perf_counter_ns()
    proc = subprocess.run(command, env=dict(os.environ, LC_ALL='C'), stdout=subprocess.PIPE,
                          text=True, check=True, timeout=120)
    copied = perf_counter_ns()
    result = v1.diagnose_saved_products(destination, expect=pin)
    end = perf_counter_ns()
    stats = dict(line.split(': ', 1) for line in proc.stdout.splitlines() if ': ' in line)

    def count(field):
        return int(stats[field].split()[0])

    return result, dict(copy_ns=copied-start, checked_ns=end-start, literal=count('Literal data'),
                        matched=count('Matched data'), sent=count('Total bytes sent'),
                        received=count('Total bytes received'))


def damage(basis, spec):
    fit = basis/spec['fit']
    largest = max((p for p in fit.rglob('*') if p.is_file()), key=lambda p: p.stat().st_size)
    info = largest.stat()
    assert info.st_size == spec['changed_file_bytes']
    with largest.open('r+b') as stream:
        byte = stream.read(1)
        stream.seek(0)
        stream.write(bytes([byte[0] ^ 1]))
    os.utime(largest, ns=(info.st_atime_ns, info.st_mtime_ns))
    assert largest.stat().st_mtime_ns == info.st_mtime_ns
    (basis/spec['score']).rename(basis.parent/'removed')


def trial(source, spec, root):
    pin = spec['sha256']
    manifest = (source/'products.json').read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == pin
    original = diagnosis(source, pin)
    assert original['complete'] and len(original['products']) == spec['verified_runs']
    expected = v1.verify_saved_benchmark_inputs(source, 'validation', expect=pin)
    basis = shutil.copytree(source, root/'damaged', symlinks=True)
    damage(basis, spec)
    witness = integrity.tree_digest(basis)
    damaged = diagnosis(basis, pin)
    assert {r['run_id']: r['tree'] for r in damaged['products'] if r['tree'] != 'verified'} == {
        spec['fit']: 'changed', spec['score']: 'missing'}
    quick, result = transfer(source, basis, root/'quick', pin, 'quick')
    assert not quick['complete']
    assert [r['run_id'] for r in quick['products'] if r['tree'] != 'verified'] == [spec['fit']]
    rows = []
    for i in range(5):
        for method in (('delta', 'whole') if i in (2, 4) else ('whole', 'delta')):
            target = root/'stage'
            report, times = transfer(source, basis, target, pin, method)
            assert report == original and (target/'products.json').read_bytes() == manifest
            integrity._files.close()
            assert v1.verify_saved_benchmark_inputs(target, 'validation', expect=pin) == expected
            assert all(not path.samefile(parent/path.relative_to(target))
                       for path in target.rglob('*') if path.is_file()
                       for parent in (source, basis) if (parent/path.relative_to(target)).exists())
            rows.append(dict(round=i, method=method, **times))
            shutil.rmtree(target)
    assert diagnosis(source, pin) == original and diagnosis(basis, pin) == damaged
    integrity._files.close()
    assert integrity.tree_digest(basis) == witness
    medians = {}
    for method in ('whole', 'delta'):
        kept = [r for r in rows if r['round'] and r['method'] == method]
        medians[method] = dict(protocol=statistics.median(r['sent']+r['received'] for r in kept),
                               **{k: statistics.median(r[k] for r in kept)
                                  for k in ('literal', 'copy_ns', 'checked_ns')})
    return dict(inventory=pin, patch=spec['patch_bytes'], quick_refused=result, median=medians, rounds=rows)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    source, output = map(Path, sys.argv[1:])
    records = {}
    for study, spec in json.loads(Path(__file__).with_name('b90-cli.json').read_bytes()).items():
        with tempfile.TemporaryDirectory() as scratch:
            record = records[study] = trial((source/study).resolve(), spec, Path(scratch).resolve())
            print(study, record['median'], flush=True)
    with output.open('x') as stream:
        print(json.dumps(records, indent=2), file=stream)
