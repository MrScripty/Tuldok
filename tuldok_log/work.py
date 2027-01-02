"""Time one contiguous training window. No framework imports or background work."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import re
import time

from . import _reports

FORMAT = 'tuldok_work_v1'
SCHEDULED = 'tuldok_work_v2'
COUNTED = 'tuldok_work_v3'
PERIODIC = 'tuldok_work_v4'
GROWING = 'tuldok_work_v5'
PROFILE = 'tuldok_work_profile_v1'
STOP_WINDOW = 'tuldok_stop_window_v1'
MAX_FLOPS = 10**40 - 1
VARIABLE = 'TULDOK_WORK_REPORT'
MAX_INT = (1 << 53) - 1
FIELDS = {'format', 'workload', 'unit', 'batch_size', 'context_length', 'precision', 'timing',
          'steps', 'units', 'elapsed_ns', 'data_wait_ns', 'compute_ns'}


def _count(value, name, *, minimum=1):
    if type(value) is not int or not minimum <= value <= MAX_INT:
        raise ValueError(f'{name} must be an integer between {minimum} and {MAX_INT}.')


def _identifier(value, name):
    if type(value) is not str or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', value):
        raise ValueError(f'Use a short identifier for {name}.')


def _configuration(workload, unit, batch_size, context_length, precision):
    for name, value in [('workload', workload), ('unit', unit), ('precision', precision)]:
        if value is None and name == 'precision':
            continue
        _identifier(value, name)
    for name, value in [('batch_size', batch_size), ('context_length', context_length)]:
        if value is not None:
            _count(value, name)


@dataclass(frozen=True)
class TrainingCost:
    """A declared FLOP estimate for every training update, including warmup."""
    convention: str
    variant: str
    flops_per_step: int
    warmup_steps: int

    def __post_init__(self):
        _identifier(self.convention, 'FLOP convention')
        _identifier(self.variant, 'variant')
        _count(self.warmup_steps, 'warmup steps', minimum=0)
        if type(self.flops_per_step) is not int or not 1 <= self.flops_per_step <= MAX_FLOPS:
            raise ValueError('Use a positive integer FLOP estimate of at most 40 digits.')

    def report(self, steps):
        _count(steps, 'measured steps')
        total = self.flops_per_step * (self.warmup_steps + steps)
        if total > MAX_FLOPS or self.warmup_steps + steps > MAX_INT:
            raise ValueError('Training estimate exceeds the supported FLOP or step range.')
        return dict(convention=self.convention, variant=self.variant, flops_per_step=str(self.flops_per_step),
                    warmup_steps=self.warmup_steps, total_flops=str(total))


def _validate_training(report):
    training = report['training']
    fields = {'convention', 'variant', 'flops_per_step', 'warmup_steps', 'total_flops'}
    if (type(training) is not dict or training.keys() != fields or report['units'] % report['steps']
            or type(training['flops_per_step']) is not str
            or not re.fullmatch('[1-9][0-9]{0,39}', training['flops_per_step'])):
        raise ValueError('Expected a fixed training cost and constant units per step.')
    cost = TrainingCost(training['convention'], training['variant'], int(training['flops_per_step']),
                        training['warmup_steps'])
    if training != cost.report(report['steps']):
        raise ValueError('Training estimate disagrees with step counts.')


@dataclass(frozen=True)
class PhaseSchedule:
    """Schedule after every N updates, optionally skipping the final update."""
    every: int
    offset: int = 0
    skip_last: bool = False
    keep_last: int | None = None

    def __post_init__(self):
        _count(self.every, 'phase interval')
        _count(self.offset, 'phase offset', minimum=0)
        if self.offset >= self.every or type(self.skip_last) is not bool:
            raise ValueError('Use an offset below the interval and a boolean skip_last.')
        if self.keep_last is not None:
            _count(self.keep_last, 'phase retention')


def phase_count(phase, steps, *, final=True):
    """Count occurrences at global boundaries in a measured prefix."""
    if final and phase.get('skip_last'):
        steps = max(0, steps - 1)
    return (steps + phase.get('offset', 0)) // phase['every']


def _schedule(schedule):
    if type(schedule) is not dict or not 1 <= len(schedule) <= 8:
        raise ValueError('Supply one to eight named phases.')
    for name, every in schedule.items():
        _identifier(name, 'phase')
        if not isinstance(every, PhaseSchedule):
            _count(every, 'phase interval')


def _validate_phases(report):
    phases = report['phases']
    if type(phases) is not dict or report['units'] % report['steps']:
        raise ValueError('Scheduled work requires constant units per step.')
    total = report['compute_ns'] + report['data_wait_ns']
    fields = {'every', 'count', 'elapsed_ns', 'retained_bytes'}
    if report['format'] in (PERIODIC, GROWING):
        fields.update(('offset', 'skip_last', 'keep_last'))
    for p in phases.values():
        if type(p) is not dict or p.keys() != fields:
            raise ValueError('Invalid phase measurement.')
        if report['format'] in (PERIODIC, GROWING):
            PhaseSchedule(p['every'], p['offset'], p['skip_last'], p['keep_last'])
    if phases or report['format'] != GROWING:
        _schedule({name: p['every'] for name, p in phases.items()})
    for p in phases.values():
        _count(p['count'], 'phase count', minimum=0)
        _count(p['elapsed_ns'], 'phase duration', minimum=p['count'])
        if p['retained_bytes'] is not None:
            _count(p['retained_bytes'], 'retained bytes', minimum=0)
        if (p['count'] != phase_count(p, report['steps'])
                or not p['count'] and (p['elapsed_ns'] or p['retained_bytes'] is not None)):
            raise ValueError('Phase measurement disagrees with schedule.')
        total += p['elapsed_ns']
    if total > report['elapsed_ns']:
        raise ValueError('Overlapping phase measurements.')


def validate(report):
    """Apply the same strict contract to handwritten private reports."""
    if type(report) is not dict or report.get('format') not in (FORMAT, SCHEDULED, COUNTED, PERIODIC, GROWING):
        raise ValueError('Expected a work measurement.')
    periodic = report['format'] in (PERIODIC, GROWING)
    counted = report['format'] == COUNTED or (periodic and 'training' in report)
    scheduled = periodic or report['format'] == SCHEDULED or (counted and 'phases' in report)
    fields = FIELDS | ({'phases'} if scheduled else set()) | ({'training'} if counted else set())
    if report['format'] == GROWING:
        _count(report.get('step_output_bytes'), 'step_output_bytes', minimum=0)
        fields.add('step_output_bytes')
    if report.keys() != fields or report['timing'] not in ('host', 'synchronized'):
        raise ValueError('Expected a work measurement.')
    _configuration(*(report[k] for k in ('workload', 'unit', 'batch_size', 'context_length', 'precision')))
    for key in ('steps', 'units', 'elapsed_ns', 'compute_ns', 'data_wait_ns'):
        _count(report[key], key, minimum=0 if key == 'data_wait_ns' else 1)
    if (report['steps'] > report['units'] or report['compute_ns'] + report['data_wait_ns'] > report['elapsed_ns']):
        raise ValueError('Invalid counts or overlapping intervals in the measurement.')
    if scheduled:
        _validate_phases(report)
    if counted:
        _validate_training(report)


def recovery_schedule(report, *, prefix, start_step=None):
    """Validate counted work and return the global checkpoint policy, if any."""
    stopping = type(report) is dict and report.get('format') == STOP_WINDOW
    if stopping:
        if not prefix:
            raise ValueError('A stop window cannot be used as a finished measurement.')
        report = dict(report, format=PERIODIC)
        stop_step = report.pop('stop_step', None)
        _count(stop_step, 'stop step')
    validate(report)
    if prefix and report['format'] == GROWING:
        raise ValueError('Use checkpoint_window() before publication, without final output sizes.')
    if not stopping and 'training' in report and not report.get('phases'):
        return None
    if (report['format'] not in (PERIODIC, GROWING) or 'training' not in report
            or set(report['phases']) != {'checkpoint'}):
        raise ValueError('Use counted training with no phases or one periodic checkpoint.')
    save = report['phases']['checkpoint']
    every = save['every']
    warmup = report['training']['warmup_steps']
    if stopping:
        start = stop_step - report['steps'] - warmup
        if start < 0 or stop_step % every == 0 or start_step is not None and start != start_step:
            raise ValueError('The requested stop must match the measured updates between periodic saves.')
        start_step = start
    # Before publication a resumed meter knows its offset. The checkpoint
    # writer and the attempt chain independently check the absolute step.
    if warmup and start_step:
        raise ValueError('Count warmup only on the initial attempt.')
    if not save['skip_last'] or ((warmup or start_step is not None)
                                 and save['offset'] != ((start_step or 0) + warmup) % every):
        raise ValueError('Schedule checkpoints on global update boundaries and skip the final save.')
    if prefix and not stopping and (report['steps'] + save['offset']) % every:
        raise ValueError('The checkpoint measurement must end at a scheduled save.')
    return every, save['keep_last']


class _Phase:
    def __init__(self, rotating):
        self.size = None
        self._rotating = rotating

    def retain(self, size):
        """Declare new output bytes kept permanently from this occurrence, including zero."""
        if self._rotating:
            raise ValueError('Use retain_total for a rotating phase.')
        self._record(size)

    def retain_total(self, size):
        """Declare all payload bytes still live for this phase after rotation."""
        if not self._rotating:
            raise ValueError('Use retain for an additive phase.')
        self._record(size)

    def _record(self, size):
        _count(size, 'retained bytes', minimum=0)
        if self.size is not None:
            raise ValueError('Declare retained bytes once per phase.')
        self.size = size


class _Step:
    def __init__(self):
        self.units = self.boundary = None

    def compute(self, units):
        """End the input wait immediately before the forward pass."""
        if self.boundary is not None:
            raise ValueError('Call compute once per step.')
        _count(units, 'units')
        self.units = units
        self.boundary = time.perf_counter_ns()


def validate_publication(report):
    """The optional envelope never changes the window used by checkpoints."""
    if type(report) is not dict or report.get('format') != PROFILE:
        return validate(report)
    if report.keys() != {'format', 'window', 'sections_ns'}:
        raise ValueError('Expected a window and its outside measurements.')
    validate(report['window'])
    sections = report['sections_ns']
    if type(sections) is not dict or not 1 <= len(sections) <= 8:
        raise ValueError('Supply one to eight outside measurements.')
    for name, duration in sections.items():
        _identifier(name, 'outside measurement')
        _count(duration, 'outside duration', minimum=0)


class OverheadTimer:
    """Measure up to eight distinct tasks outside a single WorkMeter window."""

    def __init__(self):
        self._active = False
        self._sections = {}

    @contextmanager
    def measure(self, name, *, synchronize=None):
        """Fence asynchronous work on both sides. Discard this timer after a failed task."""
        _identifier(name, 'outside measurement')
        if self._active or name in self._sections or len(self._sections) >= 8:
            raise ValueError('Use up to eight distinct, completed, non-overlapping tasks.')
        self._active = True
        if synchronize is not None:
            synchronize()
        start = time.perf_counter_ns()
        yield
        if synchronize is not None:
            synchronize()
        self._sections[name] = start, time.perf_counter_ns()
        self._active = False

    def _profile(self, window, origin):
        if self._active:
            raise ValueError('An outside measurement did not finish.')
        end = origin + window['elapsed_ns']
        sections = {}
        for name, (a, b) in self._sections.items():
            if b > origin and a < end:
                raise ValueError('Outside measurements cannot overlap the training window.')
            sections[name] = b - a
        report = dict(format=PROFILE, window=window, sections_ns=sections)
        validate_publication(report)
        return report


class WorkMeter:
    """Wrap measured batches after warmup. Pass synchronize for asynchronous devices.

    Use one writer per process tree. Each step includes the input fetch,
    one compute(units) boundary and all computation through step exit.
    """
    def __init__(self, workload, unit, *, batch_size=None, context_length=None, precision=None, synchronize=None,
                 schedule=None, training=None, measured_steps=None):
        _configuration(workload, unit, batch_size, context_length, precision)
        if synchronize is not None and not callable(synchronize):
            raise TypeError('synchronize must be callable.')
        self._sync = synchronize
        self._data = dict(format=FORMAT, workload=workload, unit=unit, batch_size=batch_size,
                          context_length=context_length, precision=precision,
                          timing='host' if synchronize is None else 'synchronized',
                          steps=0, units=0, elapsed_ns=0, data_wait_ns=0, compute_ns=0)
        self._origin = None
        self._active = self._published = False
        self._pending = set()
        self._uniform_steps = True
        if training is not None and not isinstance(training, TrainingCost):
            raise TypeError('Pass a TrainingCost for training.')
        self._training = training
        if measured_steps is not None:
            _count(measured_steps, 'measured_steps')
        self._measured_steps = measured_steps
        if schedule is not None:
            _schedule(schedule)
            extended = any(isinstance(item, PhaseSchedule) for item in schedule.values())
            phases = {}
            for name, item in schedule.items():
                policy = item if isinstance(item, PhaseSchedule) else PhaseSchedule(item)
                if policy.skip_last and measured_steps is None:
                    raise ValueError('Supply measured_steps when skipping the final update.')
                phase = dict(every=policy.every, elapsed_ns=0, count=0, retained_bytes=None)
                if extended:
                    phase.update(offset=policy.offset, skip_last=policy.skip_last, keep_last=policy.keep_last)
                phases[name] = phase
            self._data.update(format=PERIODIC if extended else SCHEDULED, phases=phases)

    def _ready(self):
        if self._active or self._pending:
            raise ValueError('Cannot report or advance past an incomplete step or scheduled phase.')

    def due(self, name):
        """Check after each measured update, including the last."""
        if name not in self._data.get('phases', {}):
            raise ValueError('Unknown scheduled phase.')
        return name in self._pending

    @contextmanager
    def phase(self, name):
        """Measure a scheduled task between steps, synchronizing at its end."""
        if self._active or not self.due(name):
            raise ValueError('Run this phase once when due, outside the step.')
        self._active = True
        p = self._data['phases'][name]
        item = _Phase(p.get('keep_last') is not None)
        start = time.perf_counter_ns()
        yield item
        if self._sync is not None:
            self._sync()
        end = time.perf_counter_ns()
        if not p['count'] or p.get('keep_last') is not None:
            p['retained_bytes'] = item.size
        elif item.size is None or p['retained_bytes'] is None:
            p['retained_bytes'] = None
        else:
            p['retained_bytes'] += item.size
        p['elapsed_ns'] += end - start
        p['count'] += 1
        self._data['elapsed_ns'] = end - self._origin
        self._pending.remove(name)
        self._active = False

    @contextmanager
    def step(self):
        self._ready()
        if self._published:
            raise ValueError('Start a fresh meter after publication or an unfinished step.')
        if self._data['steps'] == self._measured_steps:
            raise ValueError('Already reached the declared measured_steps.')
        self._active = True
        if self._origin is None and self._sync is not None:
            self._sync()
        item = _Step()
        start = time.perf_counter_ns()
        if self._origin is None:
            self._origin = start
        yield item
        if item.boundary is None:
            raise ValueError('Call step.compute(units) after fetching input.')
        fixed = self._training is not None or 'phases' in self._data
        if self._data['units'] != self._data['steps'] * item.units:
            self._uniform_steps = False
            if fixed:
                raise ValueError('Scheduled or costed work requires constant units per step.')
        if self._sync is not None:
            self._sync()
        end = time.perf_counter_ns()
        self._data['steps'] += 1
        self._data['units'] += item.units
        self._data['data_wait_ns'] += item.boundary - start
        self._data['compute_ns'] += end - item.boundary
        self._data['elapsed_ns'] = end - self._origin
        for name, p in self._data.get('phases', {}).items():
            steps = self._data['steps']
            if phase_count(p, steps, final=steps == self._measured_steps) > p['count']:
                self._pending.add(name)
        self._active = False

    def _report(self):
        report = deepcopy(self._data)
        if self._training is not None:
            if report['format'] != PERIODIC:
                report['format'] = COUNTED
            report['training'] = self._training.report(report['steps'])
        return report

    def checkpoint_window(self):
        """Snapshot a counted prefix immediately before entering the due checkpoint phase."""
        if self._active or self._pending != {'checkpoint'}:
            raise ValueError('Read the checkpoint window before starting a due checkpoint phase.')
        # Treat this step as the end of the prefix. skip_last excludes the
        # pending save, whose duration and size cannot be known until it ends.
        report = self._report()
        recovery_schedule(report, prefix=True)
        return report

    def stop_window(self, step):
        """Count completed updates for a requested stop, before writing the final checkpoint."""
        _count(step, 'stop step')
        if (self._active or self._published or not self._measured_steps
                or not 0 < self._data['steps'] < self._measured_steps
                or self._data['format'] != PERIODIC or set(self._data['phases']) != {'checkpoint'}):
            raise ValueError('Stop after a measured update, before the last update and checkpoint phase.')
        if self.due('checkpoint'):
            report = self.checkpoint_window()
        else:
            report = dict(self._report(), format=STOP_WINDOW, stop_step=step)
        if 'training' not in report:
            raise ValueError('A stop window requires counted training.')
        start = step - report['steps'] - report['training']['warmup_steps']
        _count(start, 'start step', minimum=0)
        recovery_schedule(report, prefix=True, start_step=start)
        return report

    def summary(self):
        self._ready()
        if self._measured_steps is not None and self._data['steps'] != self._measured_steps:
            raise ValueError('Complete the declared measured_steps before reporting.')
        report = self._report()
        validate(report)
        return report

    def publish(self, *, step_output_bytes=None, overhead=None):
        """Publish the window once, optionally wrapped with OverheadTimer measurements."""
        report = self.summary()
        if self._published:
            raise ValueError('Already published this measurement.')
        if step_output_bytes is not None:
            if not self._uniform_steps:
                raise ValueError('Projecting step output requires constant units per step.')
            phases = report.setdefault('phases', {})
            if report['format'] != PERIODIC:
                for phase in phases.values():
                    phase.update(offset=0, skip_last=False, keep_last=None)
            report.update(format=GROWING, step_output_bytes=step_output_bytes)
            validate(report)
        if overhead is not None:
            if not isinstance(overhead, OverheadTimer):
                raise TypeError('Pass an OverheadTimer for overhead.')
            report = overhead._profile(report, self._origin)
        _reports.publish(VARIABLE, report)
        self._published = True
        return report
