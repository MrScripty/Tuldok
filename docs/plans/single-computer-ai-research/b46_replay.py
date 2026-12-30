"""Compare the same known run across three local diagnostic reads."""
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

from tuldok_project import launcher

FIELDS = ('id', 'state', 'exit_status', 'strays', 'problem', 'gpu_report', 'product')
LOGS = ('stdout', 'stderr', 'stdout_bytes', 'stderr_bytes')


def cli(*args):
    raw = subprocess.check_output([sys.executable, '-m', 'tuldok_project', *args, '--json'], timeout=30)
    return json.loads(raw)


def read(folder, run, method):
    start = perf_counter_ns()
    row = cli('run', folder, run, *(['--logs'] if method == 'combined' else []))
    if method == 'combined':
        logs = row['logs']
    else:
        found = cli('progress', folder, run) if method == 'separate' else launcher.progress(row['directory'])
        logs = {k: found[k] for k in LOGS}
    answer = {k: row.get(k) for k in FIELDS}
    encoded = json.dumps(dict(answer, logs=logs), sort_keys=True)
    return encoded, perf_counter_ns() - start


def check(name, folder, run):
    before = cli('runs', folder)
    methods = ('separate', 'combined', 'python')
    expected = None
    for iteration, order in enumerate([methods, *permutations(methods)]):
        for method in order:
            result, ns = read(folder, run, method)
            if expected is None:
                expected = result
                row = json.loads(result)
                assert row['id'] == run and row['strays'] == 0
                if name == 'cpu':
                    assert row['state'] == 'failed' and row['exit_status'] == 1
                    assert row['logs']['stderr'] == 'validation split is empty\n'
                    assert row['logs']['stdout'] == 'x' * 8191 + '\n'
                    assert row['logs']['stdout_bytes'] == 9001
                else:
                    assert row['exit_status'] == 0 and row['logs'] == dict(
                        stdout='', stderr='', stdout_bytes=0, stderr_bytes=0)
                    if name == 'refused':
                        assert row['state'] == 'failed' and row['product'] is None
                        assert row['gpu_report']['stop'] == 'ownership' and row['gpu_report']['samples'] == 43
                    else:
                        assert row['state'] == 'succeeded' and row['product'] is not None
                        assert row['gpu_report']['stop'] is None
            assert result == expected, (name, method)
            print(name, iteration, method, ns, sep=',', flush=True)
    assert cli('runs', folder) == before


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled.')
    gpu, successful, rejected, cpu, failed = sys.argv[1:]
    check('refused', Path(gpu), rejected)
    check('published', Path(gpu), successful)
    check('cpu', Path(cpu), failed)
