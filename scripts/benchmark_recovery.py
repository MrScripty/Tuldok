"""Interrupt the reference CPU decoder and check a reviewed continuation against direct PyTorch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_checkpoint_budget as budget, benchmark_decoder, benchmark_research as b1  # noqa: E402

REFERENCE = b1.ROOT / 'docs/plans/single-computer-ai-research/b1-cpu.json'


@dataclass(frozen=True)
class Schedule:
    checkpoint: int
    cancel_after: int
    total: int

    def __post_init__(self):
        b1.require(all(type(value) is int for value in (self.checkpoint, self.cancel_after, self.total))
                   and 0 < self.checkpoint < self.cancel_after < self.total,
                   'Choose whole updates with a checkpoint before cancellation and cancellation before completion.')


REFERENCE_SCHEDULE = Schedule(24, 26, 48)


def trace(directory):
    rows = (directory / 'trace.jsonl').read_bytes().splitlines(keepends=True)
    return [json.loads(line) for line in rows if line.endswith(b'\n')]


def verify_trace(control, before, after, *, schedule=REFERENCE_SCHEDULE):
    b1.require([r['step'] for r in control] == list(range(1, schedule.total + 1)), 'Incomplete control.')
    b1.require(schedule.cancel_after <= len(before) < schedule.total, 'Cancellation missed its window.')
    b1.require(before == control[:len(before)], 'Interrupted trace diverged.')
    b1.require(after == control[schedule.checkpoint:], 'Continued trace diverged.')
    return dict(interrupted=len(before), repeated=len(before) - schedule.checkpoint, continued=len(after),
                prefix=b1.digest(before), overlap=b1.digest(after[:len(before) - schedule.checkpoint]),
                suffix=b1.digest(after), combined=b1.digest(before[:schedule.checkpoint] + after))


def interrupt(flow, recipe, *, schedule=REFERENCE_SCHEDULE, during_write=False):
    start = time.perf_counter()
    asked = None
    with ThreadPoolExecutor(max_workers=1) as worker:
        build = worker.submit(flow.tu, 'build', recipe, '--yes')
        while not build.done() and asked is None:
            for path in (flow.root / 'products').glob('*/runs/*/output/trace.jsonl'):
                if during_write and not (path.parent / 'paused-save').is_file():
                    continue
                if len(trace(path.parent)) >= schedule.cancel_after:
                    run = path.parents[1].name
                    when = time.perf_counter()
                    asked = json.loads(flow.tu('cancel', run, '--json'))
                    break
            time.sleep(0.05)
        try:
            build.result()
        except RuntimeError:
            if asked is None:
                raise
        else:
            raise ValueError('Build returned success after cancellation window.')
    end = time.perf_counter()
    parent = json.loads(flow.tu('run', run, '--json'))
    b1.require(asked['id'] == parent['id'] == run and parent['state'] == 'cancelled'
               and parent['reference'] == recipe, 'Expected a cancelled training attempt.')
    return parent, dict(before_cancel=when - start, cancel_to_exit=end - when)


def checkout(root):
    def git(*args):
        return b1.invoke(root, 'git', *args).strip()

    return dict(head=git('rev-parse', 'HEAD'), committed=git('rev-parse', 'HEAD:code/train.py'),
                staged=git('rev-parse', ':code/train.py'), draft=git('hash-object', 'code/train.py'))


def resume(flow, parent, times, *, parallel_edits, schedule=REFERENCE_SCHEDULE, by_step=False):
    [checkpoint] = parent['recovery']['checkpoints']
    b1.require(checkpoint['step'] == schedule.checkpoint, 'Unexpected checkpoint.')
    selection = dict(run=parent['id'], step=schedule.checkpoint, identity=checkpoint['identity'])
    edits = {}
    options = []
    evaluation_revision = flow.revision
    if parallel_edits:
        trainer = flow.root / 'code' / 'train.py'
        original = trainer.read_bytes()
        trainer.write_text('raise RuntimeError("later experiment")\n')
        revision = b1.commit(flow.root, 'Change the trainer after cancellation')
        selection['parent_commit'] = parent['commit']
        options = ['--parent-commit', parent['commit']]
    review = flow.root.parent / 'review.json'
    explicit = flow.root.parent / 'explicit.json' if by_step else review
    start = time.perf_counter()
    flow.tu('plan', parent['reference'], '--continue-from', parent['id'], str(schedule.checkpoint),
            checkpoint['identity'], *options, '--save-review', str(explicit))
    if by_step:
        times['explicit_review'] = time.perf_counter() - start
        start = time.perf_counter()
        flow.tu('plan', '--continue-at', parent['id'][:12], str(schedule.checkpoint),
                *options, '--save-review', str(review))
    planned = time.perf_counter()
    if by_step:
        b1.require(b1.read(review) == b1.read(explicit), 'Run and step changed the reviewed plan.')
    b1.require(b1.read(review)['continuation'] == selection, 'Saved review changed the selected state or code.')
    if parallel_edits:
        trainer.write_text('raise RuntimeError("staged")\n')
        b1.invoke(flow.root, 'git', 'add', 'code/train.py')
        trainer.write_text('raise RuntimeError("in progress")\n')
        edits['before'] = checkout(flow.root)
        b1.require(edits['before']['head'] == revision != parent['commit']
                   and len(set(edits['before'].values())) == 4, 'Expected three distinct later versions.')
    launching = time.perf_counter()
    flow.tu('build', '--review', str(review), '--yes')
    finished = time.perf_counter()
    if parallel_edits:
        edits['after'] = checkout(flow.root)
        b1.require(edits['after'] == edits['before'], 'Continuation altered the checkout.')
        ordinary = json.loads(flow.tu('plan', parent['reference'], '--json'))
        [step] = [s for s in ordinary['steps'] if s['reference'] == parent['reference']]
        b1.require(step['action'] == 'build' and step['state'] == 'out-of-date', 'Draft reused old training.')
        edits['ordinary_state'] = step['state']
        trainer.write_bytes(original)
        evaluation_revision = edits['evaluation_commit'] = b1.commit(flow.root, 'Evaluate the original trainer')
    evaluating = time.perf_counter()
    flow.tu('build', b1.TARGET, '--yes')
    times.update(review=planned - start, continuation=finished - launching, evaluation=time.perf_counter() - evaluating)
    products = {r['reference']: r for r in json.loads(flow.tu('products', '--json'))}
    child = json.loads(flow.tu('run', products[parent['reference']]['run_id'], '--json'))
    runs = json.loads(flow.tu('runs', '--json'))
    b1.require(len(runs) == 4 and set(products) == set(flow.refs)
               and all(r['commit'] == (evaluation_revision if r['reference'] == b1.TARGET else flow.revision)
                       for r in runs)
               and {r['id'] for r in runs if r['state'] == 'succeeded'} == {r['run_id'] for r in products.values()}
               and child['continuation'] == selection, 'Unexpected runs, revisions or parent selection.')
    counts = json.loads(flow.tu('plan', b1.TARGET, '--json'))['counts']
    b1.require(counts['build'] == counts['blocked'] == 0, 'Validation still needs work.')
    return child, {ref: Path(item['directory']) for ref, item in products.items()}, counts, edits


def compare(root, *, parallel_edits=False, recompute=False, by_step=False):
    schedule = REFERENCE_SCHEDULE
    template, jobs, design, bench = b1.prepare(root, 'byte-decoder', 'reference', None)
    sources = budget.sources(template)
    original = b1.read(REFERENCE)['studies']['byte-decoder']
    baseline = benchmark_decoder.verified_reference(sources, original, recompute=recompute)
    if recompute:
        recipe = template / 'project/recipes/decoder.json'
        definition = b1.read(recipe)
        jobs['fit']['settings']['recompute_blocks'] = True
        definition['run'] = jobs['fit']
        b1.write(recipe, definition)
    b1.require(jobs['fit']['settings'] == baseline['settings'], 'Recovery settings differ from the verified fit.')
    direct = b1.Workflow(template, 'direct', jobs, design, None)
    managed = b1.Workflow(template, 'tuldok', jobs, design, None)
    print('Running uninterrupted direct control', flush=True)
    dirs, request = direct.request('first')
    control, fit = b1.verify_fit(dirs, jobs, 'tokens')
    expected = b1.verify_results(dirs['evaluate'], bench, design['metric'], 1)
    control.update({k: v for k, v in expected.items() if k != 'cases'})
    b1.require(control == baseline['fingerprint']
               and expected['cases'] == baseline['workflows']['direct']['requests'][0]['ranking'],
               'Control differs from the verified decoder reference.')
    print('Requesting cancellation after update', schedule.cancel_after, flush=True)
    parent, times = interrupt(managed, design['recipe'])
    print('Resuming from update', schedule.checkpoint, flush=True)
    child, products, counts, edits = resume(managed, parent, times, parallel_edits=parallel_edits, by_step=by_step)
    before = Path(parent['directory']) / 'output'
    after = products[design['recipe']]
    updates = verify_trace(trace(dirs['fit']), trace(before), trace(after))
    restore = child['restoration']
    state = before / 'checkpoints-v1' / f'step-{schedule.checkpoint}' / 'state'
    b1.require(restore['status'] == 'confirmed' and restore['last_logged_step'] == updates['interrupted']
               and restore['logged_step_gap'] == updates['repeated'] and restore['checkpoint_bytes'] == state.stat().st_size
               and b1.read(after / 'fit.json')['start_step'] == schedule.checkpoint, 'Wrong recovery report.')
    data = products[managed.refs[0]]
    observed = dict(dataset=b1.digest({v['path']: b1.file_digest(data / v['path'])
                                       for v in jobs['data']['outputs'].values()}),
                    checkpoint=b1.file_digest(state), trace=updates['combined'],
                    weights={p: b1.tensors(after / p) for p in control['weights']})
    observed.update(b1.verify_results(products[b1.TARGET], bench, design['metric'], 1))
    b1.require(observed == dict(control, cases=expected['cases']), 'Recovered results differ from the control.')
    protocol = 'R7a' if edits else 'R4a'
    comparison = {}
    if by_step:
        protocol = 'R10'
        comparison = dict(prefix=parent['id'][:12], step=schedule.checkpoint, identical_reviews=True)
    return dict(protocol=protocol, **comparison, **({'edits': edits} if edits else {}),
                reference=b1.file_digest(REFERENCE), sources=sources, script=b1.file_digest(Path(__file__)),
                torch=metadata.version('torch'), parameters=fit['parameters'], settings=jobs['fit']['settings'],
                control=request, revision=managed.revision, selection=child['continuation'], run=child['id'],
                seconds=times, restoration=restore, updates=updates, fingerprint=observed, final_plan=counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--recompute-blocks', action='store_true',
                        help='interrupt the verified activation recomputation fit')
    parser.add_argument('--parallel-edits', action='store_true',
                        help='commit a different trainer and stage further edits around review in the disposable project')
    parser.add_argument('--by-step', action='store_true',
                        help='compare both plans and launch the review saved by run prefix and step')
    args = parser.parse_args()
    root = args.destination.resolve()
    b1.require(os.environ.get('TULDOK_DATABASE_URL'), 'Configure a disposable local Tuldok database.')
    b1.require(metadata.version('torch').endswith('+cpu'), 'Use CPU-only torch.')
    b1.require(not root.is_relative_to(b1.ROOT) and not any((p / '.git').exists() for p in root.parents),
               'Use a new directory outside Git.')
    b1.require(shutil.disk_usage(root.parent).free >= 6 << 30, 'Need at least 6 GiB available.')
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    report = compare(root, parallel_edits=args.parallel_edits, recompute=args.recompute_blocks, by_step=args.by_step)
    b1.write(root / 'report.json', report)
    print(report['updates'], flush=True)


if __name__ == '__main__':
    main()
