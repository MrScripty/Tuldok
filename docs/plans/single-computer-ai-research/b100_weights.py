"""Verify selective recovery on larger R21 weights and the B90 inventories."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from b100_replay import files, refused, size
from b71_replay import fault
from tuldok_project import v1


def verify(study, spec, archive, manifests, work):
    raw = (manifests/(study+'-products.json')).read_bytes()
    pin = spec['sha256']
    assert sha256(raw).hexdigest() == pin
    inventory = json.loads(raw)
    products = archive/(study+'.archive')/'payload/products'/inventory['project_id']/'runs'
    original, primary, patch, dest = [work/k for k in ('original', 'primary', 'patch', 'dest')]
    original.mkdir()
    for row in inventory['products']:
        key = row['run_id']
        shutil.copytree(products/key/'output', original/key, symlinks=True)
    (original/'products.json').write_bytes(raw)
    assert v1.diagnose_saved_products(original, expect=pin)['complete']
    fit, score = spec['fit'], spec['score']
    trace = v1.verify_saved_inputs(original, fit)
    shutil.copytree(original, primary)
    v1.select_saved_products(original, patch, runs=[fit])
    (primary/score).rename(work/'absent')
    path, _ = fault(primary, fit)
    assert path.stat().st_size == spec['changed_file_bytes']
    refused(lambda: v1.restore_products(primary, dest, recover_from=patch, expect_inventory=pin), dest)

    command = [sys.executable, '-m', 'tuldok_project', 'select-products', primary, '--recipes',
               '--with-inputs', '--recover-from', patch, '--expect-inventory', pin, '--save-to', dest, '--json']
    result = json.loads(subprocess.check_output(command))
    assert [r['run_id'] for r in result['products']] == [trace['root']] + [
        r['run_id'] for r in trace['products'] if r['run_id'] != fit]
    assert score not in result['inputs']
    assert v1.verify_saved_inputs(dest, fit) == trace
    for row in result['products']:
        run = row['run_id']
        assert files(original/run) == files(dest/run)
    assert files(primary/fit) != files(dest/fit)
    assert not (primary/score).exists()
    return dict(study=study, input_pin=pin, fit=fit, damaged_bytes=path.stat().st_size, output_bytes=size(dest),
                selected=[r['run_id'] for r in result['products']],
                output_pin=sha256((dest/'products.json').read_bytes()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify recovery.')
    specs = json.loads(Path(__file__).with_name('b90-cli.json').read_bytes())
    for project, spec in specs.items():
        with TemporaryDirectory() as temp:
            print(json.dumps(verify(project, spec, Path(sys.argv[1]), Path(sys.argv[2]), Path(temp))), flush=True)
