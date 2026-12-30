"""Review and rebind recorded directories in an idle, restored project database."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import psycopg

from tuldok_log import checkpoints

from . import builds, integrity, launcher, local, operations, run_states, store
from .errors import ProjectError


@dataclass(frozen=True)
class _Run:
    id: str
    reference: str
    state: str
    plan: str
    directory: str
    partial: str | None
    selection: dict | None
    product: str | None
    digest: str | None
    current: bool | None


def _inventory(project):
    active = project._execute(
        """SELECT EXISTS (SELECT 1 FROM {schema}.build_requests WHERE state = ANY(%s))
               OR EXISTS (SELECT 1 FROM {schema}.sweep_runs WHERE state = 'running')""",
        ([*operations.REQUEST_PENDING, 'running'],)).fetchone()[0]
    rows = project._execute(
        """SELECT r.id, r.reference, r.state, r.plan_id, r.directory, r.partial_sha256,
                  r.continuation, p.directory, p.content_sha256, p.current
             FROM {schema}.runs r FULL JOIN {schema}.products p ON p.run_id = r.id ORDER BY r.id""")
    runs = [_Run(*row) for row in rows]
    if active or any(r.state in run_states.ACTIVE for r in runs):
        raise ProjectError('Finish or cancel running work and pending requests before relocating runs.', 'busy')
    if not runs:
        raise ProjectError('No runs recorded. Check the restored project database.', 'not-found')
    return runs


def _original(run, project_id):
    if (not run.id or not re.fullmatch('[0-9a-f]{32}', run.id)
            or run.state not in run_states.PERSISTED):
        raise ProjectError('Invalid or incomplete run history. Check the restored database.', 'invalid')
    path = Path(run.directory)
    if (not path.is_absolute() or '..' in path.parts
            or path.parts[-3:] != (project_id, builds.RUNS, run.id)
            or (run.product is not None and run.product != str(path / builds.OUTPUT))):
        raise ProjectError(f'Unexpected recorded layout for run {run.id}.', 'invalid')
    if ((run.state in ('succeeded', run_states.ADOPTED)) != (run.product is not None)
            or (run.product is not None and not run.digest)):
        raise ProjectError(f'Inconsistent product or missing original digest for run {run.id}.', 'invalid')
    return path.parents[2]


def _check_copy(run, directory, saves):
    output = directory / builds.OUTPUT
    expected = run.digest or run.partial
    files = {}
    try:
        if directory.is_symlink() or output.is_symlink():
            raise OSError('linked directory')
        if expected and integrity.tree_digest(output) != expected:
            raise ProjectError(f'The output of run {run.id} differs from its recorded digest.', 'stale')
        if not run.product and run.reference.startswith('recipes/'):
            if launcher.strays(run.id):
                raise ProjectError(f'Run {run.id} still has live processes.', 'busy')
            if output.exists():
                for item in checkpoints.discover(output):
                    if item.run_id != run.id:
                        raise ProjectError(f'A checkpoint belongs to another run in {run.id}.', 'stale')
                    saves[run.id, item.step] = item.identity
                    files[f'{builds.OUTPUT}/{item.path}'] = item.sha256
        # Bind even unrecorded logs and sidecars to this review. Checkpoints
        # have their own manifests and do not imply a successful product.
        return integrity.tree_digest(directory, expected_files=files)
    except checkpoints.CheckpointError as exc:
        where = f' at step {exc.step}' if exc.step is not None else ''
        reason = ('The checkpoint format is unsupported. '
                  if isinstance(exc, checkpoints.UnsupportedCheckpoint) else '')
        raise ProjectError(f'Cannot verify the checkpoint{where} in copied run {run.id}. {reason}'
                           'Check the Tuldok version used to save it and the original checkpoint files.',
                           'stale') from exc
    except (OSError, RecursionError) as exc:
        raise ProjectError(f'Cannot verify copied run {run.id}. Check its directory, files and checkpoints.',
                           'stale') from exc


def _review(project, root, runs):
    sources = {_original(run, project.project_id) for run in runs}
    home = Path(local.projects_home())
    if sources == {home}:
        raise ProjectError('All recorded paths already use this home. No relocation required.', 'invalid')
    base = home / project.project_id / builds.RUNS
    if base.parent.is_symlink() or base.is_symlink():
        raise ProjectError('Choose ordinary project and runs directories below the selected home.', 'invalid')
    saves = {}
    contents = [(vars(run), _check_copy(run, base / run.id, saves)) for run in runs]
    for run in runs:
        if run.selection is not None:
            choice = run.selection
            if (not isinstance(choice, dict) or not isinstance(choice.get('run'), str)
                    or type(choice.get('step')) is not int or not choice.get('identity')
                    or saves.get((choice['run'], choice['step'])) != choice['identity']):
                raise ProjectError(f'The copy lacks the exact parent checkpoint selected by run {run.id}.', 'stale')
    report = dict(format='tuldok_relocate_runs_v1', project=project.project_id, checkout=root,
                  previous_homes=sorted(map(str, sources)), home=str(home), runs=len(runs),
                  products=sum(bool(r.product) for r in runs), checkpoints=len(saves),
                  without_output_digest=[r.id for r in runs if not r.digest and not r.partial])
    bound = [report, project._schema_place(), contents]
    report['review'] = hashlib.sha256(json.dumps(bound, sort_keys=True).encode()).hexdigest()
    return report, base


def _apply(project, runs, base):
    with project._connection.transaction():
        project._execute('''LOCK TABLE {schema}.runs, {schema}.products, {schema}.build_requests,
                            {schema}.sweep_runs IN SHARE ROW EXCLUSIVE MODE NOWAIT''')
        if _inventory(project) != runs:
            raise ProjectError('Run history changed during verification. Preview again.', 'stale')
        for run in runs:
            directory = base / run.id
            project._execute('UPDATE {schema}.runs SET directory = %s WHERE id = %s', (str(directory), run.id))
            if run.product:
                project._execute('UPDATE {schema}.products SET directory = %s WHERE run_id = %s',
                                 (str(directory / builds.OUTPUT), run.id))


def relocate(root, project_id, dsn, apply):
    if apply is not None and (not isinstance(apply, str) or not re.fullmatch('[0-9a-f]{64}', apply)):
        raise ProjectError('Use the full review ID from the relocation preview.', 'invalid')
    try:
        with store.lock_project(project_id, dsn) as project:
            if not project._schema_exists():
                raise ProjectError('Restore this project database before relocating runs.', 'not-found')
            runs = _inventory(project)
            report, base = _review(project, root, runs)
            if apply is not None:
                if apply != report['review']:
                    raise ProjectError('The relocation review differs. Preview this copy again.', 'stale')
                _apply(project, runs, base)
            return dict(report, applied=apply is not None)
    except psycopg.Error as exc:
        raise ProjectError('Cannot access the restored records. Check the database and close active sessions.',
                           'unavailable') from exc
