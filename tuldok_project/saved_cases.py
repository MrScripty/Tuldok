"""Pair captured measurements with their historical Git definitions, without a project store."""
import hashlib
import heapq
import math
import statistics

from . import check, documents, folder, integrity, result_rows, results, saved_products, snapshot


def reject_error(level, file, pointer, message):
    if level == 'error':
        raise ValueError(f'{file} {pointer}: {message}')


def _recipe_hints(rows):
    """Only predict regular recipe names. The committed benchmark still decides the roster."""
    hints = {}
    for row in rows:
        edge = (row.get('inputs') or {}).get(documents.RECIPE_INPUT)
        ref = edge and edge.get('reference')
        if not documents.parse_reference(ref) or not ref.startswith('recipes/'):
            return {}
        hints[ref+'.json'] = folder.DEFINITION_LIMIT
    return hints


def benchmark_definition(project, project_id, reference, rows, *, with_recipes=False):
    path = reference + '.json'
    limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT, path: folder.DEFINITION_LIMIT}
    original = None
    projects = {}
    for commit in dict.fromkeys(row['commit'] for row in rows):
        revision = snapshot.ProjectDocuments(project, commit=commit, exact=True)
        files = revision.required(limits, {}, following=_recipe_hints(rows) if with_recipes else None)
        if files is None:
            raise ValueError(f'Restore {folder.PROJECT_FILE} and {path} at {commit} in this Git project.')
        manifest, raw = files
        metadata = checked_manifest(manifest, project_id)
        if original is not None and raw != original:
            raise ValueError('The benchmark definitions differ between the two evaluation commits.')
        projects[commit] = revision, metadata
        original = raw

    return *checked_benchmark(original, reference, rows), projects


def checked_manifest(raw, project_id):
    metadata = documents.decode(raw)
    if documents.schema_problems('project', metadata) or metadata['id'] != project_id:
        raise ValueError('The saved outputs belong to another project or its manifest is invalid.')
    return metadata


def checked_benchmark(original, reference, rows):
    path = reference + '.json'
    doc = documents.decode(original)
    if documents.schema_problems('benchmark', doc) or doc.get('kind') != 'benchmark':
        raise ValueError(f'Invalid historical benchmark {reference}.')

    check.check_execution(doc, 'benchmark', path, reject_error)
    for row in rows:
        if sum(entry['name'] == row['subject'] for entry in doc.get('subjects', [])) != 1:
            raise ValueError(f"Expected one declaration of {row['subject']} at the saved commit.")
        if 'inputs' in row and not documents.recorded_inputs(doc, row['subject'], row['inputs']):
            raise ValueError(f"Saved evaluation {row['run_id']} for {row['subject']} has input links that disagree "
                             f"with {reference} at {row['commit']}. Check the original export and benchmark.")
    outputs = doc.get('run', {}).get('outputs', {})
    paths = [spec['path'] for spec in outputs.values() if spec.get('role') == 'results']
    if len(paths) != 1:
        raise ValueError('Choose a benchmark with one declared results file.')
    return doc, paths[0], hashlib.sha256(original).hexdigest()


def _read(root, item, name, benchmark, path, remaining, metrics):
    try:
        captured = integrity.verified_files(root / item['run_id'], item['content_sha256'], [path],
                                            limit=remaining)
    except OSError as exc:
        raise OSError(f"Cannot verify saved evaluation {item['run_id']} for {item['subject']}. {exc}") from exc
    source = result_rows.ValuesSource(bytes(captured[path]))
    if source.document.get('subject') != item['subject']:
        raise ValueError(f"Expected results for {item['subject']} in {item['run_id']}.")
    values, errors = result_rows.check_values(source, lambda key: benchmark if key == name else None,
                                              keep_metrics=frozenset(metrics))
    if errors:
        raise ValueError(f"{item['subject']} {errors[0].pointer}: {errors[0].message}")
    if values.commit and values.commit != item['commit']:
        raise ValueError('The results commit disagrees with the saved evaluation.')
    if results.producer_changed(benchmark, values.subject, values.producer):
        raise ValueError('The results producer disagrees with the committed benchmark.')
    return values.values, len(captured[path])


def measurements(root, item, name, benchmark, path, metrics, *, remaining=result_rows.VALUES_LIMIT):
    values, size = _read(root, item, name, benchmark, path, remaining, metrics)
    selected = {key: [] for key in metrics}
    for row in values:
        selected[row.metric].append(row)
    for metric, rows in selected.items():
        if not rows:
            raise ValueError(f'No {metric} measurements for {item["subject"]}.')
    return selected, size


def _rank(candidate, baseline, better, limit, declared):
    counts = dict(regressed=0, improved=0, tied=0, unavailable=0, candidate_only=0, baseline_only=0)
    direction = 1 if better == 'higher' else -1
    gaps = []

    def missing(key, category):
        counts[category] += 1
        if len(gaps) < 10:
            gaps.append(dict(case=key[0], group=key[1], category=category,
                             candidate_reason=candidate.get(key, (None, 'No row'))[1],
                             baseline_reason=baseline.get(key, (None, 'No row'))[1]))

    def pairs():
        for key, (value, _) in candidate.items():
            if key not in baseline:
                missing(key, 'candidate_only')
                continue
            control = baseline[key][0]
            if value is None or control is None:
                missing(key, 'unavailable')
                continue
            change = value - control
            if not math.isfinite(change):
                raise ValueError('Rescale both subjects before comparing differences of this magnitude.')
            effect = direction * change
            counts['regressed' if effect < 0 else 'improved' if effect > 0 else 'tied'] += 1
            yield effect, key, change

    worst = heapq.nsmallest(limit, pairs())
    for key in baseline:
        if key not in candidate:
            missing(key, 'baseline_only')
    ranked = [dict(case=k[0], group=k[1], candidate=candidate[k][0], baseline=baseline[k][0], difference=change)
              for _, k, change in worst]
    compared = counts['regressed'] + counts['improved'] + counts['tied']
    cases = dict(candidate=len({case for case, _ in candidate}), baseline=len({case for case, _ in baseline}),
                 declared=declared)
    complete = compared == len(candidate) == len(baseline) and declared in (None, cases['candidate'])
    return dict(counts=counts, cases=cases, rows=ranked, omitted=compared - len(ranked),
                complete=complete, missing_examples=gaps)


def _axis(option, doc, action):
    if (not isinstance(option, (tuple, list)) or not 3 <= len(option) <= 65
            or any(not isinstance(x, str) or not x or not x.isprintable() for x in option)
            or len(set(option[1:])) != len(option) - 1):
        raise ValueError(f'Give a group field and 2 to 64 distinct levels to {action} over.')
    if option[0] not in doc.get('summary', {}).get('group_by', []):
        raise ValueError(f'{action.capitalize()} over a declared benchmark group field.')
    if doc.get('cases', {}).get('count') is None:
        raise ValueError('A declared case count is required to compare all levels.')
    return dict(field=option[0], levels=list(option[1:]))


def average_spec(option, doc):
    return _axis(option, doc, 'average')


def _mean(scores):
    # Validated values are finite floats. Scaling by two preserves rounding.
    # Fall back to the exact ratio if the intermediate sum overflows.
    if len(scores) == 2:
        a, b = scores
        total = a + b
        if math.isfinite(total):
            return total / 2 if total else 0.0
    return statistics.mean(scores)


def _means(values, metrics, spec, declared):
    field, levels = spec['field'], spec['levels']
    cells = {m: {} for m in metrics}
    for row in values:
        if row.metric not in cells:
            continue
        level = dict(row.pairs).get(field)
        if level not in levels or row.value is None:
            raise ValueError(f'Check {row.metric} on {row.case!r}. Expected a numeric score at a requested {field} level.')
        rest = result_rows.group_key((k, v) for k, v in row.pairs if k != field)
        cells[row.metric].setdefault((row.case, rest), {})[level] = row.value

    for metric, panel in cells.items():
        cases = {case for case, _ in panel}
        groups = {group for _, group in panel}
        if len(cases) != declared or len(panel) != declared * len(groups):
            raise ValueError(f'Expected all {declared} cases with the same remaining groups for {metric}.')
        for key, scores in panel.items():
            if len(scores) != len(levels):
                raise ValueError(f'Expected every requested {field} level for {metric} at {key!r}.')
            panel[key] = _mean(scores.values()), None
    return cells


def _trace(candidate, baseline, better, limit, declared, spec):
    """Rank only at the last observation. Count suffixes before limiting the display."""
    field, levels = spec['field'], spec['levels']
    panels = {level: {} for level in levels}
    for (case, group), (value, _) in candidate.items():
        labels = dict(pair.split('=', 1) for pair in group.split(';') if pair)
        level = labels.pop(field, None)
        control = baseline[case, group][0]
        if level not in panels or value is None or control is None:
            raise ValueError(f'Expected paired numeric scores at every requested {field} level for {case!r}.')
        delta = value - control
        if not math.isfinite(delta):
            raise ValueError('Rescale both subjects before comparing differences of this magnitude.')
        panels[level][case, result_rows.group_key(labels.items())] = value, control, delta

    final = panels[levels[-1]]
    groups = {group for _, group in final}
    if (len({case for case, _ in final}) != declared or len(final) != declared * len(groups)
            or any(p.keys() != final.keys() for p in panels.values())):
        raise ValueError(f'Expected all {declared} cases and the same remaining groups at every {field} level.')

    direction = 1 if better == 'higher' else -1
    persistent = set(final)
    summaries = []
    for level in reversed(levels):
        panel = panels[level]
        losses = {key for key, (_, _, delta) in panel.items() if direction*delta < 0}
        ties = sum(delta == 0 for _, _, delta in panel.values())
        persistent.intersection_update(losses)
        summaries.append(dict(level=level, regressed=len(losses), improved=len(final) - len(losses) - ties,
                              tied=ties, persistent=len(persistent)))
    rows = []
    for key in heapq.nsmallest(limit, final, key=lambda k: (direction*final[k][2], k)):
        trace = []
        for level in levels:
            value, control, delta = panels[level][key]
            trace.append(dict(level=level, candidate=value, baseline=control, difference=delta))
        rows.append(dict(case=key[0], group=key[1], trace=trace))
    return dict(complete=True, cases=declared, pairs=len(final), levels=summaries[::-1],
                rows=rows, omitted=len(final) - len(rows))


def same_scale(doc, metrics, directions):
    if directions[metrics[0]] != directions[metrics[1]]:
        raise ValueError('Use the same better direction for both readings of the outcome.')
    units = {item.get('units') for item in doc['metrics'] if item['id'] in metrics}
    if len(units) != 1:
        raise ValueError('Use the same units for both readings of the outcome.')
    return units.pop()


def compare(project, root, benchmark, subject, baseline, metric, limit, *, also=(), average_over=None,
            trace_over=None, baseline_metric=None):
    name = documents.bare_name(benchmark, 'benchmarks')
    within = baseline_metric is not None
    if within and (baseline is not None or also):
        raise ValueError('Use a baseline metric in place of a baseline subject and omit --also.')
    subjects = (subject,) if within else (subject, baseline)
    if not all(documents.is_name(x) for x in (name, *subjects)) or subject == baseline:
        if within:
            raise ValueError('Choose a benchmark and one subject for the metric pair.')
        raise ValueError('Choose a benchmark and two distinct subject names.')
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError('Choose a limit from 1 to 200.')
    if not isinstance(also, (list, tuple)) or len(also) >= 16:
        raise ValueError('Choose up to 16 metrics, giving additional metrics as a list or tuple.')
    metrics = (metric, baseline_metric) if within else (metric, *also)
    if any(not isinstance(m, str) for m in metrics) or len(set(metrics)) != len(metrics):
        raise ValueError('Choose distinct metric names.')
    reference = 'benchmarks/' + name
    selection = root, reference, subjects
    project_id, rows = saved_products.evaluation_metadata(*selection)
    doc, path, digest, _ = benchmark_definition(project, project_id, reference, rows)
    directions = {}
    for key in metrics:
        specs = [entry for entry in doc['metrics'] if entry['id'] == key]
        if len(specs) != 1 or specs[0].get('better') not in ('higher', 'lower'):
            raise ValueError(f'Choose a declared metric with higher or lower as its better direction. Check {key!r}.')
        directions[key] = specs[0]['better']

    if within:
        units = same_scale(doc, metrics, directions)
    average = average_spec(average_over, doc) if average_over is not None else None
    trace = _axis(trace_over, doc, 'trace') if trace_over is not None else None
    if average and trace and average['field'] == trace['field']:
        raise ValueError('Trace and average over different fields.')
    spec = trace or average
    declared = doc.get('cases', {}).get('count')

    def scores(item):
        values, _ = _read(root, item, name, doc, path, result_rows.VALUES_LIMIT, metrics)
        if average:
            return _means(values, metrics, average, declared)
        groups = {m: {} for m in metrics}
        for row in values:
            groups[row.metric][row.case, row.group] = row.value, row.reason
        for key, group in groups.items():
            if not group:
                raise ValueError(f"No {key} measurements for {item['subject']}.")
        return groups

    left = scores(rows[0])
    if within:
        right = {metric: left[baseline_metric]}
        left = {metric: left[metric]}
        directions = {metric: directions[metric]}
    else:
        right = scores(rows[1])
    if average and any(left[m].keys() != right[m].keys() for m in directions):
        raise ValueError('Both sides must match on case IDs and remaining group labels.')
    if trace:
        if any(panel.keys() != left[metric].keys() for panels in (left, right) for panel in panels.values()):
            raise ValueError('Use matching case and group labels for all traced subjects and metrics.')
        rankings = {m: _trace(left[m], right[m], better, limit, declared, trace)
                    for m, better in directions.items()}
    else:
        rankings = {m: _rank(left[m], right[m], better, limit, declared) for m, better in directions.items()}
    if saved_products.evaluation_metadata(*selection) != (project_id, rows):
        raise ValueError('The saved evaluation metadata changed during the comparison.')
    header = dict(project_id=project_id, benchmark=reference, definition_sha256=digest, results_path=path)
    if within:
        return dict(format='tuldok_saved_case_pair_v1', **header, evaluation=saved_products.product_identity(rows[0]),
                    fit_lineage_verified=False, metric=metric, baseline_metric=baseline_metric, units=units,
                    better=directions[metric], trace_over=trace, average_over=average, ranking=rankings[metric])
    candidate, control = map(saved_products.product_identity, rows)
    evidence = dict(candidate=candidate, baseline=control, fit_lineage_verified=False)
    if not also and not spec:
        return dict(format='tuldok_saved_cases_v1', **header, metric=metric, better=directions[metric],
                    **evidence, **rankings[metric])
    reports = [dict(metric=m, better=directions[m], **rankings[m]) for m in metrics]
    if trace:
        return dict(format='tuldok_saved_case_traces_v1', **header, **evidence,
                    trace_over=trace, average_over=average, metrics=reports)
    if spec:
        return dict(format='tuldok_saved_case_means_v1', **header, **evidence, average_over=spec, metrics=reports)
    return dict(format='tuldok_saved_case_metrics_v1', **header, **evidence, metrics=reports)
