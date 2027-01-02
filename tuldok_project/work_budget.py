"""Private training measurements and deterministic single-run projections."""
from fractions import Fraction
import math
import os
import stat
from statistics import fmean, median, median_high, median_low

from tuldok_log import memory, work

from . import documents, launcher, run_limits
from .errors import ProjectError

FILENAME = 'work.json'
VARIABLE = work.VARIABLE
LIMIT = 4096
MEMORY_FILENAME = 'memory.json'
MEMORY_VARIABLE = memory.VARIABLE
MEMORY_LIMIT = 64 * 1024
NS = 1_000_000_000
DEFAULT_HOURS = 8
MAX_RUNS = 16
CANDIDATES = 64
THREADS = ('omp_threads', 'mkl_threads', 'openblas_threads')


def _read(directory, filename, limit, validate):
    parent = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        except FileNotFoundError:
            return None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= limit:
                raise ValueError
            raw = os.read(fd, limit + 1)
            if len(raw) != info.st_size:
                raise ValueError
        finally:
            os.close(fd)
    finally:
        os.close(parent)
    report = launcher._decode_json(raw.decode('utf-8'))
    validate(report)
    return report


def capture_memory(directory):
    """Keep completed phases even if a later allocation failed."""
    try:
        return _read(directory, MEMORY_FILENAME, MEMORY_LIMIT, memory.validate)
    except (OSError, ValueError, OverflowError, RecursionError):
        return {'status': 'invalid'}


def _cadence(window):
    return {name: (p['every'], p.get('offset', 0), p.get('skip_last', False), p.get('keep_last'))
            for name, p in window.get('phases', {}).items()}


def _kept(phase, occurrences):
    limit = phase.get('keep_last')
    return min(limit, occurrences) if limit is not None else occurrences


def _scheduled_cost(window, steps, field, initial):
    """Scale the base cost separately from completed occurrences of each phase."""
    phases = window['phases'].values()
    if any(not p['count'] or p[field] is None for p in phases):
        return None
    remaining = initial - sum(p[field] for p in phases)
    growing = remaining if field == 'elapsed_ns' else window.get('step_output_bytes', 0)
    base = remaining - growing + Fraction(growing * steps, window['steps'])
    for p in phases:
        observed, projected = p['count'], work.phase_count(p, steps)
        if field == 'retained_bytes':
            observed, projected = _kept(p, observed), _kept(p, projected)
        base += Fraction(p[field] * projected, observed)
    return base


def _scheduled_time(window, steps):
    return _scheduled_cost(window, steps, 'elapsed_ns', window['elapsed_ns'])


def _last_step(upper, fits):
    """Find the longest fitting prefix for a nondecreasing cost."""
    low, high = 0, upper + 1
    while high - low > 1:
        mid = (low + high) // 2
        if fits(mid):
            low = mid
        else:
            high = mid
    return low


def _capacity(window, outside_ns, hours):
    """Keep the exact count for deadline checks, even if JSON cannot carry it."""
    available = max(0, round(hours * 3600 * NS) - outside_ns)
    if 'phases' in window:
        if any(not p['count'] for p in window['phases'].values()):
            return None
        # Each step costs at least its share of compute. Search complete
        # steps only, including all phases due at the last boundary.
        upper = available * window['steps'] // window['compute_ns']
        steps = _last_step(upper, lambda n: _scheduled_time(window, n) <= available)
        return steps * (window['units'] // window['steps'])
    count = available * window['units'] // window['elapsed_ns']
    if 'training' in window:
        per_step = window['units'] // window['steps']
        count -= count % per_step
    return count


def _reported_count(count):
    return count if count is not None and count <= work.MAX_INT else None


def capture(directory, seconds, gpu, output_size):
    """After a successful command. An unusable observation must never invalidate the product."""
    try:
        report = _read(directory, FILENAME, LIMIT, work.validate_publication)
        if report is None:
            return None
        window = report.get('window', report)
        # The custodian rounds to milliseconds. Never infer negative fixed time.
        outside = round(seconds * NS) - window['elapsed_ns']
        remaining = outside - sum(report.get('sections_ns', {}).values())
        if remaining < -500_000:
            raise ValueError
        outside = max(0, outside)
        extra = {}
        if 'sections_ns' in report:
            extra['overhead'] = dict(sections_ns=report['sections_ns'], unassigned_ns=max(0, remaining),
                                     rounding_ns=max(0, -remaining))
        if gpu and window['timing'] != 'synchronized':
            return {'status': 'unsynchronized'}
        size = output_size()
        phased = sum(p['retained_bytes'] or 0 for p in window.get('phases', {}).values())
        if phased + window.get('step_output_bytes', 0) > size:
            raise ValueError
        return dict(status='measured', window=window, device='gpu' if gpu else 'cpu',
                    output_bytes=size, outside_ns=outside, **extra,
                    units_per_second=window['units'] * NS / window['elapsed_ns'],
                    overnight_units=_reported_count(_capacity(window, outside, DEFAULT_HOURS)))
    except (OSError, ValueError, OverflowError, RecursionError):
        return {'status': 'invalid'}


def _measured(row):
    report = row.get('work_report') or {}
    if row['state'] != 'succeeded' or report.get('status') != 'measured':
        reason = ('Pass a synchronization callback to WorkMeter for a GPU run.'
                  if report.get('status') == 'unsynchronized' else 'Publish a valid WorkMeter window on success.')
        raise ProjectError(f"Run {row['id']} has no usable work measurement. {reason}", 'not-ready')
    return report


def _schedule_projection(w, output_bytes, target, capacity):
    per_step = w['units'] // w['steps']
    steps = (target + per_step - 1) // per_step if target is not None else None
    budget_steps = capacity // per_step if capacity is not None else None
    if steps is not None and steps * per_step > work.MAX_INT:
        raise ProjectError('The target rounded to whole steps exceeds the supported count.', 'invalid')

    counts = {}
    for name, phase in w['phases'].items():
        row = {}
        for key, total in (('target', steps), ('budget', budget_steps)):
            row[key] = work.phase_count(phase, total) if total is not None else None
            if phase.get('keep_last') is not None:
                row[key + '_kept'] = _kept(phase, row[key]) if total is not None else None
        counts[name] = row
    result = dict(units_per_step=per_step, target_steps=steps, budget_steps=budget_steps,
                  unobserved=sorted(name for name, p in w['phases'].items() if not p['count']),
                  counts=counts)
    rotating = any(p.get('keep_last') is not None for p in w['phases'].values())
    for key, total in (('target', steps), ('budget', budget_steps)):
        size, phase, extra = _scheduled_storage(w, total, output_bytes)
        result[key + '_output_bytes'] = _reported_count(size)
        if rotating:
            result[key + '_rotation'] = None if size is None else dict(
                phase=phase, extra_bytes=extra, output_bytes=_reported_count(size + extra))
    return result


def _scheduled_storage(window, steps, output_bytes):
    """Round retained output and one incoming replacement independently."""
    size = _scheduled_cost(window, steps, 'retained_bytes', output_bytes) if steps is not None else None
    if size is None:
        return None, None, None
    replacements = {name: Fraction(p['retained_bytes'], _kept(p, p['count']))
                    for name, p in window['phases'].items()
                    if p.get('keep_last') is not None and work.phase_count(p, steps) > p['keep_last']}
    # Break ties by name so database key order cannot change the forecast.
    phase = max(sorted(replacements), key=replacements.get, default=None)
    return math.ceil(size), phase, math.ceil(replacements.get(phase, 0))


def _joint_capacity(report, time_units, limit, disk_bytes):
    """Apply the disk ceiling to the tighter of the two exact time capacities."""
    window = report['window']
    if time_units is None or any(p['retained_bytes'] is None for p in window['phases'].values()):
        return None
    per_step = window['units'] // window['steps']
    upper = time_units // per_step

    def storage(steps):
        size, _, extra = _scheduled_storage(window, steps, report['output_bytes'])
        return size + extra

    # Retained counts and the largest serial replacement never decrease.
    steps = upper
    if upper and storage(upper) > disk_bytes:
        steps = _last_step(upper - 1, lambda n: storage(n) <= disk_bytes)
        limit = 'disk'
    units = steps * per_step
    if units > work.MAX_INT:
        return None
    return dict(steps=steps, units=units, limit=limit,
                output_bytes=_reported_count(storage(steps)) if steps else None)


def _pilot_limits(limits, capacity, target, schedule):
    """Apply the launcher's thresholds independently of the researcher's time budget."""
    wall = limits['wall_seconds']
    key = 'target' if target is not None else 'budget'
    output = schedule.get(key + '_output_bytes')
    extra = {}
    if key + '_rotation' in schedule:
        rotation = schedule[key + '_rotation']
        reserved = rotation and rotation['output_bytes']
        extra['rotation_exceeds_disk'] = None if reserved is None else reserved > limits['disk_bytes']
    return dict(wall_seconds=wall, disk_bytes=_reported_count(limits['disk_bytes']),
                wall_units=_reported_count(capacity),
                target_fits_wall=None if target is None or capacity is None else target <= capacity,
                scheduled_output_exceeds_disk=None if output is None else output > limits['disk_bytes'], **extra)


def _project(row, hours, target):
    report = _measured(row)
    w = report['window']
    outside = report['outside_ns']

    def scaled(count):
        if count is None:
            return None
        result = (report['output_bytes'] * count + w['units'] - 1) // w['units']
        return _reported_count(result)

    exact_capacity = _capacity(w, outside, hours)
    capacity = _reported_count(exact_capacity)
    limits = run_limits.for_run(row.get('resources') or {})
    wall = limits['wall_seconds']
    # Very large finite wall limits cannot be converted to nanoseconds.
    wall_capacity = _capacity(w, outside, wall / 3600) if wall <= work.MAX_INT else None
    seconds = None
    extra = {}
    if 'training' in w and target is not None:
        per_step = w['units'] // w['steps']
        target = (target + per_step - 1) // per_step * per_step
        if target > work.MAX_INT:
            raise ProjectError('The target rounded to whole steps exceeds the supported count.', 'invalid')
        extra['planned_units'] = target
    stop = None
    if run_limits.CHECKPOINT_MARGIN in limits:
        stop = wall - limits[run_limits.CHECKPOINT_MARGIN]
        before_stop = _capacity(w, outside, stop / 3600) if stop <= work.MAX_INT else None
    if 'phases' in w:
        schedule = _schedule_projection(w, report['output_bytes'], target, capacity)
        time_units, limit = (wall_capacity, 'wall') if wall < hours * 3600 else (exact_capacity, 'hours')
        if stop is not None and stop < hours * 3600:
            time_units, limit = before_stop, 'checkpoint'
        schedule['capacity'] = _joint_capacity(report, time_units, limit, limits['disk_bytes'])
        extra['schedule'] = schedule
        if target is not None:
            target = schedule['target_steps'] * schedule['units_per_step']
            duration = _scheduled_time(w, schedule['target_steps'])
            if duration is not None:
                seconds = float((outside + duration) / NS)
    elif target is not None:
        seconds = (outside + w['elapsed_ns'] * target / w['units']) / NS
    pilot = _pilot_limits(limits, wall_capacity, target, extra.get('schedule', {}))
    if stop is not None:
        fits = None if target is None or before_stop is None else target <= before_stop
        pilot['checkpoint_stop'] = dict(seconds=stop, units=_reported_count(before_stop), target_fits=fits)
    return dict(run=row['id'], reference=row['reference'], commit=row['commit'], scratch=row['scratch'],
                device=report['device'], window=w, seconds=row['seconds'],
                units_per_second=report['units_per_second'], outside_seconds=outside / NS,
                **({'overhead': report['overhead']} if 'overhead' in report else {}),
                budget_units=capacity, budget_linear_output_bytes=scaled(capacity), target_seconds=seconds,
                target_fits=None if target is None or exact_capacity is None else target <= exact_capacity,
                pilot_limits=pilot,
                fixed_output_bytes=report['output_bytes'], linear_output_bytes=scaled(target),
                peak_compute_bytes=(row.get('gpu_report') or {}).get('peak_compute_bytes'),
                **extra,
                **({'memory_report': row['memory_report']} if row['memory_report'] else {}))


def _training_controls(window):
    cost = window.get('training')
    if cost is not None:
        return (cost['convention'], cost['variant'], cost['flops_per_step'], cost['warmup_steps'])


def _differences(rows):
    """Name mismatched controls without returning input bindings or environment values."""
    checks = (
        ('input runs', lambda row: row['inputs']),
        ('environment', lambda row: row['environment']),
        ('thread limits', lambda row: tuple(row.get(key) for key in THREADS)),
        ('device selection', lambda row: (row['work_report']['device'], row['mask'])),
        ('timing', lambda row: row['work_report']['window']['timing']),
        ('phase schedule', lambda row: _cadence(row['work_report']['window'])),
        ('step output accounting', lambda row: 'step_output_bytes' in row['work_report']['window']),
        ('checkpoint selection', lambda row: row['continuation']),
    )
    return [label for label, read in checks if any(read(row) != read(rows[0]) for row in rows[1:])]


def _window_parts(window, target):
    """Project base durations by work and scheduled durations by their own occurrences."""
    scale = Fraction(target['units'], window['units'])
    compute, wait = window['compute_ns'], window['data_wait_ns']
    phases = window.get('phases', {})
    other = window['elapsed_ns'] - compute - wait - sum(p['elapsed_ns'] for p in phases.values())
    yield wait * scale
    yield compute * scale
    yield other * scale
    for name in sorted(phases):
        phase = phases[name]
        count = target['phases'][name]['count']
        # A shorter observed run may have no occurrences, including on a skipped final boundary.
        yield Fraction(phase['elapsed_ns'] * count, phase['count']) if count else Fraction(0)


def _window_breakdown(groups, observed):
    """Use the median total's pilot weights, never separate medians for each category."""
    rows = []
    labels = [dict(component=k) for k in ('data_wait', 'compute', 'other')]
    labels.extend(dict(component='phase', phase=k) for k in sorted(observed.get('phases', {})))
    weighted = [(tuple(_window_parts(p['window'], observed)), len(group)*len(groups))
                for group in groups for p in group]
    for i, (label, actual) in enumerate(zip(labels, _window_parts(observed, observed), strict=True)):
        estimate = sum(parts[i] / divisor for parts, divisor in weighted)
        rows.append(dict(**label, estimated_seconds=float(estimate / NS), observed_seconds=float(actual / NS),
                         error_seconds=float((estimate - actual) / NS)))
    return rows


def _timing_errors(predictions, actual):
    """Split the median total using the same middle ranks for both components."""
    times = [p['target_seconds'] for p in predictions]
    middle = {median_low(times), median_high(times)}
    # Tied totals need not have identical overhead. Give each middle rank
    # equal weight, then distribute its weight across every tied pilot.
    groups = [[p for p in predictions if p['target_seconds'] == t] for t in middle]
    outside = fmean(fmean(p['outside_seconds'] for p in group) for group in groups)
    observed = actual['seconds']
    window = actual['work_report']['window']['elapsed_ns'] / NS
    error = median(times) - observed
    outside_error = outside - (observed - window)
    return dict(time_error_seconds=error, time_error_fraction=error / observed if observed else None,
                outside_error_seconds=outside_error, window_error_seconds=error - outside_error,
                window_breakdown=_window_breakdown(groups, actual['work_report']['window']))


def _check_actual(source, actual, prediction):
    report = _measured(actual)
    left, right = prediction['window'], report['window']
    controls = ('workload', 'unit', 'precision', 'context_length', 'batch_size')
    if different := _differences([source, actual]):
        raise ProjectError('Choose an observation with matching ' + ', '.join(different) + '.', 'invalid')
    if (actual['id'] == source['id'] or any(left[key] != right[key] for key in controls)
            or _training_controls(left) != _training_controls(right)
            or (('phases' in left or 'training' in left)
                and left['units'] * right['steps'] != right['units'] * left['steps'])):
        raise ProjectError('Use a different run with matching workload, unit, settings, schedule, training cost, '
                           'timing and environment.',
                           'invalid')
    if prediction['target_seconds'] is None:
        raise ProjectError('Measure each scheduled phase in the pilot before checking actuals.', 'not-ready')
    linear = prediction['linear_output_bytes']
    size = report['output_bytes']
    extra = {}
    if 'overhead' in report:
        extra.update(overhead=report['overhead'], outside_seconds=report['outside_ns'] / NS)
    if 'schedule' in prediction:
        predicted = prediction['schedule']['target_output_bytes']
        extra['scheduled_output_error_bytes'] = None if predicted is None else predicted - size
    return dict(run=actual['id'], seconds=actual['seconds'], output_bytes=size,
                **_timing_errors([prediction], actual),
                fixed_output_error_bytes=prediction['fixed_output_bytes'] - size,
                linear_output_error_bytes=None if linear is None else linear - size, **extra)


def _observation(project, run):
    """Leave logs, settings, products and unrelated environment variables out of the query."""
    from . import builds
    run_id = builds.find_run(project, run)
    fields = ('id', 'reference', 'state', 'commit', 'scratch', 'seconds', 'work_report', 'gpu_report',
              'memory_report', 'environment', 'inputs', 'continuation', 'restoration')
    selection = ', '.join(fields) + (", definition::jsonb -> 'run' -> 'resources',"
                                     " env ->> 'CUDA_VISIBLE_DEVICES', env ->> 'OMP_NUM_THREADS',"
                                     " env ->> 'MKL_NUM_THREADS', env ->> 'OPENBLAS_NUM_THREADS'")
    names = (*fields, 'resources', 'mask', *THREADS)
    row = project._execute('SELECT ' + selection + ' FROM {schema}.runs WHERE id = %s', (run_id,)).fetchone()
    return dict(zip(names, row, strict=True))


def _cost_bounds(costs):
    multiple = math.lcm(*(int(c['flops_per_step']) for c in costs))
    minimum = max((c['warmup_steps'] + 1) * int(c['flops_per_step']) for c in costs)
    minimum = (minimum + multiple - 1) // multiple * multiple
    return multiple, minimum


def _common_cost(costs, ceiling):
    """Greatest feasible common total with one or more timed steps in each arm."""
    multiple, minimum = _cost_bounds(costs)
    if minimum > work.MAX_FLOPS:
        raise ProjectError('No supported common FLOP total. Change the update sizes.', 'invalid')
    if ceiling < minimum:
        raise ProjectError(f'No exact match under this ceiling. At least {minimum} FLOPs per run are needed '
                           'for warmup and one or more timed updates.', 'invalid')
    return ceiling // multiple * multiple


def _check_cost_controls(rows, *, verified_recovery=()):
    first = rows[0]
    reference = first['work_report']
    for row in rows:
        report = row['work_report']
        w = report['window']
        if 'training' not in w:
            raise ProjectError(f"Run {row['id']} needs a TrainingCost estimate including warmup.", 'not-ready')
        if row['continuation'] is not None and row['id'] not in verified_recovery:
            raise ProjectError('Use fresh training runs. Continuations can omit earlier work.', 'invalid')
        if (not w['precision'] or w['precision'] != reference['window']['precision']
                or w['timing'] != reference['window']['timing'] or report['device'] != reference['device']
                or not row['environment'] or row['environment'] != first['environment'] or row['mask'] != first['mask']
                or w['training']['convention'] != reference['window']['training']['convention']):
            raise ProjectError('Use one FLOP convention, explicit precision, timing, device and recorded environment.',
                               'invalid')


def _verify_cost(project, pilots, predictions, verify, total):
    if (type(verify) not in (list, tuple) or len(verify) != len(pilots)
            or not all(type(run) is str and run for run in verify)):
        raise ProjectError('Supply one observed run per pilot in the same order.', 'invalid')
    seen = {row['id'] for row in pilots}
    checked = []
    for pilot, forecast, run in zip(pilots, predictions, verify, strict=True):
        row = _observation(project, run)
        w = _measured(row)['window']
        if row['id'] in seen:
            raise ProjectError('Use distinct observed runs separate from all pilots.', 'invalid')
        seen.add(row['id'])
        if row['inputs'] != pilot['inputs'] or row['continuation'] is not None:
            raise ProjectError('Each observation needs the pilot inputs and a fresh training run.', 'invalid')
        result = _check_actual(pilot, row, forecast)
        training = w['training']
        if training['total_flops'] != str(total):
            raise ProjectError(f"Run {row['id']} reports {training['total_flops']} estimated training FLOPs. "
                               f"Expected {total} with {forecast['planned_steps']} timed updates.", 'invalid')
        checked.append(dict(result, pilot=pilot['id'], reference=row['reference'], commit=row['commit'],
                            scratch=row['scratch'], window=w))
    return checked


def _pilot_capacity(row, projection, hours):
    """Bound measured steps by the requested total, including any launch cutoff."""
    report = row['work_report']
    window = report['window']
    limits = run_limits.for_run(row.get('resources') or {})
    seconds = limits['wall_seconds']
    hours_limit = 'wall'
    if run_limits.CHECKPOINT_MARGIN in limits:
        seconds -= limits[run_limits.CHECKPOINT_MARGIN]
        hours_limit = 'checkpoint'
    if hours * 3600 <= seconds:
        hours_limit = 'hours'
    else:
        hours = seconds / 3600
    units = _capacity(window, report['outside_ns'], hours)
    if units is None:
        return None, 'unmeasured'
    if units >= projection['planned_units']:
        units, hours_limit = projection['planned_units'], 'ceiling'
    steps = units // (window['units'] // window['steps'])
    if 'phases' not in window:
        return steps, hours_limit
    capacity = _joint_capacity(report, units, hours_limit, limits['disk_bytes'])
    if capacity is None:
        return (0, hours_limit) if not steps else (None, 'unmeasured')
    return capacity['steps'], capacity['limit']


def _matched_capacity(rows, predictions, hours, total):
    """Find a common alternative without changing the target or its verification."""
    costs = [p['window']['training'] for p in predictions]
    multiple, minimum = _cost_bounds(costs)
    upper = total
    pilots, unchecked = [], []
    for row, prediction, cost in zip(rows, predictions, costs, strict=True):
        steps, limit = _pilot_capacity(row, prediction, hours)
        if 'phases' not in prediction['window']:
            unchecked.append(row['id'])
        pilots.append(dict(run=row['id'], max_steps=steps, limit=limit))
        if steps is not None:
            upper = min(upper, (steps + cost['warmup_steps']) * int(cost['flops_per_step']))
    result = dict(minimum_flops=str(minimum), flops=None, runs=pilots, unchecked_disk=unchecked)
    if upper < minimum:
        for row, pilot, cost in zip(rows, pilots, costs, strict=True):
            steps = minimum // int(cost['flops_per_step']) - cost['warmup_steps']
            w = row['work_report']['window']
            estimate = _project(row, hours, steps * (w['units'] // w['steps']))
            schedule = estimate.get('schedule', {})
            rotation = schedule.get('target_rotation')
            size = rotation['output_bytes'] if rotation else schedule.get('target_output_bytes')
            pilot.update(minimum_steps=steps, minimum_seconds=estimate['target_seconds'], minimum_output_bytes=size)
        return dict(result, status='insufficient')
    if any(p['max_steps'] is None for p in pilots):
        return dict(result, status='unknown')
    matched = upper // multiple * multiple
    for pilot, prediction, cost in zip(pilots, predictions, costs, strict=True):
        steps = matched // int(cost['flops_per_step']) - cost['warmup_steps']
        window = prediction['window']
        pilot.update(planned_steps=steps, planned_units=steps * (window['units'] // window['steps']))
    return dict(result, status='estimated', flops=str(matched))


def _compute_budget(project, rows, hours, ceiling, verify):
    _check_cost_controls(rows)
    windows = [r['work_report']['window'] for r in rows]
    total = _common_cost([w['training'] for w in windows], ceiling)
    predictions = []
    for row, w in zip(rows, windows, strict=True):
        training = w['training']
        updates = total // int(training['flops_per_step'])
        steps = updates - training['warmup_steps']
        units = steps * (w['units'] // w['steps'])
        if updates > work.MAX_INT or units > work.MAX_INT:
            raise ProjectError('Lower the FLOP ceiling to stay within supported step and unit counts.', 'invalid')
        predictions.append(dict(_project(row, hours, units), planned_steps=steps, total_steps=updates))
    checked = _verify_cost(project, rows, predictions, verify, total) if verify is not None else None
    return dict(format='tuldok_compute_budget_v1', hours=hours, workload=windows[0]['workload'], unit=windows[0]['unit'],
                convention=windows[0]['training']['convention'], ceiling_flops=str(ceiling), target_flops=str(total),
                matched_capacity=_matched_capacity(rows, predictions, hours, total),
                unused_flops=str(ceiling - total), runs=predictions, verified=checked)


def repeat_summary(predictions):
    """Descriptive spread across selected pilots, without assuming independent timings."""
    if not 3 <= len(predictions) <= MAX_RUNS:
        raise ProjectError(f'Choose 3 to {MAX_RUNS} matching pilot runs for a repeat forecast.', 'invalid')
    times = [p['target_seconds'] for p in predictions]
    if None in times:
        raise ProjectError('Supply a work target and measure every scheduled phase in each pilot.', 'not-ready')
    return dict(min_seconds=min(times), median_seconds=median(times), max_seconds=max(times),
                within_time=sum(p['target_fits'] is True for p in predictions))


def _step_controls(text, settings, name, steps):
    """Keep the actual settings file and recipe comparable except for a verified length."""
    run = documents.decode(text, preserve_numbers=True).get('run', {})
    inline = run.get('settings')
    if (not isinstance(inline, dict) or settings is None or '{settings}' not in run.get('command', [])):
        raise ProjectError('Use inline recipe settings and pass {settings} to the same command.', 'invalid')
    recorded = documents.decode(settings, preserve_numbers=True)
    for values in (inline, recorded):
        count = values.pop(name, None)
        if type(count) is not int or count != steps:
            raise ProjectError('The step setting must match the measured steps in every run, excluding warmup.',
                               'invalid')
    # Ordinary equality would allow True to match 1, or 1.0 to match 1.
    return documents.render_copy(run), documents.render_copy(recorded)


def _repeat_controls(project, rows, observed, step_setting):
    """Check recorded scripts and bindings under the lock. Keep private values in the database."""
    pilots = [row['id'] for row in rows]
    actual = observed['id'] if observed else None
    if actual in pilots:
        raise ProjectError('Use an observation separate from all the pilots.', 'invalid')
    first = rows[0]['work_report']['window']
    if _differences(rows) or any(row['continuation'] is not None for row in rows):
        raise ProjectError('Use fresh pilots with matching inputs, environment, thread limits, device and schedule.',
                           'invalid')
    for row in rows[1:]:
        window = row['work_report']['window']
        if any(window[key] != first[key] for key in ('steps', 'units', 'batch_size', 'context_length', 'precision')) or (
                _training_controls(window) != _training_controls(first)):
            raise ProjectError('Repeat the same measurement length, batch, context, precision and training cost.', 'invalid')
    ids = pilots + ([actual] if actual else [])
    records = project._execute("""
        SELECT r.id, r.definition, r.settings,
               r.env = p.env AND r.dependencies = p.dependencies AND r.scratch = p.scratch
               AND (r.settings IS NOT DISTINCT FROM p.settings OR (r.id = %s AND %s))
        FROM {schema}.runs r CROSS JOIN {schema}.runs p
        WHERE p.id = %s AND r.id = ANY(%s) AND r.subject = ''
        """, (actual, step_setting is not None, pilots[0], ids)).fetchall()
    if len(records) != len(ids) or not all(match for _, _, _, match in records):
        raise ProjectError('Use matching recorded sources, settings and runtime variables for all runs.', 'invalid')
    if step_setting is not None:
        steps = {r['id']: r['work_report']['window']['steps'] for r in rows + ([observed] if observed else [])}
        controls = [_step_controls(text, settings, step_setting, steps[run]) for run, text, settings, _ in records]
        if any(control != controls[0] for control in controls):
            raise ProjectError('Only the named step setting may change. Check the command and other settings.', 'invalid')
        return
    commands = [documents.decode(text).get('run', {}) for run, text, _, _ in records if run != actual]
    if not commands[0].get('command') or any(command != commands[0] for command in commands):
        raise ProjectError('Use the same recorded command and run definition for all repeat pilots.', 'invalid')


def _median_actual(rows, predictions, observed):
    results = [_check_actual(row, observed, prediction) for row, prediction in zip(rows, predictions, strict=True)]
    result = dict(results[0], **_timing_errors(predictions, observed))
    for key in result:
        if key.endswith('_error_bytes'):
            values = [entry[key] for entry in results]
            result[key] = None if None in values else median(values)
    return result


def _interval_limits(projection):
    limits = projection['pilot_limits']
    fits = {'hours': projection['target_fits'], 'wall': limits['target_fits_wall']}
    if stop := limits.get('checkpoint_stop'):
        fits['checkpoint'] = stop['target_fits']
    exceeds_disk = limits['scheduled_output_exceeds_disk']
    if not exceeds_disk and 'rotation_exceeds_disk' in limits:
        exceeds_disk = limits['rotation_exceeds_disk']
    fits['disk'] = None if exceeds_disk is None else not exceeds_disk
    missed = [name for name, ok in fits.items() if ok is False]
    verdict = not missed
    if not missed and None in fits.values():
        verdict = None
    return dict(capacity=projection['schedule']['capacity'], exceeded_limits=missed, fits_limits=verdict)


def _checkpoint_intervals(row, hours, target, choices):
    """Vary future save boundaries while retaining the measured cost and count."""
    report = _measured(row)
    w = report['window']
    try:
        policy = work.recovery_schedule(w, prefix=False, start_step=0)
    except ValueError:
        policy = None
    if row.get('continuation') or not policy or not w['phases']['checkpoint']['count']:
        raise ProjectError('Use an uninterrupted counted pilot with a measured periodic checkpoint '
                           'on global steps, skipping the final save.', 'invalid')
    original, keep = policy
    warmup = w['training']['warmup_steps']
    if (type(choices) not in (list, tuple) or not 1 <= len(choices) <= MAX_RUNS
            or any(type(n) is not int or not warmup < n <= work.MAX_INT for n in (original, *choices))):
        raise ProjectError(f'Use 1 to {MAX_RUNS} whole checkpoint intervals. The pilot and all choices '
                           f'must exceed the {warmup} warmup steps and be at most {work.MAX_INT}.', 'invalid')
    phase = w['phases']['checkpoint']
    results = []
    for every in dict.fromkeys([original, *choices]):
        # Only the projection uses the new interval. The divisor for time
        # and retained bytes still comes from the original pilot.
        projected = dict(w, phases={'checkpoint': dict(phase, every=every, offset=warmup)})
        projection = _project(dict(row, work_report=dict(report, window=projected)), hours, target)
        schedule = projection['schedule']
        steps = schedule['target_steps']
        total = steps + warmup
        if total > work.MAX_INT:
            raise ProjectError('The training length including warmup exceeds the supported count.', 'invalid')
        saves = schedule['counts']['checkpoint']['target']
        retained = min(keep, saves) if keep is not None else saves
        size = schedule['target_output_bytes']
        rotation = schedule.get('target_rotation')
        results.append(dict(every=every, saves=saves, retained=retained,
                            last_save_step=every*saves if saves else None, max_replay_steps=min(every, total),
                            saving_seconds=float(Fraction(saves*phase['elapsed_ns'], phase['count']*NS)),
                            target_seconds=projection['target_seconds'], output_bytes=size,
                            with_rotation_bytes=rotation['output_bytes'] if rotation else size,
                            **_interval_limits(projection)))
    return results


def budget(project, runs, *, hours=DEFAULT_HOURS, units=None, actual=None, flops=None, verify=None,
           repeats=False, step_setting=None, checkpoint_every=None, evaluation_jobs=None):
    """Read only saved observations. Never launch a new job or infer work from log text."""
    if (type(runs) not in (list, tuple) or not 1 <= len(runs) <= MAX_RUNS
            or not all(type(run) is str and run for run in runs)):
        raise ProjectError(f'Choose 1 to {MAX_RUNS} measured runs.', 'invalid')
    if type(hours) not in (float, int) or not 1 / 3600 <= hours <= 8760:
        raise ProjectError('Choose a time budget between one second and 8760 hours.', 'invalid')
    if step_setting is not None and (repeats is not True or not documents.is_name(step_setting)):
        raise ProjectError('Name one measured step setting for repeated pilots.', 'invalid')
    if evaluation_jobs is not None:
        from . import evaluation_budget
        if (len(runs) != 1 or repeats is not False
                or any(value is not None for value in (units, flops, verify, checkpoint_every))):
            raise ProjectError('For evaluations choose one pilot run and omit training options.', 'invalid')
        return evaluation_budget.forecast(project, runs[0], hours, evaluation_jobs, actual)
    if units is not None and (type(units) is not int or not 1 <= units <= work.MAX_INT):
        raise ProjectError(f'Choose a positive whole work target up to {work.MAX_INT}.', 'invalid')
    if type(repeats) is not bool or (repeats and (flops is not None or (units is None and actual is None))):
        raise ProjectError('For repeated pilots, choose a work target or an observed run and omit FLOPs.', 'invalid')
    if flops is not None:
        if type(flops) is not int or not 1 <= flops <= work.MAX_FLOPS:
            raise ProjectError('Use a positive whole FLOP ceiling of at most 40 digits.', 'invalid')
        if units is not None or actual is not None:
            raise ProjectError('For a FLOP ceiling, omit units and use verify for observed runs.', 'invalid')
    elif verify is not None:
        raise ProjectError('Specify the FLOP ceiling when verifying a compute budget.', 'invalid')
    if checkpoint_every is not None and (len(runs) != 1 or units is None or actual is not None or repeats):
        raise ProjectError('For checkpoint intervals use one pilot and a units target without actual or repeats.', 'invalid')
    rows = [_observation(project, run) for run in runs]
    if len({row['id'] for row in rows}) != len(rows):
        raise ProjectError('Choose distinct runs.', 'invalid')
    windows = [_measured(row)['window'] for row in rows]
    if len({(w['workload'], w['unit']) for w in windows}) != 1:
        raise ProjectError('Choose runs of the same workload with the same work unit.', 'invalid')
    differences = _differences(rows)
    if flops is not None:
        result = _compute_budget(project, rows, hours, flops, verify)
        if differences:
            result['differences'] = differences
        return result
    observed = None
    if actual is not None:
        if (len(rows) != 1 and not repeats) or type(actual) is not str or not actual:
            raise ProjectError('Compare one pilot with one observed run.', 'invalid')
        observed = _observation(project, actual)
        count = _measured(observed)['window']['units']
        if units is not None and units != count:
            raise ProjectError('The actual run measured a different number of units.', 'invalid')
        units = count
    predictions = [_project(row, hours, units) for row in rows]
    extra = {}
    if checkpoint_every is not None:
        extra['checkpoint_intervals'] = _checkpoint_intervals(rows[0], hours, units, checkpoint_every)
    checked = None
    if repeats:
        summary = repeat_summary(predictions)
        _repeat_controls(project, rows, observed, step_setting)
        if step_setting is not None:
            summary['step_setting'] = step_setting
        extra['repeats'] = summary
        if observed:
            checked = _median_actual(rows, predictions, observed)
    elif observed:
        checked = _check_actual(rows[0], observed, predictions[0])
    if differences:
        extra['differences'] = differences
    return dict(format='tuldok_budget_v1', hours=hours, target_units=units,
                workload=windows[0]['workload'], unit=windows[0]['unit'], runs=predictions, actual=checked, **extra)


def compare(project, runs, **options):
    """Return one forecast and bounded choices from the same project read."""
    forecast = budget(project, runs, **options)
    rows = project._execute("""
        SELECT id, reference, work_report -> 'window', work_report ->> 'device'
        FROM {schema}.runs
        WHERE state = 'succeeded' AND work_report ->> 'status' = 'measured'
          AND work_report -> 'window' ->> 'workload' = %s
          AND work_report -> 'window' ->> 'unit' = %s
          AND NOT (id = ANY(%s))
        ORDER BY queued_at DESC, id LIMIT %s
        """, (forecast['workload'], forecast['unit'], [item['run'] for item in forecast['runs']],
              CANDIDATES + 1)).fetchall()
    choices = [dict(run=run, reference=ref, device=device, batch_size=w['batch_size'],
                    context_length=w['context_length'], precision=w['precision'], units=w['units'])
               for run, ref, w, device in rows[:CANDIDATES]]
    return dict(forecast=forecast, candidates=choices, truncated=len(rows) > CANDIDATES)


def _effective_work(project, subject, row, window):
    """Follow the confirmed selections back to warmup. Never combine clock intervals."""
    from . import builds

    def refuse(reason):
        raise ProjectError(f'{subject} cannot establish effective training work. {reason} '
                           'Inspect the interrupted runs or use an uninterrupted fit.', 'invalid')

    schedule = work.recovery_schedule(window, prefix=False, start_step=row['continuation']['step'])
    training = window['training']
    per_step = window['units'] // window['steps']
    fields = ('reference', 'commit', 'environment', 'inputs', 'mask', *THREADS)
    attempts = []
    seen = set()
    segment = window
    current = row
    while True:
        if current['id'] in seen or len(attempts) >= 64:
            refuse('Check the attempt chain for a cycle or more than 64 attempts.')
        seen.add(current['id'])
        seconds = current['seconds']
        if (seconds is None or not math.isfinite(seconds) or segment['elapsed_ns'] > round(seconds * NS) + 500_000
                or current['scratch'] or not current['commit'] or any(current[k] != row[k] for k in fields)):
            refuse('Check attempt durations, inputs, runtime and committed revision.')
        choice = current['continuation']
        warmup = segment['training']['warmup_steps']
        if choice is not None and warmup:
            refuse('Count warmup only on the first attempt.')
        attempt = dict(run=current['id'], seconds=seconds, steps=segment['steps'], warmup_steps=warmup)
        attempts.append(attempt)
        if choice is None:
            break
        restoration = current['restoration']
        if not isinstance(restoration, dict) or restoration.get('status') != 'confirmed':
            refuse('A checkpoint restoration lacks confirmation.')
        saved = restoration.get('checkpoint_work')
        if (not isinstance(saved, dict) or type(saved.get('step')) is not int
                or any(saved.get(k) != choice[k] for k in ('step', 'run', 'identity'))):
            method = 'meter.checkpoint_window() before the checkpoint phase' if schedule else 'meter.summary()'
            refuse(f'Save window={method} with each selected checkpoint and confirm restoration.')
        parent = _observation(project, choice['run'])
        if parent['id'] != choice['run'] or parent['state'] not in (*builds.ENDED_BADLY, 'cancelled'):
            refuse('The selected parent is not an interrupted attempt.')
        segment = saved.get('window')
        start = parent['continuation']['step'] if parent['continuation'] else 0
        if work.recovery_schedule(segment, prefix=True, start_step=start) != schedule:
            refuse('Checkpoint interval or retention changed between attempts.')
        if (start + segment['steps'] + segment['training']['warmup_steps'] != choice['step']
                or segment['units'] != segment['steps'] * per_step
                or any(segment[k] != window[k] for k in ('workload', 'unit', 'precision', 'batch_size',
                                                         'context_length', 'timing'))
                or any(segment['training'][k] != training[k] for k in ('convention', 'variant', 'flops_per_step'))):
            refuse('Checkpoint work differs from its update range or training configuration.')
        gap = restoration['logged_step_gap']
        if gap is not None and (type(gap) is not int or gap < 0
                                or choice['step'] + gap != restoration['last_logged_step']):
            refuse('Check the recorded gap between the checkpoint and last logged update.')
        attempt.update(restored_step=choice['step'], checkpoint=choice['identity'], logged_step_gap=gap)
        current = parent
    steps = sum(a['steps'] for a in attempts)
    cost = work.TrainingCost(training['convention'], training['variant'], int(training['flops_per_step']), warmup)
    gaps = [a['logged_step_gap'] for a in attempts[:-1]]
    if steps * per_step > work.MAX_INT or (None not in gaps and sum(gaps) > work.MAX_INT):
        refuse('Total work exceeds the supported count range.')
    return dict(attempts=attempts[::-1], attempt_seconds=math.fsum(a['seconds'] for a in attempts),
                logged_step_gap=None if None in gaps else sum(gaps), training=cost.report(steps),
                steps=steps, units=steps * per_step)


def matrix_fit(project, subject, run, expected, recovery):
    """Check an individual fit before using its checkpoint ancestry for inference."""
    row = _observation(project, run)
    report = _measured(row)
    resumed = row['continuation'] is not None
    if resumed and recovery != 'effective-updates':
        raise ProjectError(f'{subject} resumed training. This design requires uninterrupted fits. '
                           'Declare recovery "effective-updates" before starting a new study.', 'invalid')
    try:
        window = report['window']
        if resumed:
            counted = _effective_work(project, subject, row, window)
        else:
            work.validate(window)
            counted = window
    except (ValueError, KeyError, TypeError) as error:
        raise ProjectError(f'Check the recorded work window for {run}.', 'invalid') from error
    if counted.get('training') != expected['training'] or counted['steps'] != expected['steps']:
        raise ProjectError(f'{subject} differs from the planned TrainingCost or timed step count. '
                           f'Inspect run {run}.', 'invalid')
    observed = dict(run=run, seconds=row['seconds'], device=report['device'], window=window)
    if resumed:
        observed['recovery'] = counted
    return row, observed


def verify_matrix(fits):
    """Check shared controls across all arms. Return only non-private observations."""
    rows, observed, per_arm = [], {}, {}
    for subject, (row, fit) in fits.items():
        window = fit['window']
        counted = fit.get('recovery', window)
        if rows and (row['inputs'] != rows[0]['inputs'] or any(
                window[k] != rows[0]['work_report']['window'][k] for k in ('workload', 'unit'))):
            raise ProjectError('Use the same training inputs, workload and unit for every fit.', 'invalid')
        if rows and any(row[k] != rows[0][k] for k in THREADS):
            raise ProjectError('Use equal OMP_NUM_THREADS, MKL_NUM_THREADS and OPENBLAS_NUM_THREADS across all '
                               'fits. Check run.env and any thread overrides passed to build.', 'invalid')
        arm = window['training']['variant']
        cadence = _cadence(window)
        if 'recovery' in fit and cadence:
            # Compare the original warmup offset across seeds. A restored
            # attempt starts on a checkpoint boundary and has zero warmup.
            every, _, skip_last, keep = cadence['checkpoint']
            cadence['checkpoint'] = (every, counted['training']['warmup_steps'] % every, skip_last, keep)
        size = (counted['units'], window['batch_size'], window['context_length'], cadence)
        if size != per_arm.setdefault(arm, size):
            raise ProjectError(f'Work per seed changed within {arm}. Check batch, context and cadence.', 'invalid')
        if rows and row['commit'] != rows[0]['commit']:
            raise ProjectError('Use the same training revision across all matrix fits.', 'invalid')
        rows.append(row)
        observed[subject] = fit
    _check_cost_controls(rows, verified_recovery={f['run'] for f in observed.values() if 'recovery' in f})
    return observed
