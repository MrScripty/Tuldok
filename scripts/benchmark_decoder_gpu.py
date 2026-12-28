"""Run one bounded full decoder fit on a trusted Linux workstation per invocation."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
from statistics import median
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_checkpoint_budget as budget, benchmark_research as b1  # noqa: E402
from scripts.benchmark_research import require  # noqa: E402
from tuldok_project import builds, gpu_guard as guard, run_limits  # noqa: E402

ORDER = ('direct', 'tuldok', 'tuldok', 'direct')
POLICY = dict(reserve_mib=8192, limit_mib=6144, background_mib=128)
LIMITS = dict(wall_seconds=480, disk_bytes=3_000_000_000)
EXAMPLE = b1.ROOT / 'examples/byte-decoder'
RECIPE = 'recipes/decoder'
TOKENS = 4094 * 4096


def check(row):
    identity = row['identity']
    fields = ('recipe', 'sources', 'data', 'trace', 'schedule', 'weights', 'checkpoint')
    require(identity.get('updates') == 4096 and all(re.fullmatch('[0-9a-f]{64}', identity.get(k, ''))
                                                   for k in fields), 'Incomplete fit identity.')
    gpu, fit = row['gpu'], row['fit']
    require(gpu['policy'] == POLICY and gpu['stop'] is None and gpu['samples'] > 0
            and 0 < (gpu['peak_compute_bytes'] or 0) <= 6144 << 20
            and gpu['min_free_bytes'] >= 8192 << 20
            and 0 <= gpu['peak_background_bytes'] <= 128 << 20, 'Incomplete or unsafe GPU measurement.')
    require(fit['start_step'] == 0 and fit['timed_tokens'] == TOKENS and fit['parameters'] == 50759680
            and 0 < fit['seconds'] <= row['command_seconds'] <= 480, 'Unexpected decoder work or timing.')
    saved = fit['snapshots']
    require([s['step'] for s in saved] == list(range(512, 4096, 512))
            and all(s['size'] > 0 and s['seconds'] > 0 for s in saved)
            and sum(s['seconds'] for s in saved) < fit['seconds'], 'Unexpected checkpoint schedule.')
    window = fit['window']
    if row['engine'] == 'direct':
        require(window is None, 'Unexpected instrumentation in control.')
    else:
        require(window and window['steps'] == 4094 and window['timing'] == 'synchronized'
                and window['units'] == TOKENS and window['batch_size'] == 8
                and window['context_length'] == 512 and window['precision'] == 'bf16',
                'Missing synchronized work report.')


def compare(rows):
    require(tuple(r['engine'] for r in rows) == ORDER, 'Expected two complete pairs in opposite order.')
    for row in rows:
        check(row)
        require(row['identity'] == rows[0]['identity'], 'Decoder inputs or results differ.')
    a, b, c, d = rates = [TOKENS / r['fit']['seconds'] for r in rows]
    ratios = [b / a, c / d]
    ratio = median([b, c]) / median([a, d])
    return dict(tokens_per_second=rates, paired_ratios=ratios, median_ratio=ratio, median_pass=ratio >= 0.90,
                below_target=[i for i, value in enumerate(ratios, 1) if value < 0.90])


def project(root, action, *args):
    variables = {key: os.environ[key] for key in
                 ('CUDA_VISIBLE_DEVICES', guard.RESERVE, guard.LIMIT, guard.BACKGROUND)}
    return b1.invoke(root, sys.executable, '-m', 'tuldok_project', action, 'study/project', *args,
                     app=True, variables=variables)


def prepare(root, cuda):
    root.mkdir(mode=0o700)
    study = root / 'study'
    b1.invoke(root, cuda, EXAMPLE / 'prepare.py', study, '--profile', 'study', '--fit-seconds', '480', app=True)
    b1.invoke(study, 'git', 'init', '-q')
    b1.commit(study, 'Pin decoder comparison')
    job = b1.read(study / 'project' / (RECIPE + '.json'))['run']
    require(run_limits.for_run(job['resources']) == LIMITS and job['resources']['gpu']
            and job['settings']['device'] == 'cuda' and job['settings']['seed'] == 17
            and job['settings']['window'] == 0, 'Unexpected decoder recipe.')
    project(root, 'connect', 'python', str(cuda))
    project(root, 'build', 'datasets/python', '--yes')
    data, = json.loads(project(root, 'products', '--json'))
    require(data['reference'] == 'datasets/python', 'Unexpected data producer.')
    return job, Path(data['directory']) / 'train.bin'


def idle(monitor, probe):
    for index in range(3):
        if index:
            time.sleep(0.5)
        monitor.sample(probe, running=False)


def direct(root, cuda, data, job, slot, monitor, probe):
    out = root / 'control'
    out.mkdir()
    settings = out / 'settings.json'
    b1.write(settings, job['settings'])
    env = dict(job['env'], CUDA_VISIBLE_DEVICES='0', PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1',
               HOME=str(out), PATH=os.environ['PATH'], LC_ALL='C.UTF-8')
    command = [str(cuda), 'train.py', str(data), str(settings), str(out / 'fit'), '--bare']
    result = monitor.run(probe, dict(argv=command, directory=str(out), cwd=str(root / 'study/code'),
                                     run_id=monitor.run_id, env=env, limits=LIMITS, reservation_fd=slot))
    b1.write(out / 'monitor.json', monitor.report)
    require(result.state == 'succeeded' and not result.strays, 'Direct fit failed. Inspect control logs.')
    return out / 'fit', result.seconds, monitor.report


def managed(root):
    plan = json.loads(project(root, 'plan', RECIPE, '--json'))
    step, = [s for s in plan['steps'] if s['reference'] == RECIPE]
    require(plan['gpu_steps'] == 1 and step['action'] == 'build' and step['limits'] == LIMITS
            and plan['counts']['build'] == 1, 'Expected one bounded fresh fit.')
    project(root, 'build', RECIPE, '--yes')
    product, = [p for p in json.loads(project(root, 'products', '--json')) if p['reference'] == RECIPE]
    run = json.loads(project(root, 'run', product['run_id'], '--json'))
    require(run['state'] == 'succeeded' and not run['strays'], 'Managed fit failed.')
    return Path(product['directory']), run['seconds'], run['gpu_report']


def run(base, cuda, number):
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '0' and guard.policy() == POLICY,
            'Select device 0 and the declared GPU limits.')
    require(shutil.disk_usage(base).free >= 8 << 30, 'Need 8 GiB free before each fit.')
    rows = [b1.read(base / str(i) / 'result.json') for i in range(1, number)]
    for index, row in enumerate(rows):
        check(row)
        require(row['engine'] == ORDER[index] and row['identity'] == rows[0]['identity'],
                'Previous measurements differ. Review before continuing.')
    root, engine = base / str(number), ORDER[number - 1]
    with builds.gpu_slot(True) as slot, guard.Probe() as probe:
        monitor = guard.Monitor(POLICY, uuid.uuid4().hex)
        idle(monitor, probe)
        job, data = prepare(root, cuda)
        study = root / 'study'
        identity = dict(recipe=b1.digest(job), sources=budget.sources(study), data=b1.file_digest(data))
        if rows:
            require(all(rows[0]['identity'][k] == v for k, v in identity.items()), 'Training inputs changed.')
        idle(monitor, probe)
        if engine == 'direct':
            fit, seconds, gpu = direct(root, cuda, data, job, slot, monitor, probe)
        else:
            fit, seconds, gpu = managed(root)
        idle(guard.Monitor(POLICY, None), probe)

    sys.path.insert(0, str(EXAMPLE))
    from verify import training

    report = b1.read(fit / 'fit.json')
    checkpoint = fit / ('state.pt' if engine == 'direct' else 'checkpoints-v1/step-3584/state')
    identity.update(training(fit, [(fit, 4096)]), checkpoint=b1.file_digest(checkpoint))
    row = dict(engine=engine, command_seconds=seconds, fit=report, gpu=gpu, identity=identity)
    check(row)
    require(checkpoint.stat().st_size == report['snapshots'][-1]['size'], 'Incomplete checkpoint.')
    require(not rows or identity == rows[0]['identity'], 'Results differ. Inspect retained products.')
    b1.write(root / 'result.json', row)
    print(engine, 'tokens/s', TOKENS / report['seconds'], 'command seconds', seconds)
    if number == len(ORDER):
        rows.append(row)
        result = compare(rows)
        b1.write(base / 'comparison.json', dict(rows=rows, summary=result))
        print(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Private comparison directory outside the checkout')
    parser.add_argument('cuda', type=Path, help='Trusted study interpreter')
    parser.add_argument('number', choices=range(1, 5), type=int, help='Run one trial in order')
    options = parser.parse_args()
    run(options.directory.resolve(), options.cuda.absolute(), options.number)
