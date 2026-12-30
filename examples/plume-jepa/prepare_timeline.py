"""Create a new command-timeline study downstream of the W66 teacher starts."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import uuid

from prepare_teacher import HERE, save
from prepare_teacher_start import prepare as starts

REVISIONS = {True: '05fc4ee193c58c2527e29d44b19d48778e7b74f7', False: '593e6c6745a3ce618db173b1aa73dc7898075513'}


def prepare(root, quick=False, bundle=None):
    if root.exists():
        raise ValueError('Choose a new checkout.')
    if bundle:
        subprocess.run(['git', 'clone', '-q', '-b', 'teacher-start', bundle, root], check=True)
        if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip() != REVISIONS[quick]:
            raise ValueError('Choose the matching W66 teacher-start archive.')
        subprocess.run(['git', 'remote', 'remove', 'origin'], cwd=root, check=True)
    else:
        starts(root, quick)
        subprocess.run(['git', 'add', 'code', 'project'], cwd=root, check=True)
        subprocess.run(['git', 'commit', '-qm', 'Generate the matched teacher-start grid'], cwd=root, check=True)
    subprocess.run(['git', 'switch', '-qc', 'command-timeline'], cwd=root, check=True)
    project = root/'project'
    path = project/'tuldok.json'
    name = 'JEPA command timeline pilot' if quick else 'JEPA · When does steering diverge?'
    save(path, dict(json.loads(path.read_bytes()), name=name, id=uuid.uuid4().hex))
    sources = ['command_timeline.py', 'command_access.py', 'fit_readouts.py', 'jepa.py', 'simulate.py']
    for filename in sources[:-1]:
        shutil.copyfile(HERE/filename, root/'code'/filename)
    for path in (project/'recipes').glob('*.json'):
        recipe = json.loads(path.read_bytes())
        run = recipe['run']
        run['sources'] = [*sources, 'tuldok_log']
        run['command'][1:2] = ['command_timeline.py', 'train']
        run['outputs']['timeline'] = dict(path='timeline.safetensors', role='weights')
        save(path, recipe)
    path = project/'benchmarks/test.json'
    benchmark = json.loads(path.read_bytes())
    for subject in benchmark['subjects']:
        subject['argument'] = '{recipe}/timeline.safetensors'
    run = benchmark['run']
    run['command'][1:3] = ['command_timeline.py', 'score']
    run['sources'] = sources
    run['outputs']['fields']['path'] = 'errors.npz'
    metrics = [dict(id=key+'_'+source, title=f'Sharp {label} · {source} error', better='lower')
               for key, label in [('field', 'density'), ('raw', 'edge magnitude')] for source in ('pooled', 'forecast')]
    save(path, dict(benchmark, title='Steering by training update', metrics=metrics,
                    summary=dict(group_by=['future', 'update'])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--bundle', type=Path, help='Trusted W66 teacher-start project bundle')
    parser.add_argument('--quick', action='store_true')
    prepare(**vars(parser.parse_args()))
