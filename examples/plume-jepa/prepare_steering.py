"""W57. Make a new project from a trusted W55 checkout with the 36 frozen probes."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS


def prepare(previous, root):
    frozen = previous/'code/frozen'
    panel = json.loads((frozen/'panels.json').read_bytes())
    if panel['seeds'] != {k: list(v) for k, v in COHORTS.items()}:
        raise ValueError('Expected the original six and twelve fit pairs.')
    root.mkdir()
    code, project = root/'code', root/'project'
    target = code/'frozen'
    target.mkdir(parents=True)
    for cohort, seeds in COHORTS.items():
        shutil.copyfile(frozen/f'{cohort}-products.json', target/f'{cohort}-products.json')
        for seed in seeds:
            for arm in ('direct', 'jepa'):
                name = f'{cohort}-{seed}-{arm}.safetensors'
                shutil.copyfile(frozen/name, target/name)
    shutil.copyfile(frozen/'panels.json', target/'panels.json')
    for source in (SIMULATOR/'simulate.py', HERE/'jepa.py', HERE/'steering_fields.py', HERE/'steering_scores.py'):
        shutil.copyfile(source, code/source.name)
    v1.initialize(project, 'JEPA · Does steering explain the readout reversal?', code_root='../code')
    (project/'notes').mkdir(exist_ok=True)
    shutil.copyfile(HERE.parents[1]/'docs/plans/single-computer-ai-research/w57-steering.md',
                    project/'notes/protocol.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    for name, title, script, source, files, outputs in [
            ('predict', 'Predict opposing commands and the background flow', 'steering_fields.py', 'frozen',
             ['frozen', 'jepa.py', 'simulate.py'], dict(fields='forecasts.npz')),
            ('exchange', 'Exchange background and steering between models', 'steering_scores.py', '{inputs.fields}',
             [], dict(errors='errors.npz', summary='summary.csv', fits='fits.csv'))]:
        run = dict(environment='environments/cpu', command=['python', script, source, '{output}'],
                   sources=[script, *files], env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   resources=dict(cpu_threads=1, wall_hours=.1, disk_gb=.5),
                   outputs={key: dict(path=path, role='file') for key, path in outputs.items()})
        if name == 'exchange':
            run['inputs'] = {'fields': {'from': 'steps/predict', 'output': 'fields'}}
        write(project/f'steps/{name}.json', dict(format='tuldok_definition_v1', kind='step', title=title, run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    prepare(args.previous, args.root)
