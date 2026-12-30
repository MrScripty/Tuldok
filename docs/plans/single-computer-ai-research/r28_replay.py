"""R28. Exercise the real CPU plume workflow in an isolated profile with CUDA hidden."""
import json
import os
from pathlib import Path
import sys
import time

from scripts import benchmark_research as b
from tuldok_log import checkpoints


def scheduled(base):
    name = 'plume-world'
    profile, unit = b.STUDIES[name]
    template, jobs, design, bench = b.prepare(base, name, profile, None)
    path = template/'project'/(design['recipe'] + '.json')
    job = jobs['fit']
    job['resources'].update(wall_hours=19 / 3600, checkpoint_before_timeout_seconds=5)
    b.write(path, dict(b.read(path), run=job))
    flow = b.Workflow(template, 'tuldok', jobs, design, None)
    fit = flow.refs[1]
    flow.tu('build', flow.refs[0], '--yes')
    plan = flow.tu('plan', fit)
    (base/'plan.txt').write_text(plan)
    b.require('checkpoint stop 5 seconds' in plan, 'Missing schedule.')
    selection = None
    trace = b''
    attempts = []
    for index in range(5):
        args = [fit]
        if selection:
            review = base/f'review-{index}.json'
            flow.tu('plan', '--continue-at', selection['run'], str(selection['step']), '--save-review', review)
            b.require(b.read(review)['continuation'] == selection, 'Wrong checkpoint in review.')
            args = ['--review', review]
        start = time.monotonic()
        try:
            log = flow.tu('build', *args, '--yes')
        except RuntimeError as exc:
            log = str(exc)
        seconds = time.monotonic() - start
        (base/f'build-{index}.log').write_text(log)
        runs = [p for p in (flow.root/'products').glob('*/runs/*/output/trace.jsonl')
                if p.parents[1].name not in {r['run'] for r in attempts}]
        if len(runs) != 1:
            raise RuntimeError(log)
        file, = runs
        run = file.parents[1].name
        row = json.loads(flow.tu('run', run, '--json'))
        b.write(base/f'run-{index}.json', row)
        if selection:
            b.require(row['continuation'] == selection and row['restoration']['status'] == 'confirmed'
                      and row['restoration']['logged_step_gap'] == 0, 'Missing continuation or repeated work.')
        trace += file.read_bytes()
        steps = trace.count(b'\n')
        attempts.append(dict(run=run, state=row['state'], step=steps, launch_to_return=seconds))
        print(attempts[-1], flush=True)
        products = {p['reference']: p for p in json.loads(flow.tu('products', '--json'))}
        if row['state'] == 'succeeded':
            b.require(selection and products[fit]['run_id'] == run, 'Expected a resumed fit.')
            break
        b.require(row['state'] == 'cancelled' and fit not in products and
                  (file.parents[1]/'checkpoint-request').is_file(), 'Missing safe stop or unexpected fit product.')
        item = checkpoints.inspect_checkpoint(file.parent, steps)
        b.require(item.run_id == run and item.window['stop_step'] == steps, 'Wrong saved step.')
        selection = dict(run=run, step=steps, identity=item.identity)
    else:
        raise ValueError('Attempt limit reached.')
    flow.tu('build', b.TARGET, '--yes')
    counts = json.loads(flow.tu('plan', b.TARGET, '--json'))['counts']
    b.require(counts['build'] == counts['blocked'] == 0, 'Expected reuse.')
    products = {p['reference']: Path(p['directory']) for p in json.loads(flow.tu('products', '--json'))}
    full, _ = b.Workflow(template, 'direct', jobs, design, None).request('first')
    fingerprint, train = b.verify_fit(full, jobs, unit)
    b.require(trace == (full['fit']/'trace.jsonl').read_bytes(), 'Different update history.')
    for key, digest in fingerprint['weights'].items():
        b.require(b.tensors(products[fit]/key) == digest, 'Different weights.')
    scores = b.verify_results(full['evaluate'], bench, design['metric'], 1)
    b.require(b.verify_results(products[b.TARGET], bench, design['metric'], 1) == scores, 'Evaluation differs.')
    return dict(attempts=attempts, updates=train['updates'], validation=scores, direct=fingerprint)


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    b.require(os.environ.get('TULDOK_DATABASE_URL') and not root.is_relative_to(b.ROOT)
              and not any((p/'.git').exists() for p in root.parents), 'Use isolated storage outside Git.')
    root.mkdir(mode=0o700)
    b.write(root/'report.json', scheduled(root))
