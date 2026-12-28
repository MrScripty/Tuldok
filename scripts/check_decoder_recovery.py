"""Compare two trusted local byte-decoder projects after one interrupted and continued fit. No trainer launches."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_recovery as recovery, benchmark_research as study  # noqa: E402
from tuldok_log import checkpoints  # noqa: E402

DATA, FIT, EVAL = 'datasets/python', 'recipes/decoder', 'benchmarks/validation'
require = study.require


def records(project, home):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='', PYTHONPATH=str(study.ROOT))
    if home:
        env['TULDOK_PROJECT_HOME'] = str(home.resolve())

    def query(command, *args):
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', command, project.resolve(), *args, '--json'],
                                cwd=study.ROOT, env=env, capture_output=True, text=True, timeout=60)
        require(result.returncode == 0, f'{command} failed for {project}. {result.stderr.strip()}')
        return json.loads(result.stdout)

    products = query('products')
    runs = {}
    for ref in (DATA, FIT, EVAL):
        ids = [p['run_id'] for p in products if p['reference'] == ref]
        require(len(ids) == 1, f'Expected one current {ref} product in {project}.')
        runs[ref] = query('run', ids[0])
    if selection := runs[FIT].get('continuation'):
        runs['parent'] = query('run', selection['run'])
    return runs


def check_links(runs):
    data, fit, evaluation = (runs[key] for key in (DATA, FIT, EVAL))
    for key in (DATA, FIT, EVAL):
        row = runs[key]
        require(row['reference'] == key and row['state'] == 'succeeded' and not row['scratch']
                and row['product'] and row['product']['current'], f'Expected a successful committed {key} product.')
    require(fit['inputs']['data']['run_id'] == evaluation['inputs']['data']['run_id'] == data['id']
            and fit['inputs']['data']['output'] == 'train' and evaluation['inputs']['data']['output'] == 'validation'
            and evaluation['inputs']['{recipe}']['run_id'] == fit['id'], 'Validation used different products.')


def outputs(runs):
    data, fit, evaluation = (Path(runs[key]['product']['directory']) for key in (DATA, FIT, EVAL))
    values = study.read(evaluation / 'results.json')['values']
    require(len(values) == len({row['case'] for row in values}) == 32 and
            all(row['metric'] == 'nll' and math.isfinite(row['value']) for row in values), 'Invalid validation panel.')
    sample = study.read(evaluation / 'sample.json')
    # A generated end-of-sequence token can stop decoding before the byte limit.
    require(sample['seed'] == 23 and len(bytes.fromhex(sample['hex'])) <= 32, 'Invalid generated sample.')
    return dict(inputs={p: study.file_digest(data / p) for p in ('train.bin', 'validation.npz', 'test.npz')},
                weights=study.tensors(fit / 'model.safetensors'), metrics=study.digest(values),
                sample=study.file_digest(evaluation / 'sample.json'))


def compare(control, resumed, schedule):
    check_links(control)
    check_links(resumed)
    original, child = control[FIT], resumed[FIT]
    require(not original.get('continuation') and child.get('continuation'), 'Expected a control and a continuation.')
    parent = resumed['parent']
    require(parent['state'] == 'cancelled' and not parent['scratch'] and not parent['product']
            and parent['reference'] == FIT and not parent.get('continuation')
            and parent['inputs'] == child['inputs'], 'Expected a cancelled parent on the same data.')
    require(original['settings'] == parent['settings'] == child['settings']
            and original['definition'] == parent['definition'] == child['definition'], 'Different training recipes.')
    base, after = (Path(row['product']['directory']) for row in (original, child))
    before = Path(parent['directory']) / 'output'
    saved = checkpoints.inspect_checkpoint(before, schedule.checkpoint)
    reference = checkpoints.inspect_checkpoint(base, schedule.checkpoint)
    require(saved.run_id == parent['id'] and reference.run_id == original['id']
            and saved.compatibility == reference.compatibility and saved.sha256 == reference.sha256
            and child['continuation'] == dict(run=parent['id'], identity=saved.identity, step=schedule.checkpoint),
            'Checkpoint or continuation mismatch.')
    for path, item in ((before, saved), (base, reference)):
        with checkpoints.open_checkpoint(path, item.step, identity=item.identity, compatibility=item.compatibility):
            pass  # Verify the receipt and payload without deserializing trainer state.
    settings = json.loads(original['settings'])
    require(settings['steps'] + 2 == schedule.total and study.read(base / 'fit.json')['start_step'] == 0,
            'Wrong control length or initial step.')
    baseline = recovery.trace(base)
    for row in baseline:
        require(len(row['offsets']) == settings['batch']
                and all(type(offset) is int and offset >= 0 for offset in row['offsets'])
                and all(math.isfinite(row[key]) for key in ('loss', 'lr', 'grad')),
                'Missing offsets or invalid training metrics.')
    updates = recovery.verify_trace(baseline, recovery.trace(before), recovery.trace(after), schedule=schedule)
    restoration = child['restoration']
    require(restoration['status'] == 'confirmed' and restoration['logged_step_gap'] == updates['repeated']
            and restoration['last_logged_step'] == updates['interrupted'] and restoration['checkpoint_bytes'] == saved.size
            and study.read(after / 'fit.json')['start_step'] == saved.step, 'Wrong recovery report.')
    actual = outputs(resumed)
    for key, value in outputs(control).items():
        require(actual[key] == value, f'Recovered {key} differ from the control.')
    return dict(updates=updates, restoration=restoration, checkpoint_sha256=saved.sha256, **actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control', type=Path)
    parser.add_argument('resumed', type=Path)
    parser.add_argument('--control-home', type=Path)
    parser.add_argument('--resumed-home', type=Path)
    parser.add_argument('--checkpoint', required=True, type=int)
    parser.add_argument('--cancel-after', required=True, type=int)
    parser.add_argument('--total', required=True, type=int)
    args = parser.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    try:
        from safetensors import SafetensorError
        import torch  # noqa: F401
    except ImportError:
        parser.error('Install PyTorch and SafeTensors in the checking interpreter.')
    try:
        schedule = recovery.Schedule(args.checkpoint, args.cancel_after, args.total)
        result = compare(records(args.control, args.control_home), records(args.resumed, args.resumed_home), schedule)
    except (ValueError, KeyError, OSError, TypeError, SafetensorError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
    print(json.dumps(result, allow_nan=False, indent=2))


if __name__ == '__main__':
    main()
