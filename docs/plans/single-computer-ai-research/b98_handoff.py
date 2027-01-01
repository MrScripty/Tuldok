"""Run the B87 handoff checks with an extra post-timing comparison of all producer chains."""
from pathlib import Path
import sys

import b87_replay
from b93_replay import PINS
from tuldok_project import v1


def handoff(archive, baseline, output, order):
    original = b87_replay.verify
    reports = {}
    for study, name in b87_replay.STUDIES:
        path = archive/study/'lineage'
        reports[path] = (name, PINS[study], v1.verify_saved_benchmark_inputs(path, name, expect=PINS[study]))

    def check(source, target, result, expected):
        original(source, target, result, expected)
        benchmark, pin, report = reports[source]
        assert len(report['roots']) == 4
        assert v1.verify_saved_benchmark_inputs(target, benchmark, expect=pin) == report

    b87_replay.verify = check
    try:
        b87_replay.run(archive, baseline, output, 'follow-'+order)
    finally:
        b87_replay.verify = original


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5 or sys.argv[4] not in ('forward', 'reverse'):
        raise SystemExit('Enable assertions and specify ARCHIVE BASELINE OUTPUT forward|reverse')
    handoff(*map(Path, sys.argv[1:4]), sys.argv[4])
