"""Cancel a private CPU study partway through torch.save and verify explicit recovery."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import shutil

from scripts import benchmark_recovery as recovery, benchmark_research as base
from scripts.benchmark_research import require
from scripts.benchmark_restarts import fingerprint


PAUSE = '''
    class Partial:
        def __init__(self, stream):
            self.stream = stream

        def write(self, data):
            remaining = {pause} - self.stream.tell()
            if len(data) < remaining:
                return self.stream.write(data)
            self.stream.write(data[:remaining])
            self.stream.flush()
            (out / 'paused-save').touch(exist_ok=False)
            time.sleep(45)
            raise TimeoutError('Cancellation missed the partial checkpoint.')

        def flush(self):
            self.stream.flush()

    def scheduled(stream):
        if not resume and fit.step == 2 * cfg['save_every']:
            fit.write(Partial(stream))
        else:
            fit.write(stream)
'''


def prepare(root, study, profile, kmnist, pause):
    template, jobs, design, bench = base.prepare(root, study, profile, kmnist)
    path = template / 'project' / (design['recipe'] + '.json')
    cfg = jobs['fit']['settings']
    cfg['save_every'] //= 2
    total = cfg['steps'] + 2
    require(4 * cfg['save_every'] == total, 'Expected a checkpoint every quarter.')
    base.write(path, dict(base.read(path), run=jobs['fit']))
    trainer = template / 'code/train.py'
    code = trainer.read_text()
    save = 'writer.save(fit.step, fit.write, window=prefix)'
    loop = "    with log"  # Match both log and logger at the training loop.
    require(code.count(save) == code.count(loop) == 1, 'Recheck the trainer before inserting the pause.')
    code = code.replace(save, save.replace('fit.write', 'scheduled'))
    trainer.write_text(code.replace(loop, PAUSE.format(pause=pause) + loop))
    return template, jobs, design, bench, recovery.Schedule(total // 4, total // 2, total)


def checkpoint_state(path, step):
    """Compare trainer state from these two local jobs independently of pickle memoization."""
    import torch

    state = torch.load(path, map_location='cpu', weights_only=True)
    require(state['step'] == step, 'Wrong checkpoint step.')
    return {key: fingerprint(value) for key, value in state.items()}


def verify_diagnosis(managed, child, selection, metric, expected):
    """Follow the worst validation case to the restored fit and its cancelled parent."""
    page = json.loads(managed.tu('cases', 'validation', '--subject', 'baseline',
                                 '--metric', metric, '--limit', '1', '--json'))
    row, = page['rows']
    require(row['case'] == expected['case'] and row['value'] == expected['value'], 'Wrong worst case.')
    producer, = [r for r in page['lineage'] if r['reference'].startswith('recipes/')]
    history = producer['checkpoint_history']
    require(producer['run'] == child and history['state'] == 'complete'
            and history['selections'] == [dict(selection, commit=managed.revision, restoration='confirmed')],
            'Wrong checkpoint history in case diagnosis.')


def compare(root, study, profile, kmnist):
    # The 16-channel quick transport checkpoint is only 24 KiB.
    pause = 8192 if study == 'plume-world' and profile == 'quick' else 32768
    template, jobs, design, bench, schedule = prepare(root, study, profile, kmnist, pause)
    direct = base.Workflow(template, 'direct', jobs, design, None)
    managed = base.Workflow(template, 'tuldok', jobs, design, None)
    print(study, profile, 'control', flush=True)
    control, request = direct.request('first')
    reference = base.verify_results(control['evaluate'], bench, design['metric'], 1)
    recipe = design['recipe']
    print(study, 'cancel during save', schedule.cancel_after, flush=True)
    parent, seconds = recovery.interrupt(managed, recipe, schedule=schedule, during_write=True)
    before = Path(parent['directory']) / 'output'
    partial, = (before / 'checkpoints-v1').glob('.writing-*/state')
    require(partial.stat().st_size == pause and len(recovery.trace(before)) == schedule.cancel_after,
            'Did not interrupt a partial checkpoint.')
    audit = json.loads(managed.tu('run', parent['id'], '--verify-checkpoints', '--json'))['checkpoint_check']
    item, = audit['checkpoints']
    require(audit['unpublished_writes'] == 1 and audit['count'] == 1 and audit['omitted'] == 0,
            'Unexpected inventory during recovery.')
    require(audit['status'] == 'verified' and item['bytes'] > pause and item['step'] == schedule.checkpoint
            and item['identity'] == parent['recovery']['checkpoints'][0]['identity'],
            'Expected only the first complete checkpoint.')
    print(study, 'continue from', schedule.checkpoint, flush=True)
    child, products, counts, _ = recovery.resume(managed, parent, seconds, parallel_edits=False,
                                                schedule=schedule, by_step=True)
    after = products[recipe]
    updates = recovery.verify_trace(recovery.trace(control['fit']), recovery.trace(before),
                                    recovery.trace(after), schedule=schedule)
    restore = child['restoration']
    require(restore['status'] == 'confirmed' and restore['last_logged_step'] == schedule.cancel_after
            and restore['logged_step_gap'] == updates['repeated'] and restore['checkpoint_bytes'] == item['bytes'],
            'Incorrect recovery report.')
    for output in jobs['data']['outputs'].values():
        require(base.file_digest(products[managed.refs[0]] / output['path'])
                == base.file_digest(control['data'] / output['path']), 'Dataset changed.')
    weights = {v['path']: base.tensors(after / v['path']) for v in jobs['fit']['outputs'].values()
               if v['role'] == 'weights'}
    require(weights and all(base.tensors(control['fit'] / k) == v for k, v in weights.items()), 'Weights changed.')
    require(base.verify_results(products[base.TARGET], bench, design['metric'], 1) == reference,
            'Validation changed.')
    worst, = base.read(control['evaluate'] / 'worst.json')
    verify_diagnosis(managed, child['id'], child['continuation'], design['metric'], worst)
    last = after / 'checkpoints-v1' / f'step-{3 * schedule.checkpoint}' / 'state'
    direct_state = control['fit'] / 'state.pt'
    state = checkpoint_state(last, 3 * schedule.checkpoint)
    require(state == checkpoint_state(direct_state, 3 * schedule.checkpoint), 'Last scheduled state changed.')
    files = dict(control=base.file_digest(direct_state), resumed=base.file_digest(last))
    return dict(study=study, profile=profile, settings=jobs['fit']['settings'], revision=managed.revision,
                torch=metadata.version('torch'), parameters=base.read(after / 'fit.json')['parameters'],
                partial_bytes=partial.stat().st_size, audit=audit, updates=updates, validation=reference,
                final_checkpoint=state, file_hashes=files, weights=weights, control=request, seconds=seconds, plan=counts,
                child=child['id'], selection=child['continuation'], restoration=restore)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('study', choices=base.STUDIES)
    parser.add_argument('--kmnist', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    if args.study == 'character-flow' and not args.kmnist:
        parser.error('Supply the four verified KMNIST archives with --kmnist.')
    root = args.destination.resolve()
    require(os.environ.get('TULDOK_DATABASE_URL') and metadata.version('torch').endswith('+cpu'),
            'Use a disposable local database and CPU PyTorch.')
    require(not any((p / '.git').exists() for p in root.parents) and shutil.disk_usage(root.parent).free >= 8 << 30,
            'Use a new directory outside Git with at least 8 GiB free.')
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    profile = 'quick' if args.quick else base.STUDIES[args.study][0]
    report = compare(root, args.study, profile, args.kmnist.resolve() if args.kmnist else None)
    base.write(root / 'report.json', report)
    print(args.study, report['updates'], flush=True)


if __name__ == '__main__':
    main()
