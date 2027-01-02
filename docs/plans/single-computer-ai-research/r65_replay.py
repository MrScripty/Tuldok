"""Check CLI publication on trusted local exports. Requires the earlier checkout and private scratch."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from b93_replay import PINS

INJECT = """
from pathlib import Path
import json, os, runpy, sys
from tuldok_project import product_index, saved_products

root = Path(sys.argv[2])
manifest = root/'products.json'
when, what = os.environ['CHANGE'].split()
remaining = len(json.loads(manifest.read_bytes())['products']) if when == 'verify' else 1
module, name = (saved_products, '_verify_run') if when == 'verify' else (product_index, '_write')
original = getattr(module, name)

def change(*args, **kw):
    global remaining
    original(*args, **kw)
    remaining -= 1
    if remaining == 0:
        if what == 'membership':
            (root/'unexpected').mkdir()
        else:
            doc = json.loads(manifest.read_bytes())
            assert doc['project_id'] != 'b'*32
            doc['project_id'] = 'b'*32
            manifest.write_text(json.dumps(doc))

setattr(module, name, change)
runpy.run_module('tuldok_project', run_name='__main__')
"""


def cli(app, root, *, index, change=''):
    env = dict(os.environ, PYTHONPATH=str(app), CHANGE=change, CUDA_VISIBLE_DEVICES='')
    env.pop('TULDOK_DATABASE_URL', None)
    command = ['-c', INJECT] if change else ['-m', 'tuldok_project']
    flags = ['--index'] if index else []
    return subprocess.run([sys.executable, *command, 'verify-products', root, '--json', *flags],
                          cwd=app, env=env, timeout=120, capture_output=True)


def verify(app, root, raw, *, prior):
    page = root.with_suffix('.html')
    for index in (False, True):
        answer = cli(app, root, index=index)
        assert answer.returncode == 0 and json.loads(answer.stdout) == json.loads(raw), answer.stderr
    html = page.read_bytes()
    page.unlink()
    manifest = root/'products.json'
    for stage, index in [('verify', False), ('verify', True), ('render', True)]:
        for change in ('metadata', 'membership'):
            result = cli(app, root, index=index, change=stage+' '+change)
            if prior:
                assert result.returncode == 0 and json.loads(result.stdout) == json.loads(raw), result.stderr
                if index:
                    assert page.read_bytes() == html
                    page.unlink()
            else:
                assert result.returncode == 1 and not result.stdout, result.stderr
                assert b'Cannot verify products' in result.stderr, result.stderr
            assert list(root.parent.iterdir()) == [root]
            if change == 'metadata':
                assert json.loads(manifest.read_bytes())['project_id'] == 'b'*32
                manifest.write_bytes(raw)
            else:
                (root/'unexpected').rmdir()
    return html


def main(base, prior):
    for name, pin in dict(PINS, local='43377798f210af6601da26c77830efb1e1bf27831bc53ad603fd048c4d12de1e').items():
        source = (base/'checkpoint-lineage-2026-12-29/outputs' if name == 'local'
                  else base/'case-regressions-2026-12-29'/name/'lineage')
        raw = (source/'products.json').read_bytes()
        assert sha256(raw).hexdigest() == pin
        with tempfile.TemporaryDirectory() as scratch:
            root = shutil.copytree(source, Path(scratch)/'export')
            original = verify(prior, root, raw, prior=True)
            html = verify(Path.cwd(), root, raw, prior=False)
            assert original == html
            final = cli(Path.cwd(), root, index=False)
            assert final.returncode == 0 and json.loads(final.stdout) == json.loads(raw)
            print(json.dumps(dict(name=name, runs=len(json.loads(raw)['products']), page=sha256(html).hexdigest(),
                                  previous_acceptances=6, current_refusals=6)), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    main(*map(Path, sys.argv[1:]))
