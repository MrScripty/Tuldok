"""Compare committed CPU study iteration with DVC and direct PyTorch in new disposable repositories."""
import argparse
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import shlex
import shutil
import signal
from statistics import median
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ('direct', 'dvc', 'tuldok')
STAGES = ('data', 'fit', 'evaluate')
STUDIES = {'byte-decoder': ('reference', 'tokens'), 'character-flow': ('pilot', 'images'),
           'plume-world': ('pilot', 'windows')}
START = "if __name__ == '__main__':"
MARK = 'BENCH_STAGE_STARTED '
TARGET = 'benchmarks/validation'


def read(path):
    return json.loads(path.read_bytes())


def write(path, doc):
    path.write_text(json.dumps(doc, allow_nan=False, indent=2) + '\n')


def digest(doc):
    return hashlib.sha256(json.dumps(doc, allow_nan=False, sort_keys=True).encode()).hexdigest()


def file_digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def invoke(cwd, *args, app=False, variables=None):
    if shutil.disk_usage(cwd).free < 3 << 30:
        raise RuntimeError('Less than 3 GiB free. Stop before another launch.')
    env = {key: value for key, value in os.environ.items()
           if key in ('PATH', 'HOME', 'LANG', 'TMPDIR') or (app and key == 'TULDOK_DATABASE_URL')}
    env.update(CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
               PYTHONDONTWRITEBYTECODE='1', DVC_NO_ANALYTICS='1', DVC_NO_VERSION_CHECK='1',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
    if app:
        env.update(PYTHONPATH=str(ROOT), TULDOK_SETTINGS=str(cwd / 'settings.local'),
                   TULDOK_PROJECT_HOME=str(cwd / 'products'))
    env.update(variables or {})
    with subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL, text=True, start_new_session=True) as child:
        try:
            output, _ = child.communicate(timeout=600)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            raise
    if child.returncode:
        raise RuntimeError(f'{Path(args[0]).name} exited {child.returncode} in {cwd}\n{output[-2000:]}')
    return output


def commit(root, message):
    invoke(root, 'git', 'add', '.')
    invoke(root, 'git', '-c', 'user.name=CPU comparison', '-c', 'user.email=benchmark@example.invalid',
           'commit', '-qm', message)
    return invoke(root, 'git', 'rev-parse', 'HEAD').strip()


def prepare(base, name, profile, kmnist):
    template = base / 'template'
    extra = [kmnist] if name == 'character-flow' else []
    invoke(base, sys.executable, ROOT / 'examples' / name / 'prepare.py', template, *extra, '--profile', profile, app=True)
    return instrument(template, 'cpu')


def instrument(template, device, *, preserve_training=False):
    """Record executed stages and rank cases in a generated, disposable baseline project."""
    project = template / 'project'
    design = read(template / 'design.json')
    recipe = read(project / (design['recipe'] + '.json'))['run']
    data_ref = recipe['inputs']['data']['from']
    data = read(project / (data_ref + '.json'))['run']
    settings = recipe['settings']
    require(settings['seed'] == 17 and settings['device'] == device, f'Expected the {device} seed-17 baseline.')
    path = project / (TARGET + '.json')
    bench = read(path)
    bench['subjects'] = [dict(name='baseline', recipe=design['recipe'], argument=design['argument'])]
    bench['run']['outputs']['diagnostic'] = dict(path='worst.json', role='report')
    write(path, bench)
    jobs = dict(zip(STAGES, [data, recipe, bench['run']], strict=True))
    for stage, job in jobs.items():
        script = template / 'code' / job['command'][1]
        if preserve_training and stage != 'evaluate':
            # The decoder hashes both trainer and packer into each checkpoint.
            # Print the marker in a fresh launcher and leave their bytes intact.
            wrapper = script.with_name(f'mark_{stage}.py')
            with wrapper.open('x') as stream:
                stream.write("import os, sys\n"
                             f"print('{MARK}{stage}', flush=True)\n"
                             "os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n")
            job['command'].insert(1, wrapper.name)
            job['sources'].append(wrapper.name)
            definition = project / ((data_ref if stage == 'data' else design['recipe']) + '.json')
            write(definition, dict(read(definition), run=job))
            continue
        text = script.read_text()
        require(text.count(START) == 1, f'Cannot instrument {script.name}')
        text = text.replace(START, START + f"\n    print('{MARK}{stage}', flush=True)")
        if stage == 'evaluate':
            text += f"""
    folder = Path(sys.argv[-1])
    rows = json.loads((folder / 'results.json').read_bytes())['values']
    errors = [r for r in rows if r['metric'] == {design['metric']!r}]
    errors.sort(key=lambda r: (-r['value'], r['case']))
    report_count = 1
    (folder / 'worst.json').write_text(json.dumps(errors[:report_count], allow_nan=False))
"""
        script.write_text(text)
    return template, jobs, design, bench


def controls(jobs, argument, *, python=None):
    """Use explicit Python argv for the direct oracle and derive DVC stages from those same commands."""
    direct, dvc = {}, {}
    for stage, job in jobs.items():
        out = '../products/' + stage
        values = {'{output}': out, '{settings}': '../settings.json', '{subject.name}': 'baseline',
                  '{benchmark.name}': 'validation', '{subject}': argument.replace('{recipe}', '../products/fit')}
        deps = ['code/' + source for source in job['sources']]
        for key, link in job.get('inputs', {}).items():
            filename = jobs['data']['outputs'][link['output']]['path']
            values['{inputs.' + key + '}'] = '../products/data/' + filename
            deps.append('products/data/' + filename)
        if stage == 'evaluate':
            deps.append(values['{subject}'].removeprefix('../'))
        if stage == 'fit':
            deps.append('settings.json')
        args = [python or sys.executable, *(values.get(word, word) for word in job['command'][1:])]
        require(not any('{' in word for word in args), 'Unexpanded command word.')
        if stage == 'fit':
            args.append('--bare')
        direct[stage] = (args, job['env'])
        cmd = ['env', *(f'{k}={v}' for k, v in job['env'].items()), *args]
        dvc[stage] = dict(cmd='cd code && ' + shlex.join(cmd), deps=deps, outs=['products/' + stage])
    return direct, dvc


def verify_results(out, benchmark, metric, count):
    rows = read(out / 'results.json')['values']
    cases = {row['case'] for row in rows}
    metrics = {entry['id'] for entry in benchmark['metrics']}
    require(len(cases) == benchmark['cases']['count'] and len(rows) == len(metrics) * len(cases)
            and {(row['case'], row['metric']) for row in rows} == {(c, m) for c in cases for m in metrics}
            and all(math.isfinite(row['value']) for row in rows), 'Incomplete or invalid validation panel.')
    values = [row for row in rows if row['metric'] == metric]
    worst = sorted(values, key=lambda r: (-r['value'], r['case']))[:count]
    require(len(worst) == count and read(out / 'worst.json') == worst, 'Stale or incorrect case ranking.')
    files = {v['path'] for v in benchmark['run']['outputs'].values()}
    require(all((out / path).stat().st_size > 0 for path in files), 'Missing validation artifact.')
    comparable = files - {'sampling.json', 'timing.json', 'results.json', 'worst.json'}
    return dict(observations=len(rows), scores=digest(rows), cases=digest(worst),
                artifacts=digest({p: file_digest(out / p) for p in comparable}))


def tensors(path):
    # Hash named tensors, ignoring nondeterministic header ordering.
    import torch
    from safetensors import safe_open
    hashes = {}
    with safe_open(path, framework='pt', device='cpu') as archive:
        for name in archive.keys():
            value = archive.get_tensor(name)
            raw = value.reshape(-1).view(torch.uint8).numpy()
            hashes[name] = (list(value.shape), str(value.dtype), hashlib.sha256(raw).hexdigest())
    require(hashes, 'Missing tensors.')
    return digest(hashes)


def verify_fit(dirs, jobs, unit):
    data, fit = dirs['data'], dirs['fit']
    sources = {v['path']: file_digest(data / v['path']) for v in jobs['data']['outputs'].values()}
    weights = {v['path']: tensors(fit / v['path']) for v in jobs['fit']['outputs'].values() if v['role'] == 'weights'}
    trace = (fit / 'trace.jsonl').read_text().splitlines()
    cfg = jobs['fit']['settings']
    report = read(fit / 'fit.json')
    work = report['timed_' + unit]
    expected = cfg['steps'] * cfg['batch'] * cfg.get('context', 1)
    require(weights and len(trace) == cfg['steps'] + 2 and work == expected
            and len(report['snapshots']) == 1 and report['seconds'] > 0, 'Training budget mismatch.')
    checkpoint = fit / 'state.pt' if (fit / 'state.pt').exists() else (
        fit / 'checkpoints-v1' / f"step-{cfg['save_every']}" / 'state')
    require(checkpoint.stat().st_size > 0, 'Empty checkpoint.')
    return (dict(dataset=digest(sources), weights=weights, trace=digest([json.loads(line) for line in trace]),
                 checkpoint=file_digest(checkpoint)),
            dict(parameters=report['parameters'], updates=len(trace), unit=unit, work=work,
                 seconds=report['seconds'], rate=work / report['seconds'], peak_rss_kib=report['peak_rss_kib']))


def order(offset):
    first = offset % len(ENGINES)
    return ENGINES[first:] + ENGINES[:first]


class Workflow:
    def __init__(self, template, engine, jobs, design, dvc, *, python=None):
        self.root = template.parent / engine
        self.engine = engine
        self.dvc = dvc
        self.count = 1
        self.history = set()
        self.refs = [jobs['fit']['inputs']['data']['from'], design['recipe'], TARGET]
        shutil.copytree(template, self.root)
        invoke(self.root, 'git', 'init', '-q')
        (self.root / 'products').mkdir()
        (self.root / '.gitignore').write_text('/products/\n/settings.local\n')
        self.direct, pipeline = controls(jobs, design['argument'], python=python)
        if engine == 'dvc':
            write(self.root / 'dvc.yaml', {'stages': pipeline})
        if engine != 'tuldok':
            write(self.root / 'settings.json', jobs['fit']['settings'])
        self.revision = commit(self.root, 'Initial study')
        start = time.perf_counter()
        if engine == 'dvc':
            invoke(self.root, dvc, 'init')
        if engine == 'tuldok':
            self.tu('connect', 'python', python or sys.executable)
        self.setup = time.perf_counter() - start if engine != 'direct' else 0.0
        if engine == 'dvc':
            self.revision = commit(self.root, 'Initialize DVC')

    def tu(self, command, *args):
        return invoke(self.root, sys.executable, '-m', 'tuldok_project', command, 'project', *args, app=True)

    def edit(self, task):
        if task == 'note':
            (self.root / 'notes.md').write_text(f'Reviewed the {self.count} highest errors.\n')
        elif task == 'evaluator':
            path = self.root / 'code/evaluate.py'
            old = f'report_count = {self.count}'
            self.count *= 2
            text = path.read_text()
            require(text.count(old) == 1, 'Missing evaluator edit point.')
            path.write_text(text.replace(old, f'report_count = {self.count}'))
        else:
            return
        self.revision = commit(self.root, task)

    def execute(self, expected):
        if self.engine == 'tuldok':
            return self.tu('build', TARGET, '--yes')
        if self.engine == 'dvc':
            return invoke(self.root, self.dvc, 'repro', 'evaluate')
        output = ''
        for stage in expected:
            args, variables = self.direct[stage]
            output += invoke(self.root / 'code', *args, variables=variables)
        return output

    def request(self, task):
        self.edit(task)
        revision = self.revision
        expected = list(STAGES) if task == 'first' else ['evaluate'] if task == 'evaluator' else []
        start = time.perf_counter()
        output = self.execute(expected)
        seconds = time.perf_counter() - start
        if self.engine == 'tuldok':
            runs = json.loads(self.tu('runs', '--json'))
            rows = [r for r in reversed(runs) if r['id'] not in self.history]
            self.history.update(r['id'] for r in rows)
            require(all(r['state'] == 'succeeded' and r['commit'] == self.revision for r in rows),
                    'Expected successful committed builds.')
            stages = [STAGES[self.refs.index(r['reference'])] for r in rows]
            dirs = {STAGES[self.refs.index(item['reference'])]: Path(item['directory'])
                    for item in json.loads(self.tu('products', '--json'))}
        else:
            stages = [line.split(MARK, 1)[1].strip() for line in output.splitlines() if MARK in line]
            dirs = {stage: self.root / 'products' / stage for stage in STAGES}
            if self.engine == 'dvc' and expected:
                self.revision = commit(self.root, 'Record DVC lock')
        require(stages == expected, f'{self.engine} {task} executed {stages}, expected {expected}.')
        return dirs, dict(task=task, seconds=seconds if self.engine != 'direct' or expected else None,
                          stages=stages, revision=revision, count=self.count)


def summary(records):
    medians = {engine: {task: median(row['seconds'] for row in records[engine]['requests'] if row['task'] == task)
                        for task in ('unchanged', 'note', 'evaluator') if task == 'evaluator' or engine != 'direct'}
               for engine in ENGINES}
    flags = []
    for engine, record in records.items():
        training = record['training']
        if training['peak_rss_kib'] > 4 * 1024**2:
            flags.append(engine + ' peak trainer RSS above 4 GiB')
        if training['rate'] < 0.9 * records['direct']['training']['rate']:
            flags.append(engine + ' training throughput under 90% of direct')
    return dict(median_seconds=medians, flags=flags)


def compare(root, name, index, options):
    base = root / name
    base.mkdir()
    profile, unit = STUDIES[name]
    profile = 'quick' if options.quick else profile
    start = time.perf_counter()
    template, jobs, design, bench = prepare(base, name, profile, options.kmnist)
    prepared = time.perf_counter() - start
    workflows = {engine: Workflow(template, engine, jobs, design, options.dvc) for engine in order(index)}
    records = {engine: dict(setup_seconds=flow.setup, requests=[]) for engine, flow in workflows.items()}
    report = dict(profile=profile, preparation_seconds=prepared, settings=jobs['fit']['settings'], workflows=records,
                  sources=digest({str(p.relative_to(template)): file_digest(p)
                                  for p in (template / 'code').rglob('*') if p.is_file()}))
    tasks = ['first'] + ['unchanged', 'note', 'evaluator'] * (1 if options.quick else 3)
    reference = None
    for i, task in enumerate(tasks):
        for position, engine in enumerate(order(index + (i + 2) // 3)):
            workflow = workflows[engine]
            print(name, task, engine, flush=True)
            dirs, row = workflow.request(task)
            row['position'] = position
            current = verify_results(dirs['evaluate'], bench, design['metric'], workflow.count)
            row['ranking'] = current.pop('cases')
            if task == 'first' or i == len(tasks) - 1:
                fingerprint, metrics = verify_fit(dirs, jobs, unit)
                if task == 'first':
                    records[engine]['training'] = metrics
                current.update(fingerprint)
            if reference is None:
                reference = current
                report['fingerprint'] = current
            require(all(value == reference[key] for key, value in current.items()),
                    f'{engine} changed {[key for key in current if current[key] != reference[key]]}.')
            records[engine]['requests'].append(row)
            write(base / 'progress.json', report)
        require(len({r['requests'][-1]['ranking'] for r in records.values()}) == 1, 'Rankings differ.')
    report.update(summary(records))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new directory outside Git, at least 6 GiB free')
    parser.add_argument('--kmnist', required=True, type=Path, help='verified local KMNIST archive directory')
    parser.add_argument('--dvc', type=Path, required=True, help='absolute executable path in a separate environment')
    parser.add_argument('--quick', action='store_true', help='exercise one edit using quick profiles')
    args = parser.parse_args()
    require(os.environ.get('TULDOK_DATABASE_URL'), 'Configure a disposable local Tuldok database.')
    require(metadata.version('torch').endswith('+cpu'), 'Use CPU-only torch.')
    require(args.dvc.is_absolute(), 'Specify a trusted absolute DVC executable.')
    args.kmnist = args.kmnist.resolve(strict=True)
    root = args.destination.resolve()
    require(not root.is_relative_to(ROOT) and not any((p / '.git').exists() for p in root.parents),
            'Use a new directory outside Git.')
    require(shutil.disk_usage(root.parent).free >= 6 << 30, 'Need at least 6 GiB available.')
    root.mkdir(mode=0o700)
    home = root / 'home'
    home.mkdir()
    os.environ.update(HOME=str(home), CUDA_VISIBLE_DEVICES='')
    version = invoke(root, args.dvc, '--version').strip()
    require(version == '3.68.0', 'Use DVC 3.68.0 for this protocol.')
    report = dict(protocol='B1', quick=args.quick, dvc=version, python=platform.python_version(),
                  packages={key: metadata.version(key) for key in ('torch', 'numpy', 'safetensors', 'pillow')},
                  script=file_digest(Path(__file__)), studies={})
    for index, name in enumerate(STUDIES):
        report['studies'][name] = compare(root, name, index, args)
        write(root / 'report.json', report)
        print(report['studies'][name]['median_seconds'], flush=True)


if __name__ == '__main__':
    main()
