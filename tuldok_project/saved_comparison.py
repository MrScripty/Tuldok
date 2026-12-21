"""Inspect selected summary rows in one committed project revision, without opening a project."""
from copy import deepcopy
import json
import math
import re

from . import documents, folder, results, snapshot

_METRIC = re.compile(r'[a-z][a-z0-9_]{0,63}')
_MISSING = object()
REPORT_FORMAT = 'tuldok_saved_comparison_v1'
COVERAGE_FORMAT = 'tuldok_saved_comparison_coverage_v1'
_MAX_CHANGED_KEYS = 12
_MAX_EXACT_JSON_INTEGER = 2**53 - 1
MAX_METRICS = 16


def _one(items, key, value, label):
    found = [item for item in items if item[key] == value]
    if len(found) != 1:
        raise snapshot.SnapshotError(f'Select one declared {label} {value!r}.',
                                     'invalid' if found else 'not-found')
    return found[0]


def _required(files, path):
    if files[path] is None:
        raise snapshot.SnapshotError(f'No regular file {path} in the selected revision.',
                                     'not-found', files=[path])
    return files[path][1]


def _document(raw, kind, path):
    try:
        document = documents.decode(raw)
        problems = documents.schema_problems(kind, document)
    except (ValueError, RecursionError) as error:
        raise snapshot.SnapshotError(f'Invalid {kind} document {path}.', 'invalid', files=[path]) from error
    if problems or (kind != 'project' and document.get('kind') != kind):
        raise snapshot.SnapshotError(f'Invalid {kind} document {path}.', 'invalid', files=[path])
    return document


def _citation(files, path):
    return {'path': path, 'blob': files[path][0]} if files.get(path) else None


def _name(value):
    name = documents.bare_name(value, 'benchmarks')
    if not documents.is_name(name):
        raise snapshot.SnapshotError('Choose a benchmark by its definition name.', 'invalid')
    return name


def _side(name, subject_name, metric, files, parsed):
    benchmark_path = f'benchmarks/{name}.json'
    summary_path = f'results/{name}.csv'
    if name not in parsed:
        document = _document(_required(files, benchmark_path), 'benchmark', benchmark_path)
        raw = _required(files, summary_path)
        # Reuse the project's format checks, including duplicate row rejection.
        problems = results.check_results(raw, document)
        if any(level == 'error' for level, _, _ in problems):
            raise snapshot.SnapshotError(f'Invalid summary {summary_path}.', 'invalid', files=[summary_path])
        try:
            rows = results.read_results(raw.decode('utf-8'))
        except ValueError as error:
            raise snapshot.SnapshotError(f'Invalid summary {summary_path}.', 'invalid', files=[summary_path]) from error
        parsed[name] = document, rows
    document, rows = parsed[name]
    subject = _one(document['subjects'], 'name', subject_name, 'benchmark subject')
    metric_ = _one(document['metrics'], 'id', metric, 'benchmark metric')
    matches = [row for row in rows if (row.subject, row.metric, row.group) == (subject_name, metric, '')]
    if not matches:
        raise snapshot.SnapshotError(f'No ungrouped summary for {subject_name}/{metric} in {summary_path}.',
                                     'not-found', files=[summary_path])
    row = matches[0]  # The normal summary validator already rejected duplicates.
    if results.producer_changed(document, subject_name, row.producer_token):
        raise snapshot.SnapshotError(f'The recorded producer no longer matches {subject_name} in {summary_path}.',
                                     'stale', files=[summary_path])
    statistics = {key: getattr(row, key) for key in results.STATISTICS}
    if not all(value is None or math.isfinite(value) for value in statistics.values()):
        raise snapshot.SnapshotError(f'Nonfinite statistic for {subject_name}/{metric} in {summary_path}.',
                                     'invalid', files=[summary_path])
    recipe = subject.get('recipe')
    side = dict(benchmark=f'benchmarks/{name}', subject=subject_name, recipe=recipe, metric=metric_,
                evidence={'definition': _citation(files, benchmark_path), 'summary': _citation(files, summary_path)},
                summary=dict(count=row.count, unavailable=row.unavailable, statistics=statistics,
                             producer_commit=row.commit or None, produced=row.produced,
                             producer_binding='execution-digest' if row.identity else
                             'reference' if row.producer else 'unbound'))
    return side, document.get('cases', {}), document.get('run', {}), subject


def _known(left, right):
    return left is not _MISSING and right is not _MISSING and left is not None and right is not None


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def _state(left, right):
    if not _known(left, right):
        return {'state': 'unknown'}
    return {'state': 'same' if _canonical(left) == _canonical(right) else 'changed'}


def _factor(left, right, key):
    return _state(left.get(key, _MISSING), right.get(key, _MISSING))


def _exact_value(value):
    def ordered(item):
        if isinstance(item, dict):
            return {key: ordered(item[key]) for key in sorted(item)}
        if isinstance(item, list):
            return [ordered(child) for child in item]
        return item

    return documents.render_copy(ordered(value), indent='')


def _settings(left, right):
    if not _known(left, right):
        return {'state': 'unknown'}
    keys = sorted(key for key in left.keys() | right.keys() if key not in left or key not in right
                  or _exact_value(left[key]) != _exact_value(right[key]))
    result = {'state': 'changed' if keys else 'same'}
    if keys:
        # Name only identifier-like settings, not arbitrary string keys or their values.
        visible = [key for key in keys if _METRIC.fullmatch(key)]
        result['changed_keys'] = visible[:_MAX_CHANGED_KEYS]
        result['omitted_keys'] = len(keys) - len(result['changed_keys'])
    return result


def _training(read, baseline, candidate, parsed=None):
    paths = {side['recipe'] + '.json': folder.DEFINITION_LIMIT
             for side in (baseline, candidate) if side['recipe'] is not None}
    files = read(paths) if paths else {}
    if parsed is None:
        parsed = {}
    for side in (baseline, candidate):
        path = side['recipe'] + '.json' if side['recipe'] is not None else None
        side['evidence']['recipe'] = _citation(files, path)
        if files.get(path) and path not in parsed:
            raw = files[path][1]
            run = _document(raw, 'recipe', path).get('run', {})
            if 'settings' in run:
                run['settings'] = documents.decode(raw, preserve_numbers=True)['run']['settings']
            parsed[path] = run
    return tuple(parsed.get(side['recipe'] + '.json', {}) if side['recipe'] else {}
                 for side in (baseline, candidate))


def compare(directory, *, revision, baseline_benchmark, baseline_subject, candidate_benchmark,
            candidate_subject, metric):
    """Read descriptive statistics and declarations, not paired observations or causal evidence."""
    return _selected_comparison(directory, revision=revision, baseline_benchmark=baseline_benchmark,
                                baseline_subject=baseline_subject, candidate_benchmark=candidate_benchmark,
                                candidate_subject=candidate_subject, metric=metric).report(metric)


def compare_coverage(directory, *, revision, baseline_benchmark, baseline_subject,
                     candidate_benchmark, candidate_subject, metric):
    """Read planned and reported counts separately, without altering the saved report."""
    comparison = _selected_comparison(directory, revision=revision, baseline_benchmark=baseline_benchmark,
                                      baseline_subject=baseline_subject, candidate_benchmark=candidate_benchmark,
                                      candidate_subject=candidate_subject, metric=metric)
    return _coverage_response(comparison, comparison.report(metric))


def _coverage_response(comparison, report):
    coverage = comparison.declared_coverage(report)
    for role, name in zip(('baseline', 'candidate'), comparison.names):
        side = report[role]
        definition, _ = comparison.parsed[name]
        coverage[role].update(
            benchmark=side['benchmark'], subject=side['subject'],
            declared_planned_cases=_bounded_count(definition.get('cases', {}).get('count'), minimum=0),
            evidence={key: side['evidence'][key] for key in ('definition', 'summary')},
        )
    return dict(format=COVERAGE_FORMAT, revision=report['revision'], project_path=report['project_path'],
                manifest=report['manifest'], pairing=report['pairing'], scientific_verification=False, **coverage)


def _bounded_count(value, *, minimum):
    return value if type(value) is int and minimum <= value <= _MAX_EXACT_JSON_INTEGER else None


def _selected_comparison(directory, *, revision, baseline_benchmark, baseline_subject,
                         candidate_benchmark, candidate_subject, metric, note_project=None, historical=None):
    names = _selection(baseline_benchmark, baseline_subject, candidate_benchmark, candidate_subject)
    if not isinstance(metric, str) or not _METRIC.fullmatch(metric):
        raise snapshot.SnapshotError('Choose one valid benchmark metric ID.', 'invalid')
    return _Comparison(directory, revision, names, baseline_subject, candidate_subject,
                       note_project=note_project, historical=historical)


def _selection(baseline_benchmark, baseline_subject, candidate_benchmark, candidate_subject):
    names = _name(baseline_benchmark), _name(candidate_benchmark)
    if (names[0], baseline_subject) == (names[1], candidate_subject):
        raise snapshot.SnapshotError('Choose two distinct benchmark/subject selections.', 'invalid')
    if not all(documents.is_name(item) for item in (baseline_subject, candidate_subject)):
        raise snapshot.SnapshotError('Choose valid benchmark subject names.', 'invalid')
    return names


class _Comparison:
    """One call's immutable-revision reads and parsers; never retained between requests."""

    def __init__(self, directory, revision, names, baseline_subject, candidate_subject, *,
                 note_project=None, historical=None):
        self.revision = revision
        self.names = names
        self.subjects = baseline_subject, candidate_subject
        self.parsed = {}
        self.training = {}
        self.training_files = None
        # Resolve a nested project against the repository root: ls-tree names are
        # literal repo-relative paths. Do not read working files or project code.
        self.committed = committed = (historical[0] if historical is not None else
                                      snapshot.ProjectDocuments(directory, commit=revision))
        if historical is not None:
            manifest = {folder.PROJECT_FILE: historical[1]}
        elif note_project is not None:
            top, prefix, project_id = note_project
            if (committed.top, committed.prefix) != (top, prefix):
                raise snapshot.SnapshotError('The committed note belongs to another project location.', 'stale')
            snapshot.require_commit(committed.top, revision, exact=True)
            # Bind actual historical project identity before reading its benchmark evidence.
            manifest = self.read({folder.PROJECT_FILE: folder.PROJECT_LIMIT})
            actual = _document(_required(manifest, folder.PROJECT_FILE), 'project', folder.PROJECT_FILE)
            if actual['id'] != project_id:
                raise snapshot.SnapshotError('The committed note and report name different projects.', 'stale')
        else:
            snapshot.require_commit(committed.top, revision)
            object_type = snapshot._git(directory, 'verify the exact comparison revision', 'cat-file', '-t', revision)
            if object_type.strip() != b'commit':
                raise snapshot.SnapshotError('The selected revision must be a commit, not a tag object.', 'invalid')
            manifest = None
        limits = {} if manifest is not None else {folder.PROJECT_FILE: folder.PROJECT_LIMIT}
        for name in names:
            limits.update({f'benchmarks/{name}.json': folder.DEFINITION_LIMIT,
                           f'results/{name}.csv': folder.RESULTS_LIMIT})

        self.files = {**manifest, **self.read(limits)} if manifest is not None else self.read(limits)
        if manifest is None:
            _document(_required(self.files, folder.PROJECT_FILE), 'project', folder.PROJECT_FILE)

    def read(self, selected):
        committed = self.committed
        paths = {f'{committed.prefix}/{path}' if committed.prefix else path: limit for path, limit in selected.items()}
        return dict(zip(selected, committed.read_regular(paths)))

    def report(self, metric):
        names = self.names
        files, parsed = self.files, self.parsed
        baseline_subject, candidate_subject = self.subjects
        a, a_cases, a_evaluator, a_subject = _side(names[0], baseline_subject, metric, files, parsed)
        b, b_cases, b_evaluator, b_subject = _side(names[1], candidate_subject, metric, files, parsed)
        if self.training_files is None:
            # Recipes are loaded only after both requested summary sides pass.
            self.training_files = self.read({side['recipe'] + '.json': folder.DEFINITION_LIMIT
                                            for side in (a, b) if side['recipe'] is not None})
        a_train, b_train = _training(lambda _paths: self.training_files, a, b, self.training)
        return {
            'format': REPORT_FORMAT, 'revision': self.revision,
            'project_path': self.committed.prefix or '.', 'manifest': _citation(files, folder.PROJECT_FILE),
            'metric': metric, 'baseline': a, 'candidate': b,
            'factors': {
                'declared_metric': _state(a['metric'], b['metric']),
                'declared_case_count': _factor(a_cases, b_cases, 'count'),
                'declared_case_dataset': _factor(a_cases, b_cases, 'dataset'),
                'declared_case_split': _factor(a_cases, b_cases, 'split'),
                'declared_evaluator_command': _factor(a_evaluator, b_evaluator, 'command'),
                'declared_evaluator_argument': _factor(a_subject, b_subject, 'argument'),
                'declared_recipe': _factor(a_subject, b_subject, 'recipe'),
                'declared_training_inputs': _factor(a_train, b_train, 'inputs'),
                'declared_training_settings': _settings(a_train.get('settings'), b_train.get('settings')),
                'producer_commit': _factor(a['summary'], b['summary'], 'producer_commit'),
                'measured_case_count': _factor(a['summary'], b['summary'], 'count'),
                'unavailable_case_count': _factor(a['summary'], b['summary'], 'unavailable'),
                'actual_cases': {'state': 'unknown'},
                'actual_training_compute': {'state': 'unknown'},
            },
            'pairing': {'state': 'unavailable',
                        'reason': 'Committed summary rows have no case identities or per-case observations.'},
        }

    def declared_coverage(self, report):
        """Describe row counts only, never distinct cases or coverage verification."""
        metric = report['metric']
        context = {'metric': metric, 'scope': 'reported-ungrouped-row-counts',
                   'declaration_basis': 'comparison-revision', 'sampling_unit': 'unknown',
                   'case_identity_coverage': 'not-checked', 'fit_scope': 'not-checked'}
        for role, name in zip(('baseline', 'candidate'), self.names):
            document, _ = self.parsed[name]
            expected, declaration = results.declared_tolerance_observations(document, metric)
            measured, unavailable = (report[role]['summary'][key] for key in ('count', 'unavailable'))
            # Do not interpret rounded floats or nonportable integers.
            expected = _bounded_count(expected, minimum=1)
            if expected is None:
                declaration = None
            measured = measured if measured <= _MAX_EXACT_JSON_INTEGER else None
            unavailable = unavailable if unavailable <= _MAX_EXACT_JSON_INTEGER else None
            # Including reported unavailable observations accounts for them without calling them measured.
            difference = None if None in (expected, measured, unavailable) else measured + unavailable - expected
            state = ('unknown' if difference is None else 'count-matches' if difference == 0 else 'count-differs')
            if difference is not None and abs(difference) > _MAX_EXACT_JSON_INTEGER:
                difference = None  # Keep the previously known comparison state, not a rounded residual.
            if measured is None or unavailable is None:
                availability = 'unknown'
            elif measured == 0:
                availability = 'none-reported-measured'
            elif unavailable:
                availability = 'some-reported-unavailable'
            else:
                availability = 'all-reported-measured'
            context[role] = dict(state=state, measured_observations=measured,
                                 reported_unavailable_observations=unavailable,
                                 declared_expected_observations=expected, declaration=declaration,
                                 measurement_availability=availability,
                                 reported_minus_expected_observations=difference)
        return context


def compare_many(directory, *, revision, baseline_benchmark, baseline_subject,
                 candidate_benchmark, candidate_subject, metrics):
    """Atomically return ordered unchanged reports for one to sixteen explicit metrics.

    This array is a transport convenience, not a saved-report or scientific format.
    Immutable Git reads and validation are reused only inside this invocation.
    """
    if (not isinstance(metrics, (list, tuple)) or not 1 <= len(metrics) <= MAX_METRICS
            or any(not isinstance(metric, str) or not _METRIC.fullmatch(metric) for metric in metrics)
            or len(set(metrics)) != len(metrics)):
        raise snapshot.SnapshotError('Choose one to sixteen distinct valid metric IDs.', 'invalid')
    names = _selection(baseline_benchmark, baseline_subject, candidate_benchmark, candidate_subject)
    comparison = _Comparison(directory, revision, names, baseline_subject, candidate_subject)
    # No shared mutable result values and no output until every selection succeeds.
    return [deepcopy(comparison.report(metric)) for metric in metrics]


def review_metadata(raw):
    """Decode the original saved-report selectors; never certify its recorded values."""
    report = documents.decode(raw, preserve_numbers=True)
    if report.get('format') != REPORT_FORMAT:
        raise ValueError
    selected = {key: report[key] for key in ('revision', 'metric')}
    for side in ('baseline', 'candidate'):
        selected[f'{side}_benchmark'] = report[side]['benchmark']
        selected[f'{side}_subject'] = report[side]['subject']
    if not all(type(value) is str for value in selected.values()):
        raise ValueError
    return report, selected


def check_review(directory, path):
    """Recompute a saved report from its selectors; none of its other claims are authority."""
    try:
        raw = folder.read(None, path, folder.DEFINITION_LIMIT)
    except (TypeError, ValueError, folder.Unsafe, OSError):
        raise snapshot.SnapshotError('Use a valid saved evidence comparison JSON file.', 'invalid') from None
    return check_review_bytes(directory, raw)


def check_review_note(directory, path, revision, *, coverage=False):
    """Recheck one immutable same-project note, optionally returning just its count context."""
    if documents.relative_path_problem(path):
        raise snapshot.SnapshotError('Choose a path relative to the project notes directory.', 'invalid')
    try:
        path.encode('utf-8')
    except UnicodeError:
        raise snapshot.SnapshotError('Choose a UTF-8 path relative to the project notes directory.', 'invalid') from None
    selected = snapshot.ProjectDocuments(directory, commit=revision)
    snapshot.require_commit(selected.top, revision, exact=True)
    files = selected.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT,
                               f'{folder.NOTES}/{path}': folder.DEFINITION_LIMIT}, {})
    if files is None:
        raise snapshot.SnapshotError('No regular note and project manifest at the selected revision.', 'not-found')
    manifest = _document(next(files), 'project', folder.PROJECT_FILE)
    return check_review_bytes(directory, next(files), note_project=(selected.top, selected.prefix, manifest['id']),
                              _coverage_view=coverage)


def check_review_bytes(directory, raw, *, include_coverage=False, note_project=None, _historical=None,
                       _coverage_view=False):
    """Recheck captured bytes; opt in to separate (report, count context), never persisted."""
    try:
        if not isinstance(raw, bytes) or len(raw) > folder.DEFINITION_LIMIT:
            raise ValueError
        report, selected = review_metadata(raw)
        expected = _exact_value(report)
    except (KeyError, TypeError, ValueError, UnicodeError, RecursionError):
        raise snapshot.SnapshotError('Use a valid saved evidence comparison JSON file.', 'invalid') from None
    if note_project is not None and report.get('project_path') != (note_project[1] or '.'):
        raise snapshot.SnapshotError('The committed note and report name different project locations.', 'stale')
    if _historical is not None:
        # Internal proposal path: this invocation already checked the exact Git revision,
        # project identity and bounded regular manifest together, before any evidence reads.
        # Bind that same snapshot to the report whose bytes are being rechecked here.
        historical, manifest = _historical
        if (note_project is not None or historical.commit != selected['revision']
                or report.get('project_path') != (historical.prefix or '.')
                or report.get('manifest') != {'path': folder.PROJECT_FILE, 'blob': manifest[0]}):
            raise snapshot.SnapshotError('The saved comparison does not match the checked historical project.', 'stale')
    comparison = _selected_comparison(directory, **selected, note_project=note_project, historical=_historical)
    result = comparison.report(selected['metric'])
    if _exact_value(result) != expected:
        raise snapshot.SnapshotError('Saved comparison differs from the committed evidence. Review the file and selected project.',
                                     'stale')
    if _coverage_view:
        return _coverage_response(comparison, result)
    return (result, comparison.declared_coverage(result)) if include_coverage else result
