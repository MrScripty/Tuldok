"""Recover a trusted private backup into an unused checkout, store and database schema."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

import psycopg
from psycopg import sql

from . import folder, local, project_backup, relocate, saved_products, snapshot, store, study_sources
from .errors import ProjectError


def _tool(command, source, destination, env):
    try:
        subprocess.run(command, stdin=source, stdout=destination, env=env, stderr=subprocess.DEVNULL,
                       check=True, timeout=600)
    except (OSError, subprocess.SubprocessError):
        raise ProjectError(f'Cannot import the private history with {command[0]}. Check the matching PostgreSQL '
                           'client, permissions and free space.', 'unavailable') from None


def _import_history(project, dump, stage):
    # The schema filter omits CREATE SCHEMA. Create it exclusively and move it
    # out of the project namespace in the same transaction. Never import over
    # an existing schema, even if it appeared after the first check.
    info = project._connection.info
    env = dict(PATH=os.environ.get('PATH', os.defpath), PGHOST=info.host, PGPORT=str(info.port),
               PGUSER=info.user, PGDATABASE=info.dbname, PGCONNECT_TIMEOUT='5')
    if info.hostaddr:
        env['PGHOSTADDR'] = info.hostaddr
    if info.password:
        env['PGPASSWORD'] = info.password
    name = sql.Identifier(project.schema)
    create = sql.SQL('CREATE SCHEMA {}').format(name)
    rename = sql.SQL('ALTER SCHEMA {} RENAME TO {}').format(name, sql.Identifier(stage))
    # Finish decoding first. A truncated pg_restore stream must never look
    # like a successful EOF to psql. Only the verified, private copy is read.
    with tempfile.TemporaryFile() as script, dump.open('rb') as stream:
        _tool(['pg_restore', '--no-owner', '--no-privileges', '--strict-names',
               '--schema=' + project.schema, '--file=-'], stream, script, env)
        script.seek(0)
        _tool(['psql', '-X', '--no-password', '--single-transaction', '--set=ON_ERROR_STOP=1',
               '-c', create.as_string(project._connection), '-f', '-', '-c', rename.as_string(project._connection)],
              script, subprocess.DEVNULL, env)


def _history(project, report, copied, destination):
    state = project._state()
    if not state or state['project_id'] != report['project']:
        raise ProjectError('The project in the database differs from the backup.', 'stale')
    rows = project_backup._runs(project)
    if (len(rows) != report['runs'] or sum(bool(r.product) for r in rows) != report['products']
            or {r.id for r in rows} != set(os.listdir(copied))):
        raise ProjectError('The recovered run inventory differs from the backup.', 'stale')
    saves = {}
    if rows:
        runs = relocate._inventory(project)
        for run in runs:
            relocate._original(run, project.project_id)
            relocate._check_copy(run, copied / run.id, saves)
        for run in runs:
            choice = run.selection
            if choice is not None and (not isinstance(choice, dict) or not isinstance(choice.get('run'), str)
                    or type(choice.get('step')) is not int or not choice.get('identity')
                    or saves.get((choice['run'], choice['step'])) != choice['identity']):
                raise ProjectError(f'Missing original parent checkpoint for {run.id}.', 'stale')
        relocate._apply(project, runs, destination)
    if len(saves) != report['checkpoints']:
        raise ProjectError('The checkpoint count differs from the backup.', 'stale')


def _publish(copied, storage, checkout, target):
    # Claim both names before moving anything. On a late failure preserve
    # files already moved rather than recursively deleting a visible tree.
    target.mkdir(mode=0o700)
    try:
        storage.mkdir(mode=0o700)
        try:
            copied.replace(storage)
        except OSError:
            storage.rmdir()
            raise
        checkout.replace(target)
    except OSError:
        target.rmdir()
        raise


def _recover(project, report, payload, checkout, target, storage):
    root = checkout / report['folder']
    final = target / report['folder']
    copied = payload / 'products' / project.project_id
    _, branch = study_sources._checkout(checkout, payload / 'project.bundle', report['revision'],
                                       keep_branches=True, saved_branch=report.get('branch', ''))
    warnings = list(report['warnings'])
    if 'branch' not in report:
        warnings.append('This backup did not record the active branch. Check the selected branch before editing.')
    manifest = folder.read_project_file(root)
    if not manifest or manifest['id'] != project.project_id or snapshot.head(checkout) != report['revision']:
        raise ProjectError('The recovered checkout differs from the backup.', 'stale')
    stage = 'recover_' + project.project_id + '_' + uuid.uuid4().hex[:20]
    _import_history(project, payload / 'history.dump', stage)
    connection = project._connection
    try:
        with connection.transaction():
            connection.execute(sql.SQL('ALTER SCHEMA {} RENAME TO {}').format(
                sql.Identifier(stage), sql.Identifier(project.schema)))
            _history(project, report, copied / 'runs', storage / 'runs')
            project._execute('UPDATE {schema}.state SET folder = %s', (str(final),))
            _publish(copied, storage, checkout, target)
    except BaseException:
        # A rollback restores only the private, randomly named import. The
        # project schema, original homes and user-owned files are never dropped.
        if not connection.closed:
            connection.execute(sql.SQL('DROP SCHEMA IF EXISTS {} CASCADE').format(sql.Identifier(stage)))
        raise
    return dict(format='tuldok_recovery_v1', project=project.project_id, backup=report['sha256'],
                folder=str(final), home=str(storage.parent), revision=report['revision'], branch=branch,
                runs=report['runs'], products=report['products'], checkpoints=report['checkpoints'],
                warnings=warnings)


def recover(archive, destination, expect, dsn):
    if not isinstance(expect, str) or not re.fullmatch('[0-9a-f]{64}', expect):
        raise ProjectError('Supply the full SHA-256 recorded separately when making the trusted backup.', 'invalid')
    try:
        report = project_backup.verify(archive, expect)
        target = Path(destination).absolute()
        target = target.parent.resolve(strict=True) / target.name
        home = Path(local.projects_home())
        storage = home / report['project']
        source = Path(archive).resolve()
        if (os.path.lexists(target) or os.path.lexists(storage) or target.is_relative_to(source)
                or home.resolve().is_relative_to(source) or target.is_relative_to(home.resolve())
                or home.resolve().is_relative_to(target)):
            raise ProjectError('Choose a new checkout and unused project storage outside the backup.', 'invalid')
        with store.lock_project(report['project'], dsn) as project:
            if project._schema_exists():
                raise ProjectError('This project already exists in this database. Use a fresh local profile.', 'busy')
            home.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=home) as tmp, tempfile.TemporaryDirectory(dir=target.parent) as work:
                copy = Path(tmp) / 'backup'
                opened = os.open(source, folder.DIRECTORY_FLAGS)
                try:
                    saved_products._copy(opened, copy)
                finally:
                    os.close(opened)
                project_backup.verify(copy, expect)
                checkout = Path(work) / 'checkout'
                checkout.mkdir(mode=0o700)
                return _recover(project, report, copy / 'payload', checkout, target, storage)
    except psycopg.Error:
        raise ProjectError('Cannot recover this project database. Check the local profile and available space.',
                           'unavailable') from None
    except (OSError, ValueError, RecursionError, folder.Unsafe, snapshot.SnapshotError) as exc:
        raise ProjectError(f'Cannot recover the project. Check the checkout, storage and free space. {exc}',
                           'invalid') from exc
