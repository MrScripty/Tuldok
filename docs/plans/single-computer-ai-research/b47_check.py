"""Independently check the retained files and export B47 timings in request order."""
import csv
import hashlib
import json
from pathlib import Path
import sys

ENGINES = ('metaflow', 'direct', 'tuldok')
STUDIES = ('byte-decoder', 'character-flow', 'plume-world')


def read(path):
    return json.loads(path.read_bytes())


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def check(folder, engine):
    repo = folder / engine
    result = read(folder / f'{engine}.json')
    retry = (folder / f'{engine}.retry').read_text()
    if engine == 'tuldok':
        assert 'Done: 1 run succeeded, 2 already built.' in retry
        runs = list((repo / 'products').glob('*/runs/*'))
        assert len(runs) == 4
        paths = [d / 'output/results.json' for d in runs if (d / 'output/results.json').exists()]
        assert sum('B47 deliberate evaluator failure' in (p.parent.parent / 'stderr.log').read_text()
                   for p in paths) == 1
        trace, = (repo / 'products').glob('*/runs/*/output/trace.jsonl')
    else:
        paths = [folder / f'{engine}-failed-output/results.json', repo / 'products/evaluate/results.json']
        trace = repo / 'products/fit/trace.jsonl'
        if engine == 'metaflow':
            origin = (repo / 'failed.id').read_text().strip()
            assert origin and origin != (repo / 'recovered.id').read_text().strip()
            for stage in ('fit', 'start'):
                assert f'Cloning previously run task {origin}/{stage}/' in retry
            assert (repo / 'launches.log').read_text().splitlines() == ['data', 'fit', 'evaluate', 'evaluate']
        assert [s for s in retry.splitlines() if 'BENCH_STAGE_STARTED' in s][0].endswith(' evaluate')
        assert retry.count('BENCH_STAGE_STARTED') == 1
    failed, recovered = [read(p)['values'] for p in paths]
    updates = [json.loads(line) for line in trace.read_bytes().splitlines()]
    assert [row['step'] for row in updates] == list(range(1, 17))
    assert result['result']['fit']['trace'] == digest(updates)
    assert failed == recovered and digest(failed) == result['result']['validation']['scores']
    return result, len(failed)


def export(root, rounds):
    rows = []
    evidence = {}
    for i in range(rounds):
        for study in STUDIES:
            for engine in ENGINES[i:] + ENGINES[:i]:
                report, n = check(root / f'{study}-{i}', engine)
                fingerprint = digest(report['result'])
                assert fingerprint == evidence.setdefault(study, fingerprint)
                times = [float(report['seconds'][k]) for k in ('setup', 'failure', 'quarantine', 'retry')]
                assert all(t > 0 for t in times)
                rows.append([i, study, engine, *times, n, fingerprint])
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['round', 'study', 'engine', 'setup_s', 'failure_s', 'quarantine_s', 'retry_s',
                     'observations', 'evidence_sha256'])
    writer.writerows(rows)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions.')
    export(Path(sys.argv[1]), 1 if sys.argv[2:] == ['--rehearse'] else 3)
