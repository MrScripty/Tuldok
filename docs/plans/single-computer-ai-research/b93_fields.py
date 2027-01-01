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

from b93_replay import damage, diagnosis, integrity, transfer, v1

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location('basis', HERE.parents[2]/'examples/plume-world/reference_basis.py')
basis = module_from_spec(spec)
spec.loader.exec_module(basis)


def measure(source, root):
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
    rows = []
    for n, order in enumerate([methods, *itertools.permutations(methods)]):
        for method in order:
            args = ['--compress', '--compress-choice=zstd'] if method.endswith('-zstd') else []
            prepare = 0
            integrity._files.close()
            if method.startswith('fields'):
                start = perf_counter_ns()
                run = basis.prepare(partial, fields, pin)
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
    with tempfile.TemporaryDirectory() as scratch:
        result = measure(Path(sys.argv[1]).resolve(), Path(scratch).resolve())
    with Path(sys.argv[2]).open('x') as output:
        print(json.dumps(result, indent=2), file=output)
    print(json.dumps(result['median'], indent=2))
