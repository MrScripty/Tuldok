"""Check three real quick projects against the same private B21 installations."""
import argparse
import os
from pathlib import Path

from scripts import benchmark_research as base
from scripts.benchmark_decoder_startup import MODES


def check(root, installs, data):
    root.mkdir(mode=0o700)
    envs, = (installs / 'template/products').glob('*/environments')
    tools = {mode: str(envs / mode / 'bin/python') for mode in ('compiled', 'ordinary')}
    tools['direct'] = tools['compiled']
    result = dict(script=base.file_digest(Path(__file__)), studies={})
    for i, (study, (_, unit)) in enumerate(base.STUDIES.items()):
        folder = root / study
        folder.mkdir()
        record = result['studies'][study] = dict(trials=[], panels={})
        for mode in MODES[i:] + MODES[:i]:
            run = folder / mode
            run.mkdir()
            extra = [data] if study == 'character-flow' else []
            base.invoke(run, tools[mode], base.ROOT / 'examples' / study / 'prepare.py',
                        run / 'template', *extra, '--profile', 'quick', app=True)
            template, jobs, design, bench = base.instrument(run / 'template', 'cpu')
            flow = base.Workflow(template, 'direct' if mode == 'direct' else 'tuldok', jobs, design, None,
                                 python=tools[mode])
            requests = []
            for task in ('first', 'note', 'evaluator'):
                dirs, row = flow.request(task)
                fit, _ = base.verify_fit(dirs, jobs, unit)
                panel = base.verify_results(dirs['evaluate'], bench, design['metric'], row['count'])
                base.require(record.setdefault('fit', fit) == fit, 'Different data, trace, weights or checkpoint.')
                base.require(record['panels'].setdefault(str(row['count']), panel) == panel, 'Different evaluation.')
                requests.append(row)
                print(study, mode, task, row['seconds'], flush=True)
            record['trials'].append(dict(mode=mode, requests=requests))
            base.write(root / 'progress.json', result)
    base.write(root / 'report.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('destination', 'installs', 'kmnist'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    target = args.destination.resolve()
    base.require(os.environ.get('TULDOK_DATABASE_URL') and not any((p / '.git').exists() for p in target.parents),
                 'Use a fresh directory outside Git and disposable PostgreSQL.')
    check(target, args.installs.resolve(strict=True), args.kmnist.resolve(strict=True))
