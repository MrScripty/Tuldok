"""B25. Switch the active evaluation after returning to an earlier committed evaluator."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys
import time

from scripts import benchmark_research as b


def activate(flow, version, benchmark, metric, ranking, runs):
    """Time a fresh process and verify scores, ranked cases and declared sample files."""
    out = flow.root / 'products/evaluate'
    started = time.perf_counter()
    if flow.engine == 'tuldok':
        report = json.loads(flow.tu('restore-evaluation', b.TARGET, '--json'))
        row, = report['products']
        b.require(row['current'] and row['run_id'] == runs[version] and
                  list(report['previous'].values()) == [runs[3-version]], 'Expected the exact earlier producer.')
        out = Path(row['directory'])
    elif flow.engine == 'dvc':
        b.require(b.MARK not in flow.execute([]), 'DVC ran a stage instead of restoring from cache.')
    else:
        # Manual oracle. The caller supplies the correct directory and keeps both results.
        b.invoke(out.parent, sys.executable, '-c',
                 'import os,sys; os.symlink(sys.argv[1], "next"); os.replace("next", "evaluate")', str(version))
    actual = b.verify_results(out, benchmark, metric, version)
    b.require(actual == ranking, 'Restored validation results differ.')
    elapsed = time.perf_counter() - started
    if flow.engine == 'dvc':
        b.commit(flow.root, 'Keep the restored DVC lock')
    if flow.engine == 'tuldok':
        b.require('0 steps to build' in flow.tu('plan', b.TARGET).splitlines()[0], 'Expected a zero-step plan.')
        selected, = json.loads(flow.tu('products', b.TARGET, '--json'))
        b.require(selected['run_id'] == runs[version], 'The earlier evaluation is not current.')
    return elapsed


def compare(base, name, index, args):
    base.mkdir()
    template, jobs, design, benchmark = b.prepare(base, name, 'quick', args.kmnist)
    metric = design['metric']
    flows, rankings, runs, sources = {}, {}, {}, {}
    for engine in b.order(index):
        flow = flows[engine] = b.Workflow(template, engine, jobs, design, args.dvc)
        for version, task in enumerate(('first', 'evaluator'), 1):
            dirs, _ = flow.request(task)
            source = (flow.root / 'code/evaluate.py').read_bytes()
            b.require(sources.setdefault(version, source) == source, 'Evaluator source differs.')
            out = dirs['evaluate']
            result = b.verify_results(out, benchmark, metric, version)
            b.require(rankings.setdefault(version, result) == result, 'Control results differ.')
            if engine == 'direct':
                out.rename(out.parent / str(version))
                if version == 2:
                    out.symlink_to('2', target_is_directory=True)
            if engine == 'tuldok':
                runs[version] = out.parent.name
    managed = flows['tuldok']
    history = json.loads(managed.tu('runs', '--json'))
    timings = []
    for number in range(6):
        for engine in b.order(index + number):
            flow = flows[engine]
            script = flow.root / 'code/evaluate.py'
            for version in ([2, 1] if number else [1]):
                script.write_bytes(sources[version])
                b.commit(flow.root, f'Return to evaluator {version}')
                seconds = activate(flow, version, benchmark, metric, rankings[version], runs)
                if version == 1:
                    timings.append([number+1, engine, seconds])
    b.require(history == json.loads(managed.tu('runs', '--json')), 'Run history changed.')
    medians = {engine: median(t for _, tool, t in timings if tool == engine) for engine in flows}
    return dict(rankings=rankings, runs=runs, seconds=timings, medians=medians)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--dvc', required=True, type=Path)
    parser.add_argument('--kmnist', required=True, type=Path)
    args = parser.parse_args()
    args.kmnist = args.kmnist.resolve(strict=True)
    base = args.destination.resolve()
    b.require(args.dvc.is_absolute() and os.environ.get('TULDOK_DATABASE_URL') and
              metadata.version('torch').endswith('+cpu') and os.environ.get('CUDA_VISIBLE_DEVICES') == '',
              'Use private PostgreSQL, CPU PyTorch, hidden CUDA and an absolute DVC executable.')
    b.require(not any((p / '.git').exists() for p in base.parents) and shutil.disk_usage(base.parent).free >= 6 << 30,
              'Choose a new folder outside Git with 6 GiB free.')
    base.mkdir(mode=0o700)
    (base / 'home').mkdir()
    os.environ['HOME'] = str(base / 'home')
    b.require(b.invoke(base, args.dvc, '--version').strip() == '3.68.0', 'Use DVC 3.68.0.')
    report = dict(protocol='B25', script=b.file_digest(Path(__file__)), studies={})
    for index, name in enumerate(b.STUDIES):
        print(name, flush=True)
        report['studies'][name] = compare(base / name, name, index, args)
        b.write(base / 'report.json', report)


if __name__ == '__main__':
    main()
