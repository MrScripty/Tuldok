"""Read a ranked page of current measurements with the producing runs and optional prediction traces."""
from functools import cached_property
import json
import math
from copy import deepcopy

from . import builds, documents, integrity, result_rows, results, run_lineage
from .errors import ProjectError

PAGE = 50
TRACE_BYTES = 4 * 1024 * 1024
MAX_STEPS = 512


def _number(value):
    return type(value) in (int, float) and math.isfinite(value) and (
        type(value) is float or abs(value) < 2**53)


def _scalar(value):
    return _number(value) or isinstance(value, str) and len(value) <= 512 and value.isprintable()


class _Predictions:
    """Keep only the selected subjects' optional traces from the product verification walk."""

    def __init__(self, reference, subject, baseline, *, follow_limit=0):
        self.follow_limit = follow_limit
        self.targets = {reference}
        self.subjects = {subject, baseline}
        self.files = {}

    def verify(self, product, *, history=None):
        paths = ['predictions.json'] if product['subject'] in self.subjects else []
        files = integrity.verified_files(product['directory'], product['content_sha256'], paths,
                                         limit=TRACE_BYTES, optional=True)
        if paths:
            self.files[product['run_id']] = _TraceFile(files['predictions.json'])


_INVALID = object()


class _TraceFile:
    """Decode a verified producer's bytes only if a page needs them. Lifetime is one inspection."""

    def __init__(self, raw):
        self.raw = raw

    @cached_property
    def rows(self):
        raw, self.raw = self.raw, None
        if raw is None:
            return None
        try:
            data = json.loads(raw)
            if isinstance(data, list) and all(isinstance(item, dict) for item in data):
                return data
        except (ValueError, OverflowError, RecursionError):
            pass
        return _INVALID


def _trace(raw, case, metric, measurement, *, group='', repeated=False):
    """No interpolation or positional joins. A series needs unique integer checkpoints."""
    data = raw.rows if isinstance(raw, _TraceFile) else _TraceFile(raw).rows
    if data is None:
        return [], 'No readable predictions.json (up to 4 MiB). A prediction trace is optional for this measurement.'
    if data is _INVALID:
        raise ValueError
    rows = []
    seen = set()
    for item in data:
        if item.get('case') != case:
            continue
        if 'group' in item:
            if not isinstance(item['group'], str):
                raise ValueError
            if item['group'] != group:
                continue
        elif repeated:
            return [], ('Ambiguous prediction for this case. Include the full group string on each '
                        'matching row in predictions.json and rebuild.')
        step = item.get('step')
        if step is not None and (type(step) is not int or not 0 <= step < 2**53):
            raise ValueError
        value = item.get(metric) if metric not in ('step', 'target', 'case', 'prediction') else None
        if (step in seen or len(rows) >= MAX_STEPS or not _scalar(item.get('target'))
                or not _scalar(item.get('prediction')) or value is not None and not _number(value)):
            raise ValueError
        seen.add(step)
        rows.append(dict(step=step, target=item['target'], prediction=item['prediction'], value=value))
    if not rows:
        return [], 'This case has no saved prediction. Record its case ID and group in predictions.json and rebuild.'
    if len(rows) > 1 and None in seen:
        raise ValueError
    rows.sort(key=lambda r: r['step'])
    terminal = rows[-1]['value']
    if terminal is not None and measurement != terminal:
        return [], 'The last trace value disagrees with the case measurement. Check the evaluator and rebuild.'
    return rows, None


def _read_trace(raw, case, metric, value, group, occurrences):
    try:
        return _trace(raw, case, metric, value, group=group, repeated=occurrences != 1)
    except (ValueError, OverflowError, RecursionError):
        return [], 'Invalid or ambiguous prediction trace. Check IDs, steps and finite values, then rebuild.'


def _trace_changes(trace, baseline, better):
    """Compare only sampled points of two validated traces for the selected case and group."""
    if not trace or not baseline or trace[0]['step'] is None or baseline[0]['step'] is None:
        return None
    subject = {row['step']: row for row in trace}
    control = {row['step']: row for row in baseline}
    excluded = dict(subject_only=len(subject.keys() - control.keys()),
                    baseline_only=len(control.keys() - subject.keys()),
                    target_mismatch=0, missing_value=0, overflow=0)
    points = []
    for step in sorted(subject.keys() & control.keys()):
        left, right = subject[step], control[step]
        if left['target'] != right['target']:
            excluded['target_mismatch'] += 1
            continue
        value, old = left['value'], right['value']
        if value is None or old is None:
            excluded['missing_value'] += 1
            continue
        difference = value - old
        if not _number(difference):
            excluded['overflow'] += 1
            continue
        points.append(dict(step=step, value=value, baseline=old, difference=difference))

    def magnitude(point):
        return abs(point['difference'])

    summary = dict(matched=len(points), total=len(points) + sum(excluded.values()), excluded=excluded)
    if better not in ('higher', 'lower'):
        return dict(summary, largest_change=max(points, key=magnitude, default=None))
    sign = 1 if better == 'lower' else -1
    losses = [p for p in points if sign * p['difference'] > 0]
    gains = [p for p in points if sign * p['difference'] < 0]
    return dict(summary, first_worse=losses[0] if losses else None,
                largest_worse=max(losses, key=magnitude, default=None),
                largest_better=max(gains, key=magnitude, default=None))


def _baseline_trace(project, traces, run, name, baseline, metric, row):
    if row['baseline'] is None:
        return [], row['baseline_reason'] or 'No baseline measurement.'
    # A case may repeat outside the selected group, independently on either side.
    saved = project._execute('''SELECT count(*) FROM {schema}.products p
        JOIN {schema}.result_summaries s ON s.run_id = p.run_id AND s.grp = ''
        JOIN {schema}.result_values v ON v.benchmark = s.benchmark AND v.subject = s.subject
          AND v.metric = s.metric
        WHERE p.current AND p.run_id = %s AND v.benchmark = %s AND v.subject = %s
          AND v.metric = %s AND v.case_id = %s GROUP BY p.run_id''',
                             (run, name, baseline, metric, row['case'])).fetchone()
    if not saved:
        return [], 'Baseline product unavailable. Refresh the comparison.'
    return _read_trace(traces.files[run], row['case'], metric, row['baseline'], row['group'], saved[0])


def _failed_product(inspection, run, reference, subject):
    failure = run_lineage.failed_check(inspection, run, reference, subject)
    if failure:
        source, producer, problem = failure
        return (f'Check {source} because {problem}. Inspect the producer with tu run PROJECT {producer}. '
                f'Rebuild {subject} only after checking the original output.')


def _control(inspection, name, subject, baseline, states, history):
    """Check the pair before using the control to rank any measurements."""
    project = inspection.project
    entry = states.get('benchmarks/' + name, {})
    other = (entry.get('subjects') or {}).get(baseline, {})
    problems = result_rows.observation_problems(project, [name], committed=True, states=states, inspection=inspection)
    failure = _failed_product(inspection, other.get('run_id'), 'benchmarks/' + name, baseline)
    if failure:
        return dict(reason=failure)
    for key in (subject, baseline):
        if (name, key) in problems:
            return dict(reason=problems[name, key])
    if other.get('state') != 'built' or not other.get('run_id'):
        return dict(reason=f'Rebuild {baseline} from committed code before comparing cases.')
    lineage, truncated = history.describe(other['run_id'], 'benchmarks/' + name, baseline)
    if not lineage:
        return dict(reason=f'Rebuild {baseline} with committed inputs before comparing cases.')
    return dict(lineage=lineage, truncated=truncated)


def _compare(project, name, subject, baseline, metric, page, *, exact):
    """Count the union in SQL. Only bring matches for the visible page across."""
    # Direct selections need the outcome of just this pair, even on a large panel.
    condition = 'case_id = %s AND grp = %s' if exact else "(%s = '' OR string_to_array(grp, ';') @> string_to_array(%s, ';'))"
    filters = (page['rows'][0]['case'], page['rows'][0]['group']) if exact else (page['group'], page['group'])
    counts = project._execute(f'''WITH pairs AS (
        SELECT case_id, grp, max(value) FILTER (WHERE subject = %s) AS candidate,
               max(value) FILTER (WHERE subject = %s) AS control
        FROM {{schema}}.result_values
        WHERE benchmark = %s AND metric = %s AND subject IN (%s, %s)
          AND {condition}
        GROUP BY case_id, grp
    ) SELECT count(*) FILTER (WHERE candidate < control), count(*) FILTER (WHERE candidate > control),
             count(*) FILTER (WHERE candidate = control),
             count(*) FILTER (WHERE candidate IS NULL OR control IS NULL) FROM pairs''',
                              (subject, baseline, name, metric, subject, baseline, *filters)).fetchone()
    # The primary key includes the entire group. No positional matching or pooling.
    rows = page['rows']
    values = project._execute('''SELECT case_id, grp, value, reason FROM {schema}.result_values
        WHERE benchmark = %s AND metric = %s AND subject = %s
          AND (case_id, grp) IN (SELECT * FROM unnest(%s::text[], %s::text[]))''',
                              (name, metric, baseline, [r['case'] for r in rows], [r['group'] for r in rows]))
    lookup = {(case, group): (value, reason) for case, group, value, reason in values}
    for row in rows:
        row['baseline'], row['baseline_reason'] = lookup.get((row['case'], row['group']), (None, 'No matching row'))
    return dict(zip(('lower', 'higher', 'equal', 'missing'), counts, strict=True))


def _ranked(project, query, parameters, by, offset, locate):
    # Filtering before the window would make every requested case rank first.
    if locate is not None:
        return project._execute(f'''SELECT * FROM (
            SELECT panel.*, row_number() OVER (ORDER BY {by}) - 1 AS position
            FROM ({query}) panel
        ) ranked WHERE case_id = %s AND grp = %s''', (*parameters, *locate)).fetchall()
    return project._execute(f'SELECT * FROM ({query}) panel ORDER BY {by} LIMIT %s OFFSET %s',
                            (*parameters, PAGE, offset)).fetchall()


def _changes(project, name, subject, baseline, metric, group, offset, order, locate):
    """Sort the entire paired panel. Keep the candidate's case multiplicity across all groups."""
    from psycopg.errors import NumericValueOutOfRange

    try:
        with project._connection.transaction():
            query = '''WITH candidate AS (
                  SELECT case_id, grp, value, reason, count(*) OVER (PARTITION BY case_id) AS occurrences
                  FROM {schema}.result_values WHERE benchmark = %s AND subject = %s AND metric = %s
                )
                SELECT c.case_id, c.grp, c.value, c.reason, count(*) OVER (), c.occurrences,
                       c.value - b.value AS difference
                FROM candidate c LEFT JOIN {schema}.result_values b
                  ON b.benchmark = %s AND b.subject = %s AND b.metric = %s
                  AND b.case_id = c.case_id AND b.grp = c.grp
                WHERE %s = '' OR string_to_array(c.grp, ';') @> string_to_array(%s, ';')'''
            params = (name, subject, metric, name, baseline, metric, group, group)
            by = f'difference {order} NULLS LAST, case_id COLLATE "C", grp COLLATE "C"'
            return _ranked(project, query, params, by, offset, locate)
    except NumericValueOutOfRange as exc:
        raise ProjectError('Rescale both subjects before comparing differences of this magnitude.', 'invalid') from exc


def _values(project, name, subject, metric, group, offset, order, run, case, case_group, locate):
    # A pinned lookup can narrow by ID before counting all its groups, never by group before counting.
    where = ' AND case_id = %s' if run is not None else ''
    selection = 'grp = %s' if run is not None else "(%s = '' OR string_to_array(grp, ';') @> string_to_array(%s, ';'))"
    filters = (case, case_group) if run is not None else (group, group)
    query = f'''WITH measurements AS (
          SELECT case_id, grp, value, reason, count(*) OVER (PARTITION BY case_id) AS occurrences
          FROM {{schema}}.result_values WHERE benchmark = %s AND subject = %s AND metric = %s{where}
        )
        SELECT case_id, grp, value, reason, count(*) OVER (), occurrences
        FROM measurements WHERE {selection}'''
    by = f'value {order} NULLS LAST, case_id COLLATE "C", grp COLLATE "C"'
    return _ranked(project, query, (name, subject, metric, *filters), by, offset, locate)


def _metrics(metric, also_metrics):
    if also_metrics is not None and (not isinstance(also_metrics, (list, tuple)) or not 1 <= len(also_metrics) <= 7):
        raise ProjectError('Choose one to seven additional metrics.', 'invalid')
    metrics = [metric, *(also_metrics or [])]
    if any(not isinstance(key, str) or not key for key in metrics):
        raise ProjectError('Choose nonempty metric IDs.', 'invalid')
    if len(set(metrics)) != len(metrics):
        raise ProjectError('Choose each metric once.', 'invalid')
    return metrics


class _MetricEvidence:
    """Share the checked subject and group only for the lifetime of one inspection."""

    def __init__(self, inspection, states, name, subject, baseline, metrics, group):
        self.inspection, self.states = inspection, states
        self.name, self.subject, self.baseline = name, subject, baseline
        self.metrics, self.group = metrics, group
        self.entry = states.get('benchmarks/' + name, {})
        self.item = (self.entry.get('subjects') or {}).get(subject, {})
        self.run_id = self.item.get('run_id')
        self.history = run_lineage.Lineage(inspection)
        self._summaries = self._lineage = self._comparison = None

    def _intersections(self):
        # Stored summaries cover single pairs only. Reuse the importer's statistics
        # on the whole selection, before paging or limiting additional rankings.
        rows = self.inspection.project._execute("""WITH linked AS (
                SELECT s.benchmark, s.subject, s.metric
                FROM {schema}.products p JOIN {schema}.result_summaries s ON s.run_id = p.run_id
                WHERE p.current AND p.run_id = %s AND s.benchmark = %s AND s.subject = %s
                  AND s.metric = ANY(%s) AND s.grp = ''
            )
            SELECT s.metric, array_agg(v.value) FILTER (WHERE v.value IS NOT NULL),
                   count(v.case_id) FILTER (WHERE v.value IS NULL)
            FROM linked s LEFT JOIN {schema}.result_values v
              ON (v.benchmark, v.subject, v.metric) = (s.benchmark, s.subject, s.metric)
              AND string_to_array(v.grp, ';') @> string_to_array(%s, ';')
            GROUP BY s.metric""", (self.run_id, self.name, self.subject, self.metrics, self.group))
        summaries = {}
        for key, values, unavailable in rows:
            try:
                summary = results.summarise(values or (), unavailable)
            except OverflowError as exc:
                raise ProjectError('Rescale measurements before summarising this group.', 'invalid') from exc
            summaries[key] = [summary[k] for k in ('count', 'unavailable', *results.STATISTICS)]
        return summaries

    def summary(self, metric):
        if self._summaries is None and ';' in self.group:
            self._summaries = self._intersections()
        if self._summaries is None:
            rows = self.inspection.project._execute("""SELECT s.metric, s.count, s.unavailable, s.mean, s.median,
                s.p10, s.p90, s.min, s.max FROM {schema}.products p
                JOIN {schema}.result_summaries s ON s.run_id = p.run_id
                WHERE p.current AND p.run_id = %s AND s.benchmark = %s AND s.subject = %s
                  AND s.metric = ANY(%s) AND s.grp = %s""",
                                                    (self.run_id, self.name, self.subject, self.metrics, self.group))
            self._summaries = {key: values for key, *values in rows}
        return self._summaries.get(metric)

    def lineage(self):
        if self._lineage is None:
            self._lineage = self.history.describe(self.run_id, 'benchmarks/' + self.name, self.subject)
            return self._lineage
        return deepcopy(self._lineage)

    def control(self):
        if self._comparison is None:
            self._comparison = _control(self.inspection, self.name, self.subject, self.baseline, self.states, self.history)
        # _page adds counts and a trace to this dictionary for its own metric.
        return deepcopy(self._comparison) if len(self.metrics) > 1 else self._comparison


def inspect(project, benchmark, subject, metric, *, group='', offset=0, case=None, case_group=None, baseline=None,
            run=None, baseline_run=None, rank='value', also_metrics=None, limit=None, locate=None, predictions=None):
    name = documents.bare_name(benchmark, 'benchmarks')
    reference = 'benchmarks/' + name
    traces = predictions if predictions is not None else _Predictions(reference, subject, baseline)
    inspection = builds.Inspection(project, files=traces)
    doc = project._require_benchmark(name, subject, baseline, definitions=inspection.definitions)
    if baseline == subject:
        raise ProjectError('Choose a different baseline subject.', 'invalid')
    if also_metrics is not None or limit is not None:
        single = rank == 'value' and baseline is None and run is None and also_metrics is not None
        if (rank != 'regression' and not single) or case is not None:
            raise ProjectError('Use one subject or rank=regression without a case for additional metrics.', 'invalid')
    metrics = _metrics(metric, also_metrics)
    specs = {m['id']: m for m in doc['metrics']}
    if any(key not in specs for key in metrics):
        raise ProjectError('Choose a metric declared by the benchmark.', 'not-found')
    if rank not in ('value', 'regression'):
        raise ProjectError('Choose value or regression ranking.', 'invalid')
    if rank == 'regression' and (not baseline or run is not None or
                                 any(specs[k].get('better') not in ('lower', 'higher') for k in metrics)):
        raise ProjectError('Rank regressions with a baseline and a metric declaring lower or higher as better.', 'invalid')
    if not isinstance(group, str) or '\0' in group:
        raise ProjectError('Supply the group filter as text.', 'invalid')
    group = ';'.join(sorted(group.split(';'), key=lambda pair: pair.partition('=')[0]))
    if results._group_problems(group, doc.get('summary', {}).get('group_by', [])):
        raise ProjectError('Choose declared key=value groups, each key at most once.', 'invalid')
    if locate is not None:
        identifier, full_group = locate
        if (case is not None or run is not None or offset or group or not isinstance(identifier, str)
                or not identifier or not isinstance(full_group, str) or '\0' in identifier or '\0' in full_group
                or results._group_problems(full_group, doc.get('summary', {}).get('group_by', []))):
            raise ProjectError('Choose a case ID and its full group without an offset or group filter.', 'invalid')
    if case_group is not None and case is None:
        raise ProjectError('A measurement group requires a case.', 'invalid')
    subjects = (subject,) if baseline is None else (subject, baseline)
    states = builds.status(project, reproduction_targets=[reference], recover=baseline is not None,
                           inspection=inspection, case_subjects=subjects)

    evidence = _MetricEvidence(inspection, states, name, subject, baseline, metrics, group)

    def page(key):
        result = _page(evidence, traces, doc, specs[key],
                       offset=offset, case=case, case_group=case_group,
                       run=run, baseline_run=baseline_run, rank=rank, locate=locate)
        if limit is not None:
            result['rows'] = result['rows'][:limit]
        return result

    primary = page(metric)
    if also_metrics:
        primary['additional'] = {key: page(key) for key in also_metrics}
    return primary


def _page(evidence, traces, doc, spec, *, offset, case, case_group, run, baseline_run, rank, locate):
    """Keep selection, missing pairs and traces local to this outcome."""
    inspection, group, baseline = evidence.inspection, evidence.group, evidence.baseline
    name, subject = evidence.name, evidence.subject
    project, reference, metric = inspection.project, 'benchmarks/' + name, spec['id']
    rules = [r for r in doc.get('assessment', {}).get('objectives', [])
             if r['metric'] == metric and r['subject'] == subject]
    result = dict(group=group, summary=None, rows=[], total=0, offset=offset, rules=rules,
                  lineage=[], truncated=False,
                  selected=None, selected_group=None, trace=[], reason=None)
    entry, item, run_id = evidence.entry, evidence.item, evidence.run_id
    if run is not None:
        for label, expected in [(subject, run)] + ([(baseline, baseline_run)] if baseline else []):
            current = (entry.get('subjects') or {}).get(label, {})
            if (current.get('run_id') != expected or current.get('state') != 'built'
                    or entry.get('state') == 'running'):
                raise ProjectError(f'The checked run for {label} is no longer current and intact. '
                                   'Check the comparison again.', 'stale')
    if not run_id or item['state'] != 'built' or entry.get('state') == 'running':
        failure = _failed_product(inspection, run_id, reference, subject)
        if failure:
            return dict(result, reason=failure)
        cause = next(iter(item.get('causes', [])), 'No current measurement from committed code.')
        return dict(result, reason=cause + ' Review the benchmark plan and build this subject.')
    product = evidence.summary(metric)
    if not product:
        if run is not None:
            raise ProjectError('The checked measurements are no longer linked to this run.', 'stale')
        return dict(result, reason='No local measurements linked to this run. Rebuild the benchmark.')
    result['summary'] = dict(zip(('count', 'unavailable', *results.STATISTICS), product, strict=True))
    if ';' in group and not (result['summary']['count'] or result['summary']['unavailable']):
        return dict(result, reason='No rows match all the selected groups.')
    # Nulls come last. In the absence of an optimisation direction, show the largest values first.
    order = 'ASC' if spec.get('better') == 'higher' else 'DESC'
    if rank == 'regression':
        control = evidence.control()
        if control.get('reason'):
            return dict(result, reason=control['reason'], comparison=control)
        rows = _changes(project, name, subject, baseline, metric, group, offset, order, locate)
    else:
        rows = _values(project, name, subject, metric, group, offset, order, run, case, case_group, locate)
    if locate is not None:
        if not rows:
            return dict(result, reason='No matching case and full group for this metric. Check the case ID and group.')
        result['offset'] = rows[0][-1]
    if run is not None and not rows:
        raise ProjectError('The checked case and group are unavailable. Check the comparison again.', 'stale')
    if not rows:
        return dict(result, reason='No measurements on this page. Return to the first page or rebuild the benchmark.')
    result['lineage'], result['truncated'] = evidence.lineage()
    if not result['lineage']:
        if run is not None:
            raise ProjectError('The checked producer has incomplete source history.', 'stale')
        return dict(result, reason='Incomplete, adopted or scratch inputs. Rebuild from committed sources.')
    result.update(total=rows[0][4], rows=[dict(case=r[0], group=r[1], value=r[2], reason=r[3]) for r in rows])
    if baseline is not None:
        if rank == 'value':
            control = evidence.control()
        result['comparison'] = control
        if not control.get('reason'):
            control['counts'] = _compare(project, name, subject, baseline, metric, result, exact=run is not None)
        if run is not None and (control.get('reason') or result['rows'][0]['baseline'] is None):
            raise ProjectError('The checked control is unavailable. Check the comparison again.', 'stale')
        if rank == 'regression':
            for item, raw in zip(result['rows'], rows, strict=True):
                delta = raw[6]
                if delta is None:
                    outcome = 'missing'
                elif delta == 0:
                    outcome = 'equal'
                else:
                    outcome = 'worse' if (delta > 0) == (spec['better'] == 'lower') else 'better'
                item.update(difference=delta, outcome=outcome)
    selected = rows[0]
    if case is not None:
        selected = next((r for r in rows if r[0] == case and (case_group is None or r[1] == case_group)), None)
        if selected is None:
            return dict(result, reason='This measurement is no longer on the page. Select a row again.')
        if case_group is None and selected[5] != 1:
            return dict(result, reason='This case occurs in several groups. Select a row with its full group.')
    result['selected'], result['selected_group'] = selected[:2]
    result['trace'], result['reason'] = _read_trace(traces.files[run_id], selected[0], metric, selected[2],
                                                   selected[1], selected[5])
    if traces.follow_limit:
        for i, row in enumerate(result['rows'][:traces.follow_limit]):
            trace, issue = _read_trace(traces.files[run_id], row['case'], metric, row['value'], row['group'], rows[i][5])
            row.update(position=result['offset'] + i + 1, total=result['total'], trace=trace, trace_reason=issue)
    comparison = result.get('comparison')
    if comparison and not comparison.get('reason'):
        row = next(r for r in result['rows'] if (r['case'], r['group']) == selected[:2])
        comparison['trace'], comparison['trace_reason'] = _baseline_trace(
            project, traces, comparison['lineage'][0]['run'], name, baseline, metric, row)
        if row['value'] is not None:
            changes = _trace_changes(result['trace'], comparison['trace'], spec.get('better'))
            if changes is not None:
                comparison['trace_changes'] = changes
    return result


def _shared_cases(pages):
    """Match measured positions on these pages only, keeping repeated IDs in distinct groups."""
    positions = {}
    for metric, page in pages.items():
        if not page['rows']:
            return None
        for rank, row in enumerate(page['rows'], page['offset'] + 1):
            if row['value'] is not None:
                positions.setdefault((row['case'], row['group']), {})[metric] = rank
    return [dict(case=case, group=group, positions=ranks)
            for (case, group), ranks in sorted(positions.items()) if len(ranks) > 1]


def _follow_columns(project, page, specs, keys, predictions):
    """Rank inside the group filter, count repetitions across all groups, then select exact rows."""
    run = page['lineage'][0]['run']
    rows = page['rows']
    higher = [key for key in keys if specs[key].get('better') == 'higher']
    records = project._execute('''WITH linked AS (
            SELECT s.metric FROM {schema}.result_summaries s
            JOIN {schema}.products p ON p.run_id = s.run_id AND p.current
            WHERE s.run_id = %s AND s.benchmark = %s AND s.subject = %s
              AND s.grp = '' AND s.metric = ANY(%s)
        ), measurements AS (
            SELECT metric, case_id, grp, value, reason,
                   count(*) OVER (PARTITION BY metric, case_id) AS occurrences
            FROM {schema}.result_values JOIN linked USING (metric)
            WHERE benchmark = %s AND subject = %s
        ), ranked AS (
            SELECT *, count(*) OVER (PARTITION BY metric) AS total,
                   row_number() OVER (PARTITION BY metric ORDER BY
                       CASE WHEN metric = ANY(%s::text[]) THEN value ELSE -value END ASC NULLS LAST,
                       case_id COLLATE "C", grp COLLATE "C") AS position
            FROM measurements WHERE %s = '' OR string_to_array(grp, ';') @> string_to_array(%s, ';')
        )
        SELECT metric, case_id, grp, value, reason, occurrences, position, total
        FROM linked LEFT JOIN (
            SELECT * FROM ranked
            WHERE (case_id, grp) IN (SELECT * FROM unnest(%s::text[], %s::text[]))
        ) selected USING (metric)''',
        (run, page['benchmark'], page['subject'], list(keys), page['benchmark'], page['subject'],
         higher, page['group'], page['group'], [r['case'] for r in rows], [r['group'] for r in rows]))
    linked = {}
    for key, case, labels, value, reason, occurrences, position, total in records:
        linked.setdefault(key, {})[case, labels] = (value, reason, occurrences, position, total)
    for row in rows:
        case, labels = row['case'], row['group']
        row['readings'] = {key: {} for key in keys}
        for key, cell in row['readings'].items():
            match = linked.get(key, {}).get((case, labels))
            if not match:
                reason = 'No matching row' if key in linked else 'No measurements linked to this run'
                cell.update(value=None, reason=reason, position=None, total=None, trace=[], trace_reason=reason)
                continue
            value, reason, occurrences, position, total = match
            trace, issue = _read_trace(predictions.files[run], case, key, value, labels, occurrences)
            cell.update(value=value, reason=reason, position=position, total=total, trace=trace, trace_reason=issue)


def readings(project, benchmark, subject, metric, *, show_metrics=None, also_metrics=None, group='', offset=0,
             limit=10, case=None, case_group=None, follow=False):
    """Rank a subject once with extra columns or independently on each requested outcome."""
    if type(limit) is not int or not 1 <= limit <= PAGE or type(offset) is not int or not 0 <= offset < 2**31:
        raise ProjectError(f'Choose a limit of 1 to {PAGE} and an offset of 0 to 2147483647.', 'invalid')
    if not all(isinstance(item, str) for item in (benchmark, subject, group)):
        raise ProjectError('Supply benchmark, subject and group as text.', 'invalid')
    if type(follow) is not bool or follow and (limit > 10 or also_metrics is not None):
        raise ProjectError('Follow up to ten rows with optional extra columns, without separate rankings.', 'invalid')
    if show_metrics is not None and also_metrics is not None:
        raise ProjectError('Choose extra columns or separate rankings.', 'invalid')
    keys = _metrics(metric, show_metrics)
    name = documents.bare_name(benchmark, 'benchmarks')
    locate = None if case is None and case_group is None else (case, '' if case_group is None else case_group)
    predictions = _Predictions('benchmarks/' + name, subject, None, follow_limit=limit if follow else 0)
    page = inspect(project, name, subject, metric, group=group, offset=offset, also_metrics=also_metrics,
                   locate=locate, predictions=predictions)
    doc = project.definition_record('benchmarks/' + name)['document']
    specs = {m['id']: m for m in doc['metrics']}
    if any(key not in specs for key in keys):
        raise ProjectError('Choose metrics declared by the benchmark.', 'not-found')
    pages = {metric: page, **page.get('additional', {})}
    for key, report in pages.items():
        report.update(benchmark=name, subject=subject, metric=key, rank='value',
                      better=specs[key].get('better', 'none'), baseline=None, rows=report['rows'][:limit])
    if also_metrics:
        page['shared_cases'] = _shared_cases(pages)
    rows = page['rows']
    if show_metrics:
        page['shown_metrics'] = {key: specs[key].get('better', 'none') for key in show_metrics}
    if not show_metrics or not rows:
        return page
    if follow:
        _follow_columns(project, page, specs, show_metrics, predictions)
        return page
    run = page['lineage'][0]['run']
    values = project._execute('''SELECT s.metric, v.case_id, v.grp, v.value, v.reason
        FROM {schema}.result_summaries s
        JOIN {schema}.products p ON p.run_id = s.run_id AND p.current
        LEFT JOIN {schema}.result_values v ON v.benchmark = s.benchmark AND v.subject = s.subject
          AND v.metric = s.metric
          AND (v.case_id, v.grp) IN (SELECT * FROM unnest(%s::text[], %s::text[]))
        WHERE s.benchmark = %s AND s.subject = %s AND s.run_id = %s AND s.grp = ''
          AND s.metric = ANY(%s)''',
                              ([r['case'] for r in rows], [r['group'] for r in rows],
                               name, subject, run, list(show_metrics)))
    linked = {}
    for key, case, labels, value, reason in values:
        linked.setdefault(key, {})[case, labels] = dict(value=value, reason=reason)
    for row in rows:
        readings = row['readings'] = {}
        for key in show_metrics:
            if key not in linked:
                readings[key] = dict(value=None, reason='No measurements linked to this run')
            else:
                readings[key] = linked[key].get((row['case'], row['group']), dict(value=None, reason='No matching row'))
    return page


def _seed_changes(study, key):
    for left, right in study.pairs:
        a, b = left.rows[key][0], right.rows[key][0]
        if a is None or b is None:
            raise ProjectError(f'Found a null measurement in case {key[0]!r}. Check both subjects.', 'invalid')
        yield dict(baseline=a, candidate=b, difference=b - a)


def _status(deltas, sign):
    if all(sign * d > 0 for d in deltas):
        return 'worse'
    if all(sign * d < 0 for d in deltas):
        return 'better'
    return 'mixed' if any(deltas) else 'tied'


def _recurring_page(study, offset, limit):
    from collections import defaultdict
    from . import uncertainty

    if type(offset) is not int or not 0 <= offset < 2**31 or type(limit) is not int or not 1 <= limit <= PAGE:
        raise ProjectError(f'Choose a nonnegative offset below 2147483648 and a limit of 1 to {PAGE}.', 'invalid')
    spec = study.benchmark['metric']
    if spec.get('better') not in ('lower', 'higher'):
        raise ProjectError('Declare a better direction of higher or lower for this metric.', 'invalid')
    sign = 1 if spec['better'] == 'lower' else -1
    if len(study.pairs) < 2:
        raise ProjectError('Compare at least two independent fit pairs.', 'invalid')
    if uncertainty._shared(study.pairs):
        raise ProjectError('Shared training history prevents independent seed comparisons.', 'invalid')
    issues = uncertainty._fit_issues(study.pairs)
    if issues:
        raise ProjectError(' '.join(sorted(issues)), 'invalid')
    keys = study.pairs[0][0].rows.keys()
    if any(panel.rows.keys() != keys for pair in study.pairs for panel in pair):
        raise ProjectError('Compare the same cases and full group labels across every fit.', 'invalid')
    cases = len({case for case, _ in keys})
    if study.benchmark['cases'].get('count', cases) != cases:
        raise ProjectError('Observed case count differs from the benchmark declaration.', 'invalid')

    statuses = {}
    losses, means = [], defaultdict(list)
    try:
        for key in keys:
            deltas = [row['difference'] for row in _seed_changes(study, key)]
            mean = math.fsum(deltas) / len(deltas)
            if not math.isfinite(mean):
                raise OverflowError
            means[key[0]].append(mean)
            statuses[key] = _status(deltas, sign)
            if statuses[key] == 'worse':
                losses.append((-sign * mean, key))
        case_means = {case: math.fsum(values) / len(values) for case, values in means.items()}
    except (ValueError, OverflowError) as exc:
        raise ProjectError('Rescale scores to represent the paired changes.', 'invalid') from exc

    rows = []
    losses.sort()
    for rank, key in losses[offset:offset+limit]:
        case, labels = key
        rows.append(dict(case=case, group=result_rows.group_key(labels), difference=-sign * rank,
                         case_difference=case_means[case], hidden=sign * case_means[case] <= 0,
                         changes=list(_seed_changes(study, key))))
    pairs = [dict(seed=left.evidence['fit']['seed'], baseline=left.evidence, candidate=right.evidence)
             for left, right in study.pairs]
    page = dict(format='tuldok_recurring_cases_v1', benchmark=study.benchmark, pairs=pairs, cases=cases,
                readings=len(keys), total=len(losses), hidden=sum(sign * case_means[key[0]] <= 0 for _, key in losses),
                rows=rows, offset=offset, truncated=offset + len(rows) < len(losses))
    return page, [key for _, key in losses], statuses


def recurring_report(study, *, offset=0, limit=10):
    """Join by full reading key before pagination, with independent rankings for each outcome."""
    page, losses, primary = _recurring_page(study, offset, limit)
    for other in study.components:
        metric = other.benchmark['metric']['id']
        extra, _, statuses = _recurring_page(other, offset, limit)
        if extra.pop('pairs') != page['pairs'] or statuses.keys() != primary.keys():
            raise ProjectError('Compare the same fits, cases and full group labels across metrics.', 'invalid')
        counts = dict(worse=0, better=0, tied=0, mixed=0)
        for key in losses:
            counts[statuses[key]] += 1
        page.setdefault('overlap', {})[metric] = counts
        page.setdefault('additional', {})[metric] = extra
        for row, key in zip(page['rows'], losses[offset:offset+limit], strict=True):
            row.setdefault('also', {})[metric] = dict(status=statuses[key], changes=list(_seed_changes(other, key)))
    return page


def recurring(project, benchmark, baseline_prefix, candidate_prefix, metric, *, offset=0, limit=10,
              also_metrics=None):
    from . import study_runs

    selection = study_runs.SeedPairs(benchmark, baseline_prefix, candidate_prefix)
    metrics = _metrics(metric, also_metrics)
    study = study_runs.read(project, metric, selection, components=metrics[1:])
    return recurring_report(study, offset=offset, limit=limit)
