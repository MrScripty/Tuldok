"""Time fresh installed CLI processes on two isolated local profiles and a direct CPU control."""
import argparse
from importlib import metadata
import os
from pathlib import Path
import shutil
from statistics import median
import sys

from scripts import benchmark_research as b1, profile_decoder


class Installed(b1.Workflow):
    def __init__(self, profile, template, jobs, design):
        self.launcher = profile / 'bin/tu'
        super().__init__(template, 'tuldok', jobs, design, None)

    def tu(self, command, *args):
        return b1.invoke(self.root, self.launcher, command, 'project', *args)


def measure(flow, task, jobs, design, bench):
    dirs, row = flow.request(task)
    panel = b1.verify_results(dirs['evaluate'], bench, design['metric'], row['count'])
    files = {p.name: b1.file_digest(p) for p in dirs['evaluate'].glob('*.npy')}
    b1.require(len(files) == 48, 'Missing spatial fields.')
    fit, _ = b1.verify_fit(dirs, jobs, 'windows')
    return row, dict(panel=panel, fields=b1.digest(files), fit=fit)


def summarize(rows):
    results = {}
    for task in ('unchanged', 'note', 'evaluator'):
        sample = [r for r in rows if r['task'] == task]
        order = [(pair, label) for pair in range(6)
                 for label in (('before', 'after') if pair % 2 == 0 else ('after', 'before'))]
        b1.require([(r['pair'], r['profile']) for r in sample] == order, 'Missing or reordered pairs.')
        b1.require(all(r['stages'] == (['evaluate'] if task == 'evaluator' else [])
                       and r['seconds'] > 0 for r in sample), 'Unexpected stage or duration.')
        values = {label: median(r['seconds'] for r in sample if r['profile'] == label)
                  for label in ('before', 'after')}
        results[task] = dict(values, ratio=values['after'] / values['before'])
    return results


def compare(base, profiles):
    template, jobs, design, bench = b1.prepare(base, 'plume-world', 'quick', None)
    control = b1.Workflow(template, 'direct', jobs, design, None)
    reference, direct = {}, []
    for task in ['first', 'evaluator', 'evaluator', 'evaluator']:
        row, identity = measure(control, task, jobs, design, bench)
        direct.append(row['seconds'])
        reference[row['count']] = identity
    rows = []
    for group in range(2):
        # A fresh project ID prevents the second set of edits reusing the first group's products.
        workspace = base / f'group-{group}'
        workspace.mkdir()
        template, jobs, design, bench = b1.prepare(workspace, 'plume-world', 'quick', None)
        flows = {}
        for label, profile in profiles.items():
            source = base / f'{group}-{label}' / 'template'
            shutil.copytree(template, source)
            flows[label] = Installed(profile, source, jobs, design)
            _, identity = measure(flows[label], 'first', jobs, design, bench)
            b1.require(identity == reference[1], 'First build changed the study.')
        for pair in range(group * 3, group * 3 + 3):
            for task in ('unchanged', 'note', 'evaluator'):
                for label in list(profiles)[::1 if pair % 2 == 0 else -1]:
                    pressure = profile_decoder.pressure()['cpu']['avg10']
                    row, identity = measure(flows[label], task, jobs, design, bench)
                    b1.require(identity == reference[row['count']], 'Changed control or evaluation.')
                    rows.append(dict(pair=pair, profile=label, cpu_avg10=pressure, **row))
            print('Finished pair', pair, flush=True)
            b1.write(base / 'progress.json', rows)
    return dict(protocol='B17', python=sys.version.split()[0], torch=metadata.version('torch'),
                script=b1.file_digest(Path(__file__)), runner=b1.file_digest(Path(b1.__file__)),
                affinity=sorted(os.sched_getaffinity(0)), direct=direct, reference=reference,
                cache_bytes=sum(p.stat().st_size for p in (profiles['after'] / 'bytecode').rglob('*.pyc')),
                trials=rows, summary=summarize(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('destination', 'before', 'after'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    base = args.destination.resolve()
    profiles = {label: getattr(args, label).resolve() for label in ('before', 'after')}
    b1.require(len(set(profiles.values())) == 2 and all((p / 'bin/tu').is_file() for p in profiles.values()),
               'Choose two separate disposable profiles.')
    b1.require(metadata.version('torch').endswith('+cpu') and len(os.sched_getaffinity(0)) == 1,
               'Use CPU-only torch with single CPU affinity.')
    b1.require(not any((p / '.git').exists() for p in base.parents), 'Choose a fresh directory outside Git.')
    base.mkdir(mode=0o700)
    report = compare(base, profiles)
    b1.write(base / 'report.json', report)
    print(report['summary'])


if __name__ == '__main__':
    main()
