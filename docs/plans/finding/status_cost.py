"""Measure repeated service reads on an isolated study. Select the revision with PYTHONPATH."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
from time import monotonic
from unittest.mock import patch

from tuldok_project import result_rows, results, service, store


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def measure(folder, repeats):
    actor = dict(kind='owner', scopes=['inspect'])
    reader = service.Service(folder)
    operations = ('status', 'results_overview')
    expected = {}
    times = {name: [] for name in operations}

    def read(name):
        start = monotonic()
        answer = reader.call(name, {}, actor)
        elapsed = monotonic() - start
        digest = fingerprint(answer)
        if expected.setdefault(name, digest) != digest:
            raise ValueError(f'{name} changed during measurement.')
        return elapsed

    try:
        cold = read('status')
        for _ in range(repeats):
            for name in operations:
                times[name].append(read(name))
        counts = {}
        for name in operations:
            with patch.object(results, 'write_results', wraps=results.write_results) as write:
                read(name)
                counts[name] = write.call_count
        # Independently compare all candidate save bytes and recorded digests
        # across revisions, without writing or publishing anything.
        with store.open_project(folder) as project:
            files = result_rows.file_texts(project._connection, project.schema)
            expected['save_targets'] = fingerprint(files)
        return dict(cold_status=cold, seconds=times, renders=counts, digests=expected, targets=len(files))
    finally:
        reader.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--compare', type=Path, help='Check against an earlier JSON measurement')
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('Choose a positive repeat count.')
    if not os.environ.get('TULDOK_DATABASE_URL') or not os.environ.get('TULDOK_PROJECT_HOME'):
        parser.error('Use a disposable database and private store.')
    measured = measure(args.folder, args.repeats)
    if args.compare:
        previous = json.loads(args.compare.read_text())
        if previous['digests'] != measured['digests']:
            raise ValueError('The service answers or file targets differ.')
        measured['faster'] = {name: median(times) < median(previous['seconds'][name])
                              for name, times in measured['seconds'].items()}
    print(json.dumps(measured))
