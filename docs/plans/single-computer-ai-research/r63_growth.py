"""Reproduce an append between verification and copying on disposable local state."""
import argparse
import errno
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

from tuldok_log import checkpoints


def exercise(original, step, fixed, volume=None):
    item = checkpoints.inspect_checkpoint(original, step)
    verify = checkpoints._verify
    tail = b'x' * (8 << 20)
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        slot = Path(item.path).parent
        shutil.copytree(original / slot, root / slot)
        path = root / item.path
        if volume is not None:
            space = shutil.disk_usage(volume)
            if not volume.is_mount() or space.total != 8 << 20 or space.free != space.total:
                raise ValueError('Use a new private 8 MiB volume.')
        destination = (volume or root) / 'staged'
        destination.mkdir()

        def append(stream, selected, before):
            verify(stream, selected, before)
            if not stream.writable():
                with path.open('ab') as output:
                    output.write(tail)

        with patch.object(checkpoints, '_can_overlap', return_value=False), \
                patch.object(checkpoints, '_verify', append):
            try:
                checkpoints.stage_checkpoint(root, destination, item)
            except checkpoints.CheckpointError as error:
                failure = str(error)
            except OSError as error:
                if volume is None or fixed or error.errno != errno.ENOSPC:
                    raise
                failure = 'ENOSPC'
            else:
                raise ValueError('Accepted a changing checkpoint.')

        copied = (destination / item.path).stat().st_size
        if path.stat().st_size != item.size + len(tail) or list(destination.rglob('*.json')):
            raise ValueError('Unexpected growth or a receipt survived.')
        result = dict(step=step, original=item.size, appended=len(tail), copied=copied, error=failure)
        if volume is not None:
            result['free'] = shutil.disk_usage(volume).free
            if not fixed:
                if failure != 'ENOSPC' or result['free']:
                    raise ValueError('Expected an exhausted volume.')
                return result
            if 'size changed' not in failure or result['free'] < 7 << 20:
                raise ValueError('Expected a refused size change and preserved space.')
        if copied != item.size + (0 if fixed else len(tail)):
            raise ValueError('Wrong number of bytes copied.')
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reader', choices=['before', 'after'])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--decoder', type=Path)
    mode.add_argument('--private-plume-volume', type=Path)
    parser.add_argument('plume', type=Path)
    args = parser.parse_args()
    if args.decoder:
        print(json.dumps(exercise(args.decoder, 24, args.reader == 'after')), flush=True)
    print(json.dumps(exercise(args.plume, 600, args.reader == 'after', args.private_plume_volume)))
