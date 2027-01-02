"""Repeat the scheduled CPU decoder comparison in a disposable project."""
import json
from pathlib import Path
import shutil
import sys

from tuldok_project import v1


SHAPES = [('base', 160, 8, 96), ('wide', 120, 16, 96), ('short', 320, 8, 48)]
HOURS = 12 / 3600
CEILING = 6_000_000_000_000


def train(folder, action, *args, **options):
    def review(request):
        build, = [item for item in request['plan']['steps'] if item['action'] == 'build']
        print(request['target'], request['device'], build['command'], flush=True)
        return input('Run these working files? [y/N] ').strip().lower() == 'y'

    env = {'PYTHONPATH': str(Path(v1.__file__).resolve().parents[1])}
    result = action(folder, *args, extra_env=env, confirm=review, **options)
    if result['state'] != 'succeeded':
        raise RuntimeError(result['problem'])
    return result['run']


def measure(root):
    root.mkdir()
    code = root/'decoder'
    code.mkdir()
    shutil.copyfile(Path('examples/work-budget/fit.py'), code/'fit.py')
    project = code/'project'

    def save(name, data):
        with (root/name).open('x') as f:
            json.dump(data, f, indent=2, allow_nan=False)
            f.write('\n')

    pilots = []
    for name, steps, batch, length in SHAPES:
        command = ['python', 'fit.py', '{output}', '--steps', str(steps), '--batch', str(batch),
                   '--context', str(length), '--precision', 'fp32', '--count-flops', '--scheduled']
        pilots.append(train(project, v1.trial, name, command, outputs={'weights': 'weights.pt'},
                            interpreter=sys.executable, use=['torch'], seconds=60))
    first = v1.budget(project, pilots, hours=HOURS, flops=CEILING)
    save('original.json', first)
    if first['matched_capacity']['status'] != 'estimated':
        print('Original plan', first['matched_capacity']['status'])
        return
    compare(project, pilots, first, save)


def follow_up(root):
    """Keep the 12 second refusal. Reuse its exact pilot IDs at 36 seconds."""
    prior = json.loads((root/'original.json').read_bytes())
    if prior['matched_capacity']['status'] != 'insufficient':
        raise RuntimeError('Follow up only on an insufficient original plan.')
    project = root/'decoder/project'
    pilots = [r['run'] for r in prior['runs']]

    def save(name, data):
        with (root/('follow-'+name)).open('x') as f:
            json.dump(data, f, indent=2, allow_nan=False)
            f.write('\n')

    first = v1.budget(project, pilots, hours=36/3600, flops=CEILING)
    save('original.json', first)
    compare(project, pilots, first, save)


def compare(project, pilots, first, save):
    cap = first['matched_capacity']
    if cap['status'] != 'estimated' or cap['unchecked_disk'] or cap['flops'] == first['target_flops']:
        raise RuntimeError('Expected a smaller scheduled plan.')
    args = dict(hours=first['hours'], flops=int(cap['flops']))
    plan = v1.budget(project, pilots, **args)
    save('plan.json', plan)
    observed = []
    for (name, length, _, _), row, limit in zip(SHAPES, plan['runs'], cap['runs'], strict=True):
        assert row['planned_steps'] == limit['planned_steps'] and row['target_fits']
        observed.append(train(project, v1.vary, name, name+'-matched',
                              replace={str(length): str(row['planned_steps'])}))
    checked = v1.budget(project, pilots, **args, verify=observed)
    assert checked['runs'] == plan['runs'] and checked['matched_capacity'] == plan['matched_capacity']
    save('verified.json', checked)
    for item, actual in zip(plan['runs'], checked['verified'], strict=True):
        print(item['planned_steps'], item['target_seconds'], actual['seconds'],
              actual['time_error_fraction'], actual['scheduled_output_error_bytes'])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--follow-up', action='store_true')
    args = parser.parse_args()
    (follow_up if args.follow_up else measure)(args.directory.resolve())
