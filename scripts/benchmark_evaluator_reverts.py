"""B23. Change a validation report, then return to the original evaluator in four workflows."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
from statistics import median
import time

from scripts import benchmark_research as b

ENGINES = ('direct', 'dvc', 'snakemake', 'tuldok')
EDITS = (2, 4, 8, 6)


def snakefile(pipeline):
    """Declare each stage's output directory and the corresponding input directory edges."""
    rules = []
    for stage, spec in pipeline.items():
        deps = [str(Path(dep).parent) if dep.startswith('products/') else dep for dep in spec['deps']]
        output, = spec['outs']
        cmd = spec['cmd'].replace('{', '{{').replace('}', '}}')
        rules.append(f"rule {stage}:\n    input: {list(dict.fromkeys(deps))!r}\n"
                     f"    output: directory({output!r})\n    shell: {cmd!r}\n")
    return '\n'.join(rules)


def order(index):
    start = index % len(ENGINES)
    return ENGINES[start:] + ENGINES[:start]


def check_stages(task, stages):
    allowed = {'first': [list(b.STAGES)], 'edit': [['evaluate']], 'restore': [[], ['evaluate']]}
    b.require(stages in allowed[task], f'{task} unexpectedly executed {stages}.')


def upstream(dirs):
    # Even an identical refit in the same output directory must not pass for reuse.
    return {str(p): (p.stat().st_ino, p.stat().st_mtime_ns, p.stat().st_size)
            for name in ('data', 'fit') for p in dirs[name].rglob('*') if p.is_file()}


class Study(b.Workflow):
    def __init__(self, template, engine, jobs, design, options):
        super().__init__(template, engine, jobs, design, options.dvc)
        self.script = self.root / 'code/evaluate.py'
        self.original = self.script.read_bytes()
        b.require(self.original.count(b'report_count = 1') == 1, 'Missing evaluator edit point.')
        if engine == 'snakemake':
            self.snake = options.snakemake
            _, pipeline = b.controls(jobs, design['argument'])
            with (self.root / '.gitignore').open('a') as stream:
                stream.write('/.snakemake/\n')
            (self.root / 'Snakefile').write_text(snakefile(pipeline))
            self.revision = b.commit(self.root, 'Declare Snakemake dependencies')

    def run(self, task, count, metric, benchmark):
        if task != 'first':
            self.script.write_bytes(self.original.replace(b'report_count = 1', f'report_count = {count}'.encode()))
            self.revision = b.commit(self.root, f'{task} report of {count}')
        dirs = {s: self.root / 'products' / s for s in b.STAGES}
        start = time.perf_counter()
        if self.engine == 'snakemake':
            output = b.invoke(self.root, self.snake, '--cores', '4', '--scheduler', 'greedy', 'evaluate')
        elif self.engine == 'direct' and task == 'restore':
            dirs['evaluate'] = self.root / 'products/first'
            output = ''
        else:
            output = self.execute(b.STAGES if task == 'first' else ['evaluate'])
            if self.engine == 'direct' and task == 'first':
                dirs['evaluate'] = dirs['evaluate'].rename(self.root / 'products/first')
        command = time.perf_counter() - start
        if self.engine == 'tuldok':
            items = json.loads(self.tu('products', '--json'))
            dirs = {b.STAGES[self.refs.index(p['reference'])]: Path(p['directory']) for p in items}
        scores = b.verify_results(dirs['evaluate'], benchmark, metric, count)
        elapsed = time.perf_counter() - start
        if self.engine == 'tuldok':
            runs = json.loads(self.tu('runs', '--json'))
            rows = [r for r in reversed(runs) if r['id'] not in self.history]
            b.require(all(r['state'] == 'succeeded' and r['commit'] == self.revision for r in rows),
                      'Unexpected run state or commit.')
            self.history.update(r['id'] for r in rows)
            stages = [b.STAGES[self.refs.index(r['reference'])] for r in rows]
        else:
            stages = [line.split(b.MARK, 1)[1].strip() for line in output.splitlines() if b.MARK in line]
        check_stages(task, stages)
        if self.engine == 'dvc' and b.invoke(self.root, 'git', 'status', '--porcelain', 'dvc.lock'):
            b.commit(self.root, 'Record DVC lock')
        state = upstream(dirs)
        if task == 'first':
            self.initial = state
        b.require(state and state == self.initial, 'Dataset or training outputs changed.')
        return dirs, scores, dict(command=command, answer=elapsed, executed=stages)


def summary(workflows):
    for record in workflows.values():
        for task in ('edit', 'restore'):
            rows = [r for r in record['requests'] if r['task'] == task]
            record[task] = dict(median=median(r['answer'] for r in rows),
                                evaluations=sum('evaluate' in r['executed'] for r in rows))
        fit = record['training']
        record['relative_rate'] = fit['rate'] / workflows['direct']['training']['rate']
        record['within_budget'] = fit['peak_rss_kib'] <= 4 * 1024**2 and record['relative_rate'] >= 0.9


def compare(name, index, options):
    base = options.destination / name
    base.mkdir()
    profile, unit = b.STUDIES[name]
    if options.quick:
        profile = 'quick'
    start = time.perf_counter()
    template, jobs, design, bench = b.prepare(base, name, profile, options.kmnist)
    result = dict(profile=profile, preparation=time.perf_counter() - start, workflows={}, rankings={})
    flows = {}
    for engine in order(index):
        start = time.perf_counter()
        flows[engine] = Study(template, engine, jobs, design, options)
        result['workflows'][engine] = dict(setup=time.perf_counter() - start, requests=[])
    tasks = [('first', 1, index)]
    for i, count in enumerate(EDITS[:1] if options.quick else EDITS):
        tasks.extend([('edit', count, index + i + 1), ('restore', 1, index + i + 3)])
    for step, (task, count, offset) in enumerate(tasks):
        for position, engine in enumerate(order(offset)):
            print(name, task, count, engine, flush=True)
            dirs, scores, record = flows[engine].run(task, count, design['metric'], bench)
            workflow = result['workflows'][engine]
            ranking = scores.pop('cases')
            b.require(result['rankings'].setdefault(str(count), ranking) == ranking, 'Worst cases changed.')
            b.require(result.setdefault('scores', scores) == scores, 'Measurements or samples changed.')
            if step in (0, len(tasks) - 1):
                identity, training = b.verify_fit(dirs, jobs, unit)
                b.require(result.setdefault('fit', identity) == identity, 'Dataset, trace, checkpoint or weights changed.')
                workflow['training'] = training
            workflow['requests'].append(dict(record, position=position, task=task, count=count))
            b.write(base / 'progress.json', result)
    summary(result['workflows'])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    for name in ('kmnist', 'dvc', 'snakemake'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--quick', action='store_true')
    options = parser.parse_args()
    root = options.destination = options.destination.resolve()
    options.kmnist = options.kmnist.resolve(strict=True)
    b.require(os.environ.get('TULDOK_DATABASE_URL') and metadata.version('torch').endswith('+cpu')
              and os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'Use private PostgreSQL and CPU-only PyTorch.')
    b.require(not any((p / '.git').exists() for p in root.parents) and shutil.disk_usage(root.parent).free >= 16 << 30,
              'Choose a new folder outside Git with 16 GiB free.')
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ['HOME'] = str(root / 'home')
    report = dict(protocol='B23', quick=options.quick, script=b.file_digest(Path(__file__)),
                  cpu_ids=sorted(os.sched_getaffinity(0)), studies={})
    for tool, version in [('dvc', '3.68.0'), ('snakemake', '9.27.2')]:
        path = getattr(options, tool)
        b.require(path.is_absolute() and b.invoke(root, path, '--version').strip() == version, f'Use {tool} {version}.')
        report[tool] = version
    for index, name in enumerate(b.STUDIES):
        report['studies'][name] = compare(name, index, options)
        b.write(root / 'report.json', report)


if __name__ == '__main__':
    main()
