"""Recalculate the G40 flags offline. This checks recorded measurements, not live hardware."""
import json
from pathlib import Path
from statistics import median
import sys

PHASES = ('mlp', 'logits', 'backward', 'update', 'summary')


def check(row, interval, cuda):
    cost = row['cost']
    assert row['state'] == 'succeeded' and cost['updates'] == 56 and cost['every'] == interval
    assert cost['parameters'] == (50759680 if cuda else 1803648)
    pairs = cost['paired_ns']
    assert len(pairs) == 50 and all(len(pair) == 2 and min(pair) > 0 for pair in pairs)
    expected = list(range(interval, 51, interval))
    samples = cost['snapshot_times']
    assert cost['sampled_steps'] == expected == [s['step'] for s in samples]
    assert [r['phase'] for r in row['memory_report']['samples']] == list(PHASES[:-1])
    assert not any(r['skipped_tensors'] for r in row['memory_report']['samples'])
    if cuda:
        guard = row['gpu_report']
        assert row['status'] == 'passed' and row['observation']['elapsed_seconds'] >= 5
        assert row['observation']['peak_client_bytes'] == 0
        assert guard['policy'] == dict(reserve_mib=8192, limit_mib=6144, background_mib=128)
        assert guard['stop'] is None and guard['samples'] > 0 and guard['peak_background_bytes'] == 0
        assert guard['min_free_bytes'] > 8192 * 2**20
        assert 0 < cost['peak_allocated_bytes'] <= guard['peak_compute_bytes'] <= 6144 * 2**20
    shares, wall, thread = [], [], []
    for sample in samples:
        times = sample['phases']
        assert set(times) == set(PHASES)
        durations = [times[p]['wall_ns'] for p in PHASES]
        cpu = [times[p]['thread_ns'] for p in PHASES]
        assert min(durations) > 0 and min(cpu) >= 0
        assert sum(durations) <= pairs[sample['step'] - 1][1]
        wall.append(sum(durations))
        thread.append(sum(cpu))
        shares.append([d / sum(durations) for d in durations])
    by_order = [[median(col) for col in zip(*shares[start::2])] for start in (0, 1)]
    dominant = [phase for phase, a, b in zip(PHASES, *by_order, strict=True) if min(a, b) > .5]
    bare, monitored = zip(*pairs)
    total = sum(monitored) / sum(bare) - 1
    ratio = median(monitored) / median(bare)
    differences = [(b - a) / 1e6 for a, b in pairs]
    sampled = [differences[i - 1] for i in expected]
    flagged = total > .05 if interval == 5 else (median(differences) > 2 or ratio > 1.15)
    print(f'{total:.3%} extra, ratio {ratio:.4f}, flagged {flagged}')
    print('Median paired ms, all, sampled, bare first, monitored first',
          [median(group) for group in (differences, sampled, sampled[::2], sampled[1::2])])
    print('Median host wall and thread CPU ms', median(wall) / 1e6, median(thread) / 1e6)
    print('Dominant phases', dominant)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions to check the measurements.')
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('g40-sessions.json')
    rows = json.loads(path.read_bytes())['sessions']
    for name in ('rehearsalfifth', 'rehearsalevery', 'firstfifth', 'secondevery'):
        print(name)
        check(rows[name], 5 if name.endswith('fifth') else 1, name in ('firstfifth', 'secondevery'))
