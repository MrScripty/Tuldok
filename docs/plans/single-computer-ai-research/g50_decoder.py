"""Measure paired decoder trials and check that profiling preserves both weight files."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from tuldok_project import builds, store, v1

SHAPES = [('base', 8, 96), ('wide', 16, 96), ('short', 8, 48)]
SOURCE = 'examples/work-budget/fit.py'


def approve(request):
    print(request['target'], request['device'], request['plan']['steps'][-1]['command'], flush=True)
    return input('Run these working files? [y/N] ').strip().lower() == 'y'


def trial(project, name, batch, length, control=False):
    command = ['python', 'control.py' if control else 'fit.py', '{output}', '--steps', '120',
               '--batch', str(batch), '--context', str(length), '--scheduled', '--count-flops']
    result = v1.trial(project, name, command, outputs={'weights': 'weights.pt'}, confirm=approve,
                      extra_env={'PYTHONPATH': str(Path(v1.__file__).resolve().parents[1])},
                      interpreter=sys.executable, use=['torch'], seconds=90)
    if result['state'] != 'succeeded':
        raise RuntimeError(result['problem'])
    run = result['run']
    with store.open_project(project) as db:
        record = builds.run_details(db, run)
        folder = Path(record['product']['directory'])
        hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.glob('*.pt')}
    assert set(hashes) == {'snapshot-00000100.pt', 'weights.pt'}
    return dict(row=v1.budget(project, [run], units=batch * length * 120)['runs'][0], files=hashes)


def parts(row):
    window = row['window']
    assert window['steps'] == 120 and window['training']['warmup_steps'] == 5
    assert window['units'] == 120 * window['context_length'] * window['batch_size']
    assert {k: v['count'] for k, v in window['phases'].items()} == {'snapshot': 1, 'validation': 3}
    result = dict(window=window['elapsed_ns'])
    if 'overhead' in row:
        profile = row['overhead']
        assert profile['rounding_ns'] == 0
        result.update(profile['sections_ns'], unassigned=profile['unassigned_ns'])
    else:
        result.update(outside=round(row['outside_seconds'] * 1e9))
    assert sum(result.values()) == round(row['seconds'] * 1e9)
    return result


def check(results):
    rows = results['trials']
    for name, _, _ in SHAPES:
        run, repeat = rows[name], rows[name + '-repeat']
        assert run['files'] == repeat['files']
        assert run['row']['window']['training'] == repeat['row']['window']['training']
        first, second = parts(run['row']), parts(repeat['row'])
        delta = {k: v - second[k] for k, v in first.items()}
        comparison = results['checks'][name]
        assert comparison['runs'] == [run['row']]
        actual = comparison['actual']
        assert actual['overhead'] == repeat['row']['overhead']
        assert sum(delta.values()) == round(actual['time_error_seconds'] * 1e9)
        assert sum(delta.values()) - delta['window'] == round(actual['outside_error_seconds'] * 1e9)
        print(name, 'first minus repeat in ns', delta)
    for name in ('before', 'after'):
        assert rows[name]['files'] == rows['base']['files']
        assert rows[name]['row']['window']['training'] == rows['base']['row']['window']['training']
        assert 'outside' in parts(rows[name]['row'])


def measure(root):
    code = root / 'decoder'
    code.mkdir(parents=True)
    shutil.copyfile(SOURCE, code / 'fit.py')
    (code / 'control.py').write_bytes(subprocess.check_output(['git', 'show', '8b35e07e:' + SOURCE]))
    project = code / 'project'
    results = dict(trials={}, checks={})
    rows = results['trials']
    for name, batch, length in [('before', 8, 96), *SHAPES,
                                *((n + '-repeat', b, t) for n, b, t in reversed(SHAPES)), ('after', 8, 96)]:
        rows[name] = trial(project, name, batch, length, name in ('before', 'after'))
        (root / (name + '.json')).write_text(json.dumps(rows[name], indent=2) + '\n')
    for name, _, _ in SHAPES:
        results['checks'][name] = v1.budget(project, [rows[name]['row']['run']],
                                            actual=rows[name + '-repeat']['row']['run'])
    (root / 'results.json').write_text(json.dumps(results, indent=2, allow_nan=False) + '\n')
    check(results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('path', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        check(json.loads(args.path.read_bytes()))
    else:
        measure(args.path.resolve())
