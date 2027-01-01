"""Compare the stock rsync controls with and without validation fields in the receiver's cache."""
from importlib.util import module_from_spec, spec_from_file_location
import itertools
import json
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
from time import perf_counter_ns

import numpy as np

from b94_replay import damage, diagnosis, integrity, transfer, v1

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location('basis', HERE.parents[2]/'examples/plume-world/reference_basis.py')
basis = module_from_spec(spec)
spec.loader.exec_module(basis)


def direct(partial, fields, run):
    # This control knows the correct archived dataset ID and all 24 validation fields.
    data = partial/'455752bba2bc4ff7ad4e1393050781e1/validation.npz'
    with np.load(data, allow_pickle=False) as archive:
        frames = archive['frames']
    (fields/run).mkdir(parents=True)
    for i, pair in enumerate(frames):
        for j, sequence in enumerate(pair):
            field = np.ascontiguousarray(sequence[1:].transpose(1, 2, 0))
            np.save(fields/run/f'reference-{2*i+j}.npy', field, allow_pickle=False)
    return run


def balanced(methods):
    for offset in range(5):
        order = tuple(methods[(i+offset) % 5] for i in (0, 1, 4, 2, 3))
        yield order
        yield order[::-1]


def measure(source, root, limited):
    project = json.loads((HERE/'b90-cli.json').read_bytes())['plume-world']
    pin = project['sha256']
    original = diagnosis(source, pin)
    assert original['complete']
    expected = v1.verify_saved_benchmark_inputs(source, 'validation', expect=pin)
    partial = shutil.copytree(source, root/'partial', symlinks=True)
    damage(partial, project)
    before = integrity.tree_digest(partial)
    target, fields = root/'new', root/'fields'
    methods = ('delta', 'delta-zstd', 'fields', 'fields-zstd')
    if limited:
        methods += ('direct-zstd',)
    orders = balanced(methods) if limited else itertools.permutations(methods)
    rows = []
    for n, order in enumerate([methods, *orders]):
        for method in order:
            args = ['--compress', '--compress-choice=zstd'] if method.endswith('-zstd') else []
            if limited:
                args.append('--bwlimit=12207')
            prepare = 0
            integrity._files.close()
            if method.startswith(('fields', 'direct')):
                start = perf_counter_ns()
                run = (direct(partial, fields, project['score']) if method == 'direct-zstd'
                       else basis.prepare(partial, fields, pin))
                prepare = perf_counter_ns()-start
                assert run == project['score']
                args.append('--copy-dest='+str(fields))
            report, times = transfer(source, partial, target, pin, 'delta', args)
            assert report == original
            integrity._files.close()
            assert v1.verify_saved_benchmark_inputs(target, 'validation', expect=pin) == expected
            if fields.exists():
                references = list((fields/run).iterdir())
                assert len(references) == 24
                for path in references:
                    other = target/run/path.name
                    assert not path.samefile(other)
                    assert path.read_bytes() == other.read_bytes() == (source/run/path.name).read_bytes()
                shutil.rmtree(fields)
            rows.append(dict(round=n, method=method, prepare_ns=prepare, total_ns=prepare+times['checked_ns'],
                             protocol=times['sent']+times['received'], **times))
            shutil.rmtree(target)
    assert diagnosis(source, pin) == original
    integrity._files.close()
    assert integrity.tree_digest(partial) == before
    medians = {m: {k: statistics.median(r[k] for r in rows if r['method'] == m and r['round'])
                   for k in ('prepare_ns', 'copy_ns', 'checked_ns', 'total_ns', 'protocol', 'literal')} for m in methods}
    return dict(inventory=pin, median=medians, rounds=rows)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    if sys.argv[3:] not in ([], ['--limited']):
        raise SystemExit('Expected PLUME_EXPORT NEW_REPORT [--limited]')
    with tempfile.TemporaryDirectory() as scratch:
        result = measure(Path(sys.argv[1]).resolve(), Path(scratch).resolve(), bool(sys.argv[3:]))
    with Path(sys.argv[2]).open('x') as output:
        print(json.dumps(result, indent=2), file=output)
    print(json.dumps(result['median'], indent=2))
