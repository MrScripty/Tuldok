"""Explicit PyTorch storage snapshots. Importing or validating reports needs no PyTorch."""
from collections.abc import Mapping
from copy import deepcopy
import re

from . import _reports

FORMAT = 'tuldok_memory_v1'
VARIABLE = 'TULDOK_MEMORY_REPORT'
MAX_SAMPLES = 16
MAX_DEVICES = 4
MAX_NODES = 200_000
MAX_BYTES = (1 << 53) - 1
# Priority for shared bytes. A phase is a census of reachable storage, not an allocation trace.
GROUPS = ('weights', 'buffers', 'gradients', 'optimizer', 'inputs', 'activations', 'temporary')
COUNTERS = ('allocated_bytes', 'reserved_bytes', 'peak_allocated_bytes', 'peak_reserved_bytes')
_DEVICE_FIELDS = {name + '_bytes' for name in GROUPS} | {'tensor_bytes', 'allocator'}


def _valid_count(value):
    return type(value) is int and 0 <= value <= MAX_BYTES


def _valid_phase(value):
    return type(value) is str and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,47}', value)


def _valid_stats(stats):
    return (type(stats) is dict and stats.keys() == set(COUNTERS)
            and all(_valid_count(value) for value in stats.values())
            and stats['allocated_bytes'] <= stats['peak_allocated_bytes']
            and stats['reserved_bytes'] <= stats['peak_reserved_bytes'])


def _check_device(name, amounts):
    if (type(name) is not str or not re.fullmatch('cpu|cuda:[0-9]{1,3}', name)
            or type(amounts) is not dict or amounts.keys() != _DEVICE_FIELDS):
        raise ValueError('Invalid tensor memory device record.')
    total = 0
    for group in GROUPS:
        value = amounts[group + '_bytes']
        if value is None and group in ('optimizer', 'inputs', 'activations', 'temporary'):
            continue
        if not _valid_count(value):
            raise ValueError('Invalid category byte count.')
        total += value
    if not _valid_count(amounts['tensor_bytes']) or total != amounts['tensor_bytes']:
        raise ValueError('Inconsistent attributed storage total.')
    stats = amounts['allocator']
    if stats is not None and (name == 'cpu' or not _valid_stats(stats)):
        raise ValueError('Inconsistent allocator readings.')


def validate(report):
    if (type(report) is not dict or report.keys() != {'format', 'samples'} or report['format'] != FORMAT
            or type(report['samples']) is not list or not 1 <= len(report['samples']) <= MAX_SAMPLES):
        raise ValueError('Expected bounded tuldok_memory_v1 samples.')
    for sample in report['samples']:
        if (type(sample) is not dict or sample.keys() != {'phase', 'skipped_tensors', 'devices'}
                or not _valid_phase(sample['phase']) or not _valid_count(sample['skipped_tensors'])
                or sample['skipped_tensors'] > MAX_NODES or type(sample['devices']) is not dict
                or len(sample['devices']) > MAX_DEVICES):
            raise ValueError('Invalid memory sample.')
        for name, amounts in sample['devices'].items():
            _check_device(name, amounts)


def _allocator(torch, device):
    """Read existing counters without synchronizing, initializing CUDA or resetting peaks."""
    if not device.startswith('cuda:'):
        return None
    try:
        if not torch.cuda.is_initialized():
            return None
        # Avoid flattening and sorting every pool for four counters. Never
        # retry a partial read against a later snapshot.
        nested = getattr(torch.cuda, 'memory_stats_as_nested_dict', None)
        if nested is None:
            stats = torch.cuda.memory_stats(device)
            result = {prefix + field: stats[field + '.all.' + suffix]
                      for field in ('allocated_bytes', 'reserved_bytes')
                      for prefix, suffix in (('', 'current'), ('peak_', 'peak'))}
        else:
            stats = nested(device)
            allocated = stats['allocated_bytes']['all']
            reserved = stats['reserved_bytes']['all']
            result = dict(allocated_bytes=allocated['current'], peak_allocated_bytes=allocated['peak'],
                          reserved_bytes=reserved['current'], peak_reserved_bytes=reserved['peak'])
        if _valid_stats(result) and result['allocated_bytes']:
            return result
    except (RuntimeError, ValueError, TypeError, KeyError, AttributeError, OSError):
        pass
    return None


def _attribute(spans, present):
    """Attribute each byte once, in category priority order, on one device."""
    spans.sort()
    totals = [0] * len(GROUPS)
    end = 0
    for left, right, group in spans:
        if left < end:
            totals = _shared_bytes(spans)
            break
        totals[group] += right - left
        end = right
    amounts = {name + '_bytes': totals[i] if name in present else None
               for i, name in enumerate(GROUPS)}
    amounts['tensor_bytes'] = sum(totals)
    return amounts


def _shared_bytes(spans):
    # Union i covers groups 0 through i. In start order, only the part past
    # its rightmost endpoint adds bytes. Subtract adjacent unions to charge
    # each group just the storage left over by all higher priorities.
    sizes = [0] * len(GROUPS)
    ends = [0] * len(GROUPS)
    for left, right, group in spans:
        for i in range(group, len(GROUPS)):
            if ends[i] >= right:
                break  # every larger union already reaches this far
            sizes[i] += right - max(left, ends[i])
            ends[i] = right
    return [sizes[0]] + [sizes[i] - sizes[i - 1] for i in range(1, len(GROUPS))]


class _Census:
    """Collect intervals only while all the source tensors are alive in the caller."""
    def __init__(self, torch):
        self.torch = torch
        self.present = set()
        self.devices = {}
        self.skipped = self.nodes = 0

    def _tensor(self, group, tensor):
        try:
            device = tensor.device
            if (device.type not in ('cpu', 'cuda') or tensor.layout != self.torch.strided
                    or tensor.is_nested):
                self.skipped += 1
                return
            storage = tensor.untyped_storage()
            size = storage.nbytes()
            base = storage.data_ptr() if size else 0
            if size and not base:
                self.skipped += 1
                return
        except (ValueError, RuntimeError, AttributeError, NotImplementedError):
            self.skipped += 1
            return
        spans = self.devices.setdefault(device, [])
        if len(self.devices) > MAX_DEVICES:
            raise ValueError('Too many devices in a memory sample.')
        if size:
            spans.append((base, base + size, group))

    def parameters(self, parameters):
        # Priority is decided by storage attribution, independently of collection order.
        self.present.update(('weights', 'gradients'))
        weights, gradients = GROUPS.index('weights'), GROUPS.index('gradients')
        for parameter in parameters:
            gradient = parameter.grad
            self.nodes += 1 + (gradient is not None)
            if self.nodes > MAX_NODES:
                raise ValueError('Memory sample exceeds the traversal limit.')
            self._tensor(weights, parameter)
            if gradient is not None:
                self._tensor(gradients, gradient)

    def add(self, name, values):
        self.present.add(name)
        self._visit(GROUPS.index(name), values, {}, 0)

    def _visit(self, group, values, seen, depth):
        # A recursive closure would retain the census until cyclic collection.
        for value in values:
            self.nodes += 1
            if self.nodes > MAX_NODES or depth > 64:
                raise ValueError('Memory sample exceeds the traversal limit.')
            if isinstance(value, self.torch.Tensor):
                self._tensor(group, value)
                continue
            mapping = isinstance(value, dict) or isinstance(value, Mapping)
            if not mapping and not isinstance(value, (list, tuple)):
                continue
            key = id(value)
            if key in seen:
                continue
            # A lazy mapping can yield short-lived containers. Keep them alive
            # for this walk so another entry cannot reuse an already seen ID.
            seen[key] = value
            self._visit(group, value.values() if mapping else value, seen, depth + 1)

    def finish(self, phase):
        devices = {}
        for key, spans in self.devices.items():
            device = str(key)
            devices[device] = dict(_attribute(spans, self.present), allocator=_allocator(self.torch, device))
        return dict(phase=phase, skipped_tensors=self.skipped, devices=devices)


class MemoryMeter:
    """Record selected phases without changing model state or installing hooks.

    Use as a context manager to publish completed snapshots on exit, including
    when the trainer raises an exception. Otherwise call publish() explicitly.
    """
    def __init__(self, model, optimizer=None):
        self._model = model
        self._optimizer = optimizer
        self._samples = []
        self._published = False

    def sample(self, phase, *, inputs=None, activations=None, temporary=None):
        """Count model and optimizer storage plus explicitly supplied tensor trees."""
        import torch

        if self._published or len(self._samples) >= MAX_SAMPLES:
            raise ValueError('Use up to 16 samples before publishing the memory report.')
        if not _valid_phase(phase):
            raise ValueError('Choose a short memory phase identifier.')
        census = _Census(torch)
        census.parameters(self._model.parameters())
        census.add('buffers', self._model.buffers())
        if self._optimizer is not None:
            census.add('optimizer', self._optimizer.state.values())
        for name, value in [('inputs', inputs), ('activations', activations), ('temporary', temporary)]:
            if value is not None:
                census.add(name, (value,))
        sample = census.finish(phase)
        validate(dict(format=FORMAT, samples=[sample]))
        self._samples.append(sample)

    def summary(self):
        report = dict(format=FORMAT, samples=deepcopy(self._samples))
        validate(report)
        return report

    def publish(self):
        if self._published:
            raise ValueError('Already published the memory report.')
        report = self.summary()
        _reports.publish(VARIABLE, report)
        self._published = True
        return report

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self._samples and not self._published:
            try:
                self.publish()
            except (OSError, ValueError):
                if exc_type is None:
                    raise
