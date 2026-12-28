"""Half-open input-through-target windows for project freezes."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
import unicodedata

from source_groups import SplitError

WINDOW_POLICY = 'separated-windows-v1'
TIME_POLICY = 'chronological-windows-v1'
MAX_TICK = (1 << 53) - 1


def _tick(value):
    return type(value) is int and -MAX_TICK <= value <= MAX_TICK


def validate(spec, has_shares):
    """Check one of two exclusive modes. The caller validates the record field paths."""
    common = {'start', 'end', 'unit', 'gap'}
    if type(spec) is not dict or not common <= spec.keys():
        raise SplitError('Supply temporal start, end, unit and gap plus either source or test_from.')
    if not _tick(spec['gap']) or spec['gap'] < 0:
        raise SplitError('Use a nonnegative whole temporal gap up to 2^53 − 1.')
    if type(spec['unit']) is not str or not re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,31}', spec['unit']):
        raise SplitError('Give the clock unit a short name such as frame, sample or ms.')
    if 'source' in spec:
        if not has_shares or spec.keys() != common | {'source'}:
            raise SplitError('Per-source windows need shares and no cutoffs or additional temporal keys.')
        return
    if has_shares or spec.keys() - common not in ({'test_from'}, {'validation_from', 'test_from'}):
        raise SplitError('For chronological windows omit shares and give test_from, optionally validation_from.')
    for key in ('validation_from', 'test_from'):
        if key in spec and not _tick(spec[key]):
            raise SplitError(f'Use an integer {key} between −(2^53 − 1) and 2^53 − 1.')
    if spec.get('validation_from', spec['test_from']) - spec['gap'] <= -MAX_TICK:
        raise SplitError('The gap leaves no representable training window.')
    if spec['test_from'] == MAX_TICK:
        raise SplitError('The test cutoff leaves no representable test window.')
    if 'validation_from' in spec and spec['test_from'] - spec['gap'] <= spec['validation_from']:
        raise SplitError('Leave room for validation and the gap before test_from.')


def _value(record, path):
    section, key = path.split('.')
    values = record.get(section)
    return values.get(key) if isinstance(values, dict) else None


def _interval(record, spec):
    start, end = (_value(record, spec[key]) for key in ('start', 'end'))
    if not _tick(start) or not _tick(end) or start >= end:
        raise SplitError(f"Record {record['id']!r} needs integer {spec['start']} < {spec['end']} with "
                         'magnitude at most 2^53 − 1. Include all inputs and targets in [start, end).')
    return start, end


def _source(record, spec):
    value = _value(record, spec['source'])
    if type(value) is not str or not value or value.strip() != value or not value.isprintable():
        raise SplitError(f"Record {record['id']!r} needs a single nonempty printable {spec['source']} "
                         'without surrounding whitespace.')
    return unicodedata.normalize('NFC', value)


def _placement(start, end, spec):
    split = 'train'
    for following, cutoff in (('validation', spec.get('validation_from')), ('test', spec['test_from'])):
        if cutoff is None:
            continue
        if start >= cutoff:
            split = following
            continue
        if end > cutoff:
            return None, 'crosses-' + following
        if end > cutoff - spec['gap']:
            return None, 'gap-before-' + following
        break
    return split, None


@dataclass
class Windows:
    spec: dict
    intervals: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    links: dict = field(default_factory=dict)
    destinations: dict = field(default_factory=dict)
    excluded: dict = field(default_factory=dict)

    def report(self, splits):
        bounds = {}
        shared = defaultdict(set)
        for key, split in splits.items():
            start, end = self.intervals[key]
            current = bounds.setdefault(split, dict(first_start=start, last_end=end))
            current['first_start'] = min(current['first_start'], start)
            current['last_end'] = max(current['last_end'], end)
            if self.sources:
                shared[self.sources[key]].add(split)
        counts = Counter(item['reason'] for item in self.excluded.values())
        report = dict(temporal=self.spec, bounds_by_split=bounds, excluded_windows=len(self.excluded),
                      exclusions_by_reason=dict(counts))
        if self.sources:
            report.update(selected_sources=len(shared), sources_in_multiple_splits=sum(len(s) > 1 for s in shared.values()))
        return report


def prepare(universe, selected, spec):
    """Validate every window, including bridges outside the selection."""
    windows = Windows(spec)
    for key, record in universe.items():
        windows.intervals[key] = _interval(record, spec)
    if 'source' in spec:
        for key, record in universe.items():
            windows.sources[key] = _source(record, spec)
        # Sweep the rightmost end of each connected block. A long window
        # can bridge two short ones even if the short ones never intersect.
        ordered = sorted((windows.sources[k], start, end, k) for k, (start, end) in windows.intervals.items())
        previous = right = anchor = None
        for source, start, end, key in ordered:
            if source != previous or start >= right + spec['gap']:
                previous, right, anchor = source, end, key
            else:
                right = max(right, end)
            windows.links[key] = anchor
    else:
        for key, (start, end) in windows.intervals.items():
            split, reason = _placement(start, end, spec)
            fixed = universe[key].get('split')
            if fixed not in (None, 'unassigned') and fixed != split:
                raise SplitError(f'Record {key!r} has an existing split incompatible with the temporal cutoffs or gap.')
            if key in selected:
                if reason:
                    windows.excluded[key] = dict(id=key, start=start, end=end, reason=reason)
                else:
                    windows.destinations[key] = split
    return windows
