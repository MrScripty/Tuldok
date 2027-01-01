"""Independent replay of the two time ceilings on the recorded scheduled CPU pilots."""
from fractions import Fraction
import json
from pathlib import Path


def direct(pilot, seconds):
    w = pilot['window']
    cost = w['training']
    snapshot, validation = w['phases']['snapshot'], w['phases']['validation']
    compute = Fraction(w['elapsed_ns']-snapshot['elapsed_ns']-validation['elapsed_ns'], w['steps'])
    write = Fraction(snapshot['elapsed_ns'], snapshot['count'])
    check = Fraction(validation['elapsed_ns'], validation['count'])
    clock = round(pilot['outside_seconds']*1e9)
    size = pilot['fixed_output_bytes']-snapshot['retained_bytes']
    allowed = {}
    for i in range(1, 100001):
        clock += compute
        if i % 40 == 0:
            clock += check
        if i % 100 == 0:
            clock += write
            size += snapshot['retained_bytes']//snapshot['count']
        total = int(cost['flops_per_step'])*(i+5)
        if clock > seconds*10**9 or size > 50_000_000_000 or total > 6_000_000_000_000:
            return allowed
        allowed[total] = (i, float(clock/10**9), size)
    raise AssertionError('Pilot exceeded enumeration bound.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    data = json.loads(Path(__file__).with_name('g48-matched.json').read_bytes())
    for seconds in (12, 36):
        plans = [direct(p, seconds) for p in data['pilots']]
        shared = set.intersection(*(set(p) for p in plans))
        cap = data[str(seconds)]
        assert [len(p) for p in plans] == [r['max_steps'] for r in cap['runs']]
        if seconds == 12:
            assert not shared and cap['status'] == 'insufficient' and cap['flops'] is None
            continue
        largest = max(shared)
        assert str(largest) == cap['flops']
        for options, run, actual in zip(plans, cap['runs'], data['observed'], strict=True):
            steps, expected, size = options[largest]
            assert steps == run['planned_steps'] == actual['steps']
            assert str(largest) == actual['flops']
            assert size == actual['output_bytes'] and abs(expected-actual['forecast']) < 1e-9
            print(run['run'], steps, expected, actual['seconds'], size)
