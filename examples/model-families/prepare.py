"""Prepare an offline CPU study with separate model and evaluation sources."""
import argparse
from importlib import metadata
import json
from pathlib import Path
import re
import shutil
import sys

from tuldok_project import v1

HERE = Path(__file__).resolve().parent


def prepare(root, pilot=False):
    specs = json.loads((HERE / 'families.json').read_bytes())
    packages = {name: metadata.version(name) for name in ('torch', 'numpy', 'safetensors')}
    if not packages['torch'].endswith('+cpu'):
        raise ValueError('Use the CPU-only PyTorch environment.')
    groups = {}
    for task, spec in specs.items():
        if not re.fullmatch('[a-z][a-z0-9-]{0,48}', task) or not re.fullmatch('[a-z][a-z0-9_]{0,31}', spec['module']):
            raise ValueError('Use a short task ID and local Python module name.')
        for suffix in ('.py', '_eval.py'):
            if not (HERE / 'code' / (spec['module'] + suffix)).is_file():
                raise ValueError(f"Add code/{spec['module']}{suffix} for {task}.")
        if spec.get('base') and spec['base'] not in list(specs)[:list(specs).index(task)]:
            raise ValueError('List base tasks before the tasks that use them.')
        groups[task] = groups[spec['base']] if spec.get('base') else task
        if not re.fullmatch('[a-z][a-z0-9_-]*[.][a-z0-9]+', spec['artifact']):
            raise ValueError('Use a plain file name for the evaluation artifact.')
    root.mkdir()
    code, project = root / 'code', root / 'project'
    v1.initialize(project, 'Small research experiments', code_root='../code')
    manifest = project / 'tuldok.json'
    metadata_doc = json.loads(manifest.read_bytes())
    metadata_doc['groups'] = [dict(id=task, title=spec.get('section', spec['title']))
                              for task, spec in specs.items() if not spec.get('base')]
    manifest.write_text(json.dumps(metadata_doc, indent=2) + '\n')
    ignore = shutil.ignore_patterns('__pycache__', '*.pyc')
    shutil.copytree(HERE / 'code', code, ignore=ignore)
    shutil.copytree(HERE.parents[1] / 'tuldok_log', code / 'tuldok_log', ignore=ignore)

    def define(kind, key, title, **fields):
        doc = dict(format='tuldok_definition_v1', kind=kind, title=title, **fields)
        directory = project / (kind + 's')
        directory.mkdir(exist_ok=True)
        with (directory / (key+'.json')).open('x') as stream:
            print(json.dumps(doc, indent=2), file=stream)

    def command(args, module, outputs):
        return dict(command=['python', *args], environment='environments/cpu',
                    sources=[args[0], 'common.py', module + '.py'],
                    env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                    resources=dict(cpu_threads=1, wall_hours=0.0833, disk_gb=0.1),
                    outputs={k: dict(path=p, role=r) for k, (p, r) in outputs.items()})

    define('environment', 'cpu', 'CPU experiments', device='cpu', packages=packages,
           python=f'{sys.version_info.major}.{sys.version_info.minor}')
    for task, spec in specs.items():
        subjects = []
        for seed in [17, 29] if pilot else [17]:
            name = f'{task}-s{seed}'
            module = spec['module']
            fit = command(['train.py', '{settings}', '{output}'], module,
                          dict(model=('model.safetensors', 'weights'), trace=('trace.jsonl', 'log'),
                               report=('fit.json', 'report')))
            fit['sources'].append('tuldok_log')
            fit['settings'] = dict(task=task, module=module, seed=seed, unit=spec['unit'], lr=spec['lr'],
                                   steps=spec['steps'] if pilot else 12, batch=spec['batch'])
            branch = {}
            if spec.get('base'):
                parent = f"recipes/{spec['base']}-s{seed}"
                fit['inputs'] = {'base': {'from': parent, 'output': 'model'}}
                fit['command'].extend(['--base', '{inputs.base}'])
                branch = dict(derived_from=parent, change='refinement')
            label = spec.get('short', task)
            define('recipe', name, f"{spec['title']} · seed {seed}", run=fit, group=groups[task],
                   labels=dict(short=f'{label[:13]} {seed}'), **branch)
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/model.safetensors'))
        score = command(['score.py', spec['module'], '{subject}', '{subject.name}', '{benchmark.name}', '{output}'],
                        spec['module'], dict(results=('results.json', 'results'), artifact=(spec['artifact'], 'file')))
        score['sources'].append(spec['module'] + '_eval.py')
        define('benchmark', task, spec['title'], subjects=subjects, run=score,
               cases=dict(count=spec['cases'], split='test'),
               metrics=[dict(id=m, title=m.replace('_', ' ').capitalize(), better=v) for m, v in spec['metrics'].items()])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    prepare(args.root, args.pilot)
