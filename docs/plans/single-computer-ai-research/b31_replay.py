"""Replay B31 on the four retained, previously checksum-verified archives."""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

from tuldok_project import v1


def tasks(clones, cases, replication):
    for name in ('byte-decoder', 'character-flow', 'plume-world', 'jepa'):
        project = clones / name / 'project'
        if name == 'jepa':
            root = replication / 'study' / 'outputs'
            benchmark = 'test'
            pairs = [('jepa-s' + x, 'direct-s' + x) for x in '203 211 223 227 233 239 251 263 269 277 281 293'.split()]
        else:
            root = cases / name / 'outputs'
            prior = [json.loads((root.parent / f'seed-{seed}.json').read_bytes()) for seed in (17, 29)]
            benchmark = prior[0]['benchmark'].split('/')[1]
            pairs = [(p['candidate']['subject'], p['baseline']['subject']) for p in prior]
        doc = json.loads((project / 'benchmarks' / (benchmark + '.json')).read_bytes())
        directions = {m['id']: m['better'] for m in doc['metrics'] if m['better'] in ('lower', 'higher')}
        yield name, [(project, root, benchmark, a, b, directions) for a, b in pairs]


@lru_cache(maxsize=16384)
def auxiliary_digest(path, identity):
    return hashlib.sha256(path.read_bytes()).digest()


def control(project, root, benchmark, left, right, directions, *, reuse=False):
    # Independent reader for these trusted, static, flat and fully observed exports only.
    inventory = json.loads((root / 'products.json').read_bytes())
    subjects = {r['subject']: r for r in inventory['products'] if r['reference'] == 'benchmarks/' + benchmark}

    def read(subject):
        item = subjects[subject]
        digest = hashlib.sha256(b'tuldok-output-v1\0')
        scores = {m: {} for m in directions}
        for path in sorted((root / item['run_id']).iterdir()):
            if reuse and path.name != 'results.json':
                st = path.stat()
                leaf = auxiliary_digest(path, (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
            else:
                data = path.read_bytes()
                leaf = hashlib.sha256(data).digest()
            digest.update(b'f' + path.name.encode() + b'\0' + leaf)
            if path.name == 'results.json':
                values = json.loads(data)
                assert values['subject'] == subject and values['benchmark'] == benchmark
                for row in values['values']:
                    if row['metric'] in directions:
                        key = ';'.join(f'{k}={v}' for k, v in sorted(row.get('group', {}).items()))
                        group = scores[row['metric']]
                        assert (row['case'], key) not in group
                        group[row['case'], key] = row['value']
        assert digest.hexdigest() == item['content_sha256']
        return scores

    a, b = read(left), read(right)
    reports = []
    for metric, better in directions.items():
        assert a[metric] and a[metric].keys() == b[metric].keys()
        sign = 1 if better == 'higher' else -1
        gaps = sorted(((v - b[metric][k])*sign, k) for k, v in a[metric].items())
        rows = [dict(case=k[0], group=k[1], candidate=a[metric][k], baseline=b[metric][k],
                     difference=a[metric][k] - b[metric][k]) for _, k in gaps[:20]]
        counts = dict(regressed=sum(d < 0 for d, k in gaps), improved=sum(d > 0 for d, k in gaps),
                      tied=sum(d == 0 for d, k in gaps), unavailable=0, candidate_only=0, baseline_only=0)
        reports.append(dict(metric=metric, better=better, counts=counts, rows=rows, omitted=len(gaps)-len(rows)))
    return reports


def cached(*task):
    return control(*task, reuse=True)


def serial(*task):
    return [v1.compare_saved_cases(*task[:-1], metric) for metric in task[-1]]


def combined(*task):
    first, *others = task[-1]
    return v1.compare_saved_cases(*task[:-1], first, also=others)


def expand(report):
    if report['format'] == 'tuldok_saved_cases_v1':
        return [report]
    assert report['format'] == 'tuldok_saved_case_metrics_v1'
    shared = {k: v for k, v in report.items() if k not in ('format', 'metrics')}
    return [dict(format='tuldok_saved_cases_v1', **shared, **m) for m in report['metrics']]


def replay(name, panel, output, before, reuse):
    saved = output / (name + '.json')
    if before:
        if saved.exists():
            raise FileExistsError(saved)
        expected = [serial(*task) for task in panel]
        saved.write_text(json.dumps(expected))
    else:
        expected = json.loads(saved.read_bytes())
        for task, reports in zip(panel, expected, strict=True):
            cli = [sys.executable, '-m', 'tuldok_project', 'compare-saved-cases', *task[:-1]]
            first, *others = task[-1]
            flags = [arg for m in others for arg in ('--also', m)]
            data = subprocess.check_output([*cli, first, *flags, '--json'])
            assert expand(json.loads(data)) == reports
    readers = [control, serial] if before else [control, serial, combined]
    if reuse:
        readers = [cached, combined]
    trials = {fn.__name__: [] for fn in readers}
    sizes = {}
    for i in range(7):
        for fn in (readers if i % 2 else reversed(readers)):
            start = time.perf_counter_ns()
            answers = [fn(*task) for task in panel]
            size = sum(len(json.dumps(r, separators=(',', ':'), ensure_ascii=False).encode())
                       for result in answers for r in (result if fn is serial else [result]))
            ms = (time.perf_counter_ns() - start) / 1e6
            assert sizes.setdefault(fn.__name__, size) == size
            for answer, original in zip(answers, expected, strict=True):
                if fn in (control, cached):
                    for actual, full in zip(answer, original, strict=True):
                        assert full['complete'] and actual == {k: full[k] for k in actual}
                else:
                    assert (expand(answer) if fn is combined else answer) == original
            if i:
                trials[fn.__name__].append(ms)
    return {key: dict(ms=v, bytes=sizes[key], median=statistics.median(v)) for key, v in trials.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('clones', 'cases', 'replication', 'output'):
        parser.add_argument(arg, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--before', action='store_true')
    mode.add_argument('--reuse-digests', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    for name, panel in tasks(args.clones, args.cases, args.replication):
        print(json.dumps({name: replay(name, panel, args.output, args.before, args.reuse_digests)}), flush=True)
