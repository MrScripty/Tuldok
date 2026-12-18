"""Read a ranked page of current measurements with the producing runs and one optional prediction trace."""
from collections import deque
import json
import math

from . import benchmark_evidence, builds, results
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


def inspect(project, name, subject, metric, *, group='', offset=0, case=None, case_group=None):
    doc = project._require_benchmark(name, subject)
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
    entry = builds.status(project, reproduction_targets=[reference]).get(reference, {})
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
    selected = rows[0]
    if case is not None:
        selected = next((r for r in rows if r[0] == case and (case_group is None or r[1] == case_group)), None)
        if selected is None:
            return dict(result, reason='This measurement is no longer on the page. Select a row again.')
        if case_group is None and selected[5] != 1:
            return dict(result, reason='This case occurs in several groups. Select a row with its full group.')
    result['selected'], result['selected_group'] = selected[:2]
    try:
        result['trace'], result['reason'] = _trace(product[0], selected[0], metric, selected[2],
                                                  group=selected[1], repeated=selected[5] != 1)
    except (ValueError, OverflowError, RecursionError):
        result['reason'] = 'Invalid or ambiguous prediction trace. Check IDs, steps and finite values, then rebuild.'
    return result
