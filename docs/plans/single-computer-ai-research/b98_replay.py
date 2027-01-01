"""B98. Combine B87's order design with B90's damaged, pinned exports. Trusted fixtures only."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from b71_replay import fault, recover
from b87_replay import STUDIES
from b90_replay import direct
from b93_replay import PINS
from tuldok_project import integrity, saved_products, v1


def copy_files(rows, source, target, *, mixed):
    """Hand-written fast paths for the trusted stable B90 trees only."""
    def copy_one(job):
        original, final, _ = job
        shutil.copyfile(original, final)
        integrity.file_digest(final)

    def files():
        for key in sorted(rows, key=lambda k: not rows[k]['reference'].startswith('datasets/')):
            origin = source(key)/key
            for parent, _, names in os.walk(origin):
                path = Path(parent)
                dest = target/key/path.relative_to(origin)
                dest.mkdir()
                for name in names:
                    yield path/name, dest/name, (path/name).stat().st_size

    with ThreadPoolExecutor(3) as workers:
        if mixed:
            pending = []
            for job in files():
                if job[2] >= integrity.CHUNK:
                    pending.append(workers.submit(copy_one, job))
                else:
                    copy_one(job)
            for job in pending:
                job.result()
        else:
            list(workers.map(copy_one, sorted(files(), key=lambda j: -j[2])))


def orders(names, reverse):
    keys = list(names)
    if reverse:
        keys.reverse()
    cycle = [[keys[(j+i) % 5] for j in (0, 1, 4, 2, 3)] for i in range(5)]
    return [keys] + (cycle+[k[::-1] for k in cycle])*2


def measure(root, study, benchmark, work, prior, reverse, stronger):
    pin = PINS[study]
    reference = v1.verify_saved_benchmark_inputs(root, benchmark, expect=pin)
    full = saved_products.verify(root)
    raw = (root/'products.json').read_bytes()
    fits = [r['run_id'] for r in full['products'] if r['reference'].startswith('recipes/')]
    data, = [r['run_id'] for r in full['products'] if r['reference'].startswith('datasets/')]
    assert len(fits) == len(reference['roots']) == 4 and len(full['products']) == 9
    primary = shutil.copytree(root, work/'partial', symlinks=True)
    patch, target = work/'patch', work/'result'
    v1.select_saved_products(root, patch, runs=fits[:2])
    fault(primary, fits[0])
    (primary/fits[1]).rename(work/'missing')
    original = saved_products._copy_verified

    def restore():
        return v1.restore_products(primary, target, recover_from=patch, expect_inventory=pin)

    methods = dict(previous=restore, current=restore, direct=lambda: direct(primary, patch, target, pin, False),
                   parallel=lambda: direct(primary, patch, target, pin, True),
                   concurrent=lambda: direct(primary, patch, target, pin, 'runs'))
    if stronger:
        del methods['direct'], methods['parallel']
        methods['files'] = lambda: direct(primary, patch, target, pin, partial(copy_files, mixed=False))
        methods['mixed'] = lambda: direct(primary, patch, target, pin, partial(copy_files, mixed=True))
    before = [integrity.tree_digest(p) for p in (primary, patch)]
    for i, order in enumerate(orders(methods, reverse)):
        for key in order:
            saved_products._copy_verified = prior if key == 'previous' else original
            try:
                integrity._files.close()
                start = perf_counter_ns()
                result = methods[key]()
                elapsed = perf_counter_ns()-start
            finally:
                saved_products._copy_verified = original
            integrity._files.close()
            assert result == full == saved_products.verify(target)
            assert raw == (target/'products.json').read_bytes()
            assert v1.verify_saved_benchmark_inputs(target, benchmark, expect=pin) == reference
            print(json.dumps(dict(study=study, method=key, round=i, ns=elapsed, manifest=pin)), flush=True)
            shutil.rmtree(target)
    integrity._files.close()
    assert before == [integrity.tree_digest(p) for p in (primary, patch)]

    def refused():
        try:
            restore()
        except v1.Error:
            assert not (target/'products.json').exists()
            if target.exists():
                shutil.rmtree(target)
        else:
            raise AssertionError('Published broken export')

    change = fault(patch, fits[1])
    refused()
    recover(*change)
    (patch/fits[1]).rename(work/'absent')
    refused()
    (work/'absent').rename(patch/fits[1])
    fault(primary, data)
    refused()
    v1.select_saved_products(root, work/'extended', runs=[*fits[:2], data])
    assert v1.restore_products(primary, target, recover_from=work/'extended', expect_inventory=pin) == full
    integrity._files.close()
    assert v1.verify_saved_benchmark_inputs(target, benchmark, expect=pin) == reference


if __name__ == '__main__':
    if not __debug__ or sys.argv[4:] not in ([], ['--files']) or len(sys.argv) < 4 or sys.argv[3] not in ('forward', 'reverse'):
        raise SystemExit('Enable assertions and specify ARCHIVE BASELINE forward|reverse [--files]')
    archive, baseline = map(Path, sys.argv[1:3])
    spec = spec_from_file_location('tuldok_project.previous', baseline/'tuldok_project/saved_products.py')
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    reverse = sys.argv[3] == 'reverse'
    for project, name in reversed(STUDIES) if reverse else STUDIES:
        with TemporaryDirectory() as work:
            measure(archive/project/'lineage', project, name, Path(work), previous._copy_verified, reverse, bool(sys.argv[4:]))
