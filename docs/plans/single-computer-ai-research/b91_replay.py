"""Run before and after the change on trusted B42 and F12 archives."""
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from unittest.mock import patch

from b58_replay import TASKS, encoded, load
from tuldok_project import integrity, saved_cases, v1

PAIRS = [[code+'_'+action for action in ('deliver', 'omit')] for code in ('cc', 'ck', 'kc', 'kk')]
METRICS = sum(PAIRS, [])


def pilots(source):
    with tempfile.TemporaryDirectory() as tmp:
        for key, metric in [('byte-decoder', 'nll'), ('character-flow', 'energy'), ('plume-world', 'endpoint')]:
            checkout = Path(tmp)/key
            subprocess.run(['git', 'clone', '-q', source/key/'study.bundle', checkout], check=True)
            name, kind, arms = TASKS[key]
            yield key, v1.compare_saved_seed_metrics(checkout/'project', source/key/'lineage', name, [metric],
                                                     arms=arms, arm_type=kind, verify_inputs=True, follow=True)


def compare(folder, selection, **options):
    outputs = folder/'outputs'
    pin = sha256((outputs/'products.json').read_bytes()).hexdigest()
    pairs = PAIRS[selection]
    return v1.compare_saved_seed_metrics(folder/'workspace/project', outputs, 'veto', sum(pairs, []),
                                         arms=['signal', 'constant', 'clock'], limit=1, verify_inputs=True,
                                         expect_inventory=pin, metric_pairs=pairs, **options)


def split(folder):
    return [compare(folder, subset, paired_change='describe') for subset in (slice(2), slice(2, 4))]


def joint(folder, mode='describe'):
    return compare(folder, slice(None), paired_change=mode, reading_limit=262144)


def baseline(archive, veto):
    result = dict(pilots(archive))
    for key in ('study', 'replay'):
        folder = veto/key
        with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as reads:
            try:
                compare(folder, slice(None), paired_change='describe')
            except v1.Error as exc:
                assert '262,144' in str(exc) and not reads.call_count
            else:
                raise AssertionError('Expected the default refusal.')
        result[key] = split(folder)
        print(key, 'baseline recorded', flush=True)
    return result


def check_overlap(folder, joint_report):
    # One ungrouped, lower-is-better reading per (case, metric) in these exports.
    panel = {metric: [[] for _ in range(512)] for metric in METRICS}
    for run in joint_report['runs']:
        arms = []
        for label in ('constant', 'clock'):
            path = folder/'outputs'/run['arms'][label]['run_id']/'results.json'
            arms.append({(r['metric'], r['case']): r['value'] for r in load(path)['values']})
        for metric, cases in panel.items():
            for i, values in enumerate(cases):
                key = metric, f'pair-{i}'
                values.append(arms[1][key]-arms[0][key])
    primary = panel[METRICS[0]]
    answer = {}
    for key, result in zip(METRICS[1:], joint_report['metrics'][1:], strict=True):
        overlap = dict(worse=0, tied=0, better=0, unanimous_both=0)
        for first, other in zip(primary, panel[key], strict=True):
            if math.fsum(first) > 0:
                total = math.fsum(other)
                overlap['worse' if total > 0 else 'better' if total < 0 else 'tied'] += 1
                overlap['unanimous_both'] += min(first) > 0 and min(other) > 0
        assert result['comparisons'][0]['primary_overlap'] == overlap
        answer[key] = overlap
    return answer


def check_tests(folder):
    # Check arithmetic only, without changing the descriptive F12 protocol.
    tested = joint(folder, 'independent-seeds')
    raw = []
    for change in tested['paired_changes']:
        values = change['by_seed']
        n = len(values)-values.count(0)
        wins = sum(v > 0 for v in values)
        p = sum(math.comb(n, j) for j in range(n+1) if abs(2*j-n) >= abs(2*wins-n))/2**n
        assert n and change['sign_test']['p_two_sided'] == p
        raw.append(p)
    for test, p in zip(tested['paired_changes'], raw, strict=True):
        adjusted = max(q*sum(v >= q for v in raw) for q in raw if q <= p)
        assert test['sign_test']['p_holm'] == min(1., adjusted)


def check(folder, prior, cells):
    with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as read:
        assert split(folder) == prior and read.call_count == 128
        read.reset_mock()
        report = joint(folder)
        assert read.call_count == 64
    for part in prior:
        for key in report.keys()-{'metrics', 'paired_changes'}:
            assert part[key] == report[key]
    assert report['paired_changes'] == prior[0]['paired_changes']+prior[1]['paired_changes']
    for change in report['paired_changes']:
        prefix = change['before'][:2]
        c, k = (cells[prefix+a]['by_seed'] for a in 'ck')
        for left, right, observed in zip(c, k, change['by_seed'], strict=True):
            assert abs(right-left-observed) < 1e-12
    for new, old in zip(report['metrics'], prior[0]['metrics']+prior[1]['metrics'], strict=True):
        def common(metric):
            return {**metric, 'comparisons': [{k: v for k, v in metric['comparisons'][0].items()
                                               if k != 'primary_overlap'}]}
        assert common(new) == common(old)
    check_tests(folder)
    return report, check_overlap(folder, report)


def measure(folder, prior, report):
    methods = dict(split=(split, prior), joint=(joint, report))
    elapsed = {key: [] for key in methods}
    for order in [list(methods)]+[list(methods), list(reversed(methods))]*3:
        for name in order:
            method, expected = methods[name]
            integrity._files.close()
            start = perf_counter_ns()
            result = method(folder)
            elapsed[name].append(perf_counter_ns()-start)
            assert result == expected
    return dict(elapsed_ns=elapsed, medians_ns={k: median(v[1:]) for k, v in elapsed.items()})


def replay(archive, veto, before):
    summary = {}
    for key, report in pilots(archive):
        assert report == before[key]
        summary[key] = sha256(encoded(report)).hexdigest()
    for name in ('study', 'replay'):
        folder = veto/name
        report, overlap = check(folder, before[name], load(veto/'repeat.json')['cells'])
        times = measure(folder, before[name], report)
        summary[name] = dict(**times, overlap=overlap, report_sha256=sha256(encoded(report)).hexdigest())
        print(name, times['medians_ns'], flush=True)
    return summary


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    source, steering, previous = map(Path, sys.argv[1:4])
    if len(sys.argv) == 4:
        with previous.open('xb') as stream:
            stream.write(encoded(baseline(source, steering)))
    else:
        results = replay(source, steering, load(previous))
        with Path(sys.argv[4]).open('x') as stream:
            print(json.dumps(results, indent=2), file=stream)
