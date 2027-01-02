"""Compare a fixed workload on the elapsed and calling-thread clocks."""
from collections import defaultdict
import math
from statistics import median

from .errors import ProjectError
from .study_limits import MAX_ROWS


def validate(option, metric, pairs, fields, cost_ceiling):
    if (cost_ceiling is None or len(fields) != 2 or not isinstance(pairs, (list, tuple))
            or len(pairs) != 1):
        raise ProjectError('Use thread_time with one explicit session pair, a cost ceiling and two '
                           'group keys (session, repetition).', 'invalid')
    if (not isinstance(option, (list, tuple)) or len(option) != 2
            or not isinstance(option[0], str) or not option[0] or option[0] == metric
            or type(option[1]) is not int or not 1 <= option[1] <= MAX_ROWS // 4):
        raise ProjectError('Give a distinct thread time metric and a positive repeat count '
                           f'up to {MAX_ROWS // 4:,}.', 'invalid')


def _series(study, fields, repeats):
    elapsed, cpu = study.pairs[0], study.secondary.pairs[0]
    a, b = study.benchmark['metric'], study.secondary.benchmark['metric']
    if (a.get('better') != 'lower' or b.get('better') != 'lower'
            or not a.get('units', '').strip() or a['units'] != b.get('units')):
        raise ProjectError('Declare both clocks as lower-is-better durations in the same units.', 'invalid')
    cases = study.benchmark['cases'].get('count')
    if not cases:
        raise ProjectError('Declare cases.count for the timed workload.', 'invalid')
    panels = (*elapsed, *cpu)
    keys = elapsed[0].rows.keys()
    if not keys or any(panel.rows.keys() != keys for panel in panels[1:]):
        raise ProjectError('Match both clocks and both runs on every case and group label.', 'invalid')

    by_session = defaultdict(lambda: defaultdict(dict))
    for key in sorted(keys):
        case, labels = key
        group = dict(labels)
        session, repeat = (group.get(field) for field in fields)
        if not all(label and label.isprintable() and label == label.strip() for label in (session, repeat)):
            raise ProjectError(f'Every timing needs labels for {fields[0]} and {fields[1]}.', 'invalid')
        times = tuple(panel.rows[key][0] for panel in panels)
        if not all(t is not None and 0 < t < math.inf for t in times):
            raise ProjectError(f'Use positive finite readings on both clocks for case {case!r}.', 'invalid')
        samples = by_session[session][case]
        if repeat in samples:
            raise ProjectError(f'Duplicate repetition {repeat!r} for case {case!r} in {session!r}.', 'invalid')
        samples[repeat] = (group, times)

    workload = next(iter(by_session.values()))
    expected = next(iter(workload.values())).keys()
    for session, batch in by_session.items():
        if len(batch) != cases or batch.keys() != workload.keys():
            raise ProjectError(f'Expected the same {cases} timed cases in session {session!r}.', 'invalid')
        for case, samples in batch.items():
            if len(samples) != repeats or samples.keys() != expected:
                raise ProjectError(f'Expected the same {repeats} repetition labels for case {case!r} '
                                   f'in session {session!r}.', 'invalid')
    return by_session


def _side(samples, i):
    elapsed = median(t[i] for _, t in samples.values())
    thread = median(t[i+2] for _, t in samples.values())
    group, times = max(samples.values(), key=lambda row: row[1][i] - row[1][i+2])
    largest = dict(group=group, elapsed=times[i], thread=times[i+2], gap=times[i]-times[i+2])
    return dict(elapsed=elapsed, thread=thread, gap=elapsed-thread, largest_gap=largest)


def _total(rows, clock):
    baseline = math.fsum(row['baseline'][clock] for row in rows)
    candidate = math.fsum(row['candidate'][clock] for row in rows)
    return baseline, candidate, candidate-baseline


def summarize(study, fields, repeats, limit):
    examples, elapsed, thread = [], {}, {}
    for session, batch in _series(study, fields, repeats).items():
        rows = []
        for case, samples in batch.items():
            a, b = _side(samples, 0), _side(samples, 1)
            change = b['gap'] - a['gap']
            if not math.isfinite(change):
                raise ProjectError('Rescale the timing differences to avoid overflow.', 'invalid')
            rows.append(dict(session=session, case=case, baseline=a, candidate=b, gap_change=change))
        elapsed[session] = _total(rows, 'elapsed')
        thread[session] = _total(rows, 'thread')
        examples.extend(rows)
    examples.sort(key=lambda row: (-abs(row['gap_change']), row['session'], row['case']))
    diagnostic = dict(thread_metric=study.secondary.benchmark['metric'], repeats=repeats,
                      examples=examples[:limit], truncated=len(examples) > limit)
    return elapsed, thread, diagnostic
