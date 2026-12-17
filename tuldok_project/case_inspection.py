"""Read a ranked page of current measurements with the producing runs and optional prediction traces."""
from collections import deque
import json
import math

from . import benchmark_evidence, builds, result_rows, results
from .store import ProjectError

PAGE = 50
TRACE_BYTES = 4 * 1024 * 1024
MAX_STEPS = 512
MAX_RUNS = 64


def _number(value):
    return type(value) in (int, float) and math.isfinite(value) and (
        type(value) is float or abs(value) < 2**53)


def _scalar(value):
    return _number(value) or isinstance(value, str) and len(value) <= 512 and value.isprintable()


def _trace(directory, case, metric, measurement, *, group='', repeated=False):
    """No interpolation or positional joins. A series needs unique integer checkpoints."""
    try:
        data = json.loads(benchmark_evidence._content(directory, 'predictions.json', TRACE_BYTES))
    except ProjectError:
        return [], 'No readable predictions.json (up to 4 MiB). Add it to the evaluation output and rebuild.'
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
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


def _read_trace(directory, case, metric, value, group, occurrences):
    try:
        return _trace(directory, case, metric, value, group=group, repeated=occurrences != 1)
    except (ValueError, OverflowError, RecursionError):
        return [], 'Invalid or ambiguous prediction trace. Check IDs, steps and finite values, then rebuild.'


def _baseline_trace(project, run, name, baseline, metric, row):
    if row['baseline'] is None:
        return [], row['baseline_reason'] or 'No baseline measurement.'
    # A case may repeat outside the selected group, independently on either side.
    saved = project._execute('''SELECT p.directory, count(*) FROM {schema}.products p
        JOIN {schema}.result_summaries s ON s.run_id = p.run_id AND s.grp = ''
        JOIN {schema}.result_values v ON v.benchmark = s.benchmark AND v.subject = s.subject
          AND v.metric = s.metric
        WHERE p.current AND p.run_id = %s AND v.benchmark = %s AND v.subject = %s
          AND v.metric = %s AND v.case_id = %s GROUP BY p.directory''',
                             (run, name, baseline, metric, row['case'])).fetchone()
    if not saved:
        return [], 'Baseline product unavailable. Refresh the comparison.'
    return _read_trace(saved[0], row['case'], metric, row['baseline'], row['group'], saved[1])


def _lineage(project, run_id):
    """Follow recorded input run IDs, never a recipe's newest run or its editable settings."""
    pending = deque([run_id])
    found = {}
    while pending and len(found) < MAX_RUNS:
        current = pending.popleft()
        if current in found:
            continue
        row = project._execute('''SELECT reference, commit, definition, inputs, scratch, state
                                  FROM {schema}.runs WHERE id = %s''', (current,)).fetchone()
        if not row or not row[1] or row[4] or row[5] != 'succeeded':
            return [], False
        reference, commit, definition, inputs = row[:4]
        run = json.loads(definition)['run']
        used = {k: v['run_id'] for k, v in (inputs or {}).items()}
        found[current] = dict(run=current, reference=reference, commit=commit, sources=run.get('sources', []),
                              settings=run.get('settings'), settings_file=run.get('settings_file'),
                              environment=run.get('environment'), inputs=used)
        pending.extend(used.values())
    return list(found.values()), bool(pending)


def _compare(project, name, subject, baseline, metric, states, page):
    """Count the union in SQL. Only bring matches for the visible page across."""
    entry = states.get('benchmarks/' + name, {})
    other = (entry.get('subjects') or {}).get(baseline, {})
    problems = result_rows.observation_problems(project, [name], committed=True, states=states)
    for key in (subject, baseline):
        if (name, key) in problems:
            return dict(reason=problems[name, key])
    if other.get('state') != 'built' or not other.get('run_id'):
        return dict(reason=f'Rebuild {baseline} from committed code before comparing cases.')
    lineage, truncated = _lineage(project, other['run_id'])
    if not lineage:
        return dict(reason=f'Rebuild {baseline} with committed inputs before comparing cases.')
    counts = project._execute('''WITH pairs AS (
        SELECT case_id, grp, max(value) FILTER (WHERE subject = %s) AS candidate,
               max(value) FILTER (WHERE subject = %s) AS control
        FROM {schema}.result_values
        WHERE benchmark = %s AND metric = %s AND subject IN (%s, %s)
          AND (%s = '' OR %s = ANY(string_to_array(grp, ';')))
        GROUP BY case_id, grp
    ) SELECT count(*) FILTER (WHERE candidate < control), count(*) FILTER (WHERE candidate > control),
             count(*) FILTER (WHERE candidate = control),
             count(*) FILTER (WHERE candidate IS NULL OR control IS NULL) FROM pairs''',
                              (subject, baseline, name, metric, subject, baseline, page['group'], page['group'])).fetchone()
    # The primary key includes the entire group. No positional matching or pooling.
    rows = page['rows']
    values = project._execute('''SELECT case_id, grp, value, reason FROM {schema}.result_values
        WHERE benchmark = %s AND metric = %s AND subject = %s
          AND (case_id, grp) IN (SELECT * FROM unnest(%s::text[], %s::text[]))''',
                              (name, metric, baseline, [r['case'] for r in rows], [r['group'] for r in rows]))
    lookup = {(case, group): (value, reason) for case, group, value, reason in values}
    for row in rows:
        row['baseline'], row['baseline_reason'] = lookup.get((row['case'], row['group']), (None, 'No matching row'))
    return dict(counts=dict(zip(('lower', 'higher', 'equal', 'missing'), counts, strict=True)),
                lineage=lineage, truncated=truncated)


def inspect(project, name, subject, metric, *, group='', offset=0, case=None, case_group=None, baseline=None):
    doc = project._require_benchmark(name, subject)
    if baseline is not None:
        project._require_benchmark(name, baseline)
        if baseline == subject:
            raise ProjectError('Choose a different baseline subject.', 'invalid')
    spec = next((m for m in doc['metrics'] if m['id'] == metric), None)
    if spec is None:
        raise ProjectError('Choose a metric declared by the benchmark.', 'not-found')
    if ';' in group or results._group_problems(group, doc.get('summary', {}).get('group_by', [])):
        raise ProjectError('Choose one declared key=value group or all groups.', 'invalid')
    if case_group is not None and case is None:
        raise ProjectError('A measurement group requires a case.', 'invalid')
    rules = [r for r in doc.get('assessment', {}).get('objectives', [])
             if r['metric'] == metric and r['subject'] == subject]
    reference = 'benchmarks/' + name
    result = dict(group=group, summary=None, rows=[], total=0, offset=offset, rules=rules,
                  lineage=[], truncated=False,
                  selected=None, selected_group=None, trace=[], reason=None)
    states = builds.status(project, reproduction_targets=[reference], recover=baseline is not None)
    entry = states.get(reference, {})
    item = (entry.get('subjects') or {}).get(subject, {})
    run_id = item.get('run_id')
    if not run_id or item['state'] != 'built' or entry.get('state') == 'running':
        cause = next(iter(item.get('causes', [])), 'No current measurement from committed code.')
        return dict(result, reason=cause + ' Review the benchmark plan and build this subject.')
    product = project._execute('''SELECT p.directory, s.count, s.unavailable, s.mean, s.median,
        s.p10, s.p90, s.min, s.max FROM {schema}.products p
        JOIN {schema}.result_summaries s ON s.run_id = p.run_id
        WHERE p.current AND p.run_id = %s AND s.benchmark = %s AND s.subject = %s
          AND s.metric = %s AND s.grp = %s''', (run_id, name, subject, metric, group)).fetchone()
    if not product:
        return dict(result, reason='No local measurements linked to this run. Rebuild the benchmark.')
    result['summary'] = dict(zip(('count', 'unavailable', *results.STATISTICS), product[1:], strict=True))
    # Nulls come last. In the absence of an optimisation direction, show the largest values first.
    order = 'ASC' if spec.get('better') == 'higher' else 'DESC'
    # A chart pools every observation containing its pair. Trace ambiguity
    # is measured across the entire metric, before filtering or pagination.
    rows = project._execute(f'''WITH measurements AS (
          SELECT case_id, grp, value, reason, count(*) OVER (PARTITION BY case_id) AS occurrences
          FROM {{schema}}.result_values WHERE benchmark = %s AND subject = %s AND metric = %s
        )
        SELECT case_id, grp, value, reason, count(*) OVER (), occurrences
        FROM measurements WHERE %s = '' OR %s = ANY(string_to_array(grp, ';'))
        ORDER BY value {order} NULLS LAST, case_id COLLATE "C", grp COLLATE "C" LIMIT %s OFFSET %s''',
                            (name, subject, metric, group, group, PAGE, offset)).fetchall()
    if not rows:
        return dict(result, reason='No measurements on this page. Return to the first page or rebuild the benchmark.')
    result['lineage'], result['truncated'] = _lineage(project, run_id)
    if not result['lineage']:
        return dict(result, reason='Incomplete, adopted or scratch inputs. Rebuild from committed sources.')
    result.update(total=rows[0][4], rows=[dict(case=r[0], group=r[1], value=r[2], reason=r[3]) for r in rows])
    if baseline is not None:
        result['comparison'] = _compare(project, name, subject, baseline, metric, states, result)
    selected = rows[0]
    if case is not None:
        selected = next((r for r in rows if r[0] == case and (case_group is None or r[1] == case_group)), None)
        if selected is None:
            return dict(result, reason='This measurement is no longer on the page. Select a row again.')
        if case_group is None and selected[5] != 1:
            return dict(result, reason='This case occurs in several groups. Select a row with its full group.')
    result['selected'], result['selected_group'] = selected[:2]
    result['trace'], result['reason'] = _read_trace(product[0], selected[0], metric, selected[2],
                                                   selected[1], selected[5])
    comparison = result.get('comparison')
    if comparison and not comparison.get('reason'):
        row = next(r for r in result['rows'] if (r['case'], r['group']) == selected[:2])
        comparison['trace'], comparison['trace_reason'] = _baseline_trace(
            project, comparison['lineage'][0]['run'], name, baseline, metric, row)
    return result
