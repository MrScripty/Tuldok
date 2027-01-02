"""B104. Use the complete trusted Steering gate study, including the workspace and outputs."""
import gc
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns
import tracemalloc

from b95_replay import previous
from tuldok_project import integrity, result_rows, v1

PIN = '74501e9542fa43297ca531c9305df5ccb8467a1e1a3c1319eae47a6c9a733c19'
METRICS = ['group_blocks', 'group_deal']


def read(client):
    return client.compare_saved_seed_metrics(
        folder/'workspace/project', folder/'outputs', 'cohort', METRICS, arms=['signal', 'clock'],
        paired_change='within-arm', verify_inputs=True, expect_inventory=PIN, limit=5, follow=True)


def verify(report):
    panels = []
    for run in report['runs']:
        key = run['arms']['clock']['run_id']
        raw = (folder/'outputs'/key/'results.json').read_bytes()
        values = json.loads(raw)['values']
        assert len(values) == 2048*9
        panels.append({(v['metric'], v['case']): v['value'] for v in values if v['metric'] in METRICS})
    assert len(panels) == 24 and all(len(p) == 4096 for p in panels)
    before, after = METRICS
    gaps = {case: [p[after, case]-p[before, case] for p in panels] for m, case in panels[0] if m == before}
    means = {case: math.fsum(row)/24 for case, row in gaps.items()}
    losses = sorted((c for c in gaps if means[c] > 0), key=lambda c: (-means[c], c))
    ranking = report['paired_change']['ranking']
    assert ranking['regressed_cases'] == len(losses)
    assert ranking['case_details'] == [
        dict(case=c, baseline=[p[before, c] for p in panels], candidate=[p[after, c] for p in panels],
             regression_rank=i, by_seed=gaps[c], mean=means[c]) for i,c in enumerate(losses[:5], 1)]
    return raw


def timing(title, first, second, reverse):
    methods = [first, second]
    for pair in range(7):
        for i in ([1, 0] if (pair%2 == 1) ^ reverse else [0, 1]):
            integrity._files.close()
            cache._files.close()
            start = perf_counter_ns()
            cpu = process_time_ns()
            actual = methods[i]()
            cpu = process_time_ns()-cpu
            elapsed = perf_counter_ns()-start
            if title != 'comparison':
                actual = [tuple(vars(v).values()) for v in actual]
            if not pair and i == int(reverse):
                answer = actual
            assert actual == answer
            print(json.dumps(dict(task=title, reverse=reverse, pair=pair, candidate=bool(i),
                                  wall=elapsed, cpu=cpu)), flush=True)
    return answer


def check(module, data, **options):
    result, errors = module.check_values(data, lambda _: definition, **options)
    assert not errors
    return result.values


def allocation(label, data, **options):
    gc.collect()
    tracemalloc.start()
    result, errors = result_rows.check_values(data, lambda _: definition, **options)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert not errors
    print(json.dumps(dict(selection=label, peak=peak, count=len(result.values))))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    prior, folder = map(Path, sys.argv[1:])
    cache, _, old = previous(prior)
    from prior_project import result_rows as before
    definition = json.loads((folder/'workspace/project/benchmarks/cohort.json').read_bytes())
    for reverse in (False, True):
        result = timing('comparison', lambda: read(old), lambda: read(v1), reverse)
        raw = verify(result)
        print(json.dumps(dict(answer=sha256(json.dumps(result, sort_keys=True).encode()).hexdigest())))
    for name in ['all', 'two']:
        allocation(name, raw, **({} if name == 'all' else dict(keep_metrics=METRICS)))
    source = json.loads(raw)
    definition['summary'] = dict(group_by=['level'])
    for name in ['plain', 'grouped']:
        extra = {} if name == 'plain' else dict(group={'level': 'one'})
        source['values'] = [dict(case=str(i), metric=METRICS[0], value=float(i), **extra) for i in range(20000)]
        data = json.dumps(source).encode()
        for reverse in (False, True):
            timing(name, lambda: check(before, data), lambda: check(result_rows, data), reverse)
