"""Recompute both G51 predictions from saved run counters, without Tuldok or PyTorch."""
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median
import sys


def check(data):
    rows = data['runs']
    assert len(rows) == 4 and len({r['id'] for r in rows} | {data['dataset']}) == 5
    pilots, actual = rows[:3], rows[3]
    for i, row in enumerate(rows):
        updates = 48 if i < 3 else 96
        window = row['window']
        assert window['steps'] == updates - 2 and window['units'] == (updates - 2) * 256
        assert window['training']['warmup_steps'] == 2
        assert int(window['training']['total_flops']) == updates * 80733536256
        phase = window['phases']['checkpoint']
        assert row['snapshots'] == list(range(24, updates, 24))
        assert phase['count'] == len(row['snapshots']) and phase['keep_last'] == 1
        assert phase['offset'] == 2 and phase['skip_last'] and phase['every'] == 24
        assert phase['retained_bytes'] == 606915037
        times, saves = row['logged_seconds'], row['save_seconds']
        assert len(times) == updates // 24 + 1 and len(saves) == len(times) - 2
        assert abs(times[-1] - times[0] - window['elapsed_ns'] / 1e9) < 0.01
        intervals = [(b - a - save) / (24 if i else 22)
                     for i, (a, b, save) in enumerate(zip(times[:-1], times[1:], [0, *saves], strict=True))]
        print(row['id'][:8], 'seconds/update by interval', [round(t, 4) for t in intervals],
              'first 46 measured', round((times[2] - times[0] - saves[0]) / 46, 4))

    def identical(key):
        return len({row[key] for row in pilots}) == 1

    assert all(identical(key) for key in ('header', 'tensors', 'trace', 'checkpoint'))
    predictions = []
    for row in pilots:
        ns = row['window']['elapsed_ns']
        write = row['window']['phases']['checkpoint']['elapsed_ns']
        fixed = round(row['seconds'] * 1e9) - ns
        estimate = (fixed + Fraction(ns - write, 46) * 94 + 3 * write) / 10**9
        assert math.isclose(row['predicted'], float(estimate), rel_tol=1e-12)
        assert row['estimated_bytes'] == row['output_bytes']
        predictions.append(float(estimate))
    summary = data['repeats']
    assert summary['step_setting'] == 'steps'
    assert [summary[k + '_seconds'] for k in ('min', 'median', 'max')] == sorted(predictions)
    errors = []
    for name, seconds, size in [('first', predictions[0], pilots[0]['output_bytes']),
                                ('median', median(predictions), median(r['output_bytes'] for r in pilots))]:
        result = data[name]
        assert result['run'] == actual['id'] and result['seconds'] == actual['seconds']
        error = seconds / actual['seconds'] - 1
        storage = size / actual['output_bytes'] - 1
        assert math.isclose(result['time_error_fraction'], error, abs_tol=1e-12)
        assert result['scheduled_output_error_bytes'] == size - actual['output_bytes']
        errors.append(abs(error))
        print(name, f'{seconds:.3f} s, time {error:+.2%}, storage {storage:+.5%}, within 2% {abs(storage) <= .02}')
    print('Pilot seconds', sum(r['seconds'] for r in pilots), 'observed', actual['seconds'])
    print('Identical pilot files', identical('model'), 'identical tensor bytes', identical('tensors'))
    print('Repeat time criteria met', errors[0] - errors[1] >= .02 and errors[1] <= .10)


if __name__ == '__main__':
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('g51-observations.json')
    check(json.loads(source.read_bytes()))
