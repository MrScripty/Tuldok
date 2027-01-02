"""Reproduce the paired clock checks with the trusted Steering clocks project."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from tuldok_project import v1


def verify(raw, summary, method, report):
    assert report['status'] == 'descriptive' and report['units'] == 1 and report['interval'] is None
    assert report['pairs'][0]['paired'] == 144
    assert report['weighting'] == 'sum_of_case_medians'
    rows = []
    totals = {}
    for block in raw['fits']:
        gaps, peak = {}, {}
        for key in ('assigned', method):
            times = [row[key] for row in block['times']]
            assert len(times) == 6
            # Use integer sums of the middle pair. Keep twice the nanoseconds.
            wall, cpu = [sum(sorted(col)[2:4]) for col in zip(*times, strict=True)]
            totals.setdefault(key, [0, 0])
            totals[key][0] += wall
            totals[key][1] += cpu
            gaps[key] = wall-cpu
            peak[key] = max(range(6), key=lambda i: times[i][0]-times[i][1])
        change = gaps[method]-gaps['assigned']
        rows.append((abs(change), str(block['seed']), change, peak, block))
    _, case, change, peak, block = sorted(rows, key=lambda r: (-r[0], r[1]))[0]
    row, = report['clocks']['examples']
    assert row['case'] == case and 2*row['gap_change'] == change
    for side, key in [('baseline', 'assigned'), ('candidate', method)]:
        witness = row[side]['largest_gap']
        index = peak[key]
        assert witness['group']['repeat'] == str(index+1)
        assert witness['group']['order'] == ' '.join(block['times'][index])
        assert [witness['elapsed'], witness['thread']] == block['times'][index][key]
    decisions = []
    for i, (clock, check) in enumerate(zip(('elapsed_ms', 'thread_ms'),
                                          (report['costs'], report['clocks']['thread_costs']), strict=True)):
        for side, key in [('baseline', 'assigned'), ('candidate', method)]:
            total = check[side+'_median']
            assert 2*total == totals[key][i]
            assert abs(total - summary[key][clock]*1e6) <= 1
        met = 100*totals[method][i] <= 95*totals['assigned'][i]
        assert check['median_met'] is met
        decisions.append(met)
    assert report['clocks']['disagreements'] == int(decisions[0] != decisions[1])
    return dict(cost_met=decisions, case=case, gap_change_ns=change/2)


def trial(project, runs, copy, method, raw, summary):
    pair = [runs['assigned'], runs[method]]
    kwargs = dict(unit='session', cost_ceiling=(.95, 1), limit=1)

    def clocks():
        return v1.uncertainty(project, 'elapsed', [pair], thread_time=('thread', 6),
                              group_by=['session', 'repeat'], **kwargs)

    def separate():
        return [v1.uncertainty(project, metric, [pair], group_by=['session'], **kwargs)
                for metric in ('elapsed', 'thread')]

    result, ordinary = clocks(), separate()
    command = [sys.executable, '-m', 'tuldok_project', 'uncertainty', project, 'elapsed', '--pair', *pair,
               '--unit', 'session', '--group-by', 'session', '--group-by', 'repeat', '--cost-ceiling', '.95', '1',
               '--thread-time', 'thread', '6', '--limit', '1', '--json']
    assert json.loads(subprocess.check_output(command, timeout=90)) == result
    assert [result['pairs'][0][k]['run'] for k in ('baseline', 'candidate')] == pair
    for report in ordinary:
        assert report['pairs'] == result['pairs']
    proof = verify(raw, summary, method.replace('-', '_'), result)
    readings = dict(clocks=[], separate=[])
    for i in range(10):
        methods = [(clocks, result), (separate, ordinary)]
        for read, expected in methods[::1 if i % 2 == 0 else -1]:
            start = perf_counter_ns()
            value = read()
            readings[read.__name__].append(perf_counter_ns()-start)
            assert value == expected
    return dict(copy=copy, method=method, proof=proof, report=result,
                ordinary=[r['costs']['median_ratio'] for r in ordinary], ns=readings,
                median_ms={k: median(times)/1e6 for k, times in readings.items()})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    project, selection = map(Path, sys.argv[1:])
    runs = json.loads(selection.read_bytes())
    evidence = project.parent/'evidence/routing'
    raw_summary = (evidence/'alternating.json').read_bytes()
    assert sha256(raw_summary).hexdigest() == '31e734c48d61637e7a6781ec2cc81313b1c0a8cbe514a77e348b64ffe9e7afed'
    pins = {'study': '4e4ff23577efbff2e17710f626e7df05caf466d086c096b32224a0f1a45011f9',
            'replay': 'f626b0a3b03c5d464916f2772b3e8d02dc94eff9cc32a2334185361e19af6be2'}
    for copy, summary in zip(pins, json.loads(raw_summary), strict=True):
        raw = (evidence/f'alt-{copy}.json').read_bytes()
        assert sha256(raw).hexdigest() == pins[copy]
        for name in ('deep-first', 'short-first'):
            entry = trial(project, runs[copy], copy, name, json.loads(raw), summary)
            print(json.dumps(entry, allow_nan=False), flush=True)
