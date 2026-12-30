"""Compare producer checks in two local Tuldok checkouts on a trusted B38 project."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns
from unittest.mock import patch


def worker(folder):
    from tuldok_project import builds, snapshot, v1

    code = folder.parent / 'code'
    commits = set(subprocess.check_output(['git', '-C', code, 'rev-list', 'HEAD'], text=True).splitlines())
    benchmark = json.loads((folder/'benchmarks/validation.json').read_bytes())
    first, *rest = [r['id'] for r in benchmark['metrics']]

    def read():
        return v1.case_readings(folder, 'validation', 'baseline', first, also_metrics=rest or None, limit=5)

    for line in sys.stdin:
        if line.strip() == 'audit':
            with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
                full = read()
                calls = [call.args[2] for call in git.call_args_list]
                git.reset_mock()
                builds._changes(code, commits)
            result = [full, calls, [call.args[2] for call in git.call_args_list]]
        else:
            start = perf_counter_ns()
            changes = builds._changes(code, commits)
            elapsed = perf_counter_ns()-start
            assert all(isinstance(paths, set) for paths in changes.values())
            result = [elapsed/1e6, {key: sorted(paths) for key, paths in changes.items()}]
        print(json.dumps(result, allow_nan=False), flush=True)


def compare(old, new, folder, dest):
    dest.mkdir()
    with ExitStack() as stack:
        workers = {key: stack.enter_context(subprocess.Popen(
            [sys.executable, Path(__file__).resolve(), folder], cwd=source,
            env=dict(os.environ, PYTHONPATH=str(source)), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
            for key, source in [('old', old), ('new', new)]}

        def request(method, message):
            child = workers[method]
            child.stdin.write(message+'\n')
            child.stdin.flush()
            return json.loads(child.stdout.readline())

        original, updated = [request(key, 'audit') for key in workers]
        assert original[0] == updated[0] and original[0]['rows']
        assert updated[1].count('diff-tree') == updated[2].count('diff-tree') == 1
        assert 'diff' not in updated[1]+updated[2]
        (dest/'audit.json').write_text(json.dumps(dict(old=original, new=updated), allow_nan=False))
        expected = None
        for i in range(25):
            for method in (('new', 'old') if i % 2 == 0 else ('old', 'new')):
                ms, changes = request(method, 'time')
                if expected is None:
                    expected = changes
                    (dest/'changes.json').write_text(json.dumps(expected))
                assert changes == expected
                print(folder.parent.name, i, method, ms, sep=',', flush=True)
        for child in workers.values():
            child.stdin.close()
            assert child.wait(timeout=10) == 0


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    if len(sys.argv) == 2:
        worker(Path(sys.argv[1]))
    else:
        compare(*map(Path, sys.argv[1:]))
