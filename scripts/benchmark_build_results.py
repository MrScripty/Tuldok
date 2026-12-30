"""B37. Time evaluator edits on trusted, disposable B1 studies with a private database."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys
import time

from scripts import benchmark_research as b
from scripts.benchmark_evaluator_reverts import upstream


def prepare(base, name, kmnist):
    profile, unit = b.STUDIES[name]
    base.mkdir()
    template, jobs, design, benchmark = b.prepare(base, name, profile, kmnist)
    flow = b.Workflow(template, 'tuldok', jobs, design, None)
    b.write(base/'config.json', dict(jobs=jobs, design=design, benchmark=benchmark, refs=flow.refs))
    dirs, record = flow.request('first')
    identity, training = b.verify_fit(dirs, jobs, unit)
    scores = b.verify_results(dirs['evaluate'], benchmark, design['metric'], 1)
    b.write(base/'first.json', dict(record=record, identity=identity, training=training, scores=scores))


def direct_command(config, dirs, destination):
    direct, _ = b.controls(config['jobs'], config['design']['argument'])
    args, variables = direct['evaluate']
    for stage, path in dict(dirs, evaluate=destination).items():
        args = [arg.replace('../products/' + stage, str(path)) for arg in args]
    return args, variables


def compare(base, offset):
    config, first = b.read(base/'config.json'), b.read(base/'first.json')
    root = base/'tuldok'
    evaluator = root/'code/evaluate.py'
    source = (base/'template/code/evaluate.py').read_text()
    b.require(evaluator.read_text() == source and source.count('report_count = 1') == 1
              and not b.invoke(root, 'git', 'status', '--porcelain'), 'Expected a clean initial study.')

    def tu(command, *args):
        return b.invoke(root, sys.executable, '-m', 'tuldok_project', command, 'project', *args, app=True)

    def select(rows):
        b.require(len(rows) == 3 and {p['reference'] for p in rows} == set(config['refs']),
                  'Expected one product for each stage.')
        return {b.STAGES[config['refs'].index(p['reference'])]: p for p in rows}

    def verify(path, count):
        return b.verify_results(path, config['benchmark'], config['design']['metric'], count)

    initial = select(json.loads(tu('products', '--json')))
    dirs = {key: Path(row['directory']) for key, row in initial.items()}
    original = upstream(dirs)
    history = {row['id'] for row in json.loads(tu('runs', '--json'))}
    b.require(len(history) == 3 and history == {row['run_id'] for row in initial.values()}, 'Unexpected history.')
    (base/'direct').mkdir()
    records = []
    for index, count in enumerate((2, 4, 8, 6, 4, 2, 6, 8)):
        route = ('two', 'one')[(index + offset) % 2]
        evaluator.write_text(source.replace('report_count = 1', f'report_count = {count}'))
        revision = b.commit(root, f'Rank {count} validation cases')
        destination = base/'direct'/str(index)
        args, variables = direct_command(config, dirs, destination)
        order = [route, 'direct'] if (index // 2) % 2 else ['direct', route]
        elapsed = {}
        for mode in order:
            start = time.perf_counter()
            if mode == 'direct':
                output = b.invoke(root/'code', *args, variables=variables)
                expected = verify(destination, count)
            else:
                request = ('build', b.TARGET, '--yes', '--targets-only')
                if mode == 'two':
                    tu(*request)
                    rows = json.loads(tu('products', '--json'))
                else:
                    receipt = json.loads(tu(*request, '--json'))
                    rows = receipt['products']
                products = select(rows)
                actual = verify(Path(products['evaluate']['directory']), count)
            elapsed[mode] = time.perf_counter() - start

        b.require([line.split(b.MARK)[1].strip() for line in output.splitlines() if b.MARK in line] == ['evaluate']
                  and expected == actual and actual['scores'] == first['scores']['scores']
                  and actual['artifacts'] == first['scores']['artifacts'], 'Changed validation result.')
        new = [row for row in json.loads(tu('runs', '--json')) if row['id'] not in history]
        b.require(len(new) == 1 and new[0]['reference'] == b.TARGET and new[0]['state'] == 'succeeded'
                  and new[0]['commit'] == revision and new[0]['id'] == products['evaluate']['run_id'],
                  'Expected one new evaluation at this revision.')
        history.add(new[0]['id'])
        if route == 'one':
            b.require(receipt['ok'] and not receipt['exploratory']
                      and [p['run_id'] for p in rows if not p['reused']] == [new[0]['id']],
                      'Incorrect build result.')
        b.require(upstream(dirs) == original and all(products[k]['run_id'] == initial[k]['run_id']
                  and products[k]['directory'] == str(dirs[k]) for k in ('fit', 'data')), 'Upstream change.')
        records.append(dict(count=count, order=order, seconds=elapsed, revision=revision,
                            run=new[0]['id'], validation=actual))
        b.write(base/'progress.json', records)
        print(base.name, count, elapsed, flush=True)
    identity, _ = b.verify_fit(dirs, config['jobs'], b.STUDIES[base.name][1])
    b.require(identity == first['identity'], 'Dataset or fit changed.')
    times = {key: median(r['seconds'][key] for r in records if key in r['seconds'])
             for key in ('one', 'two', 'direct')}
    return dict(medians=times, requests=[dict(count=r['count'], order=r['order'], seconds=r['seconds'])
                                         for r in records])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--kmnist', type=Path, help='Prepare all three initial fits using this KMNIST folder.')
    source.add_argument('--prepared', action='store_true', help='Reuse the untouched initial fits in destination.')
    args = parser.parse_args()
    root = args.destination.resolve()
    if args.kmnist:
        root.mkdir()
        for name in b.STUDIES:
            prepare(root/name, name, args.kmnist.resolve())
    result = {name: compare(root/name, i) for i, name in enumerate(b.STUDIES)}
    b.write(root/'timing.json', result)


if __name__ == '__main__':
    main()
