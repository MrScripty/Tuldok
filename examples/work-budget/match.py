"""Plan three CPU pilots, then vary their lengths and check the resulting runs."""
import argparse
import json
from pathlib import Path
import shutil

from tuldok_project import v1


PILOTS = [('base', 160, 8, 96), ('wide', 80, 16, 96), ('short', 320, 8, 48)]
CEILING = 60_000_000_000


def confirm(review):
    build, = (row for row in review['plan']['steps'] if row['action'] == 'build')
    print(review['target'], review['device'], review['interpreter'], review['packages'])
    print('Sources', review['sources'], 'Outputs', review['outputs'], 'Local variables', review['variables'])
    print('Command', json.dumps(build['command']))
    print('Limits', review['seconds'], 's and', review['disk_gb'], 'GB')
    return input('Run these working files? [y/N] ').strip().lower() == 'y'


def completed(result):
    if result['state'] != 'succeeded':
        raise SystemExit(f"{result['target']} {result['state']}. {result['problem'] or 'Stopped.'}")
    print('Completed', result['target'], result['run'])
    return result['run']


def save(path, record):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='a new directory for the study and its two reports')
    parser.add_argument('--cpu', required=True, help='absolute path to Python with CPU PyTorch')
    args = parser.parse_args()
    if not Path(args.cpu).is_absolute():
        parser.error('Use an absolute interpreter path.')
    root = args.directory.resolve()
    if root.exists():
        parser.error('Use a new directory to preserve earlier studies.')
    root.mkdir()
    code = root / 'decoder'
    code.mkdir()
    shutil.copyfile(Path(__file__).with_name('fit.py'), code / 'fit.py')
    project = code / 'project'
    env = {'PYTHONPATH': str(Path(v1.__file__).resolve().parents[1])}

    pilots = []
    for name, steps, batch, context in PILOTS:
        command = ['python', 'fit.py', '{output}', '--steps', str(steps), '--batch', str(batch),
                   '--context', str(context), '--precision', 'fp32', '--count-flops']
        pilots.append(completed(v1.trial(project, name, command, outputs={'weights': 'weights.pt'},
                                         interpreter=args.cpu, use=['torch'], seconds=60,
                                         extra_env=env, confirm=confirm)))
    plan = v1.budget(project, pilots, flops=CEILING)
    save(root / 'plan.json', plan)
    print('Saved plan for', plan['target_flops'], 'estimated training FLOPs each, including warmup.')
    observed = []
    for (name, steps, _, _), row in zip(PILOTS, plan['runs'], strict=True):
        observed.append(completed(v1.vary(project, name, name + '-matched',
                                          replace={str(steps): str(row['planned_steps'])},
                                          extra_env=env, confirm=confirm)))
    check = v1.budget(project, pilots, flops=CEILING, verify=observed)
    if check['runs'] != plan['runs']:
        raise SystemExit('The original projections changed. Inspect the recorded runs.')
    save(root / 'verified.json', check)
    print('Verified declared training totals. See', root / 'verified.json')
    for run in check['verified']:
        print(run['reference'], run['window']['steps'], 'timed steps,', run['seconds'], 's')


if __name__ == '__main__':
    main()
