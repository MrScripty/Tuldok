"""Recalculate the host timing diagnosis from the recorded windows and update clocks."""
import json
from pathlib import Path
from statistics import median


def history(pairs):
    assert len(pairs) == 16
    expected = {(label, mode, engine) for label in ('overhead', 'current', 'pace', 'joint')
                for mode in ('standard', 'recompute') for engine in ('direct', 'tuldok')}
    large = major = missing = 0
    print('Source, mode, engine, faster seconds, slower seconds, change in wall, runtime, wait, residual')
    for pair in pairs:
        key = pair['label'], pair['mode'], pair['engine']
        expected.remove(key)
        a, b = sorted(pair['windows'], key=lambda row: row[0])
        change = b[0] - a[0]
        include = change >= .15 * a[0]
        large += include
        if None in a + b:
            missing += include
            print(*key, a[0], b[0], change, 'unavailable')
            continue
        runtime = b[1] - a[1]
        wait = b[2] - a[2]
        major += include and wait > .5 * change
        print(*key, *(f'{x:.3f}' for x in (a[0], b[0], change, runtime, wait, change - runtime - wait)))
    assert not expected
    print(large, 'large changes,', major, 'with majority runnable wait,', missing, 'missing')


def controlled(observations, costs):
    assert [r['rotation'] for r in observations] == list(range(4))
    assert len({r['run'] for r in observations}) == 4
    assert all(len(r['samples']) == 48 for r in observations)
    passed = [0, 0, 0]
    ordinary = []
    print('Position, condition, wall, thread, recorded wait, residual in ms')
    for position in range(4):
        cells = []
        for index, name in enumerate(('ordinary', 'cpu', 'sleep', 'competition')):
            rotation = (index - position) % 4
            start = position * 12
            samples = observations[rotation]['samples'][start+2:start+12]
            assert all(type(n) is int and n >= 0 for sample in samples for n in sample)
            values = [(wall, thread, wait, wall - thread - wait) for wall, thread, wait in samples]
            cell = [median(column) / 1e6 for column in zip(*values, strict=True)]
            print(position + 1, name, *(f'{x:.3f}' for x in cell))
            cells.append(cell)
        base, cpu, sleep, peer = cells
        ordinary.append(base[0])
        passed[0] += cpu[1] - base[1] >= 18
        passed[1] += sleep[3] - base[3] >= 18 and sleep[1] - base[1] < 10
        passed[2] += peer[2] - base[2] >= 8
    print('Passing positions for CPU, sleep and competition', passed)
    cost = median(probe - empty for empty, probe in costs)
    print(f'Probe cost {cost/1000:.3f} us, {cost/1e6/median(ordinary):.3%} of ordinary update')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    data = json.loads(Path(__file__).with_name('g53-observations.json').read_bytes())
    history(data['pairs'])
    controlled(data['observations'], data['probe_ns'])
