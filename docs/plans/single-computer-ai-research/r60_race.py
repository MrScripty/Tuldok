"""Reproduce a destination edit in a private F28 copy. Do not write to the supplied study."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tuldok_project import integrity, saved_products, v1


PIN = '4e4be966d7040e200f1dfbf3d0c3f7f985b25a36b49cfa01e4a02f0ee97b9867'


def exercise(source, work, prior):
    raw = (source/'products.json').read_bytes()
    assert sha256(raw).hexdigest() == PIN
    reference = v1.verify_saved_benchmark_inputs(source, 'priority', expect=PIN)
    assert len(reference['roots']) == 24 and len(reference['products']) == 48
    first, *_, last = json.loads(raw)['products']
    peer = work/'patch'
    v1.select_saved_products(source, peer, runs=[last['run_id']])
    copy = saved_products._copy

    for method in ('select', 'restore'):
        for change in ('edit', 'remove', 'directory', 'clean'):
            target = work/(method+'-'+change)
            field = target/first['run_id']/'episodes.npz'
            edits = []

            def inject(directory, path, transfer=None):
                if path == target/last['run_id']:
                    assert field.is_file()
                    edits.append(change)
                    if change == 'edit':
                        with field.open('r+b') as stream:
                            before = stream.read(1)
                            stream.seek(0)
                            stream.write(bytes([before[0] ^ 1]))
                    elif change == 'remove':
                        field.unlink()
                    elif change == 'directory':
                        (field.parent/'new').mkdir()
                copy(directory, path, transfer)

            try:
                with patch.object(saved_products, '_copy', inject):
                    if method == 'select':
                        v1.select_saved_products(source, target, benchmark='priority', with_inputs=True)
                    else:
                        v1.restore_products(source, target, recover_from=peer, expect_inventory=PIN)
            except v1.Error as exc:
                assert change != 'clean' and not prior and first['run_id'] in str(exc)
                assert not (target/'products.json').exists()
                state = 'refused'
            else:
                assert (target/'products.json').read_bytes() == raw
                integrity._files.close()
                result = v1.diagnose_saved_products(target, expect=PIN)
                if change == 'clean':
                    assert result['complete']
                    assert v1.verify_saved_benchmark_inputs(target, 'priority', expect=PIN) == reference
                    state = 'verified'
                else:
                    damaged = [r['run_id'] for r in result['products'] if r['tree'] != 'verified']
                    assert prior and not result['complete'] and damaged == [first['run_id']]
                    state = 'published damaged output'
            assert edits == [change]
            print(method, change, state, flush=True)
    integrity._files.close()
    assert v1.verify_saved_benchmark_inputs(source, 'priority', expect=PIN) == reference


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3 or sys.argv[2] not in ('prior', 'fixed'):
        raise SystemExit('Enable assertions and pass F28_SCORES prior|fixed.')
    with TemporaryDirectory() as scratch:
        exercise(Path(sys.argv[1]), Path(scratch), sys.argv[2] == 'prior')
