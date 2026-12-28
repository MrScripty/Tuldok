"""Time paired CPU evaluations in one disposable B8 project after the nine GPU trials."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_gpu_iteration as gpu, benchmark_research as b  # noqa: E402
from scripts.benchmark_research import require  # noqa: E402

REVISIONS = {'original': 'de7ed06e066b3b5f5c0f5e36f08f8754168be5bb',
             'fixed': '3402b6caac60affc24dd8b28099bba65157e1b4e'}


def schedule(project):
    for index, count in enumerate((2, 4, 8)):
        order = ('original', 'fixed')
        if ((project - 3) // 2 + index) % 2:
            order = order[::-1]
        for controller in order:
            yield count, controller


def plan_check(plan, expected):
    steps = [s['reference'] for s in plan['steps'] if s['action'] == 'build']
    require(plan['buildable'] and not plan['gpu_steps'] and steps == expected,
            'Review the plan. Only CPU validation may be scheduled.')


def measure(base, project, controllers):
    for name, revision in REVISIONS.items():
        tree = controllers[name]
        require(b.invoke(tree, 'git', 'rev-parse', 'HEAD').strip() == revision
                and (tree / 'tuldok_project').is_dir() and not b.invoke(tree, 'git', 'status', '--porcelain'),
                f'Use a clean {name} checkout at {revision}.')
    series = b.read(base / 'results.json')
    require(series['summary'] == gpu.summary(series['trials'], gpu.IMAGES), 'Complete B8 first.')
    require(gpu.guard.policy() == gpu.POLICY and os.environ.get('CUDA_VISIBLE_DEVICES') == '0',
            'Use the original controller policy and visibility.')
    folder = base / str(project)
    trial = b.read(folder / 'result.json')
    require(trial == series['trials'][project - 1] and trial['engine'] == 'tuldok', 'Wrong project.')
    root = folder / 'tuldok'
    require(not b.invoke(root, 'git', 'status', '--porcelain'), 'Expected a clean disposable project.')
    source = root / 'code/evaluate.py'
    original = source.read_text()
    require(original.count('report_count = 8') == 1, 'Expected the last B8 edit.')
    bench = b.read(root / 'project/benchmarks/validation.json')

    def query(command, *args):
        return json.loads(b.invoke(root, sys.executable, '-m', 'tuldok_project', command, 'project',
                                   *args, '--json', app=True))

    def products():
        return {item['reference']: item['run_id'] for item in query('products')}

    previous = products()
    history = {r['id'] for r in query('runs')}
    require(len(history) == 6, 'Expected exactly six original runs.')
    plan_check(query('plan', b.TARGET), [])
    results = []
    with gpu.builds.gpu_slot(True), gpu.guard.Probe() as probe:
        for count, name in schedule(project):
            require(shutil.disk_usage(base).free >= 8 << 30, 'Need 8 GiB free.')
            code = original.replace('report_count = 8', f'report_count = {count}')
            source.write_text(code + f'# Paired request for {name}\n')
            commit = b.commit(root, f'Rank {count} labels with {name}')
            plan_check(query('plan', b.TARGET), [b.TARGET])
            env = {k: os.environ[k] for k in (gpu.guard.RESERVE, gpu.guard.LIMIT, gpu.guard.BACKGROUND,
                                               'CUDA_VISIBLE_DEVICES')}
            env['PYTHONPATH'] = str(controllers[name])
            gpu.idle(probe)
            start = time.perf_counter()
            b.invoke(root, sys.executable, '-m', 'tuldok_project', 'build', 'project', b.TARGET,
                     '--yes', app=True, variables=env)
            elapsed = time.perf_counter() - start
            gpu.idle(probe)
            current = products()
            run = query('run', current[b.TARGET])
            ids = {r['id'] for r in query('runs')}
            require(ids == history | {run['id']} and run['id'] not in history
                    and current == previous | {b.TARGET: run['id']}
                    and run['commit'] == commit and run['state'] == 'succeeded'
                    and run['env']['CUDA_VISIBLE_DEVICES'] == '', 'Unexpected runs or device.')
            panel = b.verify_results(Path(run['directory']) / 'output', bench, 'energy', count)
            require(all(panel[k] == trial['identity'][k] for k in ('scores', 'observations', 'artifacts')),
                    'Different validation evidence.')
            plan_check(query('plan', b.TARGET), [])
            previous, history = current, ids
            row = dict(project=project, labels=count, controller=name, wall=elapsed, command=run['seconds'])
            results.append(row)
            b.write(folder / 'edits.json', results)
            print(row, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('project', type=int, choices=(3, 5, 7))
    for controller in REVISIONS:
        parser.add_argument(controller, type=Path, help='Trusted controller checkout')
    args = parser.parse_args()
    measure(args.root.resolve(), args.project, dict(original=args.original.resolve(), fixed=args.fixed.resolve()))
