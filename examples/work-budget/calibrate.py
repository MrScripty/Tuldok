"""Compare short and longer CPU pilots against four fresh held-out runs."""
import argparse
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import shutil
from statistics import median
import sys
import time

from tuldok_project import v1

ROUNDS = 4
SHORT, LONG, TARGET = 160, 640, 1600
TOKENS = TARGET * 8 * 96
STRATEGIES = ('first_short', 'short_median', 'long_median')


def save(path, data):
    with path.open('x', encoding='utf-8') as file:
        json.dump(data, file, allow_nan=False, indent=2)
        file.write('\n')


def cpu_pressure():
    """Linux system-wide microseconds during which at least one task waited for a CPU."""
    try:
        for line in Path('/proc/pressure/cpu').read_text().splitlines():
            if line.startswith('some '):
                return int(line.split('total=')[1])
    except (OSError, ValueError, IndexError):
        pass
    return None


def trial(project, name, steps):
    def approve(review):
        return (review['target'] == 'steps/' + name and review['device'] == 'cpu'
                and review['seconds'] == 60 and review['interpreter'] == sys.executable)

    before = cpu_pressure()
    started = time.monotonic_ns()
    result = v1.trial(project, name, ['python', 'fit.py', '{output}', '--steps', str(steps),
                                      '--batch', '8', '--context', '96', '--precision', 'fp32'],
                      outputs={'weights': 'weights.pt'}, interpreter=sys.executable,
                      use=['torch'], device='cpu', seconds=60,
                      extra_env={'PYTHONPATH': str(Path(v1.__file__).resolve().parents[1])}, confirm=approve)
    elapsed = time.monotonic_ns() - started
    after = cpu_pressure()
    if result['state'] != 'succeeded':
        raise SystemExit(f"{name} {result['state']}. {result['problem'] or 'Stopped.'}")
    pressure = None if before is None or after is None or after < before else after - before
    print(name, result['run'], flush=True)
    return dict(run=result['run'], steps=steps, trial_ns=elapsed, host_stall_us=pressure)


def run_round(root, number):
    project = root / 'decoder' / 'project'
    order = (SHORT, LONG) if number % 2 else (LONG, SHORT)
    pilots = [trial(project, f'r{number}-pilot-{i}', steps) for i, steps in enumerate(order * 3, 1)]
    short = [p['run'] for p in pilots if p['steps'] == SHORT]
    long = [p['run'] for p in pilots if p['steps'] == LONG]
    groups = dict(first_short=short[:1], short_median=short, long_median=long)

    def forecast(actual=None):
        return {name: v1.budget(project, ids, hours=1, units=TOKENS, actual=actual, repeats=len(ids) > 1)
                for name, ids in groups.items()}

    original = forecast()
    path = root / f'forecast-{number}.json'
    save(path, original)
    observed = trial(project, f'r{number}-observed', TARGET)
    checked = forecast(observed['run'])
    if json.loads(path.read_bytes()) != original:
        raise ValueError('Saved predictions changed during the trial.')
    results = {}
    for name, check in checked.items():
        actual = check['actual']
        if dict(check, actual=None) != original[name] or actual['run'] != observed['run']:
            raise ValueError('Observed check no longer matches the saved forecast.')
        results[name] = dict(pilot_seconds=sum(p['seconds'] for p in check['runs']), **actual)
    held_out, = v1.budget(project, [observed['run']])['runs']
    record = dict(number=number, order=pilots + [observed], forecasts=original,
                  observed=held_out, results=results)
    save(root / f'checked-{number}.json', record)
    return record


def summarize(rounds):
    if len(rounds) != ROUNDS:
        raise ValueError('Require all four rounds.')
    summary = {}
    for name in STRATEGIES:
        rows = [r['results'][name] for r in rounds]
        errors = [abs(row['time_error_fraction']) for row in rows]
        sizes = [abs(row['fixed_output_error_bytes']) / row['output_bytes'] for row in rows]
        summary[name] = dict(median_absolute_fraction=median(errors), max_absolute_fraction=max(errors),
                             time_pass=max(errors) < 0.30, storage_pass=max(sizes) < 0.10,
                             pilot_seconds=sum(row['pilot_seconds'] for row in rows))
    longer = summary['long_median']
    recommend = longer['time_pass'] and longer['storage_pass'] and all(
        longer['median_absolute_fraction'] < summary[key]['median_absolute_fraction']
        for key in ('first_short', 'short_median'))
    return dict(strategies=summary, longer_met_criteria=recommend)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--run', action='store_true', required=True,
                        help='run 28 sequential CPU trials, each limited to 60 seconds')
    args = parser.parse_args()
    version = metadata.version('torch')
    if not version.endswith('+cpu'):
        parser.error('Use an interpreter with CPU-only PyTorch.')
    os.environ.update(CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    root = args.directory.resolve()
    if root.exists():
        parser.error('Use a new directory to preserve previous observations.')
    root.mkdir()
    code = root / 'decoder'
    code.mkdir()
    trainer = code / 'fit.py'
    shutil.copyfile(Path(__file__).with_name('fit.py'), trainer)
    protocol = dict(python=platform.python_version(), torch=version, short=SHORT, long=LONG, target=TARGET,
                    rounds=ROUNDS, trainer_sha256=hashlib.sha256(trainer.read_bytes()).hexdigest())
    save(root / 'protocol.json', protocol)
    rounds = [run_round(root, n) for n in range(1, ROUNDS + 1)]
    report = dict(protocol=protocol, rounds=rounds, summary=summarize(rounds))
    save(root / 'calibration.json', report)
    print(json.dumps(report['summary'], indent=2))


if __name__ == '__main__':
    main()
