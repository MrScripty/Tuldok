"""Train and evaluate the trusted prepared modules directly with one CPU thread."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def direct(root, out):
    out.mkdir()
    times = {}
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')

    def invoke(*args):
        start = time.perf_counter()
        subprocess.run([sys.executable, *args], cwd=root / 'code', env=env, timeout=300, check=True)
        return time.perf_counter()-start

    def fit(name):
        if name in times:
            return
        recipe = json.loads((root / 'project/recipes' / (name+'.json')).read_bytes())['run']
        cfg = recipe['settings']
        settings = out / (name+'.json')
        settings.write_text(json.dumps(cfg))
        options = []
        if 'inputs' in recipe:
            parent = recipe['inputs']['base']['from'].split('/')[1]
            fit(parent)
            options = ['--base', out / parent / 'model.safetensors']
        folder = out / name
        train = invoke('train.py', settings, folder, '--bare', *options)
        score = invoke('score.py', cfg['module'], folder / 'model.safetensors', name, cfg['task'], folder)
        times[name] = dict(train=train, score=score)
        print(name, times[name], flush=True)

    for file in sorted((root / 'project/recipes').glob('*.json')):
        fit(file.stem)
    (out / 'times.json').write_text(json.dumps(times, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    direct(args.study.resolve(), args.destination.resolve())
