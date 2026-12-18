"""Read-only CLI diagnostic. Run with an isolated profile on a reproduced study."""
import argparse
from collections import Counter
from contextlib import ExitStack
from functools import wraps
import hashlib
import json
import os
import resource
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch


def inspect_commands(folder, path):
    text = path.read_text(encoding='utf8')
    receipt = json.loads(text.split('```tuldok-replay-v1\n')[-1].split('\n```')[0])
    capture = ['evidence', folder]
    for stage in ('validation', 'final'):
        for target in receipt[stage]:
            capture.extend(['--' + stage, target])
    return {'validation': ['resume', folder, str(path), '--json'],
            'all': ['resume', folder, str(path), '--json', '--include-final'],
            'capture': capture}


def process_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def measure(commands, compare_with=None):
    routes = [('current', None)]
    if compare_with:
        routes = [('before', compare_with.resolve()), ('after', Path(__file__).resolve().parents[3])]
        for _, root in routes:
            if not (root / 'tuldok_project' / '__main__.py').is_file():
                raise ValueError('Choose a Tuldok source checkout.')
    for attempt in range(6 if compare_with else 3):
        for name, arguments in commands.items():
            answers = set()
            for route, root in routes:
                env = dict(os.environ, PYTHONPATH=str(root)) if root else None
                start, cpu = time.monotonic(), process_cpu()
                output = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', *arguments], env=env)
                elapsed, used = time.monotonic() - start, process_cpu() - cpu
                result = json.loads(output)
                if name != 'capture' and (result['state'] != 'matched' or result['plan']['counts']['build']):
                    raise ValueError('Run on a reproduced copy with all selected files available.')
                digest = hashlib.sha256(output).hexdigest()
                answers.add(digest)
                print(json.dumps(dict(operation=name, attempt=attempt + 1, route=route, elapsed=round(elapsed, 4),
                                      cpu=round(used, 4), sha256=digest)), flush=True)
            if len(answers) != 1:
                raise ValueError('Different CLI answers in a matched pair.')
        routes.reverse()


def trace(arguments):
    # Instrument the actual CLI in a separate process. Never collect paths or command arguments.
    from tuldok_project import __main__ as cli, builds, dependencies, integrity, replay, snapshot, store
    calls, seconds = Counter(), Counter()

    def timed(name, original):
        @wraps(original)
        def counted(*args, **kwargs):
            label = name
            if name == '_git':
                label += '.' + args[2]
            calls[label] += 1
            start = time.monotonic()
            try:
                return original(*args, **kwargs)
            finally:
                seconds[label] += time.monotonic() - start
        return counted

    with ExitStack() as stack:
        for module, names in [(store, 'open_project'), (store.Project, '_documents'),
                              (builds, 'status'), (snapshot, '_git _materialize _intact prepare proposed file_at'),
                              (dependencies, 'capture'), (integrity, 'tree_digest'), (replay, '_inputs _files')]:
            for name in names.split():
                stack.enter_context(patch.object(module, name, timed(name, getattr(module, name))))
        with open(os.devnull, 'w') as sink, patch.object(sys, 'stdout', sink):
            code = cli.main(arguments)
        if code:
            raise SystemExit(code)
    print(json.dumps(dict(calls=calls, inclusive_seconds={k: round(v, 4) for k, v in seconds.items()})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('receipt', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--compare-with', type=Path, help='alternate the old checkout with this candidate')
    mode.add_argument('--trace', choices=['validation', 'all', 'capture'])
    args = parser.parse_args()
    if not os.environ.get('TULDOK_DATABASE_URL') or not os.environ.get('TULDOK_PROJECT_HOME'):
        parser.error('Set both a private project store and a disposable database.')
    commands = inspect_commands(args.folder, args.receipt)
    if args.trace:
        trace(commands[args.trace])
    else:
        measure(commands, args.compare_with)
