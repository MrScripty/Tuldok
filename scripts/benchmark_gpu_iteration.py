"""Compare one full transport, image or decoder workflow in a trusted Linux checkout."""
import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import shutil
from statistics import median
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_checkpoint_budget as budget, benchmark_research as b1  # noqa: E402
from scripts.benchmark_research import require  # noqa: E402
from tuldok_project import builds, gpu_guard as guard, run_limits  # noqa: E402

POLICY = dict(reserve_mib=8192, limit_mib=6144, background_mib=128)
REFERENCE = b1.ROOT / 'docs/plans/single-computer-ai-research/s2-results.json'
ORDER = [engine for i in range(3) for engine in b1.order(i)]
TASKS = ['first'] + ['unchanged', 'note', 'evaluator'] * 3


@dataclass(frozen=True)
class Study:
    example: Path
    unit: str
    parameters: int
    steps: int
    batch: int
    save_every: int
    seconds: int
    context: int = 1
    disk_bytes: int = 2_000_000_000

    @property
    def work(self):
        return self.steps * self.batch * self.context

    @property
    def limits(self):
        return dict(wall_seconds=self.seconds, disk_bytes=self.disk_bytes)


TRANSPORT = Study(b1.ROOT / 'examples/plume-world', 'windows', 18181, 4998, 32, 500, 180)
IMAGES = Study(b1.ROOT / 'examples/character-flow', 'images', 24856336, 19998, 256, 1000, 420)
DECODER = Study(b1.ROOT / 'examples/byte-decoder', 'tokens', 50759680, 4094, 8, 512, 480,
                context=512, disk_bytes=3_000_000_000)


def decoder_reference():
    return b1.read(REFERENCE.with_name('b6-decoder.json'))['rows'][0]['identity']


def check_decoder(identity):
    reference = decoder_reference()
    require(all(identity.get(k) == reference[k] for k in ('updates', 'trace', 'schedule', 'weights', 'checkpoint'))
            and identity.get('packed') == reference['data'], 'Decoder training differs from B6.')
    scores = identity['validation']
    require(scores['rows'] == scores['generated'] == 32 and scores['predictions'] == DECODER.context
            and 0 <= scores['max_error'] <= 1e-5 and math.isfinite(scores['mean']),
            'Incomplete or incorrect decoder validation.')


def image_reference():
    original = b1.read(REFERENCE.with_name('i4-results.json'))['matched_sha256']['chars-add-s17']
    return {key: value for key, value in original.items() if key != 'test'}


def idle(probe):
    monitor = guard.Monitor(POLICY, None)
    for i in range(3):
        if i:
            time.sleep(0.5)
        monitor.sample(probe, running=False)


class Monitored(b1.Workflow):
    """Use the shared slot outside each disposable project, also for the controls."""

    def __init__(self, template, engine, jobs, design, dvc, python, slot, probe, study=TRANSPORT):
        self.study, self.python = study, python
        self.slot, self.probe = slot, probe
        self.gpu = None
        super().__init__(template, engine, jobs, design, dvc, python=python)

    def tu(self, command, *args):
        variables = {key: os.environ[key] for key in (guard.RESERVE, guard.LIMIT, guard.BACKGROUND)}
        # The baseline checks the shared CUDA environment even on evaluator-only builds.
        if command in ('connect', 'build'):
            variables['CUDA_VISIBLE_DEVICES'] = '0'
        return b1.invoke(self.root, sys.executable, '-m', 'tuldok_project', command, 'project', *args,
                         app=True, variables=variables)

    def control(self, cwd, argv, variables):
        env = {k: os.environ[k] for k in ('PATH', 'HOME', 'TMPDIR', 'LANG') if k in os.environ}
        env.update(variables, CUDA_VISIBLE_DEVICES='0', PYTHONDONTWRITEBYTECODE='1', DVC_NO_ANALYTICS='1',
                   DVC_NO_VERSION_CHECK='1', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        directory = self.root.parent
        monitor = guard.Monitor(POLICY, uuid.uuid4().hex)
        monitor.sample(self.probe, running=False)
        outcome = monitor.run(self.probe, dict(argv=argv, cwd=str(cwd), directory=str(directory),
                                               env=env, limits=self.study.limits, reservation_fd=self.slot,
                                               run_id=monitor.run_id))
        self.gpu = monitor.report
        b1.write(directory / 'monitor.json', self.gpu)
        require(outcome.state == 'succeeded' and not outcome.strays, 'Control failed. Review the trial logs.')
        return (directory / 'stdout.log').read_text()

    def execute(self, expected):
        if 'fit' not in expected or self.engine == 'tuldok':
            return super().execute(expected)
        if self.engine == 'dvc':
            return self.control(self.root, [str(self.dvc), 'repro', 'evaluate'], {})
        args, env = self.direct['fit']
        return (super().execute(['data']) + self.control(self.root / 'code', args, env)
                + super().execute(['evaluate']))

    def measurement(self):
        if self.engine == 'tuldok':
            fit, = [r for r in json.loads(self.tu('runs', '--json')) if r['reference'] == self.refs[1]]
            self.gpu = json.loads(self.tu('run', fit['id'], '--json'))['gpu_report']
        return self.gpu


def prepare(base, cuda, study=TRANSPORT, kmnist=None):
    template = base / 'template'
    extra = [kmnist] if study == IMAGES else []
    if study == DECODER:
        extra = ['--fit-seconds', str(study.seconds)]
    b1.invoke(base, cuda, study.example / 'prepare.py', template, *extra, '--profile', 'study', app=True)
    if study == DECODER:
        reference = decoder_reference()
        recipe = b1.read(template / 'project/recipes/decoder.json')['run']
        require(budget.sources(template) == reference['sources'] and b1.digest(recipe) == reference['recipe'],
                'Decoder sources or recipe changed since B6.')
    template, jobs, design, bench = b1.instrument(template, 'cuda', preserve_training=study == DECODER)
    fit = jobs['fit']
    fit['resources']['wall_hours'] = study.seconds / 3600
    require(fit['resources']['gpu'] and run_limits.for_run(fit['resources']) == study.limits,
            'Unexpected GPU limits.')
    cfg = fit['settings']
    require((cfg['steps'], cfg['batch'], cfg['save_every'], cfg['precision']) ==
            (study.steps, study.batch, study.save_every, 'bf16'), 'Unexpected training schedule.')
    recipe = template / 'project' / (design['recipe'] + '.json')
    b1.write(recipe, dict(b1.read(recipe), run=fit))
    # The DVC command inherits a visible device. Its other two stages must stay on CPU.
    for stage in ('data', 'evaluate'):
        jobs[stage]['env']['CUDA_VISIBLE_DEVICES'] = ''
    return template, jobs, design, bench


def transport_identity(data, fit):
    sys.path.insert(0, str(TRANSPORT.example))
    from verify import fit_identity, verify_data

    verify_data(data)
    identity = fit_identity(fit, [(fit, 5000)])
    require(identity == b1.read(REFERENCE)['recovery']['identity'], 'Training disagrees with S2.')
    return identity


def training(flow, dirs, jobs):
    data, fit = dirs['data'], dirs['fit']
    study = flow.study
    if study == IMAGES:
        output = b1.invoke(flow.root, flow.python, study.example / 'verify_iteration.py',
                           flow.root / 'code/source', data, fit, dirs['evaluate'], app=True)
        identity = json.loads(output)
        require(identity == image_reference(), 'Training or validation disagrees with I4.')
    elif study == DECODER:
        output = b1.invoke(flow.root, flow.python, study.example / 'verify_iteration.py',
                           data, fit, dirs['evaluate'], app=True)
        identity = json.loads(output)
    else:
        identity = transport_identity(data, fit)
    report = b1.read(fit / 'fit.json')
    schedule = list(range(study.save_every, study.steps + 2, study.save_every))
    checkpoint = fit / 'state.pt'
    if not checkpoint.exists():
        checkpoint = fit / f'checkpoints-v1/step-{schedule[-1]}/state'
    saved = report['snapshots']
    step, size = ('step', 'size') if study == DECODER else ('update', 'bytes')
    require([s[step] for s in saved] == schedule
            and all(s['seconds'] > 0 and s[size] > 0 for s in saved)
            and checkpoint.stat().st_size == saved[-1][size], 'Wrong checkpoint work.')
    identity.update(checkpoint=b1.file_digest(checkpoint), recipe=b1.digest(jobs['fit']),
                    data=b1.digest({k: b1.file_digest(data / v['path']) for k, v in jobs['data']['outputs'].items()}))
    if study == DECODER:
        check_decoder(identity)
        require(report['start_step'] == 0, 'Expected a fresh decoder fit.')
    return identity, report


def check(trial, study=TRANSPORT):
    gpu, fit = trial['gpu'], trial['fit']
    require(gpu['policy'] == POLICY and not gpu['stop'] and gpu['samples'] > 0
            and 0 < (gpu['peak_compute_bytes'] or 0) <= 6144 << 20
            and gpu['min_free_bytes'] >= 8192 << 20 and gpu['peak_background_bytes'] <= 128 << 20,
            'Missing measurement or exceeded limits.')
    require(fit['parameters'] == study.parameters and fit.get('timed_' + study.unit) == study.work
            and 0 < fit['seconds'] <= study.seconds and 0 < fit['save_seconds'] < fit['seconds'],
            'Wrong training work or time.')
    if study == IMAGES:
        require(all(trial['identity'].get(k) == v for k, v in image_reference().items())
                and trial['identity'].get('observations') == 70, 'Incomplete image study or changed result.')
    if study == DECODER:
        check_decoder(trial['identity'])
        require(trial['identity']['observations'] == 32, 'Incomplete decoder panel.')
    require([r['task'] for r in trial['requests']] == TASKS, 'Incomplete request sequence.')
    for row in trial['requests']:
        task = row['task']
        expected = list(b1.STAGES) if task == 'first' else ['evaluate'] if task == 'evaluator' else []
        duration = row['seconds']
        manual = trial['engine'] == 'direct' and not expected
        require(row['stages'] == expected and (duration is None if manual else
                duration is not None and math.isfinite(duration) and duration > 0), 'Unexpected timing or execution.')


def summary(trials, study=TRANSPORT):
    require([r['engine'] for r in trials] == ORDER, 'Require nine trials in counterbalanced order.')
    by_engine = {name: [] for name in b1.ENGINES}
    for trial in trials:
        check(trial, study)
        require(trial['identity'] == trials[0]['identity'], 'Mismatched trials.')
        by_engine[trial['engine']].append(trial)
    rates = {name: [r['fit']['timed_' + study.unit] / r['fit']['seconds'] for r in group]
             for name, group in by_engine.items()}
    times = {}
    for task in TASKS[:4]:
        elapsed = {name: median(median(r['seconds'] for r in t['requests'] if r['task'] == task)
                                for t in group) for name, group in by_engine.items()
                   if name != 'direct' or task in ('first', 'evaluator')}
        fastest = min(v for name, v in elapsed.items() if name != 'tuldok')
        times[task] = dict(seconds=elapsed, ratio=elapsed['tuldok'] / fastest, win=elapsed['tuldok'] <= 0.90 * fastest)
    relative = [m / d for m, d in zip(rates['tuldok'], rates['direct'], strict=True)]
    ratio = median(rates['tuldok']) / median(rates['direct'])
    return dict({study.unit + '_per_second': rates}, ratio=ratio, passed=ratio >= 0.90, rounds=relative,
                below_target=[i for i, v in enumerate(relative, 1) if v < 0.90], timings=times)


def measure(flow, jobs, design, bench):
    study = flow.study
    requests, rankings = [], []
    for task in TASKS:
        dirs, row = flow.request(task)
        panel = b1.verify_results(dirs['evaluate'], bench, design['metric'], flow.count)
        rankings.append(panel.pop('cases'))
        if task == 'first':
            gpu = flow.measurement()
            identity, fit = training(flow, dirs, jobs)
            if flow.engine == 'tuldok':
                w = fit['window']
                require(w['steps'] == study.steps and w['units'] == study.work and w['precision'] == 'bf16'
                        and w['timing'] == 'synchronized', 'Missing synchronized training report.')
                if study == DECODER:
                    require(w['batch_size'] == study.batch and w['context_length'] == study.context,
                            'Unexpected decoder batch or context.')
            else:
                require(fit['window'] is None, 'Unexpected control instrumentation.')
            initial = panel
        require(panel == initial, 'Evaluation results changed after report edit.')
        requests.append({k: row[k] for k in ('task', 'seconds', 'stages')})
        print(flow.engine, task, row['seconds'], flush=True)
    require(training(flow, dirs, jobs) == (identity, fit), 'Training changed on a warm request.')
    identity.update(initial, rankings=b1.digest(rankings))
    timings = {k: fit[k] for k in ('parameters', 'timed_' + study.unit, 'seconds', 'peak_rss_kib')}
    timings['save_seconds'] = sum(r['seconds'] for r in fit['snapshots'])
    return dict(engine=flow.engine, setup_seconds=flow.setup, gpu=gpu, fit=timings, requests=requests,
                identity=identity)


def run(root, cuda, dvc, number, kmnist=None, *, decoder=False):
    require(not decoder or kmnist is None, 'Choose one study.')
    study = DECODER if decoder else IMAGES if kmnist is not None else TRANSPORT
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '0' and guard.policy() == POLICY,
            'Select the first GPU and the declared policy.')
    require(shutil.disk_usage(root).free >= 8 << 30, 'Need at least 8 GiB free.')
    previous = [b1.read(root / str(i) / 'result.json') for i in range(1, number)]
    for i, row in enumerate(previous):
        check(row, study)
        require(row['engine'] == ORDER[i] and row['identity'] == previous[0]['identity'], 'Review previous results.')
    base = root / str(number)
    base.mkdir(mode=0o700)
    require(b1.invoke(base, dvc, '--version').strip() == '3.68.0', 'Use the B1 DVC version.')
    template, jobs, design, bench = prepare(base, cuda, study, kmnist)
    sources = budget.sources(template)
    if previous:
        require(sources == previous[0]['identity']['sources'], 'Source files changed.')
    with builds.gpu_slot(True) as slot, guard.Probe() as probe:
        idle(probe)
        flow = Monitored(template, ORDER[number-1], jobs, design, dvc, str(cuda), slot, probe, study)
        trial = measure(flow, jobs, design, bench)
        idle(probe)
    trial['identity']['sources'] = sources
    check(trial, study)
    require(not previous or trial['identity'] == previous[0]['identity'], 'Fit or evaluation differs.')
    b1.write(base / 'result.json', trial)
    if number == len(ORDER):
        trials = [*previous, trial]
        b1.write(root / 'results.json', dict(trials=trials, summary=summary(trials, study)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Private empty directory for the series, outside any Git checkout')
    parser.add_argument('cuda', type=Path, help='Trusted CUDA interpreter')
    parser.add_argument('dvc', type=Path, help='DVC executable')
    parser.add_argument('number', type=int, choices=range(1, 10))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--kmnist', type=Path, help='Run the image study using this archive directory')
    mode.add_argument('--decoder', action='store_true', help='Run the full byte decoder study')
    args = parser.parse_args()
    run(args.root.resolve(), args.cuda.absolute(), args.dvc.absolute(), args.number,
        args.kmnist.resolve() if args.kmnist else None, decoder=args.decoder)
