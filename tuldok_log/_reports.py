"""Publish one complete private measurement without replacing another writer."""
import json
import os
import tempfile


def publish(variable, report):
    path = os.environ.get(variable)
    if not path:
        return
    fd, temporary = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.measure-')
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as handle:
            json.dump(report, handle, allow_nan=False, separators=(',', ':'))
        os.link(temporary, path)
    finally:
        os.unlink(temporary)
