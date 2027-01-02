"""Reproduce an append between verification and copying on disposable local state."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

from tuldok_log import checkpoints


def exercise(original, step, fixed):
    item = checkpoints.inspect_checkpoint(original, step)
    verify = checkpoints._verify
    tail = b'x' * (8 << 20)
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        slot = Path(item.path).parent
        shutil.copytree(original / slot, root / slot)
        path = root / item.path
        destination = root / 'staged'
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
            else:
                raise ValueError('Accepted a changing checkpoint.')

        copied = (destination / item.path).stat().st_size
        if (path.stat().st_size != item.size + len(tail)
                or copied != item.size + (0 if fixed else len(tail))
                or list(destination.rglob('*.json'))):
            raise ValueError('Unexpected growth or a receipt survived.')
        return dict(step=step, original=item.size, appended=len(tail), copied=copied, error=failure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reader', choices=['before', 'after'])
    parser.add_argument('decoder', type=Path)
    parser.add_argument('plume', type=Path)
    args = parser.parse_args()
    for source, step in [(args.decoder, 24), (args.plume, 600)]:
        print(json.dumps(exercise(source, step, args.reader == 'after')), flush=True)
