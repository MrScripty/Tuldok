"""Audit trusted local JEPA archives one at a time. Keep the JSON lines private."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from tuldok_project import saved_products, v1


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def files(root):
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def replay(source, temp):
    bundle, history, outputs = source/'project.bundle', source/'runs.json', source/'outputs'
    before = files(outputs)
    bundle_id, log_id = sha(bundle), sha(history)
    checkout, copy = temp/'checkout', temp/'linked'
    subprocess.run(['git', 'clone', '-q', '--no-checkout', bundle, checkout], check=True)
    project = checkout/'project'
    project.mkdir()
    try:
        receipt = v1.link_saved_runs(project, outputs, history, copy)
    except v1.Error as exc:
        assert not (copy/'products.json').exists()
        return dict(error=str(exc))
    finally:
        assert (files(outputs), sha(bundle), sha(history)) == (before, bundle_id, log_id)
    inventory = receipt.pop('inventory')
    assert receipt['history_sha256'] == log_id
    assert receipt['source_sha256'] == before.pop('products.json')
    after = files(copy)
    assert receipt['inventory_sha256'] == after.pop('products.json')
    assert before == after and saved_products.verify(copy) == inventory
    original = json.loads((outputs/'products.json').read_bytes())
    assert inventory['products'] == original['products'] and inventory['project_id'] == original['project_id']
    records = {r['id']: r for r in json.loads(history.read_bytes())}
    assert inventory['inputs'] == {p['run_id']: records[p['run_id']]['inputs'] for p in original['products']}
    return dict(receipt, bundle_sha256=bundle_id, products=len(inventory['products']), files=len(after),
                edges=sum(map(len, inventory['inputs'].values())), other_records=len(records)-len(inventory['products']))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    base = Path(sys.argv[1])
    failed = False
    checked = 0
    for path in sorted(base.glob('jepa-*/*/outputs/products.json')):
        source = path.parent.parent
        if not all((source/name).is_file() for name in ('project.bundle', 'runs.json')):
            continue
        if json.loads(path.read_bytes())['format'] != saved_products.FORMAT:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            result = replay(source, Path(tmp))
            print(json.dumps(dict(study=str(source.relative_to(base)), **result)), flush=True)
            failed |= 'error' in result
            checked += 1
    if not checked:
        raise SystemExit("No matching v1 exports found.")
    sys.exit(int(failed))
