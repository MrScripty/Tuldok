"""B45. Use trusted B31 checkouts, copies and fully observed flat products on Linux."""
import argparse
import csv
import inspect
from itertools import permutations
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter_ns

import b31_replay as b

# Give the independent Python control only the standard library imports it needs.
DIRECT = ("import hashlib, json, sys\nfrom pathlib import Path\n" + inspect.getsource(b.control)
          + "\nprint(json.dumps(control(None, Path(sys.argv[1]), *sys.argv[2:5], json.loads(sys.argv[5]))))")
FIELDS = ('metric', 'better', 'counts', 'rows', 'omitted')


def run(root, *args):
    return json.loads(subprocess.check_output(
        [sys.executable, *args], cwd=root, env=dict(os.environ, PYTHONPATH=str(root)),
        timeout=90, stdin=subprocess.DEVNULL))


def request(task):
    first, *extra = task[-1]
    return ('-m', 'tuldok_project', 'compare-saved-cases', *task[:-1], first,
            *(arg for metric in extra for arg in ('--also', metric)), '--json')


def check(task, args):
    command = request(task)
    original = run(args.original, *command)
    updated = run(args.updated, *command)
    if original != updated or updated['fit_lineage_verified']:
        raise ValueError('The diagnosis or its scope changed.')
    reports = [{k: item[k] for k in FIELDS} for item in b.expand(updated)]
    if b.control(*task) != reports:
        raise ValueError('Independent case rankings disagree.')
    return updated, reports


def measure(task, args, expected, reports):
    command = request(task)
    routes = dict(original=(args.original, *command), updated=(args.updated, *command),
                  direct=(args.original, '-I', '-c', DIRECT, *task[1:-1], json.dumps(task[-1])))
    for i, order in enumerate([tuple(routes), *permutations(routes), *permutations(routes)]):
        times = {}
        for name in order:
            start = perf_counter_ns()
            result = run(*routes[name])
            times[name] = (perf_counter_ns()-start) / 1e6
            if result != (reports if name == 'direct' else expected):
                raise ValueError(f'{name} disagrees with the reference.')
        yield dict(round=i, order=' '.join(order), **times)


def main(args):
    for name, cases in b.tasks(args.clones, args.cases, args.replication):
        answers = [check(task, args) for task in cases]
        if name == 'jepa':
            command = ('-m', 'tuldok_project', 'compare-saved-seeds', *cases[0][:3], 'sharp',
                       '--arms', 'objective', 'direct', 'jepa', '--json')
            if run(args.updated, *command) != run(args.original, *command):
                raise ValueError('Seed reports differ.')
        rounds = list(measure(cases[0], args, *answers[0]))
        if name == 'byte-decoder':
            writer = csv.DictWriter(sys.stdout, fieldnames=['study', *rounds[0]], lineterminator='\n')
            writer.writeheader()
        writer.writerows(dict(study=name, **row) for row in rounds)
        sys.stdout.flush()
        print(name, {route: statistics.median(r[route] for r in rounds[1:])
                     for route in ('original', 'updated', 'direct')}, file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('original', 'updated', 'clones', 'cases', 'replication'):
        parser.add_argument(key, type=Path)
    main(parser.parse_args())
