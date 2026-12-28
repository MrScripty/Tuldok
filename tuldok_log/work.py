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


def _schedule(schedule):
    if type(schedule) is not dict or not 1 <= len(schedule) <= 8:
        raise ValueError('Supply one to eight named phases.')
    for name, every in schedule.items():
        _identifier(name, 'phase')
        _count(every, 'phase interval')


def _validate_phases(report):
    phases = report['phases']
    if type(phases) is not dict or report['units'] % report['steps']:
        raise ValueError('Scheduled work requires constant units per step.')
    total = report['compute_ns'] + report['data_wait_ns']
    for p in phases.values():
        if type(p) is not dict or p.keys() != {'every', 'count', 'elapsed_ns', 'retained_bytes'}:
            raise ValueError('Invalid phase measurement.')
    _schedule({name: p['every'] for name, p in phases.items()})
    for p in phases.values():
        _count(p['count'], 'phase count', minimum=0)
        _count(p['elapsed_ns'], 'phase duration', minimum=p['count'])
        if p['retained_bytes'] is not None:
            _count(p['retained_bytes'], 'retained bytes', minimum=0)
        if (p['count'] != report['steps'] // p['every']
                or not p['count'] and (p['elapsed_ns'] or p['retained_bytes'] is not None)):
            raise ValueError('Phase measurement disagrees with schedule.')
        total += p['elapsed_ns']
    if total > report['elapsed_ns']:
        raise ValueError('Overlapping phase measurements.')


def validate(report):
    """Apply the same strict contract to handwritten private reports."""
    if type(report) is not dict or report.get('format') not in (FORMAT, SCHEDULED, COUNTED):
        raise ValueError('Expected a work measurement.')
    counted = report['format'] == COUNTED
    scheduled = report['format'] == SCHEDULED or (counted and 'phases' in report)
    fields = FIELDS | ({'phases'} if scheduled else set()) | ({'training'} if counted else set())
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


class _Phase:
    def __init__(self):
        self.size = None

    def retain(self, size):
        """Declare new output bytes kept permanently from this occurrence, including zero."""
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


class WorkMeter:
    """Wrap measured batches after warmup. Pass synchronize for asynchronous devices.

    Use one writer per process tree. Each step includes the input fetch,
    one compute(units) boundary and all computation through step exit.
    """
    def __init__(self, workload, unit, *, batch_size=None, context_length=None, precision=None, synchronize=None,
                 schedule=None, training=None):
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
        if training is not None and not isinstance(training, TrainingCost):
            raise TypeError('Pass a TrainingCost for training.')
        self._training = training
        if schedule is not None:
            _schedule(schedule)
            self._data.update(format=SCHEDULED, phases={
                name: dict(every=every, elapsed_ns=0, count=0, retained_bytes=None)
                for name, every in schedule.items()})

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
        item = _Phase()
        start = time.perf_counter_ns()
        yield item
        if self._sync is not None:
            self._sync()
        end = time.perf_counter_ns()
        p = self._data['phases'][name]
        if not p['count']:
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
        if fixed and self._data['units'] != self._data['steps'] * item.units:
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
            if self._data['steps'] % p['every'] == 0:
                self._pending.add(name)
        self._active = False

    def summary(self):
        self._ready()
        report = deepcopy(self._data)
        if self._training is not None:
            report.update(format=COUNTED, training=self._training.report(report['steps']))
        validate(report)
        return report

    def publish(self):
        """Return the summary. Under Tuldok, atomically publish it once outside the product."""
        report = self.summary()
        if self._published:
            raise ValueError('Already published this measurement.')
        _reports.publish(VARIABLE, report)
        self._published = True
        return report
