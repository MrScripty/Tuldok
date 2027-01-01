"""Time the F24 analysis on trusted steering exports, one reader per process."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter_ns

from tuldok_project import v1


def combine(first, second):
    report = dict(first)
    for key, value in second.items():
        if key == 'paired_changes':
            report[key] = report[key]+value
        elif key == 'metrics':
            by_name = {m['metric']: m for m in report[key]}
            for metric in value:
                assert by_name.setdefault(metric['metric'], metric) == metric
            report[key] = list(by_name.values())
        else:
            assert report[key] == value
    return report


def measure(base, pin, joint):
    def read(pairs):
        metrics = list(dict.fromkeys(key for pair in pairs for key in pair))
        return v1.compare_saved_seed_metrics(base/'workspace/project', base/'scores', 'cohort', metrics,
                                             arms=['signal', 'clock'], paired_change='within-arm', metric_pairs=pairs,
                                             verify_inputs=True, expect_inventory=pin, reading_limit=442368)

    policies = [('short_full', k) for k in ['deep_full', 'group_full', 'group_blocks', 'group_deal']]
    policies.append(('group_blocks', 'group_deal'))
    controls = [(r+'_full', r+'_'+k) for r in ['short', 'deep'] for k in ['blocks', 'deal']]
    start = perf_counter_ns()
    reports = [read(policies+controls)] if joint else [read(policies), read(controls)]
    size = sum(len(json.dumps(r, allow_nan=False, separators=(',', ':')).encode()) for r in reports)
    elapsed = perf_counter_ns()-start
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    expected = combine(*(json.loads((base/(name+'.json')).read_bytes()) for name in ('paired', 'controls')))
    assert len(expected['metrics']) == len(expected['paired_changes']) == 9
    assert (reports[0] if joint else combine(*reports)) == expected
    return dict(joint=joint, wall_ns=elapsed, bytes=size, rss_kib=rss)


if __name__ == '__main__':
    if not __debug__ or sys.argv[3] not in ('joint', 'split'):
        raise SystemExit('Enable assertions and choose joint or split.')
    print(json.dumps(measure(Path(sys.argv[1]), sys.argv[2], sys.argv[3] == 'joint')))
