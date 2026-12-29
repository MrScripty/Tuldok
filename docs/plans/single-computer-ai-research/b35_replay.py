"""Run one B35 round using the selected Tuldok checkout on PYTHONPATH."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from b31_replay import cached, combined, expand, tasks
from tuldok_project import snapshot, v1


def measure(read, expected):
    with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
        assert read() == expected
    times = []
    for _ in range(3):
        start = perf_counter_ns()
        result = read()
        times.append((perf_counter_ns() - start) / 1e6)
        assert result == expected
    commands = [call.args[2] for call in git.call_args_list]
    return dict(ms=times, git=len(commands), contents=commands.count('cat-file'))


def replay(args):
    results = {}
    for name, panel in tasks(args.clones, args.cases, args.replication):
        expected = json.loads((args.rankings / (name + '.json')).read_bytes())
        if args.control:
            def read(panel=panel):
                return [cached(*task) for task in panel]

            fields = ('metric', 'better', 'counts', 'rows', 'omitted')
            expected = [[{k: r[k] for k in fields} for r in pair] for pair in expected]
        else:
            def read(panel=panel):
                return [expand(combined(*task)) for task in panel]

        results[name] = measure(read, expected)

    if not args.control:
        def seeds():
            return v1.compare_saved_seeds(args.clones / 'jepa/project', args.replication / 'study/outputs',
                                          'test', 'sharp', arms=('objective', 'direct', 'jepa'))

        if args.freeze:
            with args.seeds.open('x') as out:
                json.dump(seeds(), out)
        results['seeds'] = measure(seeds, json.loads(args.seeds.read_bytes()))
    return results


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled.')
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('clones', 'cases', 'replication', 'rankings', 'seeds'):
        parser.add_argument(arg, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--control', action='store_true')
    mode.add_argument('--freeze', action='store_true')
    print(json.dumps(replay(parser.parse_args())))
