"""R45. Interrupt only our own foreground build in a disposable CPU profile."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from scripts import benchmark_research as b
from tuldok_log import checkpoints


def interrupt(flow, threshold, opt_in):
    base = flow.root.parent
    fit = flow.refs[1]
    cmd = [sys.executable, '-m', 'tuldok_project', 'build', 'project', fit, '--yes', '--json']
    if opt_in:
        cmd.append('--checkpoint-on-interrupt')
    env = {key: os.environ[key] for key in ('PATH', 'HOME', 'TULDOK_DATABASE_URL', 'TMPDIR', 'LANG') if key in os.environ}
    env.update(CUDA_VISIBLE_DEVICES='', PYTHONPATH=str(b.ROOT), PYTHONDONTWRITEBYTECODE='1',
               TULDOK_SETTINGS=str(flow.root/'settings.local'), TULDOK_PROJECT_HOME=str(flow.root/'products'),
               OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
    log = base/'interrupt.json'
    deadline = time.monotonic() + 600
    with log.open('x') as out, (base/'interrupt.log').open('x') as err, subprocess.Popen(
            cmd, cwd=flow.root, env=env, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
            start_new_session=True) as child:
        try:
            while time.monotonic() < deadline and child.poll() is None:
                paths = list((flow.root/'products').glob('*/runs/*/output/trace.jsonl'))
                if paths:
                    trace, = paths
                    observed = trace.read_bytes().count(b'\n')
                    if observed >= threshold:
                        sent = time.monotonic()
                        child.send_signal(signal.SIGINT)
                        child.wait(timeout=deadline - sent)
                        latency = time.monotonic() - sent
                        break
                time.sleep(.01)
            else:
                raise RuntimeError('No live fit at the selected update.')
        finally:
            if child.poll() is None:
                child.kill()
    run = trace.parents[1].name
    result = b.read(log)
    b.require(child.returncode == 1 and not result['ok'] and result['steps'][-1]['run_id'] == run,
              'Expected an interrupted build.')
    row = json.loads(flow.tu('run', run, '--verify-checkpoints', '--json'))
    b.write(base/'parent.json', row)
    last = trace.read_bytes().count(b'\n')
    step = last if opt_in else 600
    item = checkpoints.inspect_checkpoint(trace.parent, step)
    b.require(observed <= last < (600 if threshold < 600 else 1200), 'Missed the intended interval.')
    b.require(row['state'] == 'cancelled' and item.run_id == run and
              all(p['reference'] != fit for p in json.loads(flow.tu('products', '--json'))), 'Wrong stop or product.')
    if opt_in:
        b.require(f'Verified the requested checkpoint at step {last}.' in row['problem'], 'Unconfirmed checkpoint.')
    else:
        b.require(last - step >= 150 and not (trace.parents[1]/'checkpoint-request').exists(), 'Wrong ordinary stop.')
    observation = dict(opt_in=opt_in, observed=observed, last=last, saved=step, lost=last-step, seconds=latency,
                       selection=dict(run=run, step=step, identity=item.identity))
    print(observation, flush=True)
    return observation, trace.read_bytes().splitlines(keepends=True)


def replay(base, threshold, opt_in):
    base.mkdir()
    name = 'plume-world'
    profile, unit = b.STUDIES[name]
    template, jobs, design, bench = b.prepare(base, name, profile, None)
    flow = b.Workflow(template, 'tuldok', jobs, design, None)
    data, fit, target = flow.refs
    flow.tu('build', data, '--yes')
    observation, prefix = interrupt(flow, threshold, opt_in)
    selection = observation['selection']
    review = base/'review.json'
    flow.tu('plan', '--continue-at', selection['run'], str(selection['step']), '--save-review', review)
    b.require(b.read(review)['continuation'] == selection, 'Wrong review.')
    result = json.loads(flow.tu('build', '--review', review, '--yes', '--json'))
    run = result['steps'][-1]['run_id']
    row = json.loads(flow.tu('run', run, '--json'))
    b.write(base/'child.json', row)
    b.require(row['state'] == 'succeeded' and row['continuation'] == selection and
              row['restoration']['status'] == 'confirmed' and row['restoration']['logged_step_gap'] == observation['lost'],
              'Missing restoration or unexpected logged gap.')
    flow.tu('build', target, '--yes')
    counts = json.loads(flow.tu('plan', target, '--json'))['counts']
    b.require(counts['build'] == counts['blocked'] == 0, 'Expected reuse.')
    products = {p['reference']: Path(p['directory']) for p in json.loads(flow.tu('products', '--json'))}
    full, _ = b.Workflow(template, 'direct', jobs, design, None).request('first')
    fingerprint, train = b.verify_fit(full, jobs, unit)
    control = (full['fit']/'trace.jsonl').read_bytes().splitlines(keepends=True)
    suffix = (products[fit]/'trace.jsonl').read_bytes().splitlines(keepends=True)
    b.require(len(prefix) == observation['last'] and train['updates'] == 1200 and
              prefix == control[:len(prefix)] and suffix == control[selection['step']:], 'Different update history.')
    for spec in jobs['data']['outputs'].values():
        path = spec['path']
        b.require(b.file_digest(products[data]/path) == b.file_digest(full['data']/path), 'Different training inputs.')
    for key, digest in fingerprint['weights'].items():
        b.require(b.tensors(products[fit]/key) == digest, 'Different weights.')
    scores = b.verify_results(full['evaluate'], bench, design['metric'], 1)
    b.require(b.verify_results(products[target], bench, design['metric'], 1) == scores, 'Different evaluation.')
    backup = base/'backup'
    receipt = json.loads(flow.tu('backup-project', backup, '--json'))
    b.write(base/'receipt.json', receipt)
    checked = json.loads(b.invoke(base, sys.executable, '-m', 'tuldok_project', 'verify-backup', backup,
                                 '--expect', receipt['sha256'], '--checkpoints', '--json', app=True))
    b.write(base/'verified.json', checked)
    return dict(**observation, child=run, direct=fingerprint, validation=scores, backup=receipt['sha256'])


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    b.require(os.environ.get('TULDOK_DATABASE_URL') and os.environ.get('CUDA_VISIBLE_DEVICES') == ''
              and not root.is_relative_to(b.ROOT) and not any((p/'.git').exists() for p in root.parents),
              'Use isolated storage outside Git, with CUDA hidden.')
    root.mkdir(mode=0o700)
    reports = []
    for label, threshold, flag in [('ordinary', 750, False), ('late', 750, True), ('early', 250, True)]:
        report = replay(root/label, threshold, flag)
        reports.append(report)
        b.write(root/f'{label}.json', report)
    for key in ('trace', 'weights', 'dataset'):
        b.require(all(r['direct'][key] == reports[0]['direct'][key] for r in reports), f'Changed {key}.')
    b.require(all(r['validation'] == reports[0]['validation'] for r in reports), 'Changed scores.')
    b.write(root/'report.json', reports)
