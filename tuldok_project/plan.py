"""The rebuild plan: what has to be built, in what order, to have some definitions, and what stands in the way.

Owns docs/plans/definition-first-projects/spec-m4.md. make_plan is a pure
function of the decoded definitions (reference -> document): it follows the
input, environment and subject edges from the targets (a freeze's tasks only
to note one that is missing or on another dataset), but never out of a
blocked step or into a blocked subject recipe, puts what it reaches in
graph.order, gives each step an action from graph.states (with the
environments' states recorded on this machine, spec-m5.md section 5: a ready
environment is not something to set up), explains each blocked
step by its root causes, found over the whole graph (definitions whose own earlier_work.rebuild is no or
needs-work), and adds up the figures the build steps declare in
run.resources. build_plan reads the definitions from a Project's database copy
and the recorded environment states and calls it. Planning checks local
products and source changes without running project commands. A step's estimate is what the estimate
command printed when `estimate` last ran it (spec-m6.md section 7), read from
the database and given only while the definition's text is the one it was
measured for; otherwise null. The totals add up those estimates beside the
declared figures, never mixing the two.
With what was built on this machine (spec-m6.md section 5), a step that is
built has the action built and is not work; one that is out-of-date or failed
is built again, and its reasons say why. build_plan reads those states from
builds.status, which looks at the code root's Git history only when some
product exists. A generate step (spec-d5.md section 3), or an embed step
(docs/plans/training-and-curation/spec-t5.md section 5), to be built on a
machine with no Pumas endpoint set is blocked, says so, and keeps the plan
from being buildable, as an environment that is not ready keeps it from
running; the settings file is read for that only when such a step is to be
built.
"""
from collections import deque
import math
import os

from . import documents, graph, local_inputs, run_limits
from . import local as machine   # make_plan's argument local is the recorded states
from .errors import AdditionalBuildsRequired
from .errors import ProjectError

BUILT_KINDS = ('dataset', 'recipe', 'step', 'benchmark')
ACTIONS = ('build', 'set-up', 'blocked', 'ready', 'built')
RESOURCES = ('gpu', 'cpu_threads', 'memory_gb', 'wall_hours', 'disk_gb')
CAUSE_LIMIT = 5
NO_ENDPOINT = ('No Pumas endpoint is set on this machine, so this dataset cannot be generated here; the owner sets '
               'one, then it can be built.')
NO_ENDPOINT_EMBED = ('No Pumas endpoint is set on this machine, so this dataset cannot be embedded here; the owner '
                     'sets one, then it can be built.')
NO_ENDPOINT_ANNOTATE = ('No Pumas endpoint is set on this machine, so this dataset cannot be annotated here; the owner '
                        'sets one, then it can be built.')
_CAUSE_LABELS = ('no', 'needs-work')


def _kind(reference):
    return documents.KINDS[documents.parse_reference(reference)[0]]


def _run(document):
    run = document.get('run')
    return run if isinstance(run, dict) else {}


def _own_label(document):
    earlier = document.get('earlier_work')
    return earlier if isinstance(earlier, dict) and earlier.get('rebuild') in _CAUSE_LABELS else None


def every_target(definitions):
    """Every dataset, recipe, step and benchmark, sorted by reference."""
    return sorted(reference for reference in definitions if _kind(reference) in BUILT_KINDS)


def _input_targets(edges_from, reference):
    return sorted({edge.to_ref for edge in edges_from.get(reference, ()) if edge.role.startswith('input:')})


def _held(state):
    """True for a state that blocks a definition by itself (graph.states carries it up through inputs)."""
    return state in ('cannot-rebuild', 'needs-work')


def _closure(definitions, edges_from, states, starts, adopted=frozenset()):
    """Every definition reached from starts, starts included (section 2 of spec-m4.md).

    Input and environment edges are followed; a subject edge only when its
    recipe is not blocked. Nothing is followed out of a blocked definition, out
    of a benchmark with no subject to run, nor out of a definition whose
    current product was adopted (it needs nothing it uses: spec-m8.md section 3).
    """
    seen, pending = set(), list(starts)
    while pending:
        reference = pending.pop()
        if reference in seen or reference not in definitions:
            continue
        seen.add(reference)
        if _held(states[reference]) or (reference in adopted and states[reference] == 'built'):
            continue
        if _kind(reference) == 'benchmark' and not _subjects(definitions[reference], states)['run']:
            continue
        for edge in edges_from.get(reference, ()):
            if edge.role == 'environment' or edge.role.startswith('input:'):
                pending.append(edge.to_ref)
            elif edge.role.startswith('subject:') and not _held(states.get(edge.to_ref)):
                pending.append(edge.to_ref)
    return seen


def causes(definitions, edges_from, reference):
    """The root causes of a blocked definition, nearest first (fewest input edges away, then by reference).

    A cause is the definition itself, or anything it reaches through input
    edges, whose own earlier_work.rebuild is no or needs-work. Each is
    {reference, rebuild, reason}.
    """
    distance = {reference: 0}
    queue = deque([reference])
    while queue:
        current = queue.popleft()
        for target in _input_targets(edges_from, current):
            if target in definitions and target not in distance:
                distance[target] = distance[current] + 1
                queue.append(target)
    found = []
    for item in sorted(distance, key=lambda name: (distance[name], name)):
        label = _own_label(definitions[item])
        if label is not None:
            found.append({'reference': item, 'rebuild': label['rebuild'], 'reason': label.get('reason')})
    return found


def _inputs(document):
    """{name: {reference, output}} for the run's inputs, in document order."""
    return {name: {'reference': reference, 'output': output}
            for name, reference, output, _ in documents.run_input_entries(document)}


def _tasks(run):
    """The tasks a freeze step reads (run.annotations), in order; empty for any other run."""
    tasks = run.get('annotations') if run.get('step') in ('freeze', 'annotate') else None
    return [task for task in (tasks if isinstance(tasks, list) else ()) if isinstance(task, str)]


def _task_notes(definitions, reference, document):
    """Notes on a freeze's tasks that do not exist or are on another dataset than its input (spec-d4.md section 6).

    The plan follows a step's annotations edges only this far: a task is
    never a step. Such a freeze fails before it runs.
    """
    used = _inputs(document).get('records', {}).get('reference')
    verb = 'freezes by' if _run(document).get('step') == 'freeze' else 'annotates for'
    notes = []
    for task in _tasks(_run(document)):
        target = definitions.get(task)
        if target is None:
            notes.append(f'{reference} {verb} {task}, which does not exist; it fails when built.')
        elif target.get('dataset') != used:
            notes.append(f'{reference} {verb} {task}, which annotates {target.get("dataset")}, not its input '
                         f'{used}; it fails when built.')
    return notes


def _resources(document):
    declared = _run(document).get('resources')
    declared = declared if isinstance(declared, dict) else {}
    resources = {name: declared.get(name) for name in RESOURCES}
    if run_limits.CHECKPOINT_MARGIN in declared:
        resources[run_limits.CHECKPOINT_MARGIN] = declared[run_limits.CHECKPOINT_MARGIN]
    return resources


def _subjects(document, states):
    """{run, skipped} for a benchmark: a subject is skipped when its recipe is blocked."""
    run, skipped = [], []
    subjects = document.get('subjects')
    for subject in subjects if isinstance(subjects, list) else ():
        if not isinstance(subject, dict) or not isinstance(subject.get('name'), str):
            continue
        recipe = subject.get('recipe')
        if isinstance(recipe, str) and _held(states.get(recipe)):
            skipped.append({'name': subject['name'], 'recipe': recipe,
                            'reason': f'its recipe {recipe} is blocked'})
        else:
            run.append(subject['name'])
    return {'run': run, 'skipped': skipped}


def _action(kind, state):
    if kind == 'environment':
        return 'ready' if state == 'ready' else 'set-up'  # not-set-up, or failing its last check
    if state in ('not-built', 'out-of-date', 'failed', 'running'):
        return 'build'  # a running step is refused by builds.execute, never started twice
    if state == 'built':
        return 'built'
    if state in ('cannot-rebuild', 'needs-work'):
        return 'blocked'
    return None


def _total(steps, field):
    """(sum of the declared figure over build steps, how many build steps declare none)."""
    declared = [step['resources'][field] for step in steps if step['action'] == 'build']
    numbers = [value for value in declared if isinstance(value, (int, float)) and not isinstance(value, bool)]
    return round(math.fsum(numbers), 6), len(declared) - len(numbers)


def _estimated(steps, field, scale):
    """(sum of the estimated field over build steps that have one, divided by scale; how many have one)."""
    values = [step['estimate'][field] for step in steps
              if step['action'] == 'build' and step['estimate'] and step['estimate'].get(field) is not None]
    return math.fsum(values) / scale, len(values)


def make_plan(definitions, targets, *, every=False, eligible=False, local=None, built=None, estimates=None,
              endpoint=False):
    """The plan for targets over {reference: document}, as section 3 and 4 of spec-m4.md describe it.

    local is graph.states' mapping of references to the state recorded on
    this machine; without it every environment is not-set-up and nothing is
    built. built is builds.status' mapping of reference to {causes, scratch};
    each step's reasons are its causes (why it is out of date, failed or
    running) and scratch says whether its current product is a scratch one.
    estimates is builds.stored_estimates' mapping of reference to the
    current estimate ({disk_bytes, wall_seconds, items, measured_at}).
    endpoint says whether this machine has a Pumas endpoint set, or is a
    function answering that, asked only when a generate step would be built
    (so that a plan with none reads no settings file); without one such a
    step is blocked by itself (rebuild 'endpoint').

    every adds every dataset, recipe, step and benchmark to the targets. A
    chart target is replaced by its benchmark, an annotation task by its
    dataset (spec-d4.md section 1); a model target adds nothing
    and a note saying so. Raises ValueError naming any target that is not a
    definition.
    """
    if eligible and (every or targets):
        raise ValueError('Choose eligible targets alone.')
    asked = list(targets) + (every_target(definitions) if every or eligible else [])
    unknown = [reference for reference in asked if reference not in definitions]
    if unknown:
        raise ValueError('There is no definition ' + ', '.join(unknown) + '.')
    edges_from = {}
    for edge in graph.edges(definitions):
        edges_from.setdefault(edge.from_ref, []).append(edge)
    resolved, notes = [], []
    for reference in asked:
        kind = _kind(reference)
        if kind == 'chart':
            benchmark = definitions[reference].get('benchmark')
            notes.append(f'{reference} is drawn from {benchmark}, which is planned in its place.')
            reference = benchmark
        elif kind == 'annotation':
            dataset = definitions[reference].get('dataset')
            notes.append(f'{reference} annotates the records of {dataset}, which is planned in its place.')
            reference = dataset
        elif kind == 'model':
            notes.append(f'{reference} is a model; a model is not built, only the recipes that train it.')
        if reference not in resolved:
            resolved.append(reference)
    states = graph.states(definitions, local)
    adopted = {reference for reference, entry in (built or {}).items() if entry.get('adopted')}
    members = _closure(definitions, edges_from, states,
                       [reference for reference in resolved if _kind(reference) != 'model'], adopted)
    members = {reference for reference in members if _kind(reference) not in ('model', 'chart', 'annotation')}
    ordered = graph.order({reference: definitions[reference] for reference in members})
    actions = {reference: _action(_kind(reference), states[reference]) for reference in ordered}

    asked = {}

    def has_endpoint():
        if 'set' not in asked:
            asked['set'] = bool(endpoint() if callable(endpoint) else endpoint)
        return asked['set']

    steps = []
    for number, reference in enumerate(ordered, 1):
        document, kind = definitions[reference], _kind(reference)
        run = _run(document)
        action = actions[reference]
        provided = run.get('step') if isinstance(run.get('step'), str) else None
        step = {'number': number, 'reference': reference, 'kind': kind, 'title': document.get('title'),
                'state': states[reference], 'action': action,
                'command': ['tuldok', provided] if provided else run.get('command'),
                'environment': None if provided else run.get('environment'),
                'step': provided, 'annotations': _tasks(run),
                'inputs': _inputs(document), 'resources': _resources(document),
                'estimate': (estimates or {}).get(reference),
                'blocked_by': [], 'blocked_by_more': 0,
                'reasons': list((built or {}).get(reference, {}).get('causes', [])),
                'scratch': bool((built or {}).get(reference, {}).get('scratch', False)),
                'adopted': reference in adopted}
        if run.get('local_inputs'):
            step['local_inputs'] = dict(run['local_inputs'])
        if kind == 'environment':
            step['requirements'] = {key: document.get(key) for key in ('python', 'device', 'packages')}
        if kind == 'benchmark':
            step['subjects'] = _subjects(document, states)
            if action == 'build' and not step['subjects']['run']:
                # Nothing would run: blocked, though by no cause of its own.
                step['action'] = action = actions[reference] = 'blocked'
            # Describe the exact work the worker will request approval for.
            current = (built or {}).get(reference, {}).get('subjects') or {}
            if action == 'build' and any(current.get(name, {}).get('state') == 'built' and current[name].get('scratch')
                                         for name in step['subjects']['run']):
                step['subjects']['reuses_scratch'] = True
            step['subjects']['run'] = [name for name in step['subjects']['run']
                                       if action == 'build' and current.get(name, {}).get('state') != 'built']
        if provided in ('freeze', 'annotate'):
            notes.extend(_task_notes(definitions, reference, document))
        if provided == 'freeze':
            settings = run.get('settings') or {}
            if isinstance(settings.get('image_links'), list):
                notes.append(f"{reference} keeps {len(settings['image_links'])} reviewed image pairs together. "
                             'Both files of each pair must still be present, including excluded images.')
            if settings.get('image_pixels') is False:
                notes.append(f'{reference} skips image pixel checks. Re-encoded copies can cross splits.')
            else:
                notes.append(f'{reference} compares oriented RGB pixels when splitting image records. '
                             'Use still images up to 25 MiB and 40 megapixels.')
            if fields := settings.get('group_by'):
                notes.append(f"{reference} keeps identical content and sources linked by {', '.join(fields)} "
                             'together. It checks all input records, including those outside the selection.')
            if clock := settings.get('temporal'):
                interval = f"[{clock['start']}, {clock['end']}) in {clock['unit']} ticks, gap {clock['gap']}"
                if 'source' in clock:
                    notes.append(f"{reference} groups overlapping or close windows by {clock['source']} using "
                                 f'{interval}. Separated windows can share a source across splits. '
                                 'Use group_by for a whole-source holdout.')
                else:
                    validation = f"validation from {clock['validation_from']}, " if 'validation_from' in clock else ''
                    notes.append(f"{reference} uses chronological splits with {interval}, {validation}"
                                 f"test from {clock['test_from']}. Windows crossing a cutoff or gap are omitted "
                                 'and listed in split-exclusions.jsonl. Check that all sources use the same clock.')
                if not fields:
                    notes.append(f'{reference} checks exact content. Source independence is unknown without group_by.')
            elif not fields:
                notes.append(f'{reference} preserves existing splits, including those of excluded copies. '
                             'Assigned records or transcripts beside files can require checking the entire input.')
                if sum(weight > 0 for weight in settings.get('shares', {}).values()) > 1:
                    notes.append(f'{reference} groups exact duplicates. Source independence is unknown. '
                                 'Set group_by to keep related records together.')
        if provided == 'import':
            settings = run.get('settings') or {}
            source = settings.get('source') if isinstance(settings, dict) else None
            if isinstance(source, str) and source.startswith('/'):
                notes.append(f'{reference} requires an external directory on this machine: {source}. '
                             'Verify its contents before running. Git does not track this input.')
        asks_pumas = provided in ('generate', 'embed') or (provided == 'annotate' and 'command' not in (document.get('run') or {}))
        if asks_pumas and action == 'build' and not has_endpoint():
            step['action'] = action = actions[reference] = 'blocked'
            reason, done = {'generate': (NO_ENDPOINT, 'generated'), 'embed': (NO_ENDPOINT_EMBED, 'embedded'),
                            'annotate': (NO_ENDPOINT_ANNOTATE, 'annotated')}[provided]
            step['blocked_by'] = [{'reference': reference, 'rebuild': 'endpoint', 'reason': reason}]
            notes.append(f'{reference} is {done} through a Pumas endpoint, and none is set on this machine.')
            steps.append(step)
            continue
        if action == 'build':
            step['limits'] = run_limits.for_run(step['resources'])
        elif action == 'blocked':
            found = causes(definitions, edges_from, reference)
            step['blocked_by'] = found[:CAUSE_LIMIT]
            step['blocked_by_more'] = max(0, len(found) - CAUSE_LIMIT)
        steps.append(step)

    blocked = {step['reference'] for step in steps if step['action'] == 'blocked'}
    if eligible:
        # A missing endpoint can block a transitive input without changing the
        # consumer's recorded state. Follow exactly the edges a build would use.
        omitted = {ref for ref in resolved if ref in blocked or (
            blocked and not blocked.isdisjoint(_closure(definitions, edges_from, states, [ref], adopted)))}
        selected = [ref for ref in resolved if ref not in omitted]
        made = make_plan(definitions, selected, local=local, built=built, estimates=estimates,
                         endpoint=has_endpoint)
        if omitted:
            made['notes'].insert(0, f'Excluded {len(omitted)} blocked targets and dependents. '
                                 'Review the full plan for causes. ' + ', '.join(sorted(omitted)))
        return made
    # A generate held by the missing endpoint stops the build wherever it stands, as a target or not.
    held = [step['reference'] for step in steps if step['reference'] not in resolved
            and any(cause['rebuild'] == 'endpoint' for cause in step['blocked_by'])]
    disk_gb, disk_unknown = _total(steps, 'disk_gb')
    wall_hours, wall_unknown = _total(steps, 'wall_hours')
    estimated_disk_gb, estimated_disk_steps = _estimated(steps, 'disk_bytes', 1000 ** 3)
    estimated_wall_hours, estimated_wall_steps = _estimated(steps, 'wall_seconds', 3600)
    return {'targets': resolved, 'every': every,
            'buildable': not any(reference in blocked for reference in resolved) and not held,
            'blocked_targets': [reference for reference in resolved if reference in blocked] + held,
            'counts': {action: sum(step['action'] == action for step in steps) for action in ACTIONS},
            'gpu_steps': sum(step['action'] == 'build' and step['resources']['gpu'] is True for step in steps),
            'disk_gb': disk_gb, 'disk_unknown': disk_unknown,
            'wall_hours': wall_hours, 'wall_unknown': wall_unknown,
            'estimated_disk_gb': estimated_disk_gb, 'estimated_disk_steps': estimated_disk_steps,
            'estimated_wall_hours': estimated_wall_hours, 'estimated_wall_steps': estimated_wall_steps,
            'notes': notes, 'steps': steps}


class ReviewedPlan(dict):
    """The public plan plus private approval facts for direct in-process execution."""

    def __init__(self, inspection, made):
        from . import build_requests
        super().__init__(made)
        self.input_bindings = local_inputs.bindings(made['steps'])
        names = sorted({name for name, _ in local_inputs.needed(self.input_bindings)})
        if names:
            args = ' '.join(f'--env {name}=PATH' for name in names)
            self['request_problem'] = (
                f'The workspace worker has no path to the private data. After review, use {args} with '
                'tu build or tu resume --build on the local machine. Supply absolute paths.')
        self.working_sources = {}
        working_files = inspection.working_env is not None
        if working_files:
            self['scratch'] = True
            for step in made['steps']:
                if run_limits.CHECKPOINT_MARGIN in step.get('limits', {}):
                    raise ProjectError('Scheduled checkpoint stops require a committed recipe. '
                                       'Commit the changes and build without working files.', 'invalid')
                if step['action'] == 'build' and step['command'] and not step['step']:
                    ref = step.get('recipe', step['reference'])
                    self.working_sources[ref] = inspection.working_inputs(ref)
        self.review = build_requests.covers(inspection.project, self, made['targets'], every=made['every'],
                                            scratch=working_files, planning=True, inspection=inspection)
        # Retain the reviewed benchmark producers for a local build result.
        # These IDs do not extend approval or change the public plan.
        self.reused_subjects = {}
        for step in made['steps']:
            if step['kind'] == 'benchmark' and step['action'] == 'built':
                ref = step['reference']
                subjects = inspection.reproduction.get(ref, {}).get('subjects') or {}
                self.reused_subjects[ref] = [s['run_id'] for s in subjects.values() if s['state'] == 'built']


def build_plan(project, targets, *, every=False, eligible=False, recover=False, working_files=False,
               extra_env=None, targets_only=False, continuation=None):
    """Review the selected products. A working-file plan also binds the commands it would start."""
    from . import builds
    require_build_mode(recover=recover, scratch=working_files)
    if continuation is not None and (every or eligible or recover or working_files or extra_env or len(targets) != 1
                                     or not targets[0].startswith('recipes/')):
        raise ProjectError('Choose one committed recipe without overrides for continuation.', 'invalid')
    parent_commit = None
    if continuation is not None:
        from .continuation import bind, parent_checkpoint
        # A builder may have disappeared since the attempt was last displayed.
        builds.reap_orphans(project._connection, project.schema)
        selected = parent_checkpoint(project, targets[0], continuation)
        parent_commit = continuation.get('parent_commit')
    inspection = builds.Inspection(project, working_env=dict(extra_env or {}) if working_files else None,
                                   parent_commit=parent_commit)
    made, _, _ = _plans(project, targets, every=every, eligible=eligible, recover=recover, inspection=inspection)
    if continuation is not None:
        bind(inspection, made, continuation, selected)
    if targets_only:
        require_targets_only(made.review, targets)
    return made


def _plans(project, targets, *, every=False, eligible=False, recover=False, validation=(), inspection=None):
    """Inspect once. A recovery receipt may need a second graph over a subset of the same targets."""
    from . import builds
    if eligible and (every or targets):
        raise ProjectError('Choose eligible targets alone.', 'invalid')
    inspection = inspection or builds.Inspection(project)
    definitions = inspection.definitions
    for reference in targets:
        if documents.parse_reference(reference) is None:
            raise ProjectError(f'{reference!r} is not a reference such as datasets/<name>.', 'not-found',
                               references=[reference])
        if reference not in definitions:
            raise ProjectError(f'There is no definition {reference}.', 'not-found', references=[reference])
    if recover and (every or eligible or not targets or any(_kind(ref) not in ('benchmark', 'step') for ref in targets)):
        raise ProjectError('Choose explicit step or benchmark targets for committed recovery.', 'invalid')
    if any(reference.startswith('sweeps/') for reference in targets):   # a sweep is planned alone (spec-t7.md)
        from . import sweeps
        made = sweeps.plan(project, list(targets), every=every, inspection=inspection)
        subset = None
    else:
        made, subset = command_plans(inspection, targets, every=every, eligible=eligible,
                                     recover=recover, validation=validation)
    return ReviewedPlan(inspection, made), subset, inspection


def command_plans(inspection, targets, *, every=False, eligible=False, recover=False, validation=()):
    """Resolve the command graph before a sweep or an ordinary build binds its one approval."""
    from . import builds, environments
    project, definitions = inspection.project, inspection.definitions
    requested = every_target(definitions) if every or eligible else targets
    built = builds.status(project, reproduction_targets=requested, recover=recover, inspection=inspection)
    if inspection.parent_commit:
        target, = targets
        if built.get(target, {}).get('state') == 'built':
            # This explicit attempt can coexist with the current product.
            built = {**built, target: dict(built[target], state='out-of-date',
                                          causes=['the selected checkpoint needs a separate attempt'])}
    local = {**environments.recorded_states(project._connection, project.schema),
             **{reference: entry['state'] for reference, entry in built.items()}}
    estimates = builds.stored_estimates(project, built=built, targets=requested, inspection=inspection)

    def project_targets(selected):
        return make_plan(definitions, selected, every=every, eligible=eligible, local=local, built=built,
                         estimates=estimates, endpoint=lambda: machine.pumas_endpoint() is not None)

    made = project_targets(targets)
    subset = project_targets(validation) if validation and validation != targets else made
    if inspection.from_plans:
        made['notes'].append('Historical comparison only. Current products remain selected for builds.')
    elif recover:
        made['recover'] = True
        made['notes'].append('Rebuild from committed code, including scratch and adopted dependencies. '
                             'Previous runs stay in the history. Blocked subjects need their original sources.')
    return made, subset


def require_build_mode(*, recover, scratch):
    if recover and scratch:
        raise ProjectError('Recovery requires a committed build.', 'invalid')


def require_targets_only(covered, targets, *, request_id=None):
    """Restrict the existing approval coverage, including on a lost-reply retry."""
    if not targets or covered['every']:
        raise ProjectError('Name explicit build targets for targets_only. Omit all and eligible.', 'invalid')
    allowed = set(targets)
    extra = [step['reference'] for step in covered['steps'] if step['reference'] not in allowed]
    if extra:
        if request_id:
            raise ProjectError(f'Existing request {request_id} includes other jobs. Inspect that request.',
                               'conflict', references=[request_id])
        raise AdditionalBuildsRequired('Additional builds required: ' + ', '.join(extra) +
                                       '. Use a profile with those products ready or review a wider plan separately.',
                                       'blocked', references=extra)


def require_unblocked(made):
    blocked = made['blocked_targets']
    if blocked:
        raise ProjectError('These targets cannot be built: ' + ', '.join(blocked)
                           + '. See plan for why.', 'blocked', references=blocked)


def review(project, targets, *, every=False, eligible=False, recover=False, working_files=False, runtime=None,
           expected=None, extra_env=None, targets_only=False, continuation=None):
    """Prepare the same decision for local and served callers. Advisory notes never authorize work."""
    made = build_plan(project, targets, every=every, eligible=eligible, recover=recover,
                      working_files=working_files, extra_env=extra_env, targets_only=targets_only,
                      continuation=continuation)
    return _finish_review(project, made, runtime, expected=expected)


def review_comparison(inspection, validation, final, *, runtime=None):
    """Only the selected union gets a review. The subset supplies no execution authority."""
    project = inspection.project
    made, subset, inspection = _plans(project, validation + final, recover=True, validation=validation,
                                      inspection=inspection)
    require_unblocked(subset)
    require_unblocked(made)
    if inspection.from_plans:
        for step in made['steps']:
            if step['kind'] != 'environment' and step['action'] != 'built':
                reason = next(iter(step['reasons']), 'Check the selected plans and their inputs.')
                raise ProjectError(f"Cannot verify historical {step['reference']}. {reason[:1].upper() + reason[1:]}",
                                   'stale')
        # No public review identifier or direct execution authority for historical products.
        made.pop('request_problem', None)
        return made, subset, inspection
    return _finish_review(project, made, runtime), subset, inspection


def _finish_review(project, made, runtime, *, expected=None):
    from . import build_requests
    made['review'] = build_requests.review_id(project, made, expected=expected)
    if runtime:
        # This explicit local binding belongs only to the direct executor.
        made.interpreters = {runtime['reference']: runtime['interpreter']}
    return add_advice(project, made)


def _pending_launches(steps):
    """Keep command multiplicity and the matching resource declaration together."""
    for step in steps:
        if step['action'] != 'build':
            continue
        if step['kind'] == 'sweep':
            yield step, step['trial_resources'], step['trials']
        elif step['kind'] == 'benchmark':
            count = len(step['subjects']['run'])
            if count:
                yield step, step['resources'], count
        else:
            yield step, step['resources'], 1


def launch_totals(steps):
    """Declared per-command limits across pending work. A sweep may run fewer trials."""
    launches = disk_unknown = wall_unknown = 0
    disks, hours = [], []
    for _, resources, count in _pending_launches(steps):
        launches += count
        if resources['disk_gb'] is None:
            disk_unknown += count
        else:
            disks.append(resources['disk_gb'] * count)
        if resources['wall_hours'] is None:
            wall_unknown += count
        else:
            hours.append(resources['wall_hours'] * count)
    return dict(launches=launches, disk_gb=math.fsum(disks), disk_unknown=disk_unknown,
                wall_hours=math.fsum(hours), wall_unknown=wall_unknown)


def launch_summary(steps):
    """Explain expanded workloads without changing the stored per-definition totals."""
    # A request preview can omit the trial or subject detail needed for a total.
    # A sweep's own time budget cannot stand in for a per-trial limit.
    for step in steps:
        if step['action'] != 'build':
            continue
        if ((step['kind'] == 'sweep' and (step.get('trials') is None or step.get('trial_resources') is None))
                or (step['kind'] == 'benchmark' and (step.get('subjects') or {}).get('run') is None)):
            return 'Combined launch limits are unavailable without the trial or evaluation details.'
    if not any((count > 1 or step['kind'] == 'sweep') and
               (resources['wall_hours'] is not None or resources['disk_gb'] is not None)
               for step, resources, count in _pending_launches(steps)):
        return ''
    totals = launch_totals(steps)
    count = totals['launches']
    figures = []
    for label, key, missing in [('GB', 'disk_gb', 'disk_unknown'), ('run hours', 'wall_hours', 'wall_unknown')]:
        unknown = totals[missing]
        if unknown < count:
            suffix = f' ({unknown} undeclared)' if unknown else ''
            figures.append(f'{totals[key]:.6g} {label}{suffix}')
    if not figures:
        return ''
    return (f"Declared limits across up to {count} launches sum to " + ' and '.join(figures)
            + '. Actual usage and elapsed time depend on reuse, stopping and parallelism.')


def _cpu_advice(steps):
    """Compare each pending launch with the planner's affinity, even for serial execution."""
    try:
        available = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return None
    launches = peak = 0
    for step, resources, count in _pending_launches(steps):
        threads = resources.get('cpu_threads')
        if count and threads and threads > available:
            launches += count
            if threads > peak:
                peak, reference = threads, step['reference']
    if launches:
        return (f"Check CPU affinity for {launches} planned {'launch' if launches == 1 else 'launches'}. "
                f"This process can use {available} logical CPU{'s' if available != 1 else ''} at once. "
                f"{reference} requests {peak} CPU threads. Excess threads can slow execution. "
                "Changing thread counts can affect numerical results.")


def _storage_advice(steps, free):
    """Compare pending work with live capacity, without changing per-step totals or approval."""
    budget = unknown = evaluations = 0
    sweep = False
    for step, resources, launches in _pending_launches(steps):
        if step['kind'] == 'benchmark':
            evaluations += launches
        elif step['kind'] == 'sweep':
            sweep = True
        # Only explicit limits are budgets. An estimator runs once for the whole definition.
        declared = step['limits']['disk_bytes'] * launches if resources['disk_gb'] is not None else None
        estimate = (step['estimate'] or {}).get('disk_bytes')
        if declared is None and estimate is None:
            unknown += 1
        else:
            budget += max(declared or 0, math.ceil(estimate or 0))

    parts = ['Free space on the product disk is unknown. Check it before requesting work.'
             if free is None else f'Product disk has {free / run_limits.GB:.3g} GB free now.']
    if budget:
        parts.append(f'Allow {budget / run_limits.GB:.4g} GB for steps with disk figures. '
                     'Each uses the higher of its combined run limits and its output estimate.')
    if evaluations > 1:
        parts.append(f'Benchmark limits apply separately to {evaluations} pending evaluations.')
    if sweep:
        parts.append('Sweep limits apply per trial up to the trial cap. Reuse or early stopping may reduce storage.')
    if unknown:
        parts.append(f'{unknown} build {"step has" if unknown == 1 else "steps have"} no disk budget or estimate.')
    if free is not None and budget > free:
        gap = budget - free
        amount = '1 byte' if gap == 1 else f'{gap:,} bytes'
        if gap >= 1_000_000:
            amount = f'{gap / run_limits.GB:.3g} GB'
        parts.append(f'This budget exceeds free space by {amount}. '
                     'Free up space or reduce the planned work before running.')
    elif free == 0:
        parts.append('Free up space before running.')
    return ' '.join(parts)


def reuses_exploratory_work(made):
    # Scratch and adoption describe the current products. A recovery build
    # can replace them. A partial evaluation may retain a scratch subject.
    return any((step['action'] == 'built' and (step.get('scratch') or step.get('adopted')))
               or step.get('subjects', {}).get('reuses_scratch') for step in made['steps'])


def add_advice(project, made):
    """Explain a fresh plan without generating another approval token."""
    if made['counts']['build']:
        if made.get('gpu_steps'):
            from . import gpu_guard
            made['notes'].append(gpu_guard.advice(made.review.get('gpu_policy')))
        free = machine.free_bytes(machine.home(project.project_id))
        made['notes'].insert(0, _storage_advice(made['steps'], free))
        if summary := launch_summary(made['steps']):
            made['notes'].insert(1, summary)
        if cpu := _cpu_advice(made['steps']):
            made['notes'].append(cpu)
        if not made.get('scratch'):
            made['notes'].append('Each launch requires a clean, approved checkout. Running custom steps and '
                                 'recipes with explicit sources can finish across unrelated edits. Use a separate '
                                 'Git worktree to keep the remaining plan runnable.')
    if made.get('scratch'):
        made['notes'].append('Using working files, including uncommitted changes. Avoid editing them during this run.')
    if reuses_exploratory_work(made):
        made['notes'].append('Reusing exploratory work. To rebuild from committed inputs, select a step or '
                             'benchmark and plan with recover enabled (CLI --recover).')
    return made
