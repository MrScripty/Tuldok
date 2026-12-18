"""Public local Python interface for trusted research scripts. See docs/agent-quickstart.md."""
import json
from pathlib import Path
import sys
from typing import Callable, TypedDict

from . import dependencies, documents, folder, snapshot, store

Error = store.ProjectError
VERSION = 1


def initialize(directory, name, *, code_root='..'):
    """Make a new manifest. A project subdirectory defaults to using its parent as code root."""
    try:
        return folder.create(directory, name, code_root)
    except (ValueError, OSError) as exc:
        raise Error(str(exc), 'invalid') from exc


def script(directory, name, command, *, outputs, sources=(), inputs=None, environment='cpu',
           packages=None, python=None, seconds=None, title=None, dsn=None):
    """Save a new CPU step without running it. Use a new name for each variant.

    Pass a python argument array, outputs mapping names to relative paths, and
    optional inputs mapping names to (reference, output name) pairs. Supply
    exact package versions to define an environment on first use.
    """
    if not documents.is_name(name) or not documents.is_name(environment):
        raise Error('Use a short lowercase step and environment name.', 'invalid')
    if (not isinstance(command, (list, tuple)) or not command or command[0] != 'python'
            or not all(isinstance(word, str) for word in command)):
        raise Error('Supply an argument array beginning with python.', 'invalid')
    if any(word.partition('=')[-1].startswith('/') or word.startswith('/') for word in command):
        raise Error('Keep absolute paths local. Use named inputs or a checked local data adapter.', 'invalid')
    if not isinstance(outputs, dict) or not outputs or isinstance(sources, str):
        raise Error('Declare named outputs and supply sources as a sequence of paths.', 'invalid')
    if seconds is not None and (type(seconds) is not int or seconds < 1):
        raise Error('Use a positive integer for the wall limit in seconds.', 'invalid')
    links = {}
    for key, pair in (inputs or {}).items():
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise Error('Each input needs a reference and an output name.', 'invalid')
        links[key] = {'from': pair[0], 'output': pair[1]}
    root = Path(directory).absolute()
    if not (root / folder.PROJECT_FILE).exists():
        if not packages:
            raise Error('Supply package versions for the new CPU environment.', 'invalid')
        initialize(root, root.name)
    runtime = 'environments/' + environment
    target = 'steps/' + name
    with store.open_project(root, dsn=dsn) as project:
        additions = {}
        try:
            existing = project.definition_record(runtime)['document']
        except Error as exc:
            if exc.code != 'not-found':
                raise
            if not packages:
                raise Error(f'Declare packages for {runtime} or select an existing environment.', 'invalid') from exc
            existing = {'format': documents.DEFINITION_FORMAT, 'kind': 'environment', 'title': environment,
                        'python': python or f'{sys.version_info.major}.{sys.version_info.minor}',
                        'device': 'cpu', 'packages': packages}
            additions[runtime] = existing
        if (existing['device'] != 'cpu' or (packages is not None and packages != existing['packages'])
                or (python is not None and python != existing['python'])):
            raise Error(f'{runtime} differs. Select another environment or review its definition.', 'conflict')
        code = root / project._state()['code_root']
        try:
            paths = list(dict.fromkeys([*dependencies.command_files(command, str(code)), *sources]))
        except snapshot.SnapshotError as exc:
            raise Error(str(exc), exc.code) from exc
        resources = {'cpu_threads': 1}
        if seconds is not None:
            resources['wall_hours'] = seconds / 3600
        run = {'command': list(command), 'environment': runtime, 'resources': resources,
               'env': {'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'},
               'outputs': {key: {'path': path, 'role': 'file'} for key, path in outputs.items()}}
        if paths:
            run['sources'] = paths
        if links:
            run['inputs'] = links
        additions[target] = {'format': documents.DEFINITION_FORMAT, 'kind': 'step', 'title': title or name, 'run': run}
        project.create_definitions({ref: json.dumps(doc, indent=2) + '\n' for ref, doc in additions.items()})
        saved = project.save()
    return {'target': target, 'environment': runtime, 'definition': additions[target], 'saved': saved,
            'notes': ['Review imports, data checks and package pins. Only literal entry points are inferred.',
                      'Connect the local interpreter, commit sources and definitions, then plan before building.']}


class TrialReview(TypedDict):
    target: str
    plan: dict
    sources: list[str]
    variables: list[str]
    interpreter: str
    python: str
    packages: dict[str, str]
    outputs: dict[str, dict[str, str]]
    seconds: int
    disk_gb: int
    scratch: bool


class TrialLog(TypedDict):
    text: str
    offset: int
    size: int | None
    skipped: int


class TrialResult(TypedDict):
    target: str
    state: str
    run: str | None
    seconds: float | None
    problem: str | None
    outputs: dict[str, str]
    stdout: TrialLog | None
    stderr: TrialLog | None


def trial(directory, name, command, *, outputs, confirm: Callable[[TrialReview], bool], interpreter=None,
          use=(), sources=(), inputs=None, environment='cpu', seconds=60, extra_env=None, dsn=None,
          on_event=None) -> TrialResult:
    """Save a new local step, then run it as exploratory work only after confirm(review) returns True.

    Supply an absolute trusted interpreter and installed package names on first use.
    Reuse an existing connection by omitting both. Never commits or replaces a step.
    """
    from . import environments, trials
    if not callable(confirm) or type(seconds) is not int or seconds < 1:
        raise Error('Provide an approval callback and a positive integer wall limit in seconds.', 'invalid')
    variables = dict(extra_env or {})
    if any(not isinstance(k, str) or not k or '=' in k or '\0' in k or not isinstance(v, str) or '\0' in v
           for k, v in variables.items()):
        raise Error('Pass environment variables as names mapped to text.', 'invalid')
    python, packages = environments.installed_cpu(interpreter, use) if use else (None, None)
    step = script(directory, name, command, outputs=outputs, sources=sources, inputs=inputs, environment=environment,
                  packages=packages, python=python, seconds=seconds, dsn=dsn)
    return trials.execute(directory, step, interpreter=interpreter, variables=variables, confirm=confirm,
                          dsn=dsn, on_event=on_event)


def capabilities():
    """Return the shared operation schemas, request states and common recovery actions."""
    from copy import deepcopy
    from . import launcher, operations
    return {'version': VERSION, 'request_states': list(operations.REQUEST_STATES),
            'local_trial': {'states': ['declined', *launcher.STATES], 'review_keys': list(TrialReview.__annotations__),
                            'result_keys': list(TrialResult.__annotations__), 'log_keys': list(TrialLog.__annotations__)},
            'operations': {op.name: {'summary': op.summary, 'requires': op.who, 'mutation': op.mutation,
                                     'arguments': deepcopy(op.arguments), 'result_keys': list(op.result)}
                           for op in operations.OPERATIONS},
            'remedies': {'blocked': 'Inspect blocked_by on each step of the plan.',
                         'stale': 'Plan again and review changed inputs before asking for new work.',
                         'conflict': 'Compare pending edits or inspect the request in references before retrying.',
                         'nothing-to-build': 'Read products and assessment. Check for exploratory reuse.',
                         'forbidden': 'Ask the owner to review the operation and your access.',
                         'busy': 'Wait for the open operation to finish. Retry submissions with the same key.',
                         'invalid': 'Check problems and the operation argument schema.'}}


class Project:
    """Local script session for a trusted profile. Never starts a worker or assumes owner approval.

    Use authenticated project.* tools for delegated access on another user's workspace.
    A local program already has the operating system user's filesystem and database access.
    """
    def __init__(self, directory, *, request=False, cancel=False, edit=False, dsn=None):
        from .service import Service
        scopes = ['inspect']
        for granted, scope in ((request, 'execute'), (cancel, 'cancel'), (edit, 'edit')):
            if granted:
                scopes.append(scope)
        self._actor = {'kind': 'agent', 'actor_id': 'local-python-v1', 'label': 'Local Python v1', 'scopes': scopes}
        self._service = Service(directory, dsn=dsn)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._service.close()

    def call(self, operation, **arguments):
        """Use a folder operation's bare name and arguments as returned by capabilities()."""
        return self._service.call(operation, arguments, self._actor)

    def plan(self, *targets, recover=False):
        return self.call('plan', targets=list(targets), recover=recover)

    def evidence(self, validation, *, final=()):
        return self.call('evidence', validation=list(validation), final=list(final))

    def handoff(self, validation, *, final=(), variables=()):
        return self.call('handoff', validation=list(validation), final=list(final),
                         variables=list(variables))['markdown']

    def resume(self, receipt, *, include_final=False):
        text = receipt if isinstance(receipt, str) else json.dumps(receipt)
        return self.call('resume', receipt=text, include_final=include_final)

    def submit(self, plan, *, key):
        """Use the same key and plan after a lost reply. Always awaits owner approval on first receipt."""
        return self.call('request_build', targets=plan['targets'], recover=plan.get('recover', False),
                         review=plan['review'], client_key=key)

    def status(self, request):
        return self.call('build_request', request=request)

    def wait(self, request, *, seconds=20):
        """Wait up to 1–120 seconds for a full request ID. Check ended before treating it as final."""
        return self.call('wait_build', request=request, seconds=seconds)

    def cancel(self, request):
        return self.call('cancel_build', request=request)

    def table(self, run, output, *, compare=None, **selection):
        """Preview a named CSV or pair exact classification labels using explicit column names."""
        if compare is not None:
            selection['compare'] = compare
        return self.call('output_table', run=run, output=output, **selection)

    def case_note(self, run, output, *, compare, case, reasoning, limitation, next_experiment):
        """Return a reviewable validation note. The case ID and author text will travel with it."""
        return self.call('case_note', run=run, output=output, compare=compare, case=case, reasoning=reasoning,
                         limitation=limitation, next_experiment=next_experiment)['markdown']

    def case_followup(self, markdown, *, outcome, evidence, limitation, next_experiment):
        """Return the expanded note for review. Cited evidence is author text and remains unchecked."""
        return self.call('case_followup', receipt=markdown, outcome=outcome, evidence=evidence,
                         limitation=limitation, next_experiment=next_experiment)['markdown']

    def saved_case(self, *, check=None):
        """Read the saved case without inspecting products. Pass its checksum to verify the same decision locally."""
        return self.call('saved_case', **({} if check is None else {'check': check}))

    def open_case_note(self, markdown):
        """Return the saved decision and, only on a matching replay, the local case table."""
        return self.call('open_case_note', receipt=markdown)

    def case_variant(self, markdown, reference, *, question, command, review=None):
        """Preview a variant. Pass the returned review to stage the exact proposal as a new unsaved step."""
        args = dict(receipt=markdown, reference=reference, question=question, command=command)
        if review is None:
            return self.call('draft_case_variant', **args)
        return self.call('keep_case_variant', **args, review=review)

    def compare(self, benchmark, subject, baseline, metric, **selection):
        return self.call('inspect_cases', benchmark=benchmark, subject=subject, baseline=baseline,
                         metric=metric, **selection)


def preview(directory, *, current_only=False):
    """Review the repository and reconstruction warnings before a local export."""
    from . import desktop_git
    revision, warnings = desktop_git.sharing_review(directory, current_only=current_only)
    return {'revision': revision, 'current_only': current_only, 'warnings': warnings,
            'inventory': desktop_git.preview(directory, revision, warnings, current_only=current_only)}


def export(directory, destination, *, reviewed):
    """Write a new local Git bundle. Never push or publish it."""
    from . import desktop_git
    if not reviewed['revision']:
        raise ValueError('Review the revision first.')
    desktop_git.bundle(directory, destination, current_only=reviewed['current_only'],
                       reviewed_revision=reviewed['revision'])
