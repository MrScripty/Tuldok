"""Append to a private decoder checkpoint as its saved product is being verified."""
from importlib import util
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import m15_drift
from tuldok_project import inside_weights, integrity, saved_products, v1


def answer(root):
    return v1.compare_saved_weights(root, 'recipes/local', m15_drift.FILE,
                                    'recipes/decoder', m15_drift.FILE, engine='numpy')


def change(reader, root, expected):
    target = root/m15_drift.LOCAL/'checkpoints-v1/step-16/state'
    stamp = target.stat()
    digest = reader._stream_digest
    offsets = []
    extra = b'x' * (8 << 20)

    def observe(stream, identity, **kwargs):
        fd = stream.fileno()
        if identity[:2] != (stamp.st_dev, stamp.st_ino):
            return digest(stream, identity, **kwargs)
        if not offsets:
            # Append immediately after the initial descriptor check.
            stat = os.fstat

            def append(descriptor):
                info = stat(descriptor)
                if descriptor == fd and info.st_size == stamp.st_size:
                    with target.open('ab') as dest:
                        dest.write(extra)
                return info

            try:
                with patch.object(os, 'fstat', append):
                    return digest(stream, identity, **kwargs)
            finally:
                offsets.append(os.lseek(fd, 0, os.SEEK_CUR))
        try:
            return digest(stream, identity, **kwargs)
        finally:
            offsets.append(os.lseek(fd, 0, os.SEEK_CUR))

    reader._files.close()
    with patch.object(reader, '_stream_digest', observe), patch.object(saved_products, 'integrity', reader), \
            patch.object(inside_weights, 'scan_weights', side_effect=AssertionError('Invalid scan started')):
        try:
            answer(root)
        except v1.Error as exc:
            refusal = exc.code
        else:
            raise AssertionError('Accepted changed checkpoint')
    if not offsets or target.stat().st_size != stamp.st_size + len(extra):
        raise AssertionError('Append was not exercised.')
    with target.open('r+b') as stream:
        stream.truncate(stamp.st_size)
    with patch.object(saved_products, 'integrity', reader):
        repaired = answer(root)
    if repaired != expected:
        raise AssertionError('Different answer after restoring bytes.')
    return dict(initial=stamp.st_size, appended=len(extra), offsets=offsets, refusal=refusal)


if __name__ == '__main__':
    spec = util.spec_from_file_location('tuldok_project.prior', sys.argv[2])
    old = util.module_from_spec(spec)
    spec.loader.exec_module(old)
    with TemporaryDirectory() as temp:
        copy = Path(temp)/'outputs'
        shutil.copytree(sys.argv[1], copy)
        result = answer(copy)
        first = None
        for name, module in [('prior', old), ('candidate', integrity)]:
            record = change(module, copy, result)
            print(json.dumps(dict(reader=name, **record)), flush=True)
            if first is None:
                first = record['offsets'][0]
            wanted = [first]
            if name == 'prior':
                wanted.append(record['initial'] + record['appended'])
            if record['refusal'] != 'invalid' or record['offsets'] != wanted:
                raise AssertionError('Unexpected refusal or read lengths.')
