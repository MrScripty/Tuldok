"""Run the first CPU arm directly from a trusted study checkout, outside the Tuldok runner."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def direct(project, destination):
    code = project / 'code'
    recipe = json.loads((project / 'project/recipes/span-full-s17.json').read_bytes())
    cfg = recipe['run']['settings']
    if cfg['device'] != 'cpu' or not metadata.version('torch').endswith('+cpu'):
        raise ValueError('Use a CPU study with CPU-only torch.')
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='', OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    destination.mkdir()
    settings = destination / 'settings.json'
    settings.write_text(json.dumps(cfg))
    data, fit = destination / 'data', destination / 'fit'

    def run(script, *args):
        threads = str(cfg['threads']) if script == 'train.py' else '4'
        env.update(MKL_NUM_THREADS=threads, OMP_NUM_THREADS=threads)
        start = time.perf_counter()
        subprocess.run([sys.executable, script, *args], cwd=code, env=env, check=True, timeout=600)
        return time.perf_counter() - start

    setup = run('corpus.py', 'manifest.json', data)
    train = run('train.py', data / 'train.bin', settings, fit, '--bare')
    evaluate = run('evaluate.py', '--trace', data / 'validation.npz', fit / 'model.safetensors', 'span-full-s17',
                   'span-validation', fit)
    times = dict(data_seconds=setup, training_seconds=train, evaluation_seconds=evaluate)
    (destination / 'durations.json').write_text(json.dumps(times, indent=2))
    print(times)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    direct(args.project.resolve(), args.destination.resolve())
