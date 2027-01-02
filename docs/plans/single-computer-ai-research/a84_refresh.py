"""Run one measured refresh against a trusted root and a disposable copy."""
from hashlib import sha256
import json
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from tuldok_project import research_collection


def cpu_seconds():
    return sum(r.ru_utime+r.ru_stime for r in map(getrusage, (RUSAGE_SELF, RUSAGE_CHILDREN)))


def run(root, source):
    with TemporaryDirectory() as tmp:
        destination = Path(tmp)/'collection.json'
        before = source.read_bytes() if source else None
        if source:
            destination.write_bytes(before)
        cpu = cpu_seconds()
        start = perf_counter_ns()
        receipt = research_collection.refresh(destination, [root], branches=True)
        wall = perf_counter_ns()-start
        seconds = cpu_seconds()-cpu
        result = destination.read_bytes()
        return dict(wall_ns=wall, cpu_s=seconds, sha256=sha256(result).hexdigest(),
                    unchanged=before == result, repositories=receipt['repositories'],
                    projects=receipt['projects'], studies=receipt['studies'],
                    added=len(receipt['added']), updated=len(receipt['updated']),
                    receipt=sha256(json.dumps(receipt, sort_keys=True).encode()).hexdigest())


if __name__ == '__main__':
    root, *initial = map(Path, sys.argv[1:])
    print(json.dumps(run(root, *initial) if initial else run(root, None)))
