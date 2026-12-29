"""Read the exact benchmark products and fit history selected for a paired study."""
from dataclasses import dataclass
import hashlib
import json

from . import builds, documents, integrity, result_rows, run_lineage
from .errors import ProjectError

MAX_PAIRS = 64
MAX_ROWS = 200_000
MAX_BYTES = result_rows.VALUES_LIMIT


@dataclass
class Panel:
    evidence: dict
    rows: dict


@dataclass
class Study:
    benchmark: dict
    pairs: list
    secondary: 'Study | None' = None
    components: 'tuple[Study, ...]' = ()


@dataclass(frozen=True)
class SeedPairs:
    benchmark: str
    baseline: str
    candidate: str


def _current_groups(project, selection):
    """Select both complete groups under the same lock as result verification."""
    return _current_contrasts(project, selection.benchmark, [(selection.baseline, selection.candidate)])[0]


def _current_contrasts(project, benchmark, contrasts):
    name = documents.bare_name(benchmark, 'benchmarks')
    if not documents.is_name(name) or not all(documents.is_name(p) for pair in contrasts for p in pair):
        _invalid('Choose one benchmark and two nonempty literal subject prefixes.')
    reference = 'benchmarks/' + name
    doc = project._require_benchmark(name)
    groups, selected = [], set()
    for prefixes in contrasts:
        left, right = [{s['name'] for s in doc['subjects'] if s['name'].startswith(prefix)} for prefix in prefixes]
        if left & right:
            _invalid('Choose non-overlapping subject prefixes for the two sides.')
        if not left or len(left) != len(right) or len(left) > MAX_PAIRS:
            _invalid(f'Choose equal groups of 1 to {MAX_PAIRS} subjects. Found {len(left)} and {len(right)}.')
        selected.update(left, right)
        if len(selected) > 2*MAX_PAIRS:
            _invalid(f'Choose at most {2*MAX_PAIRS} subjects across all comparisons.')
        groups.append((left, right))
    states = builds.status(project, reproduction_targets=[reference], recover=True, case_subjects=selected)
    subjects = states.get(reference, {}).get('subjects') or {}
    for subject in sorted(selected):
        entry = subjects.get(subject, {})
        if entry.get('state') != 'built' or not entry.get('run_id'):
            _invalid(f'{reference} subject {subject} must be built and current. Check the plan or use explicit run IDs.')
    return [[[subjects[key]['run_id'] for key in sorted(side)] for side in pair] for pair in groups]


def _match_seeds(groups, panels, metric):
    sides = []
    for runs in groups:
        by_seed = {}
        for run in runs:
            evidence = panels[run][metric].evidence
            fit = evidence['fit']
            if not fit or fit['seed'] is None:
                _invalid(f"Subject {evidence['subject']} needs a recorded integer seed in its recipe settings.")
            seed = fit['seed']
            if seed in by_seed:
                _invalid(f"Subject {evidence['subject']} repeats seed {seed} on the same side. Check the recipes.")
            by_seed[seed] = run
        sides.append(by_seed)
    left, right = sides
    if left.keys() != right.keys():
        _invalid(f'Seed sets differ. Baseline only: {sorted(left.keys() - right.keys())}. '
                 f'Candidate only: {sorted(right.keys() - left.keys())}.')
    return [(left[seed], right[seed]) for seed in sorted(left)]


def _invalid(message):
    raise ProjectError(message, 'invalid')


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _fit(project, link, argument, factors=()):
    if not link:
        return None
    row = project._execute(
        """SELECT definition, settings, inputs, commit, environment, continuation, env FROM {schema}.runs
           WHERE id = %s AND reference = %s AND state = 'succeeded' AND NOT scratch""",
        (link['run_id'], link['reference'])).fetchone()
    if not row:
        _invalid('Missing fit history. Check the recorded recipe input.')
    definition, settings, inputs, commit, environment, continuation, env = row
    doc = documents.decode(definition, preserve_numbers=True)
    run = dict(doc['run'])
    run.pop('settings', None)
    run.pop('settings_file', None)
    try:
        params = documents.decode(settings, preserve_numbers=True) if settings else {}
    except (ValueError, RecursionError):
        # Settings files may use the trainer's own format. Case comparisons
        # remain meaningful, but we cannot infer a seed from opaque bytes.
        params = {}
    seed = params.pop('seed', None)
    # Keep exact numeric tokens outside the seed. Do not expose settings, private paths or env values.

    def design():
        return _digest([commit, doc.get('model'), documents.render_copy(run),
                        documents.render_copy(params) if type(seed) is int else settings,
                        inputs, environment, env, argument])

    fit = dict(run=link['run_id'], reference=link['reference'], commit=commit,
               seed=seed if type(seed) is int else None, continued=bool(continuation), design_sha256=design())
    if factors:
        cell = 0
        for i, (key, before, after) in enumerate(factors):
            options = [documents.render_copy(level) for level in (before, after)]
            if key not in params or documents.render_copy(params[key]) not in options:
                _invalid(f"Fit {link['run_id']} needs one of the two declared levels for {key}.")
            cell += options.index(documents.render_copy(params.pop(key))) << i
        fit.update(cell=cell, residual_sha256=design())
    return fit


def _evidence(project, product, metric, factors=()):
    run = product['id']
    if (not product['reference'].startswith('benchmarks/') or product['scratch'] or product['adopted']
            or not product['commit']):
        _invalid(f'Choose a completed committed benchmark run. Check {run}.')
    subject, definition, settings, inputs, environment, env = project._execute(
        'SELECT subject, definition, settings, inputs, environment, env FROM {schema}.runs WHERE id = %s',
        (run,)).fetchone()
    doc = documents.decode(definition)
    lineage = run_lineage.recorded_lineage(project, dict(product, subject=subject))
    if lineage['state'] != 'complete':
        _invalid(f'Cannot trace all inputs of {run}. {lineage["description"]}')
    entry = next(item for item in doc['subjects'] if item['name'] == subject)
    selected = next((item for item in doc['metrics'] if item['id'] == metric), None)
    if not selected:
        _invalid(f'Choose a metric declared by {product["reference"]}.')
    if doc.get('generations') == 'mixed':
        _invalid('Choose a benchmark with a single data generation.')
    fit = _fit(project, inputs.get(builds.RECIPE_INPUT), entry.get('argument'), factors)
    ancestors = sorted(item['run'] for item in lineage['runs'] if item['reference'].startswith('recipes/'))
    data = {name: edge for name, edge in inputs.items() if name != builds.RECIPE_INPUT}
    benchmark = dict(reference=product['reference'], commit=product['commit'], metric=selected,
                     cases=doc.get('cases', {}), inputs=data,
                     evaluator_sha256=_digest([definition, settings, environment, env]))
    evidence = dict(run=run, subject=subject, content_sha256=product['content_sha256'], fit=fit,
                    training_runs=ancestors)
    return benchmark, evidence, doc


def _observations(product, evidence, doc, metrics, remaining):
    path = builds.outputs_path(product['outputs'])
    if not path:
        _invalid(f'No recorded results output for {product["id"]}.')
    raw = integrity.verified_files(product['directory'], product['content_sha256'], [path], limit=remaining)[path]
    name = product['reference'].split('/')[1]
    parsed, problems = result_rows.check_values(bytes(raw), lambda key: doc if key == name else None)
    if (problems or parsed is None or parsed.subject != evidence['subject']
            or (parsed.commit and parsed.commit != product['commit'])):
        _invalid(f'Results do not match the recorded benchmark, subject or revision for {product["id"]}.')
    panels = {}
    for metric in metrics:
        rows = {(row.case, row.pairs): (row.value, row.reason) for row in parsed.values if row.metric == metric}
        if not rows:
            _invalid(f'Run {product["id"]} has no observations for {metric}.')
        panels[metric] = Panel(evidence, rows)
    return panels, len(raw)


def read(project, metric, pairs, *, secondary_metric=None, factors=(), components=()):
    """Hold the project lock only for verified capture. Never consult the current summary cache."""
    if not isinstance(metric, str) or not metric:
        _invalid('Choose a benchmark metric.')
    groups = _current_groups(project, pairs) if isinstance(pairs, SeedPairs) else None
    if groups:
        # Batch the reads only. Seed matching needs the verified execution evidence below.
        pairs = list(zip(*groups, strict=True))
    if not isinstance(pairs, (list, tuple)) or not 1 <= len(pairs) <= MAX_PAIRS:
        _invalid(f'Choose 1 to {MAX_PAIRS} baseline and candidate run pairs.')
    metrics = [metric, *components]
    if secondary_metric is not None:
        if not isinstance(secondary_metric, str) or not secondary_metric or secondary_metric == metric:
            _invalid('Choose a different declared metric for the secondary analysis.')
        metrics.append(secondary_metric)
    resolved = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            _invalid('Supply baseline and candidate benchmark run IDs for each pair.')
        ids = tuple(builds.find_run(project, selector) for selector in pair)
        if ids[0] == ids[1]:
            _invalid('Choose different benchmark runs for the two sides.')
        resolved.append(ids)

    runs = dict.fromkeys(run for ids in resolved for run in ids)
    benchmark, declared, panels = _capture(project, runs, metric, metrics, secondary_metric, factors)
    # Repeated run IDs still count towards the original single-study analysis limit.
    total = sum(len(panel.rows) for ids in resolved for run in ids for panel in panels[run].values())
    if total > MAX_ROWS:
        _invalid(f'Choose at most {MAX_ROWS:,} total measurement rows across the selected metrics.')
    if groups:
        resolved = _match_seeds(groups, panels, metric)

    def paired(key):
        return [tuple(panels[run][key] for run in ids) for ids in resolved]

    study = Study(benchmark, paired(metric))
    if secondary_metric is not None:
        # Both panels share the same verified evidence, including any recovery checks added by the matrix.
        study.secondary = Study(dict(benchmark, metric=declared[secondary_metric]), paired(secondary_metric))
    study.components = tuple(Study(dict(benchmark, metric=declared[key]), paired(key)) for key in components)
    return study


def _capture(project, runs, metric, metrics, secondary_metric=None, factors=()):
    """Verify each distinct output once against a single benchmark and a shared budget."""
    benchmark, declared, panels = None, {}, {}
    remaining, total = MAX_BYTES, 0
    for run in runs:
        try:
            product = builds.inspection_product(project, run)
            protocol, evidence, doc = _evidence(project, product, metric, factors)
            if benchmark is not None and protocol != benchmark:
                _invalid('Use one benchmark revision, evaluator, environment and set of evaluation inputs.')
            benchmark = protocol
            if not declared:
                declared = {m['id']: m for m in doc['metrics']}
                if secondary_metric is not None and secondary_metric not in declared:
                    _invalid('Choose a secondary metric declared by the benchmark.')
                if any(key not in declared for key in metrics):
                    _invalid('Choose metrics declared by the benchmark.')
            panels[run], size = _observations(product, evidence, doc, metrics, remaining)
        except (ValueError, TypeError, KeyError, OSError, RecursionError, StopIteration) as error:
            raise ProjectError(f'Cannot verify run {run}. Check recorded settings, product identity and '
                               'the 64 MiB combined results limit.', 'invalid') from error
        remaining -= size
        total += sum(len(panel.rows) for panel in panels[run].values())
        if total > MAX_ROWS:
            _invalid(f'Choose at most {MAX_ROWS:,} total measurement rows across the selected metrics.')
    return benchmark, declared, panels


def read_comparisons(project, benchmark, contrasts, metrics):
    groups = _current_contrasts(project, benchmark, contrasts)
    runs = dict.fromkeys(run for pair in groups for side in pair for run in side)
    first = metrics[0]
    protocol, declared, panels = _capture(project, runs, first, metrics)
    pairs = [_match_seeds(group, panels, first) for group in groups]
    return protocol, declared, panels, pairs


def factorial(project, benchmark, metric, factors):
    """Capture every current subject together. Reading in pairs shares the study-wide verification limits."""
    name = documents.bare_name(benchmark, 'benchmarks')
    if not documents.is_name(name):
        _invalid('Choose one benchmark for the factorial study.')
    subjects = project._require_benchmark(name)['subjects']
    size = 2**len(factors)
    if not 2*size <= len(subjects) <= 2*MAX_PAIRS or len(subjects) % size:
        _invalid(f'Use {size} subjects per seed for 2 to {2*MAX_PAIRS // size} seeds.')
    reference = 'benchmarks/' + name
    states = builds.status(project, reproduction_targets=[reference], recover=True,
                           case_subjects={item['name'] for item in subjects})
    products = states.get(reference, {}).get('subjects') or {}
    ids = []
    for subject in subjects:
        entry = products.get(subject['name'], {})
        if entry.get('state') != 'built' or not entry.get('run_id'):
            _invalid(f"{reference} subject {subject['name']} must be built and current. Check the plan.")
        ids.append(entry['run_id'])
    return read(project, metric, list(zip(ids[::2], ids[1::2], strict=True)), factors=factors)
