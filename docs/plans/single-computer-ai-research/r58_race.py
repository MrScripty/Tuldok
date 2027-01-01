"""Exercise published slot changes on disposable copies of R43's two CPU saves."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

from tuldok_log import checkpoints
from tuldok_project import continuation
from tuldok_project.errors import ProjectError


def refuse(read):
    try:
        read()
    except ProjectError:
        return
    raise AssertionError('Expected a stale review to fail.')


def exercise(source, changed):
    with tempfile.TemporaryDirectory() as temp:
        output = Path(temp)/'output'
        shutil.copytree(source, output)
        older, newer = checkpoints.discover(output)
        assert older.run_id == newer.run_id
        attempt = dict(directory=temp, reference='recipes/train', scratch=False, state='failed',
                       id=older.run_id, commit='f'*40)
        slot = (output/newer.path).parent
        waiting = Path(temp)/'waiting'

        def latest():
            return continuation.latest_checkpoint(attempt)['continuation']

        def audit():
            return continuation.verify_checkpoints(attempt)['checkpoints']

        pread = os.pread

        def restore(fd, size, offset):
            block = pread(fd, size, offset)
            if not offset:
                waiting.rename(slot)
            return block

        for read in (latest, audit):
            slot.rename(waiting)
            with patch.object(os, 'pread', restore):
                if changed:
                    refuse(read)
                else:
                    result = read()
                    if read is latest:
                        assert result['identity'] == older.identity
                    else:
                        assert [r['identity'] for r in result] == [older.identity]
            assert slot.exists() and not waiting.exists()
            print(source.name, read.__name__, older.step, 'during transfer of', newer.step,
                  'refused' if changed else 'stale', flush=True)

        assert latest()['identity'] == newer.identity
        assert [r['identity'] for r in audit()] == [newer.identity, older.identity]
        with (output/newer.path).open('r+b') as stream:
            byte = stream.read(1)
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
            stream.flush()
            refuse(latest)
            bad, good = audit()
            assert bad == dict(status='invalid', step=newer.step) and good['identity'] == older.identity
            stream.seek(0)
            stream.write(byte)
        assert latest()['identity'] == newer.identity
        print(source.name, 'stable, corrupt and repaired checks passed', flush=True)


if __name__ == '__main__':
    if not __debug__ or sys.argv[2:] not in (['before'], ['after']):
        raise SystemExit('Run with assertions enabled and R43_INPUT before|after.')
    for name in ('plume', 'decoder'):
        exercise(Path(sys.argv[1])/name, sys.argv[2] == 'after')
