"""Replay a committed validation design against a pinned, complete saved panel."""
import hashlib
import posixpath
from threading import Lock

from . import documents, folder, matrix_design, saved_cases, saved_conditions as seeds, saved_products, snapshot
from . import study_limits


# Hints only choose which paths to ask Git for together. Never cache a
# document body, an inventory or the result of a verification.
_paths = {}
_paths_lock = Lock()


def _templates(design):
    names = [design.get('recipe'), design.get('validation')]
    if 'final' in design:
        names.append(design['final'])
    if not all(documents.parse_reference(name) and name.startswith('recipes/' if i == 0 else 'benchmarks/')
               for i, name in enumerate(names)):
        raise ValueError('Choose recipe and benchmark templates in the committed design.')
    return tuple(names)


class _Historical:
    """Only regular documents at the evaluation commit can supply matrix inputs."""

    def __init__(self, revision, project_id, path, reference, rows):
        self.revision = revision
        self.path = path
        self.key = revision.top, revision.prefix, revision.commit, path, reference
        with _paths_lock:
            hint = _paths.get(self.key)
        extra = {}
        if hint:
            names, settings = hint
            extra[path] = folder.DEFINITION_LIMIT
            if settings is not None:
                extra[settings] = folder.DEFINITION_LIMIT
        else:
            raw, = revision.required_regular([path], folder.DEFINITION_LIMIT)
            self.design = documents.decode(raw)
            names = _templates(self.design)
        refs = dict.fromkeys([reference, *names])
        limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT}
        limits.update({ref+'.json': folder.DEFINITION_LIMIT for ref in refs})
        files = revision.required(limits, extra, following=saved_cases._recipe_hints(rows), report_missing=True)
        manifest = next(files)
        self.manifest = saved_cases.checked_manifest(manifest, project_id)
        self.base = snapshot.committed_code_root(revision.prefix, self.manifest.get('code_root', '.'))
        definitions = {ref: next(files) for ref in refs}
        self.extra = dict(zip(extra, files, strict=True))
        if hint:
            raw = self.extra.pop(path)
            self.design = documents.decode(raw)
            if _templates(self.design) != names:
                raise ValueError('The matrix templates changed at the same commit.')
        self.digest = hashlib.sha256(raw).hexdigest()
        self.names = names
        self.size = len(raw) + len(manifest) + sum(map(len, definitions.values()))
        self.local_paths = {posixpath.join(revision.prefix, name) for name in limits}
        self.settings_path = None
        self.panel = saved_cases.checked_benchmark(definitions[reference], reference, rows)
        self.definitions = {ref: raw.decode('utf-8') for ref, raw in definitions.items()}
        for ref in names:
            kind = documents.KINDS[ref.split('/')[0]]
            doc = documents.decode(self.definitions[ref])
            if doc.get('kind') != kind or documents.schema_problems(kind, doc):
                raise ValueError(f'Invalid historical template {ref}.')

    def definition_record(self, ref):
        return dict(text=self.definitions[ref], unsaved=False, removed=False)

    def settings(self, path):
        if self.base is None or documents.relative_path_problem(path):
            raise ValueError('Choose a regular settings file inside the committed code root.')
        self.settings_path = posixpath.join(self.base, path)
        raw = self.extra.get(self.settings_path)
        if raw is None:
            raw, = self.revision.required_regular([self.settings_path], folder.DEFINITION_LIMIT)
        self.size += len(raw)
        return documents.decode(raw, preserve_numbers=True)

    def remember_paths(self):
        # Larger requests already need separate batches. Never merge a
        # repository-relative path into the same key as a project file.
        if self.size > 1 << 20:
            return
        if self.path == self.settings_path or not self.local_paths.isdisjoint((self.path, self.settings_path)):
            return
        with _paths_lock:
            if len(_paths) >= 64 and self.key not in _paths:
                del _paths[next(iter(_paths))]
            _paths[self.key] = self.names, self.settings_path


def _selection(root, benchmark, expect):
    inventory, raw = saved_products._read_inventory(root, expect=expect)
    if benchmark is None:
        choices = {p['reference'] for p in inventory['products']
                   if p['reference'].startswith('benchmarks/') and p['reference'].endswith('-validation')}
        if len(choices) != 1:
            raise ValueError('Name one saved matrix validation benchmark explicitly.')
        reference, = choices
    else:
        name = documents.bare_name(benchmark, 'benchmarks')
        if not documents.is_name(name) or not name.endswith('-validation'):
            raise ValueError('Choose a matrix validation benchmark.')
        reference = 'benchmarks/' + name
    return reference, hashlib.sha256(raw).hexdigest()


def _historical_matrix(project, design, reference, selection):
    project_id, rows, trace = selection
    if documents.relative_path_problem(design) or not design.isprintable():
        raise ValueError('Choose a repository-relative matrix design filename.')
    if len(rows) > 2*study_limits.MAX_PAIRS or len({r['commit'] for r in rows}) != 1:
        raise ValueError('Choose at most 128 evaluations at one commit.')
    revision = snapshot.ProjectDocuments(project, commit=rows[0]['commit'], exact=True)
    source = _Historical(revision, project_id, design, reference, rows)
    doc, path, digest = source.panel
    matrix = matrix_design.expand(source, source.design, validation_report=True, settings_reader=source.settings)
    if matrix.target() != reference:
        raise ValueError('The design does not select this validation benchmark.')
    expected = matrix.additions(saved_panel=source.definition_record(reference)['text'])
    if hashlib.sha256(expected[reference].encode()).hexdigest() != digest:
        raise ValueError('The saved validation definition differs from the historical matrix.')
    metric = matrix.metric
    directions = [m.get('better') for m in doc['metrics'] if m['id'] == metric]
    if directions not in (['higher'], ['lower']):
        raise ValueError('Declare a better direction for the primary matrix metric.')
    checked = seeds.checked_recipes(project, revision, source.manifest, doc, rows, trace, expected=expected)
    by_subject = {subject['name']: identity for subject, _, identity in checked}
    source.remember_paths()
    arms = matrix.panel()
    roster = [dict(seed=seed, arms={arm: by_subject[matrix.subject(arm, seed)] for arm in arms})
              for seed in matrix.seeds]
    report = dict(format='tuldok_saved_matrix_v1', project_id=project_id, benchmark=reference,
                  design_path=design, design_sha256=source.digest, matrix_id=matrix.identity,
                  commit=revision.commit, definition_sha256=digest, metric=metric, better=directions[0],
                  status='descriptive', arms=arms, cases=doc['cases']['count'], runs=roster,
                  fit_lineage_verified=False, verified_inputs=trace, fit_inputs=seeds._fit_summary(trace))
    return doc, path, report


def compare(project, root, design, *, benchmark, limit, expect_inventory, case_ids=None, follow=False):
    seeds.check_case_selection(case_ids, follow)
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError('Choose 1 to 200 regressed cases per comparison.')
    reference, pin = _selection(root, benchmark, expect_inventory)
    with saved_products.comparison_inputs(root, reference, verify_inputs=True, expect_inventory=pin) as selection:
        doc, path, report = _historical_matrix(project, design, reference, selection)
        metric, arms = report['metric'], report['arms']
        minimum = len(report['runs']) * len(arms) * report['cases']
        if minimum > study_limits.MAX_ROWS:
            raise ValueError(f'The full matrix needs at least {minimum:,} readings. '
                             f'Choose a smaller complete panel within {study_limits.MAX_ROWS:,} readings.')
        read = seeds.panel_scores(root, reference.split('/')[1], doc, path, [metric])
        levels = {arm: [] for arm in arms}
        gaps = {arm: [] for arm in arms[1:]}
        retained = {arm: [] for arm in arms} if case_ids is not None or follow else None
        labels = None
        for pair in report['runs']:
            for arm, row in pair['arms'].items():
                panel = seeds._aligned(row, read(row)[metric], labels)
                if labels is None:
                    labels = set(panel)
                    cases = sorted({case for case, _ in labels})
                    if len(cases) != report['cases']:
                        raise ValueError('Case count differs from the benchmark declaration.')
                scores = seeds._case_means(panel)
                levels[arm].append(seeds._mean(scores))
                if retained is not None:
                    retained[arm].append(scores)
                if arm == arms[0]:
                    control = panel
                else:
                    gaps[arm].append(seeds._case_means(panel, control))
    report['levels'] = {arm: dict(mean=seeds._mean(scores), by_seed=scores) for arm, scores in levels.items()}
    report['comparisons'] = []
    if retained is not None:
        positions = {case: i for i, case in enumerate(cases)}
    for arm, values in gaps.items():
        losses, _, ranked = seeds._regressions(cases, values, report['better'], limit, None)
        if retained is not None:
            selected = [row['case'] for row in losses['regressions']] if follow else case_ids
            losses['case_details'] = seeds._seed_case_details(positions, selected, ranked, retained[arms[0]],
                                                             retained[arm], values)
        report['comparisons'].append(dict(candidate=arm, **seeds._summary(values), **losses))
    return report
