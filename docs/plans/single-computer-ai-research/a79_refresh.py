"""Measure an incremental refresh when one new branch tip is already known."""
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter


def measure(before, expected, checkout, revision, destination):
    initial = before.read_bytes()
    target = expected.read_bytes()
    for i in range(6):
        for method in (['all', 'selected'] if i % 2 == 0 else ['selected', 'all']):
            destination.write_bytes(initial)
            args = ['--branches'] if method == 'all' else ['--revision', revision, '--with-branch-names']
            start = perf_counter()
            output = subprocess.check_output([sys.executable, '-m', 'tuldok_project', 'refresh-map',
                                              destination, checkout, *args, '--json'])
            duration = perf_counter()-start
            report = json.loads(output)
            if destination.read_bytes() != target or len(report['added']) != 1:
                raise ValueError('Expected exactly the same new study and Map bytes as the original full refresh.')
            print(json.dumps(dict(round=i, method=method, seconds=duration, projects=report['projects'])), flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('Supply original Map, expected full Map, checkout and new revision.')
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        measure(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(tmp)/'research.json')
