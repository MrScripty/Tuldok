"""Compare current managed measurements with Git findings and per-case research objectives."""
from collections import defaultdict
import math
import os
import re

from . import builds, documents, folder, results, snapshot
from .errors import ProjectError

EXAMPLES = 10  # Keep the response bounded even for thousands of failed cases.


def _cited_producers(name, commit, read):
    """Legacy CSVs can identify a producer through the benchmark at the cited revision."""
    if not commit:
        return {}
    try:
        found = read(commit, f'benchmarks/{name}.json', folder.DEFINITION_LIMIT)
        if not found:
            return {}
        original = documents.decode(found[1])
    except (snapshot.SnapshotError, documents.DocumentError):
        return {}
    if not isinstance(original, dict):
        return {}
    subjects = original.get('subjects')
    metrics = original.get('metrics')
    if (original.get('kind') != 'benchmark' or not isinstance(subjects, list) or not isinstance(metrics, list)
            or not all(isinstance(s, dict) for s in subjects) or not all(isinstance(m, dict) for m in metrics)):
        return {}
    producers = {}
    for item in subjects:
        if not documents.is_name(item.get('name')) or item['name'] in producers:
            return {}
        if 'recipe' in item and (not item['recipe'] or item['recipe'] == '-' or not results.valid_producer(item['recipe'])):
            return {}
        producers[item['name']] = results.encode_producer(
            item.get('recipe', '-'), documents.execution_digest(original, item['name']))
    return producers


def _published(root, name, document, revision=None, *, read=None):
    """Read only the committed CSV. Saving a local rerun cannot move this baseline."""
    if read is None:
        def read(at, path, limit):
            return snapshot.file_at(root, at, path, limit)
    try:
        if revision is None:
            revision = snapshot.head(root)
        found = read(revision, f'results/{name}.csv', folder.RESULTS_LIMIT)
    except snapshot.SnapshotError as exc:
        return None, None, f'Cannot read the committed summary ({exc.code}).'
    if not found:
        return revision, None, 'No summary is committed for this benchmark.'
    try:
        raw = found[1]
        if any(level == 'error' for level, _, _ in results.check_results(raw, document)):
            return revision, None, 'The committed summary does not fit this benchmark.'
        rows = results.read_results(raw.decode('utf-8'))
        cited = {}
        for row in rows:
            producer = row.producer_token
            if not row.identity:
                if row.commit not in cited:
                    cited[row.commit] = _cited_producers(name, row.commit, read)
                producer = cited[row.commit].get(row.subject)
                if not producer:
                    return revision, None, 'The committed summary lacks producer evidence. Check the cited revision.'
                if row.producer and results.split_producer(producer)[0] != row.producer:
                    return revision, None, 'The committed summary cites a different producer.'
            if results.producer_changed(document, row.subject, producer):
                return revision, None, (f'The committed summary for {row.subject} belongs to a different recipe '
                                        'or benchmark execution. Check the benchmark subjects.')
    except (ValueError, OverflowError):
        return revision, None, 'The committed summary is invalid.'
    if any(not math.isfinite(value) for row in rows for stat in results.STATISTICS
           if (value := getattr(row, stat)) is not None):
        return revision, None, 'The committed summary contains a non-finite statistic.'
    return revision, rows, None


def check_publication(root, name, document):
    """Check one HEAD publication against a checked declaration without evaluating a single local result."""
    reads = 0
    exceeded = False

    def read(at, path, limit):
        nonlocal reads, exceeded
        # One summary and at most 32 distinct legacy citations. New rows
        # carry their producer identities and need no historical lookup.
        if reads >= 33:
            exceeded = True
            raise snapshot.SnapshotError('Citation limit reached.', 'too-large')
        reads += 1
        return snapshot.file_at(root, at, path, limit, regular_only=True)

    revision, rows, problem = _published(root, name, document, read=read)
    if exceeded:
        problem = 'More than 32 historical citations. Review with the full assessment.'
    return revision, len(rows or ()), problem


class _HistoricalPublications:
    """Successful immutable publications within one two-sided replay only."""

    def __init__(self):
        self.location = None
        self.root = None
        self.oid_length = None
        self.commits = set()
        self.rows = {}

    def _is_exact_commit(self, revision):
        if (not isinstance(revision, str) or len(revision) != self.oid_length
                or not re.fullmatch(r'[0-9a-f]+', revision)):
            return False
        if revision not in self.commits:
            if len(self.commits) >= 32:
                return False
            snapshot.require_commit(self.location.top, revision, exact=True)
            self.commits.add(revision)
        return True

    def published(self, root, name, document, revision):
        # The caller completed its existing live source/manifest/definition fences
        # for this side before asking for a publication. Never share across roots.
        if revision is None:
            return _published(root, name, document)
        selected = os.path.realpath(root)
        try:
            if self.location is None:
                location = snapshot.ProjectDocuments(selected, commit=revision)
                form = snapshot._git(location.top, 'read the publication object format', 'rev-parse',
                                     '--show-object-format').strip()
                if form not in (b'sha1', b'sha256'):
                    return _published(root, name, document, revision)
                self.location, self.root = location, selected
                self.oid_length = 40 if form == b'sha1' else 64
            if self.root != selected or not self._is_exact_commit(revision):
                return _published(root, name, document, revision)
        except (snapshot.SnapshotError, OSError):
            return _published(root, name, document, revision)

        def read(at, path, limit):
            try:
                exact = self._is_exact_commit(at)
            except (snapshot.SnapshotError, OSError):
                exact = False
            if not exact:
                return snapshot.file_at(root, at, path, limit)
            # Preserve file_at's mode behavior and the nested caller's path.
            top = self.location.top
            found = snapshot._file_entries(top, at, {self.location._local(path): limit})
            return snapshot._read_entry(top, next(found))

        key = (revision, name, documents.render_copy(document))
        if key in self.rows:
            stored = self.rows[key]
            return revision, list(stored), None
        result = _published(root, name, document, revision, read=read)
        _, rows, _ = result
        if rows is None or len(rows) > 2048 or len(self.rows) >= 4:
            return result
        # Only exact legacy citations contribute reusable proof; their native
        # errors/unknowns have already been evaluated by the original parser.
        if all(r.identity or r.commit in self.commits for r in rows):
            self.rows[key] = tuple(rows)
        return result


def _compare(metric, limits, subjects, count, statistics, published, observed):
    """Exact group coverage and counts, then every selected statistic relative to the published value."""
    expected = {(r.subject, r.group): r for r in published if r.metric == metric}
    actual = {(r.subject, r.group): r for r in observed if r.metric == metric}
    mismatches = comparisons = 0
    examples = []
    single = len(expected) == len(actual) == len(statistics) == 1
    statistic = None

    def miss(field, before, after):
        nonlocal mismatches
        mismatches += 1
        if len(examples) < EXAMPLES:
            examples.append(dict(subject=subject, group=group, field=field, published=before, local=after))

    for subject, group in sorted(expected.keys() | actual.keys() | {(s, '') for s in subjects}):
        old, new = expected.get((subject, group)), actual.get((subject, group))
        if old is None or new is None:
            miss('row present', old is not None, new is not None)
            continue
        if not group and (old.count + old.unavailable != count or not old.count):
            miss('measured cases required', count, old.count)
        for field in ('count', 'unavailable'):
            if getattr(old, field) != getattr(new, field):
                miss(field, getattr(old, field), getattr(new, field))
        if not old.count or not new.count:
            continue
        for field in statistics:
            before, after = getattr(old, field), getattr(new, field)
            comparisons += 1
            if abs(after - before) > max(limits['absolute'], limits['relative'] * abs(before)):
                miss(field, before, after)
            elif single:
                statistic = dict(subject=subject, group=group, field=field, published=before, local=after)
    result = dict(metric=metric, **limits, comparisons=comparisons, mismatches=mismatches, examples=examples)
    if statistic is not None and not mismatches:
        result['statistic'] = statistic
    return result


def _objective(rule, cases, values):
    """One value per case. Pair on the same case and group identity, never by row position."""
    measured = values[rule['subject'], rule['metric']]
    baseline = values[rule['baseline'], rule['metric']] if 'baseline' in rule else None
    upper = 'at_most' in rule
    bound = rule['at_most' if upper else 'at_least']
    complete = len(measured) == cases and (baseline is None or measured.keys() == baseline.keys())
    passed = 0
    limiting = limiting_case = None
    examples = []
    for case, (group, value) in measured.items():
        other_group, other = baseline.get(case, (None, None)) if baseline is not None else (group, 1)
        target = bound * other if other is not None else None
        if (value is None or not math.isfinite(value) or group != other_group
                or target is None or not math.isfinite(target)):
            complete = False
            target = None
        elif (value <= target if upper else value >= target):
            passed += 1
            # A fixed bound has one limiting value. A paired target varies by case.
            if complete and baseline is None and cases > 1 and not examples:
                if (limiting is None or (value > limiting if upper else value < limiting)
                        or (value == limiting and case < limiting_case)):
                    limiting, limiting_case = value, case
            # For a single panel the actual measurement is the evidence for either outcome.
            if cases != 1 or not complete:
                continue
        if len(examples) < EXAMPLES:
            examples.append(dict(case=case, value=value, target=target))
    status = 'incomplete' if not complete else 'met' if passed == cases else 'missed'
    result = dict(rule=rule, status=status, passed=passed, cases=cases,
                  misses=cases - passed if complete else None, examples=examples)
    if status == 'met' and limiting is not None:
        result['limiting_case'] = dict(kind='maximum' if upper else 'minimum', case=limiting_case,
                                       value=limiting, target=bound)
    return result


def _observations(rows, name, rules):
    metrics = sorted({r['metric'] for r in rules})
    values = defaultdict(dict)
    if metrics:
        for subject, metric, case, group, value in rows.observations(name, metrics):
            measured = values[subject, metric]
            # A repeated case with two groups has no unique paired measurement.
            measured[case] = (group, value if case not in measured else None)
    return values


class _Objectives:
    """One benchmark in one inspection. Counts and titled rules use the same case decisions."""

    def __init__(self, rows, name, rules, cases):
        self._name = name
        self._values = _observations(rows, name, rules)
        self._cases = cases
        self._scores = {}

    def _score(self, rule):
        # Only the title is presentation. Keep every other rule field in the identity.
        key = frozenset((k, v) for k, v in rule.items() if k != 'title')
        if key not in self._scores:
            self._scores[key] = _objective(rule, self._cases, self._values)
        return self._scores[key]

    def misses(self, rule):
        return self._score(rule)['misses']

    def report(self, rule, subjects):
        score = self._score(rule)
        row = dict(score, rule=rule, examples=[dict(e) for e in score['examples']])
        samples = row['examples']
        if 'limiting_case' in score:
            row['limiting_case'] = dict(score['limiting_case'])
            samples = [row['limiting_case']]
        if not samples or row['status'] == 'incomplete':
            return row
        # Bind the displayed examples to this inspection without mutating the shared decision.
        subject, metric = rule['subject'], rule['metric']
        source = dict(benchmark=self._name, subject=subject, metric=metric, run=subjects[subject]['run_id'])
        if baseline := rule.get('baseline'):
            source.update(baseline=baseline, baseline_run=subjects[baseline]['run_id'])
        for example in samples:
            case = example['case']
            example['selection'] = dict(source, case=case, case_group=self._values[subject, metric][case][0])
        return row


def assess(project, name):
    """Read under the project lock. Missing evidence is distinct from a scientific miss."""
    document = project._require_benchmark(name)
    inspection = builds.Inspection(project)
    if document.get('assessment'):
        builds.status(project, reproduction_targets=['benchmarks/' + name], inspection=inspection)
    return _report(inspection, name, document)


def objective_counts(inspection, plan):
    """Select distinct absolute ceilings in the order declared by the selected benchmarks."""
    limits = {}
    for ref in plan['targets']:
        if ref.startswith('benchmarks/'):
            policy = inspection.definitions[ref].get('assessment', {})
            for rule in policy.get('objectives', []):
                if 'at_most' in rule and 'baseline' not in rule:
                    limits[ref.split('/')[1], rule['subject'], rule['metric'], rule['at_most']] = None
    return [dict(benchmark=name, subject=subject, metric=metric, above=limit)
            for name, subject, metric, limit in limits]


def reviewed(inspection, plan, counts=(), *, policies=True, allow_incomplete=False, publications=None):
    """Read the union of the selected metrics once for objectives and receipt counts."""
    reports = []
    measured = [None] * len(counts)
    by_target = defaultdict(list)
    for index, item in enumerate(counts):
        rule = dict(subject=item['subject'], metric=item['metric'], at_most=item['above'])
        by_target['benchmarks/' + item['benchmark']].append((index, rule))
    for ref in plan['targets']:
        if not ref.startswith('benchmarks/'):
            continue
        name = ref.split('/')[1]
        document = inspection.definitions[ref]
        policy = document.get('assessment') if policies else None
        objectives = None
        if selected := by_target.get(ref):
            subjects, metrics, _, _ = results._benchmark_names(document)
            cases = document.get('cases', {}).get('count')
            if not cases or any(r['subject'] not in subjects or r['metric'] not in metrics for _, r in selected):
                raise ProjectError(f'Check the subject, metric and declared case count for {ref}.', 'invalid')
            rules = [rule for _, rule in selected] + (policy or {}).get('objectives', [])
            objectives = _Objectives(inspection.measurements, name, rules, cases)
            for index, rule in selected:
                count = objectives.misses(rule)
                if count is None:
                    if allow_incomplete:
                        continue
                    raise ProjectError(f"Need one measured {rule['metric']} per case for {ref}#{rule['subject']}.",
                                       'invalid')
                measured[index] = dict(count=count, cases=cases)
        if policy:
            reports.append(_report(inspection, name, document, plan.review['commit'], objectives=objectives,
                                   publications=publications))
    return reports, measured


def _report(inspection, name, document, revision=None, *, objectives=None, publications=None):
    policy = document.get('assessment', {})
    tolerances = policy.get('tolerances', {})
    rules = policy.get('objectives', [])
    report = dict(benchmark=name, commit=None, reproduction='undeclared', reason=None,
                  statistics=[], metrics=[], objectives=[])
    if not policy:
        return report
    project = inspection.project
    entry = inspection.reproduction.get('benchmarks/' + name, {})
    subjects, _, _, statistics = results._benchmark_names(document)
    count = document.get('cases', {}).get('count')
    ready = entry.get('state') == 'built' and set(entry.get('subjects', {})) == subjects
    if not ready:
        reason = next(iter(entry.get('causes', [])), 'Build every subject from a committed source snapshot.')
        report.update(reproduction='pending' if tolerances else 'undeclared', reason=reason)
        report['objectives'] = [dict(rule=r, status='pending', passed=None, cases=count, misses=None, examples=[]) for r in rules]
        return report
    rows = inspection.measurements
    if objectives is None:
        objectives = _Objectives(rows, name, rules, count)
    report['objectives'] = [objectives.report(rule, entry['subjects']) for rule in rules]
    if not tolerances:
        return report
    # Even the first publication needs an unambiguous observation for each case.
    required = {metric: results.declared_tolerance_observations(document, metric)[0] for metric in tolerances}
    coverage = rows.coverage(name, sorted(tolerances))
    missing = sorted((s, m) for s in subjects for m in tolerances if coverage.get((s, m)) != required[m])
    if missing:
        subject, metric = missing[0]
        report.update(reproduction='pending', reason=f'{subject} needs {required[metric]} distinct cases for {metric} '
                      'with at least one measured value. Check the benchmark output.')
        return report
    root = inspection.state['folder']
    report['commit'], published, report['reason'] = (
        _published(root, name, document, revision) if publications is None
        else publications.published(root, name, document, revision))
    if published is None:
        report['reproduction'] = 'unavailable'
        return report
    summaries = rows.summaries(name)
    observed = [item.row for item in summaries if item.origin == 'values']
    report['statistics'] = statistics
    report['metrics'] = [_compare(metric, limits, subjects, required[metric], statistics, published, observed)
                         for metric, limits in sorted(tolerances.items())]
    actual = {row.subject: row.identity for row in observed}
    cited = defaultdict(dict)
    changed = set()
    for row in published:
        identity = actual.get(row.subject, '')
        if not row.identity:
            cited[row.commit][name, row.subject] = identity.partition(':')[2]
        elif ':' not in row.identity or row.identity != identity:
            changed.add(row.subject)
    reason = None
    if changed:
        reason = f'The measured inputs for {min(changed)} differ from the publication or lack evidence.'
    for commit, expected in cited.items():
        reason = reason or builds.citation_problem(project, commit, expected)
    if reason:
        report.update(reproduction='unavailable', reason=reason + ' The statistics compare numbers only.')
        return report
    report['reproduction'] = 'different' if any(m['mismatches'] for m in report['metrics']) else 'matched'
    return report
