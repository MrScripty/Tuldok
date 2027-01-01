"""Compare matched offline handoffs. Only use trusted benchmark fixtures."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from shutil import copyfile, copytree
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

from tuldok_project import integrity, saved_products, v1


STUDIES = [('byte-decoder', 'span-validation'), ('character-flow', 'chars-validation'),
           ('plume-world', 'plume-validation')]


def direct(source, target, name, parallel):
    raw = (source/'products.json').read_bytes()
    doc = json.loads(raw)
    rows = {row['run_id']: row for row in doc['products']}
    selected = [key for key, row in rows.items() if row['reference'] == 'benchmarks/'+name]
    for key in selected:
        for edge in doc['inputs'][key].values():
            if edge['run_id'] not in selected:
                selected.append(edge['run_id'])
    doc['products'] = [rows[key] for key in selected]
    doc['inputs'] = {key: doc['inputs'][key] for key in selected}
    target.mkdir(mode=0o700)

    def copy(key):
        copytree(source/key, target/key, copy_function=copyfile)
        assert integrity.tree_digest(target/key) == rows[key]['content_sha256']

    if parallel == 'files':
        jobs = []
        for key in selected:
            for base, _, files in os.walk(source/key):
                src = Path(base)
                dest = target/src.relative_to(source)
                dest.mkdir()
                jobs.extend((src/f, dest/f) for f in files)

        def check_file(pair):
            origin, copied = pair
            copyfile(origin, copied)
            integrity.file_digest(copied)

        jobs.sort(key=lambda pair: -pair[0].stat().st_size)
        with ThreadPoolExecutor(3) as workers:
            list(workers.map(check_file, jobs))
        for key in selected:
            assert integrity.tree_digest(target/key) == rows[key]['content_sha256']
    elif parallel:
        order = sorted(selected, key=lambda k: not rows[k]['reference'].startswith('datasets/'))
        with ThreadPoolExecutor(4) as workers:
            list(workers.map(copy, order))
    else:
        for key in selected:
            copy(key)
    assert (source/'products.json').read_bytes() == raw
    pending = target/'.partial'
    pending.write_bytes((json.dumps(doc, indent=2)+'\n').encode())
    os.link(pending, target/'products.json')
    pending.unlink()
    return doc


def verify(source, target, result, expected):
    raw = (target/'products.json').read_bytes()
    assert raw == expected and json.loads(raw) == result and len(result['products']) == 9
    integrity._files.close()
    assert saved_products.verify(target) == result
    for path in target.rglob('*'):
        if path.is_file():
            assert not path.samefile(source/path.relative_to(target))


def run(archive, baseline, output, series):
    start = now()
    spec = spec_from_file_location('tuldok_project.b87_old', baseline/'tuldok_project/saved_products.py')
    old = module_from_spec(spec)
    spec.loader.exec_module(old)
    methods = dict(previous=lambda s, t, n: old.select(s, t, benchmark=n, with_inputs=True),
                   current=lambda s, t, n: v1.select_saved_products(s, t, benchmark=n, with_inputs=True),
                   direct=lambda s, t, n: direct(s, t, n, False),
                   parallel=lambda s, t, n: direct(s, t, n, True))
    if series.startswith('follow-'):
        methods['files'] = lambda s, t, n: direct(s, t, n, 'files')
    keys = list(methods)
    studies = STUDIES
    if series.endswith('reverse'):
        studies, keys = studies[::-1], keys[::-1]
    orders = [keys] + [[keys[(j+i) % 4] for j in (0, 1, 3, 2)] for i in range(4)]*2
    if len(keys) == 5:
        cycle = [[keys[(j+i) % 5] for j in (0, 1, 4, 2, 3)] for i in range(5)]
        orders = [keys] + (cycle+[k[::-1] for k in cycle])*2
    if series == 'before':
        orders = [['previous', 'direct', 'parallel']]*2
    with output.open('x') as log:
        print(json.dumps(dict(setup_ns=now()-start, series=series)), file=log)
        for study, name in studies:
            source = archive/study/'lineage'
            times = {k: [] for k in keys}
            expected = None
            for i, order in enumerate(orders):
                for key in order:
                    with TemporaryDirectory() as tmp:
                        target = Path(tmp)/'copy'
                        assert source.stat().st_dev == target.parent.stat().st_dev
                        integrity._files.close()
                        start = now()
                        result = methods[key](source, target, name)
                        duration = now()-start
                        if expected is None:
                            expected = (target/'products.json').read_bytes()
                        verify(source, target, result, expected)
                    if i:
                        times[key].append(duration)
                    record = dict(study=study, method=key, round=i, ns=duration, manifest=sha256(expected).hexdigest())
                    print(json.dumps(record), file=log, flush=True)
            print(study, {k: round(statistics.median(s)/1e6, 3) for k, s in times.items() if s}, flush=True)


if __name__ == '__main__':
    if not __debug__ or sys.argv[4] not in ('before', 'forward', 'reverse', 'follow-forward', 'follow-reverse'):
        raise SystemExit('Enable assertions and select before, forward or reverse.')
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
