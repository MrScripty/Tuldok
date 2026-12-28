"""Forecast a 96-update CPU decoder from a 48-update run with rotating checkpoints."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_research as b1  # noqa: E402
from tuldok_log import checkpoints  # noqa: E402

BASELINE = b1.ROOT / 'docs/plans/single-computer-ai-research/b1-cpu.json'
STEPS = 94  # 96 optimizer updates including two warmups


def sources(template):
    return b1.digest({str(p.relative_to(template)): b1.file_digest(p)
                      for p in (template / 'code').rglob('*') if p.is_file()})


def fingerprint(dirs, jobs, bench, design):
    result, _ = b1.verify_fit(dirs, jobs, 'tokens')
    result.update(b1.verify_results(dirs['evaluate'], bench, design['metric'], 1))
    return result


def verify_snapshot(folder, expected):
    fit = b1.read(folder / 'fit.json')
    phase = fit['window']['phases']['checkpoint']
    last, = checkpoints.discover(folder)
    b1.require(fit['parameters'] == 50563072 and [s['step'] for s in fit['snapshots']] == expected,
               'Unexpected model or save steps.')
    b1.require(last.step == expected[-1] and last.sha256 == b1.file_digest(folder / last.path)
               and last.size == phase['retained_bytes'] and phase['count'] == len(expected)
               and phase['keep_last'] == 1 and phase['offset'] == 2 and phase['skip_last'],
               'Live state or phase accounting differs from the recorded policy.')
    return dict(live_step=last.step, payload_bytes=last.size, sha256=last.sha256, saves=fit['snapshots'])


def compare(root):
    template, jobs, design, bench = b1.prepare(root, 'byte-decoder', 'reference', None)
    settings = jobs['fit']['settings']
    baseline = b1.read(BASELINE)['studies']['byte-decoder']
    b1.require(settings == baseline['settings'] and settings['threads'] == 1, 'Expected original CPU settings.')
    direct = b1.Workflow(template, 'direct', jobs, design, None)
    managed = b1.Workflow(template, 'tuldok', jobs, design, None)
    print('Verifying direct control', flush=True)
    dirs, _ = direct.request('first')
    control = fingerprint(dirs, jobs, bench, design)
    ranking = baseline['workflows']['direct']['requests'][0]['ranking']
    b1.require(control == dict(baseline['fingerprint'], checkpoint=control['checkpoint'], cases=ranking),
               'Dataset, weights, update trace or evaluation differs from B1.')
    print('Verifying 48-update managed pilot', flush=True)
    dirs, _ = managed.request('first')
    pilot = fingerprint(dirs, jobs, bench, design)
    b1.require(pilot == control, 'Direct and managed results differ, including the full checkpoint.')
    first = verify_snapshot(dirs['fit'], [24])

    def products():
        return {row['reference']: row for row in json.loads(managed.tu('products', '--json'))}

    data, recipe, _ = managed.refs
    before = products()
    pilot_id = before[recipe]['run_id']
    units = STEPS * settings['batch'] * settings['context']
    args = [pilot_id, '--units', str(units), '--json']
    forecast = json.loads(managed.tu('budget', *args))
    row, = forecast['runs']
    window = row['window']
    counts = row['schedule']['counts']['checkpoint']
    b1.require((counts['target'], counts['target_kept']) == (3, 1), 'Wrong forecast for saves or retention.')
    simple = row['outside_seconds'] + window['elapsed_ns'] * STEPS / window['steps'] / 1e9
    prediction = dict(forecast=forecast, unscheduled_seconds=simple)
    b1.write(root / 'forecast.json', prediction)
    print('Forecast saved. Starting the 96-update observation.', flush=True)
    path = managed.root / 'project' / (recipe + '.json')
    definition = b1.read(path)
    definition['run']['settings']['steps'] = STEPS
    b1.write(path, definition)
    revision = b1.commit(managed.root, 'Extend only the measured update count')
    managed.tu('build', recipe, '--yes')
    after = products()
    observed = after[recipe]
    b1.require(after[data]['run_id'] == before[data]['run_id'] and observed['run_id'] != pilot_id,
               'Expected dataset reuse and a fresh training run.')
    second = verify_snapshot(Path(observed['directory']), [24, 48, 72])
    checked = json.loads(managed.tu('budget', *args, '--actual', observed['run_id']))
    runs = json.loads(managed.tu('runs', '--json'))
    b1.require(len(runs) == 4 and all(r['state'] == 'succeeded' for r in runs)
               and {r['id'] for r in runs} == {r['run_id'] for r in before.values()} | {observed['run_id']}
               and any(r['id'] == observed['run_id'] and r['commit'] == revision for r in runs),
               'Unexpected extra runs or revision.')
    b1.require(prediction == b1.read(root / 'forecast.json') and dict(checked, actual=None) == forecast,
               'Forecast changed after observing the extended run.')
    actual = checked['actual']
    ratio = actual['time_error_seconds'] / actual['seconds']
    size_ratio = actual['scheduled_output_error_bytes'] / actual['output_bytes']
    return dict(protocol='G10', baseline=b1.file_digest(BASELINE), sources=sources(template),
                torch=metadata.version('torch'), settings=settings, control=control, managed=pilot,
                pilot_commit=managed.revision, observed_commit=revision, dataset_run=before[data]['run_id'],
                run_count=len(runs), first=first, second=second, **prediction, actual=actual,
                unscheduled_error_fraction=simple / actual['seconds'] - 1, storage_error_fraction=size_ratio,
                time_pass=abs(ratio) < 0.30, storage_pass=abs(size_ratio) < 0.10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    root = parser.parse_args().destination.resolve()
    b1.require(os.environ.get('TULDOK_DATABASE_URL'), 'Configure a disposable local database.')
    b1.require(metadata.version('torch').endswith('+cpu'), 'Use CPU-only PyTorch.')
    b1.require(not root.is_relative_to(b1.ROOT) and not any((p / '.git').exists() for p in root.parents),
               'Use a new directory outside Git.')
    b1.require(shutil.disk_usage(root.parent).free >= 6 << 30, 'Need at least 6 GiB free.')
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    report = compare(root)
    b1.write(root / 'report.json', report)
    print(report['actual'])


if __name__ == '__main__':
    main()
