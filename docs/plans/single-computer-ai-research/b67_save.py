"""Recreate private B33 plume checkpoints on verified local inputs."""
from importlib.metadata import version
from pathlib import Path
import sys

from scripts import benchmark_restarts as b

BASE = b.base
REFERENCE = Path(__file__).with_name('b33-restarts.json')


def check(root):
    expected = BASE.read(REFERENCE)['plume-world']
    spec = BASE.read(root/'spec.json')
    BASE.require(root.name == 'plume-world' and spec == dict(data='train.npz', settings=expected['settings']),
                 'Supply a trusted copy of the B33 plume-world directory.')
    BASE.require(BASE.file_digest(root/'template/code/train.py') == expected['trainer']
                 and BASE.file_digest(root/'data/train.npz') == expected['data'], 'Input mismatch.')
    BASE.require(all(version(key) == value for key, value in expected['versions'].items()), 'Package mismatch.')
    control = BASE.read(root/'control.json')
    BASE.require(BASE.digest(control['trace']) == expected['trace'] and control['state'] == expected['control'],
                 'Control mismatch.')
    return control


def save(root, target):
    control = check(root)
    target.mkdir()
    for engine in b.ENGINES:
        folder = target/engine
        folder.mkdir()
        result = b.execute(root, folder, engine, 'save')
        BASE.require(result['trace'] == control['trace'][:602], 'Interrupted trace diverged.')
        print(engine, len(result['trace']), result['bytes'], flush=True)


if __name__ == '__main__':
    save(*(Path(p).resolve() for p in sys.argv[1:]))
