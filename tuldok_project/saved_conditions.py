"""Descriptive paired contrasts on complete two-by-two panels in trusted exports."""
import json
import math
import posixpath

from . import check, documents, folder, saved_cases, saved_products, snapshot, study_runs


def _factor(option, values):
    if (not isinstance(values, (list, tuple)) or len(values) != 3
            or any(not isinstance(x, str) or not x or x.strip() != x or not x.isprintable() for x in values)
            or values[1] == values[2]):
        raise ValueError(f'For {option} give one field and two distinct labels in order.')
    return list(values)


def _recipes(project, commit, manifest, subjects):
    revision = snapshot.ProjectDocuments(project, commit=commit)
    paths = [s.get('recipe') for s in subjects]
    if (any(not documents.parse_reference(ref) or not ref.startswith('recipes/') for ref in paths)
            or len(set(paths)) != len(paths)):
        raise ValueError('Choose a distinct recipe for each benchmark subject.')
    files = revision.required({ref+'.json': folder.DEFINITION_LIMIT for ref in paths}, {})
    if files is None:
        raise ValueError('Restore all recipe definitions at the evaluation commit.')
    remaining = study_runs.MAX_BYTES
    for subject, raw in zip(subjects, files, strict=True):
        remaining -= len(raw)
        doc = documents.decode(raw)
        if documents.schema_problems('recipe', doc) or doc.get('kind') != 'recipe':
            raise ValueError(f"Invalid recipe for {subject['name']}.")
        check.check_execution(doc, 'recipe', subject['recipe']+'.json', saved_cases.reject_error)
        run = dict(doc.get('run', {}))
        if 'settings_file' in run and 'settings' in run:
            raise ValueError('Use one source of recipe settings.')
        if 'settings_file' in run:
            path = run.pop('settings_file')
            base = snapshot.committed_code_root(revision.prefix, manifest.get('code_root', '.'))
            if base is None or documents.relative_path_problem(path):
                raise ValueError('Use a regular settings file inside the committed code root.')
            key = posixpath.join(base, path)
            settings = revision.required({}, {key: folder.DEFINITION_LIMIT})
            if settings is None:
                raise ValueError(f'Restore {key} at the evaluation commit.')
            raw = next(settings)
            remaining -= len(raw)
            run['settings'] = documents.decode(raw)
        if remaining < 0:
            raise ValueError('Use at most 64 MiB of recipe definitions and settings combined.')
        words = [*run.get('command', []), *run.get('env', {}).values()]
        if not any('settings' in documents.placeholders(word) for word in words):
            raise ValueError(f"Expected {subject['name']} to read {{settings}}.")
        yield subject, run


def _pairs(project, doc, manifest, rows, arms, seed_key):
    """Use the benchmark roster, never infer pairings from subject names or run order."""
    subjects = doc['subjects']
    by_name = {row['subject']: row for row in rows}
    if len(subjects) != len(rows) or {s['name'] for s in subjects} != by_name.keys():
        raise ValueError('Export every subject declared by this benchmark, including both arms of every seed.')
    field, baseline, candidate = arms
    pairs, signatures = {}, {}
    for subject, run in _recipes(project, rows[0]['commit'], manifest, subjects):
        settings = run.get('settings', {})
        if not isinstance(settings, dict):
            raise ValueError('Use an object for recipe settings.')
        seed = settings.pop(seed_key, None)
        arm = settings.get(field)
        if type(seed) is not int or arm not in (baseline, candidate):
            raise ValueError(f"Check {seed_key} and {field} for {subject['name']}. Expected an integer and a named arm.")
        pair = pairs.setdefault(seed, {})
        if arm in pair:
            raise ValueError(f'Duplicate {arm} evaluation for seed {seed}.')
        signature = json.dumps([subject.get('argument'), run], sort_keys=True)
        if signature != signatures.setdefault(arm, signature):
            raise ValueError(f'Recipe execution or subject argument varies in {arm} beyond the seed.')
        pair[arm] = by_name[subject['name']]
    for seed, pair in pairs.items():
        if len(pair) != 2:
            raise ValueError(f'Missing a paired arm for seed {seed}.')
    return [dict(seed=seed, baseline=pairs[seed][baseline], candidate=pairs[seed][candidate])
            for seed in sorted(pairs)]


def _panel(values, subject, change, split, count):
    cells = {}
    for row in values:
        group = dict(row.pairs)
        labels = group.get(split[0]), group.get(change[0])
        if (len(group) != 2 or labels[0] not in split[1:] or labels[1] not in change[1:]
                or row.value is None):
            raise ValueError(f'Check {subject}, {row.case!r}, {row.group!r}. Expected both group labels and a score.')
        cells.setdefault(row.case, {})[labels] = row.value
    if len(cells) != count:
        raise ValueError(f'Expected {count} distinct cases for {subject}, found {len(cells)}.')
    keys = [(level, condition) for level in split[1:] for condition in change[1:]]
    matrix = []
    for case in sorted(cells):
        for key in keys:
            if key not in cells[case]:
                raise ValueError(f'Missing {key!r} for {subject}, case {case!r}.')
        matrix.append(tuple(cells[case][key] for key in keys))
    return set(cells), matrix


def _mean(values):
    answer = math.fsum(values) / len(values)
    if not math.isfinite(answer):
        raise ValueError('Rescale the observations before comparing them.')
    return answer


def _direction(values):
    # The smallest remaining mean drops the largest value. Sum the remaining
    # terms directly to avoid cancellation when one observation dominates.
    bounds = None
    if len(values) > 1:
        ordered = sorted(values)
        bounds = [_mean(ordered[:-1]), _mean(ordered[1:])]
    return dict(positive=sum(v > 0 for v in values), negative=sum(v < 0 for v in values),
                tied=values.count(0), omit_one_range=bounds)


def _summary(matrix):
    seeds = [_mean(row) for row in matrix]
    cases = [_mean(column) for column in zip(*matrix, strict=True)]
    return dict(mean=_mean(seeds), seed=_direction(seeds), case=_direction(cases), by_seed=seeds)


def _summarize(gaps, split):
    def describe(measure):
        return _summary([[measure(*cell) for cell in row] for row in gaps])

    def contrast(level, before, after):
        return dict(level=level, before=describe(before), after=describe(after),
                    change=describe(lambda *cell: after(*cell) - before(*cell)))

    first = contrast(split[1], lambda a, b, c, d: a, lambda a, b, c, d: b)
    second = contrast(split[2], lambda a, b, c, d: c, lambda a, b, c, d: d)
    pooled = contrast(None, lambda a, b, c, d: (a+c)/2, lambda a, b, c, d: (b+d)/2)
    interaction = describe(lambda a, b, c, d: (d-c) - (b-a))
    return dict(pooled=pooled, levels=[first, second], interaction=interaction)


def compare(project, root, benchmark, metric, *, arms, seed_key, change, split):
    arms, change, split = (_factor(k, v) for k, v in [('arms', arms), ('change', change), ('split', split)])
    if not isinstance(seed_key, str) or not seed_key.strip() or arms[0] == seed_key or change[0] == split[0]:
        raise ValueError('Choose distinct arm and seed settings and distinct change and split fields.')
    name = documents.bare_name(benchmark, 'benchmarks')
    if not documents.is_name(name):
        raise ValueError('Choose a benchmark name or reference.')
    reference = 'benchmarks/' + name
    project_id, rows = saved_products.evaluation_metadata(root, reference)
    if len(rows) > 2*study_runs.MAX_PAIRS or len({r['commit'] for r in rows}) != 1:
        raise ValueError('Choose at most 64 pairs evaluated at a single commit.')
    doc, path, digest, manifest = saved_cases.benchmark_definition(project, project_id, reference, rows)
    count = doc.get('cases', {}).get('count')
    specs = [m for m in doc['metrics'] if m['id'] == metric]
    if not count or len(specs) != 1 or specs[0].get('better') not in ('lower', 'higher'):
        raise ValueError('Declare cases.count and a metric with a better direction.')
    if 4 * count * len(rows) > study_runs.MAX_ROWS:
        raise ValueError('Choose at most 200,000 measurements of the selected metric.')
    pairs = _pairs(project, doc, manifest, rows, arms, seed_key)
    remaining, cases, gaps = study_runs.MAX_BYTES, None, []
    for pair in pairs:
        panels = []
        for side in ('baseline', 'candidate'):
            row = pair[side]
            values, size = saved_cases.measurements(root, row, name, doc, path, metric, remaining=remaining)
            remaining -= size
            current, panel = _panel(values, row['subject'], change, split, count)
            if cases is not None and current != cases:
                raise ValueError(f"Case IDs differ for {row['subject']}.")
            cases = current
            panels.append(panel)
        gaps.append([tuple(b-a for a, b in zip(left, right, strict=True))
                     for left, right in zip(*panels, strict=True)])
    if saved_products.evaluation_metadata(root, reference) != (project_id, rows):
        raise ValueError('Saved evaluation identities changed during comparison.')
    return dict(format='tuldok_saved_conditions_v1', project_id=project_id, benchmark=reference,
                definition_sha256=digest, results_path=path, metric=metric, better=specs[0]['better'],
                arms=arms, seed_key=seed_key, change=change, split=split, cases=count, pairs=pairs,
                status='descriptive', fit_lineage_verified=False, **_summarize(gaps, split))
