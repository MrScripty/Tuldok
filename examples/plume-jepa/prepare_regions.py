"""Prepare the response-region diagnostic from the original W17 and W19 exports."""
import argparse
import json
from pathlib import Path

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS, products


def copy(source, dest):
    with dest.open('xb') as out:
        out.write(source.read_bytes())


def prepare(six, twelve, root, extend=False):
    project, code = root/'project', root/'code'
    sources = {'simulate.py': SIMULATOR/'simulate.py', 'jepa.py': HERE/'jepa.py'}
    for cohort, folder in [('six', six), ('twelve', twelve)]:
        runs = products(folder)
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                name = f'original/{cohort}-{arm}-{seed}.safetensors'
                sources[name] = runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors'
    if extend:
        if json.loads((project/'tuldok.json').read_bytes())['code_root'] != '../code':
            raise ValueError('Use a trusted clone of the steering study.')
        for name, path in sources.items():
            if path.read_bytes() != (code/name).read_bytes():
                raise ValueError(f'Unexpected input {name}.')
    else:
        root.mkdir()
        v1.initialize(project, 'Where do the two predicted futures differ?', code_root='../code')
        (code/'original').mkdir(parents=True)
        for name, path in sources.items():
            copy(path, code/name)
        write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
              title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))

    repo = HERE.parents[1]
    (project/'notes').mkdir(exist_ok=True)
    copy(repo/'docs/plans/single-computer-ai-research/w44-response-regions.md', project/'notes/regions.md')
    copy(repo/'tuldok_log/probes.py', code/'region_probes.py')
    copy(HERE/'response_regions.py', code/'response_regions.py')
    step = dict(command=['python', 'response_regions.py', '{output}'], environment='environments/cpu',
                sources=['response_regions.py', 'jepa.py', 'simulate.py', 'original', 'region_probes.py'],
                outputs=dict(scores=dict(path='regions.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=.2, disk_gb=.15))
    write(project/'steps/regions.json', dict(format='tuldok_definition_v1', kind='step',
          title='Locate errors in the response to opposite commands', run=step))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('six', 'twelve', 'destination'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--extend', action='store_true', help='extend a trusted local steering study clone')
    args = parser.parse_args()
    prepare(args.six, args.twelve, args.destination, args.extend)
