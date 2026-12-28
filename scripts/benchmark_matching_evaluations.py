"""B24. Retrieve the one-case evaluation after trying a two-case report."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import time

from scripts import benchmark_research as b


def restore(flow, benchmark, metric):
    """The direct control knows exactly which earlier output directory to open."""
    started = time.perf_counter()
    out = flow.root / 'products/evaluate'
    plan = None
    if flow.engine == 'tuldok':
        answer = json.loads(flow.tu('products', b.TARGET, '--matching', '--json'))
        plan = answer['plan_id']
        item, = answer['products']
        out = Path(item['directory'])
        b.require(not item['current'] and answer['checked'] == 2, 'Expected a displaced evaluation.')
    elif flow.engine == 'dvc':
        output = flow.execute([])
        b.require(b.MARK not in output, 'DVC unexpectedly recomputed a result.')
    else:
        out = flow.root / 'products/first'
    verified = b.verify_results(out, benchmark, metric, 1)
    return time.perf_counter() - started, verified, out, plan


def compare(base, name, index, args):
    base.mkdir()
    template, jobs, design, benchmark = b.prepare(base, name, 'quick', args.kmnist)
    metric = design['metric']
    flows, rankings, earlier = {}, {}, {}
    for engine in b.order(index):
        flow = flows[engine] = b.Workflow(template, engine, jobs, design, args.dvc)
        dirs, _ = flow.request('first')
        out = dirs['evaluate']
        if engine == 'direct':
            out = out.rename(flow.root / 'products/first')
        earlier[engine] = out
        ranking = b.verify_results(out, benchmark, metric, 1)
        b.require(rankings.setdefault('one', ranking) == ranking, 'First evaluations differ.')
        dirs, _ = flow.request('evaluator')
        ranking = b.verify_results(dirs['evaluate'], benchmark, metric, 2)
        b.require(rankings.setdefault('two', ranking) == ranking, 'Edited evaluations differ.')
    managed = flows['tuldok']
    history = json.loads(managed.tu('runs', '--json'))
    products = json.loads(managed.tu('products', '--json'))
    original, = [r for r in history if r['id'] == earlier['tuldok'].parent.name]
    edited = (flows['dvc'].root / 'code/evaluate.py').read_bytes()
    times = []
    for round_number in range(4):
        for engine in b.order(index + round_number):
            flow = flows[engine]
            script = flow.root / 'code/evaluate.py'
            if round_number and engine == 'dvc':
                script.write_bytes(edited)
                b.commit(flow.root, 'Return to the two-case report')
                b.require(b.MARK not in flow.execute([]), 'Unexpected stage before restoration.')
                b.require(b.verify_results(earlier[engine], benchmark, metric, 2) == rankings['two'],
                          'Expected the second report before DVC restoration.')
                b.commit(flow.root, 'Record the two-case lock')
            if not round_number or engine == 'dvc':
                script.write_bytes((template / 'code/evaluate.py').read_bytes())
                b.commit(flow.root, 'Restore the original evaluator')
            elapsed, scores, out, plan = restore(flow, benchmark, metric)
            b.require(out == earlier[engine] and scores == rankings['one'], 'Wrong earlier result.')
            if engine == 'tuldok':
                b.require(plan == original['plan_id'], 'Wrong original plan.')
            if engine == 'dvc':
                b.commit(flow.root, 'Record the restored lock')
            times.append([round_number + 1, engine, elapsed])
    b.require(history == json.loads(managed.tu('runs', '--json')) and
              products == json.loads(managed.tu('products', '--json')), 'Selection or run history changed.')
    return dict(rankings=rankings, original=original['id'], current=next(r['run_id'] for r in products
                if r['reference'] == b.TARGET), seconds=times)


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
    report = dict(protocol='B24', script=b.file_digest(Path(__file__)), studies={})
    for index, name in enumerate(b.STUDIES):
        print(name, flush=True)
        report['studies'][name] = compare(base / name, name, index, args)
        b.write(base / 'report.json', report)


if __name__ == '__main__':
    main()
