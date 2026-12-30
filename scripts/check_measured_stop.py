"""R21. Test a real requested stop and effective training work against direct CPU PyTorch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import time
from unittest.mock import patch

from scripts import benchmark_research as b1
from tuldok_log import checkpoints
from tuldok_project import builds, work_budget

THRESHOLDS = {'byte-decoder': 26, 'character-flow': 900, 'plume-world': 700}


def observe(flow, future, threshold, *, exclude=None):
    while not future.done():
        for path in (flow.root/'products').glob('*/runs/*/output/trace.jsonl'):
            run = path.parents[1].name
            if run != exclude:
                rows = path.read_bytes().count(b'\n')
                if rows >= threshold:
                    return run, rows
        time.sleep(.01)
    future.result()
    raise ValueError('The trainer finished before the observation.')


def interrupt(flow, threshold):
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(flow.tu, 'build', flow.refs[1], '--yes')
        run, seen = observe(flow, job, threshold)
        start = time.monotonic()
        receipt = json.loads(flow.tu('cancel', run, '--checkpoint', '--json'))
        b1.require(receipt['id'] == run and receipt['checkpoint_requested'], 'Wrong stop request.')
        try:
            job.result()
        except RuntimeError:
            elapsed = time.monotonic() - start
        else:
            raise ValueError('The checkpoint request missed the training loop.')
    parent = json.loads(flow.tu('run', run, '--json'))
    before = Path(parent['directory'])/'output'
    step = (before/'trace.jsonl').read_bytes().count(b'\n')
    item = checkpoints.inspect_checkpoint(before, step)
    b1.require(parent['state'] == 'cancelled' and item.run_id == run and not (before/'model.safetensors').exists()
               and step >= seen and item.window.get('stop_step') == step, 'Expected a verified stop between saves.')
    print('Stopped', run, seen, step, flush=True)
    return item, before, dict(observed=seen, saved=step, request_to_exit=elapsed)


def resume(flow, item, times):
    review = flow.root.parent/'review.json'
    flow.tu('plan', '--continue-at', item.run_id, str(item.step), '--save-review', str(review))
    selection = dict(run=item.run_id, step=item.step, identity=item.identity)
    b1.require(b1.read(review)['continuation'] == selection, 'Different checkpoint selected.')
    with ThreadPoolExecutor(max_workers=1) as pool:
        start = time.monotonic()
        job = pool.submit(flow.tu, 'build', '--review', str(review), '--yes')
        run, rows = observe(flow, job, 1, exclude=item.run_id)
        times.update(launch_to_first_trace=time.monotonic() - start, rows_when_observed=rows)
        job.result()
    flow.tu('build', b1.TARGET, '--yes')
    child = json.loads(flow.tu('run', run, '--json'))
    products = {r['reference']: r for r in json.loads(flow.tu('products', '--json'))}
    counts = json.loads(flow.tu('plan', b1.TARGET, '--json'))['counts']
    b1.require(products[flow.refs[1]]['run_id'] == run and child['continuation'] == selection
               and child['restoration']['status'] == 'confirmed' and child['restoration']['logged_step_gap'] == 0
               and counts['build'] == counts['blocked'] == 0, 'Missing confirmation, lost updates or stale outputs.')
    return run, {stage: Path(products[ref]['directory']) for stage, ref in zip(b1.STAGES, flow.refs, strict=True)}


def compare(root, name, kmnist):
    profile, unit = b1.STUDIES[name]
    source, jobs, design, bench = b1.prepare(root, name, profile, kmnist)
    flow = b1.Workflow(source, 'tuldok', jobs, design, None)
    item, before, times = interrupt(flow, THRESHOLDS[name])
    run, dirs = resume(flow, item, times)
    print('Continued', run, times, flush=True)
    control = b1.Workflow(source, 'direct', jobs, design, None)
    full, _ = control.request('first')
    fingerprint, train = b1.verify_fit(full, jobs, unit)
    trace = (before/'trace.jsonl').read_bytes() + (dirs['fit']/'trace.jsonl').read_bytes()
    b1.require(trace == (full['fit']/'trace.jsonl').read_bytes(), 'Update history differs.')
    for path, digest in fingerprint['weights'].items():
        b1.require(b1.tensors(dirs['fit']/path) == digest, 'Final model differs.')
    for entry in jobs['data']['outputs'].values():
        path = entry['path']
        b1.require(b1.file_digest(dirs['data']/path) == b1.file_digest(full['data']/path), 'Dataset differs.')
    scores = b1.verify_results(full['evaluate'], bench, design['metric'], 1)
    b1.require(b1.verify_results(dirs['evaluate'], bench, design['metric'], 1) == scores, 'Evaluation differs.')
    cfg = jobs['fit']['settings']
    arm = next(a for a in design['arms'] if not a['settings'])
    b1.require(train['updates'] == cfg['steps'] + arm['warmup_steps'], 'Unexpected global update count.')
    expected = dict(steps=cfg['steps'], training=dict(
        convention=design['convention'], variant=arm['name'], warmup_steps=arm['warmup_steps'],
        flops_per_step=arm['flops_per_step'], total_flops=str(int(arm['flops_per_step']) * train['updates'])))
    with patch.dict(os.environ, TULDOK_PROJECT_HOME=str(flow.root/'products'), TULDOK_SETTINGS=str(flow.root/'settings.local')):
        with builds.opened(flow.root/'project') as project:
            _, observation = work_budget.matrix_fit(project, flow.refs[1], run, expected, 'effective-updates')
    cost = observation['recovery']
    b1.require(cost['units'] == train['work'] and cost['logged_step_gap'] == 0
               and [a['run'] for a in cost['attempts']] == [item.run_id, run], 'Effective work differs.')
    return dict(study=name, revision=flow.revision, times=times, effective=cost, parameters=train['parameters'],
                validation=scores, direct=fingerprint)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', choices=THRESHOLDS)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--kmnist', type=Path)
    args = parser.parse_args()
    if args.study == 'character-flow' and not args.kmnist:
        parser.error('Supply --kmnist with the local data cache.')
    dest = args.destination.resolve()
    b1.require(os.environ.get('TULDOK_DATABASE_URL') and not dest.is_relative_to(b1.ROOT)
               and not any((p/'.git').exists() for p in dest.parents), 'Use isolated storage outside Git.')
    dest.mkdir(mode=0o700)
    b1.write(dest/'report.json', compare(dest, args.study, args.kmnist.resolve() if args.kmnist else None))
