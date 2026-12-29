"""Pair captured measurements with their historical Git definitions, without a project store."""
import hashlib
import heapq
import math

from . import check, documents, folder, integrity, result_rows, results, saved_products, snapshot


def reject_error(level, file, pointer, message):
    if level == 'error':
        raise ValueError(f'{file} {pointer}: {message}')


def benchmark_definition(project, project_id, reference, rows):
    path = reference + '.json'
    limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT, path: folder.DEFINITION_LIMIT}
    original = None
    for commit in dict.fromkeys(row['commit'] for row in rows):
        revision = snapshot.ProjectDocuments(project, commit=commit)
        snapshot.require_commit(revision.top, commit, exact=True)
        files = revision.required(limits, {})
        if files is None:
            raise ValueError(f'Restore {folder.PROJECT_FILE} and {path} at {commit} in this Git project.')
        manifest, raw = files
        metadata = documents.decode(manifest)
        if documents.schema_problems('project', metadata) or metadata['id'] != project_id:
            raise ValueError('The saved outputs belong to another project or its manifest is invalid.')
        if original is not None and raw != original:
            raise ValueError('The benchmark definitions differ between the two evaluation commits.')
        original = raw

    doc = documents.decode(original)
    if documents.schema_problems('benchmark', doc) or doc.get('kind') != 'benchmark':
        raise ValueError(f'Invalid historical benchmark {reference}.')

    check.check_execution(doc, 'benchmark', path, reject_error)
    for row in rows:
        if sum(entry['name'] == row['subject'] for entry in doc.get('subjects', [])) != 1:
            raise ValueError(f"Expected one declaration of {row['subject']} at the saved commit.")
    outputs = doc.get('run', {}).get('outputs', {})
    paths = [spec['path'] for spec in outputs.values() if spec.get('role') == 'results']
    if len(paths) != 1:
        raise ValueError('Choose a benchmark with one declared results file.')
    return doc, paths[0], hashlib.sha256(original).hexdigest(), metadata


def measurements(root, item, name, benchmark, path, metric, *, remaining=result_rows.VALUES_LIMIT):
    captured = integrity.verified_files(root / item['run_id'], item['content_sha256'], [path],
                                        limit=remaining)
    source = result_rows.ValuesSource(bytes(captured[path]))
    if source.document.get('subject') != item['subject']:
        raise ValueError(f"Expected results for {item['subject']} in {item['run_id']}.")
    values, errors = result_rows.check_values(source, lambda key: benchmark if key == name else None)
    if errors:
        raise ValueError(f"{item['subject']} {errors[0].pointer}: {errors[0].message}")
    if values.commit and values.commit != item['commit']:
        raise ValueError('The results commit disagrees with the saved evaluation.')
    if results.producer_changed(benchmark, values.subject, values.producer):
        raise ValueError('The results producer disagrees with the committed benchmark.')
    selected = [row for row in values.values if row.metric == metric]
    if not selected:
        raise ValueError(f'No {metric} measurements for {values.subject}.')
    return selected, len(captured[path])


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


def compare(project, root, benchmark, subject, baseline, metric, limit):
    name = documents.bare_name(benchmark, 'benchmarks')
    if not all(documents.is_name(x) for x in (name, subject, baseline)) or subject == baseline:
        raise ValueError('Choose a benchmark and two distinct subject names.')
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError('Choose a limit from 1 to 200.')
    reference = 'benchmarks/' + name
    selection = root, reference, (subject, baseline)
    project_id, rows = saved_products.evaluation_metadata(*selection)
    doc, path, digest, _ = benchmark_definition(project, project_id, reference, rows)
    specs = [entry for entry in doc['metrics'] if entry['id'] == metric]
    if len(specs) != 1 or specs[0].get('better') not in ('higher', 'lower'):
        raise ValueError('Choose a declared metric with higher or lower as its better direction.')
    better = specs[0]['better']

    def scores(item):
        selected, _ = measurements(root, item, name, doc, path, metric)
        return {(row.case, row.group): (row.value, row.reason) for row in selected}

    left, right = map(scores, rows)
    report = _rank(left, right, better, limit, doc.get('cases', {}).get('count'))
    if saved_products.evaluation_metadata(*selection) != (project_id, rows):
        raise ValueError('The saved evaluation metadata changed during the comparison.')
    return dict(format='tuldok_saved_cases_v1', project_id=project_id, benchmark=reference,
                definition_sha256=digest, results_path=path, metric=metric, better=better,
                candidate=rows[0], baseline=rows[1], fit_lineage_verified=False, **report)
