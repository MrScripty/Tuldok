"""Expand a reviewed compute ceiling into ordinary named recipes and benchmark subjects."""
from copy import deepcopy
from dataclasses import dataclass
import json
import os
import re

from tuldok_log import work
from . import dependencies, documents, folder, study_limits, sweep_definition, uncertainty, work_budget
from .errors import ProjectError

FORMAT = 'tuldok_matrix_v1'
_REQUIRED = {'format', 'name', 'recipe', 'validation', 'metric', 'argument', 'seeds', 'step_path',
             'convention', 'ceiling_flops', 'arms'}
_NAME = re.compile('[a-z][a-z0-9_-]{0,31}')
_PATH = re.compile(r'[A-Za-z_][A-Za-z0-9_-]*(?:\.(?:[A-Za-z_][A-Za-z0-9_-]*|0|[1-9][0-9]{0,5}))*')
MAX_TEXT = 8 << 20


def _invalid(message):
    raise ProjectError(message, 'invalid')


def _flops(value):
    if isinstance(value, str) and re.fullmatch('[1-9][0-9]{0,39}', value):
        value = int(value)
    if type(value) is not int or not 1 <= value <= work.MAX_FLOPS:
        _invalid('Supply a positive FLOP count of up to 40 digits as an integer or decimal string.')
    return value


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _invalid('Use a short matrix or arm name starting with a lowercase letter (a-z, digits, _ or -, up to 32).')
    return value


def _path(key):
    if not isinstance(key, str) or len(key) > 200 or not _PATH.fullmatch(key) or key.split('.')[0] == 'seed':
        _invalid('Use dotted setting paths such as attention.heads or layers.0.width. The seed is reserved.')
    return key


def _current(project, ref, directory):
    parsed = documents.parse_reference(ref)
    if not parsed or parsed[0] != directory:
        _invalid(f'Choose an existing {directory}/NAME template.')
    row = project.definition_record(ref)
    if row['removed'] or row['unsaved']:
        raise ProjectError(f'Save or resolve pending changes to {ref} first.', 'conflict')
    return row['text']


def _settings_file(project, path):
    """Read a bounded regular JSON settings file beneath the code root, without following child links."""
    if documents.relative_path_problem(path):
        _invalid('Choose a settings file inside the project code root.')
    state = project._state()
    root = os.path.realpath(os.path.join(state['folder'], state['code_root']))
    try:
        fd = os.open(root, folder.DIRECTORY_FLAGS)
        try:
            *parents, name = path.split('/')
            for part in parents:
                child = os.open(part, folder.DIRECTORY_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
            return documents.decode(folder.read(fd, name, folder.DEFINITION_LIMIT), preserve_numbers=True)
        finally:
            os.close(fd)
    except (OSError, folder.Unsafe, ValueError, RecursionError) as error:
        raise ProjectError('Use a regular JSON settings file of at most 1 MiB inside the code root.', 'invalid') from error


def _placeholders(run):
    return {name for word in [*run.get('command', []), *run.get('env', {}).values()]
            for name in documents.placeholders(word)}


def _template(project, ref, settings_reader):
    doc = documents.decode(_current(project, ref, 'recipes'), preserve_numbers=True)
    run = doc.get('run', {})
    if 'settings' not in _placeholders(run):
        _invalid('Choose a recipe that reads {settings}.')
    if 'settings_file' in run:
        path = run.pop('settings_file')
        run['settings'] = _settings_file(project, path) if settings_reader is None else settings_reader(path)
    if not isinstance(run.get('settings'), dict) or type(run['settings'].get('seed')) is not int:
        _invalid('Use JSON recipe settings with an integer seed.')
    return {key: doc[key] for key in ('format', 'kind', 'model', 'group', 'generations', 'run') if key in doc}


def _benchmark(project, ref, split, metric):
    doc = documents.decode(_current(project, ref, 'benchmarks'), preserve_numbers=True)
    run = doc.get('run', {})
    if not {'benchmark.name', 'subject.name', 'subject'} <= _placeholders(run):
        _invalid('The evaluator must receive {benchmark.name}, {subject.name} and {subject}.')
    cases = doc.get('cases', {})
    if cases.get('split') != split or type(cases.get('count')) is not int or cases['count'] < 1:
        _invalid(f'Use a benchmark with cases.split set to {split} and a positive cases.count.')
    if doc.get('generations') == 'mixed' or 'assessment' in doc:
        _invalid('Use a single-generation template without subject-specific assessment rules.')
    if not any(item['id'] == metric for item in doc['metrics']):
        _invalid(f'Choose a metric declared by {ref}.')
    for key in ('card', 'labels', 'earlier_work', 'evidence', 'subjects', 'title', 'description'):
        doc.pop(key, None)
    return doc


def _validate(design):
    if (not isinstance(design, dict) or design.keys() - {'final', 'uncertainty', 'recovery'} != _REQUIRED
            or design.get('format') != FORMAT):
        _invalid(f'Use {FORMAT} with {", ".join(sorted(_REQUIRED))} and optionally final, uncertainty and recovery.')
    if 'recovery' in design and design['recovery'] != 'effective-updates':
        _invalid('Use recovery "effective-updates" or omit it to require uninterrupted fits.')
    if 'uncertainty' in design:
        analysis = design['uncertainty']
        if (not isinstance(analysis, dict) or analysis.keys() - {'group_by', 'interval_method'} != {'unit'}
                or analysis['unit'] not in uncertainty.MATRIX_UNITS or not isinstance(analysis.get('group_by', []), list)):
            _invalid('Declare fit, fit-case or fit-source as uncertainty.unit with optional group_by and interval_method.')
        uncertainty.options(analysis['unit'], analysis.get('group_by'), 1, analysis.get('interval_method', 'bootstrap'))
    # Check that both CLI and Python can represent all proposed settings without token loss.
    try:
        encoded = json.dumps(design, allow_nan=False).encode()
    except (TypeError, ValueError, RecursionError):
        _invalid('Use finite, JSON-compatible values in the matrix design.')
    if len(encoded) > folder.DEFINITION_LIMIT:
        _invalid('Keep the matrix design within 1 MiB.')
    _name(design['name'])
    _path(design['step_path'])
    seeds, arms = design['seeds'], design['arms']
    if (not isinstance(seeds, list) or not 2 <= len(seeds) <= 64
            or any(type(s) is not int or not 0 <= s <= work.MAX_INT for s in seeds) or len(set(seeds)) != len(seeds)):
        _invalid('Supply 2 to 64 distinct nonnegative integer seeds up to 9007199254740991.')
    if not isinstance(arms, list) or not 2 <= len(arms) <= 8 or len(arms) * len(seeds) > 128:
        _invalid('Use 2 to 8 arms with at most 128 fits in total. The first arm is the control.')
    argument = design['argument']
    if not isinstance(argument, str) or len(argument) > 1024 or documents.placeholders(argument) != ['recipe']:
        _invalid('Use one {recipe} placeholder in the subject argument, for example {recipe}/model.pt.')


def _setting(settings, path):
    value = settings
    try:
        for part in path.split('.'):
            value = value[int(part)] if isinstance(value, list) else value[part]
    except (KeyError, ValueError, IndexError, TypeError):
        _invalid(f'Setting {path} does not exist in the source recipe.')
    return value


def _arms(design, template):
    base, path = template['run']['settings'], design['step_path']
    if type(_setting(base, path)) is not int:
        _invalid('The step path must name an existing integer setting.')
    settings, costs, seen = {}, {}, set()
    for arm in design['arms']:
        if not isinstance(arm, dict) or arm.keys() - {'warmup_steps'} != {'name', 'settings', 'flops_per_step'}:
            _invalid('Each arm needs name, settings, flops_per_step and optionally warmup_steps.')
        name = _name(arm['name'])
        edits = arm['settings']
        if name in settings or not isinstance(edits, dict) or len(edits) > 32:
            _invalid('Give each arm a unique name and at most 32 setting edits.')
        params = deepcopy(base)
        for key, value in edits.items():
            current = _setting(base, _path(key))
            if key == path or isinstance(current, (list, dict)) or type(value) not in (int, float, bool, str):
                _invalid('Edit existing scalar settings only. The step count is computed from the budget.')
            sweep_definition.set_path(params, key, value)
        identity = documents.render_copy(params)
        if identity in seen:
            _invalid('Two arms have identical settings. Vary at least one setting apart from the budget and seed.')
        seen.add(identity)
        settings[name] = params
        costs[name] = work.TrainingCost(design['convention'], name, _flops(arm['flops_per_step']),
                                        arm.get('warmup_steps', 0))
    ceiling = _flops(design['ceiling_flops'])
    total = work_budget._common_cost([cost.report(1) for cost in costs.values()], ceiling)
    planned = {}
    for name, cost in costs.items():
        steps = total // cost.flops_per_step - cost.warmup_steps
        planned[name] = dict(steps=steps, training=cost.report(steps))
        sweep_definition.set_path(settings[name], path, steps)
    return settings, planned, total


def _contrast(matrix, arm, settings, edits):
    """Describe the comparison symmetrically. Either end can open it on Map."""
    control = matrix.control
    paths = sorted(edits[arm].keys() | edits[control].keys())
    changed = [path for path in paths if documents.render_copy(_setting(settings[arm], path))
               != documents.render_copy(_setting(settings[control], path))]
    plans = matrix.plans
    text = (f"Control {control}. Planned steps · {arm} {plans[arm]['steps']}, {control} {plans[control]['steps']}. "
            f"Changed settings · {', '.join(changed)}")
    return text if len(text) <= 2000 else text[:1999] + '…'


@dataclass
class Matrix:
    name: str
    metric: str
    seeds: list
    plans: dict
    arm_templates: dict
    validation: dict
    final: dict | None
    argument: str
    identity: str
    total: int
    analysis: dict
    recovery: str | None

    @property
    def control(self):
        return next(iter(self.plans))

    def subject(self, arm, seed):
        return f'{self.name}-{arm}-s{seed}'

    def target(self, finalist=None):
        return f'benchmarks/{self.name}-' + ('final' if finalist else 'validation')

    def panel(self, finalist=None):
        if finalist is not None and (self.final is None or not isinstance(finalist, str)
                                     or finalist not in self.plans or finalist == self.control):
            _invalid('Declare a final benchmark and select one non-control arm by name.')
        return [self.control, finalist] if finalist else list(self.plans)

    def additions(self, finalist=None, *, selection=None, saved_panel=None):
        arms = self.panel(finalist)
        subjects = []
        for seed in self.seeds:
            for arm in arms:
                name = self.subject(arm, seed)
                subjects.append(dict(name=name, recipe='recipes/' + name, argument=self.argument))
        stage = 'final' if finalist else 'validation'
        doc = dict(self.final if finalist else self.validation, subjects=subjects,
                   title=f'{self.name} · {stage}', description=f'Paired {stage} panel. Matrix {self.identity}.')
        if self.recovery:
            doc['description'] += ' Compare effective updates across verified checkpoints.'
        if self.analysis:
            groups = ', '.join(self.analysis.get('group_by', []))
            doc['description'] += f" Uncertainty {self.analysis['unit']}" + (f" by {groups}." if groups else ".")
            if 'interval_method' in self.analysis:
                doc['description'] += f" Interval {self.analysis['interval_method']}."
        if finalist:
            doc['description'] += f' Validation runs {selection}.'
            return {self.target(finalist): documents.render_copy(doc)}

        # Only the exact original validation panel selects the old recipe format.
        # A report must still match all files from that generation byte for byte.
        linked = saved_panel is None or saved_panel != documents.render_copy(doc)
        if linked:
            doc['description'] += ' Map comparisons pair each variant with its same-seed control.'
        return {**self._recipes(linked), self.target(): documents.render_copy(doc)}

    def _recipes(self, linked):
        """Render one seed at a time so the byte limit includes comparison metadata."""
        additions = {}
        size = 0
        for arm, (template, explanation) in self.arm_templates.items():
            for seed in self.seeds:
                name = self.subject(arm, seed)
                settings = dict(template['run']['settings'], seed=seed)
                recipe = dict(template, title=name, run=dict(template['run'], settings=settings))
                if linked and arm != self.control:
                    control = self.subject(self.control, seed)
                    recipe['compared_with'] = [dict(recipe='recipes/' + control, explanation=explanation)]
                text = documents.render_copy(recipe)
                size += len(text.encode())
                if size > MAX_TEXT:
                    _invalid('Reduce the design to at most 8 MiB of expanded recipes.')
                additions['recipes/' + name] = text
        return additions


def expand(project, design, *, validation_report=False, settings_reader=None):
    try:
        _validate(design)
        template = _template(project, design['recipe'], settings_reader)
        metric = design['metric']
        validation = _benchmark(project, design['validation'], 'validation', metric)
        final = None
        if 'final' in design:
            final = _benchmark(project, design['final'], 'test', metric)
            if validation['metrics'] != final['metrics']:
                _invalid('Use identical metric definitions for validation and final evaluation.')
            if all(validation['run'].get(k) == final['run'].get(k)
                   for k in ('command', 'inputs', 'settings', 'settings_file', 'env')):
                _invalid('Use distinct evaluator inputs or commands for the two panels.')
        analysis = design.get('uncertainty', {})
        unit = analysis.get('unit', 'fit')
        rows_per_case = 2 * len(design['seeds'])
        for stage, panel in (('validation', validation), ('final', final)):
            if panel is None:
                continue
            count = panel['cases']['count']
            if unit in uncertainty.CROSSED and count < 2:
                _invalid('Crossed uncertainty needs at least two cases on each panel.')
            if unit == 'fit-case' and count > uncertainty.MAX_UNITS:
                _invalid(f'Choose at most {uncertainty.MAX_UNITS:,} cases for fit-case.')
            # Older designs could reserve an oversized final panel. Keep validation readable.
            minimum = count * rows_per_case
            if minimum > study_limits.MAX_ROWS and not (validation_report and stage == 'final'):
                _invalid(f'The {stage} panel needs at least {minimum:,} rows per comparison, '
                         f'above the {study_limits.MAX_ROWS:,} row analysis limit. '
                         f'Use at most {study_limits.MAX_ROWS // rows_per_case:,} cases with these seeds '
                         'and one reading per case, or reduce the number of seeds.')
            if not set(analysis.get('group_by', [])) <= set(panel.get('summary', {}).get('group_by', [])):
                _invalid('Declare all uncertainty groups in summary.group_by on each benchmark.')
        settings, plans, total = _arms(design, template)
        identity = dependencies.fingerprint([design, documents.render_copy(template),
                                             documents.render_copy(validation), documents.render_copy(final)])
        matrix = Matrix(design['name'], metric, design['seeds'], plans, {}, validation, final, design['argument'],
                        identity, total, analysis, design.get('recovery'))
        edits = {arm['name']: arm['settings'] for arm in design['arms']}
        for arm, params in settings.items():
            run = dict(template['run'], settings=params)
            recipe = dict(template, title=arm, derived_from=design['recipe'], run=run)
            explanation = _contrast(matrix, arm, settings, edits) if arm != matrix.control else None
            matrix.arm_templates[arm] = recipe, explanation
        return matrix
    except (ValueError, RecursionError, OverflowError) as exc:
        raise ProjectError(f'Invalid matrix. {exc}', 'invalid') from exc
