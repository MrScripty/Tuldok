#!/usr/bin/python3 -I
"""CPU-only substitute for a CUDA interpreter in isolated project tests."""
import fcntl
import json
import os
import pathlib
import sys
root = pathlib.Path(__file__).parent
if sys.argv[1] == '-I':
    request = json.loads(sys.argv[-1])
    report = dict(python='3.12.1', executable=sys.executable,
                  packages={name: '2.5.1' for name in request['packages']})
    if request['device'] == 'cuda':
        assert os.environ['CUDA_VISIBLE_DEVICES'] == 'fixture-only'
        occupied = False
        with (root / 'private' / 'gpu.lock').open('a') as slot:
            try:
                fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                occupied = True
        with (root / 'checks').open('a') as log:
            print('reserved' if occupied else 'free', file=log)
        ready = not (root / 'unavailable').exists()
        model = 'Replacement GPU' if (root / 'changed').exists() else 'Fixture GPU'
        report['cuda'] = dict(available=ready, device=model, version='fixture', driver=None, error=None)
        if 'jax' in report['packages'] and 'torch' not in report['packages']:
            assert os.environ['JAX_PLATFORMS'] == 'cuda'
            assert os.environ['XLA_PYTHON_CLIENT_PREALLOCATE'] == 'false'
            report['cuda']['backend'] = 'jax'
    print(json.dumps(report))
else:
    assert os.environ['CUDA_VISIBLE_DEVICES'] == 'fixture-only'
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    (root / 'started').touch()
    os.execv(sys.executable, [sys.executable, '-I', *sys.argv[1:]])
