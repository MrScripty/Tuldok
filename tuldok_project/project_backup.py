"""Private local backups. Offline verification never runs Git, PostgreSQL or project code."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import NamedTuple

from tuldok_log import checkpoints

from . import documents, folder, integrity, saved_products, snapshot
from .errors import ProjectError

FORMAT = 'tuldok_project_backup_v1'
RECEIPT = 'backup.json'
LIBRARY = 'research.map.json'
RECEIPT_LIMIT = 1 << 20


class _Attempt(NamedTuple):
    id: str
    reference: str
    state: str
    directory: str
    commit: str
    scratch: bool
    partial: str | None
    product: str | None
    digest: str | None
    selection: dict | None


def _seal(report):
    content = json.dumps(report, sort_keys=True, separators=(',', ':')).encode()
    return dict(report, sha256=hashlib.sha256(content).hexdigest())


def _library(path, project_id, revision):
    """Capture the reviewed library as one bounded file. Never resolve report links."""
    from . import research_collection

    raw = folder.read_relative(path.parent, path.name, research_collection.MAP_LIMIT)
    studies = research_collection._load(raw)['studies']
    if not any(s.get('project') == project_id and s.get('revision') == revision for s in studies):
        raise ValueError('The library lacks this project at HEAD. Refresh the map with --branches and try again.')
    return raw, dict(studies=len(studies), sha256=hashlib.sha256(raw).hexdigest())


def _read_receipt(root, expect):
    try:
        if root.is_symlink() or set(os.listdir(root)) != {RECEIPT, 'payload'}:
            raise ValueError('Unexpected backup layout.')
    except (OSError, ValueError) as exc:
        raise ProjectError('Choose a readable backup directory containing only backup.json and payload.', 'stale') from exc

    try:
        report = documents.decode(folder.read_relative(root, RECEIPT, RECEIPT_LIMIT))
        digest = report.pop('sha256', None)
        if digest != _seal(report)['sha256']:
            raise ProjectError('The receipt digest does not match backup.json. Check the original backup '
                               'and copy the entire directory again.', 'stale')
        if expect is not None and expect != digest:
            raise ProjectError('This backup does not match the SHA-256 recorded separately. Check the '
                               'backup selection and the original digest before recovering.', 'stale')

        required = {'format', 'project', 'revision', 'folder', 'runs', 'products', 'checkpoints',
                    'warnings', 'payload_sha256'}
        if set(report) - {'branch', 'library'} != required or report['format'] != FORMAT:
            raise ProjectError('This Tuldok version cannot read the backup receipt format or fields. '
                               'Keep the original files and try the version that wrote the backup.', 'stale')
        branch = report.get('branch')
        if branch is not None and (not isinstance(branch, str) or not branch):
            raise ValueError('Invalid branch.')
        if (not isinstance(report['project'], str) or not re.fullmatch('[0-9a-f]{32}', report['project'])
                or not isinstance(report['revision'], str) or not snapshot._COMMIT.fullmatch(report['revision'])
                or not isinstance(report['folder'], str) or not report['folder']
                or Path(report['folder']).is_absolute() or '..' in Path(report['folder']).parts
                or not isinstance(report['warnings'], list) or not all(isinstance(x, str) for x in report['warnings'])
                or any(type(report[k]) is not int or report[k] < 0 for k in ('runs', 'products', 'checkpoints'))
                or report['products'] > report['runs']):
            raise ValueError('Invalid receipt fields.')
        return dict(report, sha256=digest)
    except (OSError, folder.Unsafe, ValueError, RecursionError) as exc:
        raise ProjectError('Cannot read backup.json as a valid receipt. Check permissions and compare '
                           'the copy with the original backup.', 'stale') from exc


class _OutputCheckpoints:
    """Bind published manifests to the state bytes already hashed for the whole backup."""

    def __init__(self, payload, project):
        self.payload = payload
        self.prefix = f'products/{project}/runs/'
        self.runs = set()
        self.digests = {}
        self.sizes = {}

    def entry(self, name, digest):
        if not name.startswith(self.prefix):
            return
        run, _, path = name[len(self.prefix):].partition('/')
        if path == 'output/checkpoints-v1':
            if digest is not None or not re.fullmatch(r'[0-9a-f]{32}', run):
                raise ValueError('Invalid checkpoint directory.')
            self.runs.add(run)
        elif path.startswith('output/checkpoints-v1/step-') and digest is not None:
            self.digests[name] = digest.hex()

    def file(self, name, size):
        if '/output/checkpoints-v1/step-' in name and name.endswith('/state'):
            self.sizes[name] = size

    def checked(self, interrupted):
        rows = []
        try:
            for run in sorted(self.runs):
                output = self.prefix + run + '/output/'
                for item in checkpoints.discover(self.payload / output):
                    state = output + item.path
                    manifest = state.rpartition('/')[0] + '/' + item.identity + '.json'
                    if (item.run_id != run or self.sizes.get(state) != item.size
                            or self.digests.pop(state, None) != item.sha256
                            or self.digests.pop(manifest, None) != item.identity):
                        raise ValueError(f'Check run {run} step {item.step}.')
                    rows.append(dict(run=run, step=item.step, identity=item.identity,
                                     bytes=item.size, sha256=item.sha256))
            if self.digests or len(rows) < interrupted:
                raise ValueError('Inconsistent checkpoint inventory.')
        except (OSError, ValueError, RecursionError) as exc:
            raise ProjectError('Cannot verify the published checkpoints in this backup. '
                               'Check the original run outputs and receipt before using the states.', 'stale') from exc
        return rows


def verify(directory, expect=None, *, include_checkpoints=False):
    root = Path(directory)
    report = _read_receipt(root, expect)
    try:
        payload = root / 'payload'
        expected = {'history.dump', 'project.bundle', 'products'}
        if 'library' in report:
            expected.add(LIBRARY)
            _, metadata = _library(payload / LIBRARY, report['project'], report['revision'])
            if metadata != report['library'] or type(report['library']['studies']) is not int:
                raise ValueError('Saved library changed.')
        inventory = _OutputCheckpoints(payload, report['project']) if include_checkpoints else None
        hooks = dict(on_entry=inventory.entry, on_file=inventory.file) if inventory else {}
        if (integrity.tree_digest(payload, **hooks) != report['payload_sha256']
                or set(os.listdir(payload)) != expected
                or not (payload / 'history.dump').is_file() or not (payload / 'project.bundle').is_file()
                or len(os.listdir(payload / 'products' / report['project'] / 'runs')) != report['runs']):
            raise ValueError('Backup content changed.')
        if inventory:
            return dict(backup=report, output_checkpoints=inventory.checked(report['checkpoints']))
        return report
    except (OSError, folder.Unsafe, ValueError, RecursionError) as exc:
        raise ProjectError('Cannot verify the backup payload against its receipt. Check for missing, '
                           'unreadable or changed files and retry with a complete copy.', 'stale') from exc


def _dump(project, target):
    # Share the exact database snapshot used to select runs. Keep the local
    # connection secret out of process arguments, saved files and errors.
    info = project._connection.info
    env = dict(PATH=os.environ.get('PATH', os.defpath), PGHOST=info.host, PGPORT=str(info.port),
               PGUSER=info.user, PGDATABASE=info.dbname, PGCONNECT_TIMEOUT='5')
    if info.hostaddr:
        env['PGHOSTADDR'] = info.hostaddr
    if info.password:
        env['PGPASSWORD'] = info.password
    token, = project._execute('SELECT pg_export_snapshot()').fetchone()
    command = ['pg_dump', '--format=custom', '--no-acl', '--no-password', '--strict-names',
               '--schema=' + project.schema, '--snapshot=' + token]
    try:
        with target.open('xb') as stream:
            subprocess.run(command, stdout=stream, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env=env, check=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProjectError('Cannot dump this project. Check pg_dump, database access and free space.',
                           'unavailable') from exc


def _active_branch(root):
    # A bundle's HEAD records an object ID, even if several branches point to it.
    name = snapshot._git(root, 'identify the active branch', 'branch', '--show-current', isolated=True)
    return name.removesuffix(b'\n').decode('utf-8') or None


def _bundle(top, revision, commits, target, branch):
    if snapshot._git(top, 'check history', 'rev-parse', '--is-shallow-repository').strip() != b'false':
        raise ValueError('Use a full Git checkout for backups.')
    with target.open('xb') as stream:
        snapshot._git(top, 'bundle local branches and tags', 'bundle', 'create', '-', 'HEAD', '--branches',
                      '--tags', stdout=stream, seconds=snapshot.ARCHIVE_SECONDS, isolated=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        snapshot._git(temporary, 'open the saved history', 'clone', '--bare', '--quiet', '--template=',
                      str(target), 'review.git', isolated=True, seconds=snapshot.ARCHIVE_SECONDS)
        review = Path(temporary) / 'review.git'
        if snapshot.head(review) != revision:
            raise ValueError('The Git revision changed during backup.')
        if branch is not None:
            tip = snapshot._git(review, 'check the saved branch', 'show-ref', '--verify', '--hash',
                                'refs/heads/' + branch, isolated=True)
            if tip.strip() != revision.encode():
                raise ValueError('The active branch changed during backup.')
        if commits:
            if not all(snapshot._COMMIT.fullmatch(commit) for commit in commits):
                raise ValueError('Invalid recorded Git revision.')
            objects = snapshot._git(review, 'check recorded revisions', 'cat-file', '--batch-check=%(objecttype)',
                                    isolated=True, input_data=''.join(f'{c}\n' for c in commits).encode())
            if objects.splitlines() != [b'commit'] * len(commits):
                raise ValueError('Keep local branches for all recorded run commits before backing up.')


def _runs(project):
    from . import operations, run_states

    if project._execute("""SELECT EXISTS (SELECT 1 FROM {schema}.build_requests WHERE state = ANY(%s))
                               OR EXISTS (SELECT 1 FROM {schema}.sweep_runs WHERE state = 'running')""",
                        ([*operations.REQUEST_PENDING, 'running'],)).fetchone()[0]:
        raise ProjectError('Finish pending requests and sweeps before backing up.', 'busy')
    rows = project._execute(
        """SELECT r.id, r.reference, r.state, r.directory, r.commit, r.scratch, r.partial_sha256,
                  p.directory, p.content_sha256, r.continuation
           FROM {schema}.runs r FULL JOIN {schema}.products p ON p.run_id = r.id ORDER BY r.id""").fetchall()
    for run, _, state, directory, _, _, _, product, digest, _ in rows:
        if state in run_states.ACTIVE:
            raise ProjectError('Finish active work before backing up.', 'busy')
        if (not run or not re.fullmatch('[0-9a-f]{32}', run) or state not in run_states.PERSISTED
                or not Path(directory).is_absolute() or '..' in Path(directory).parts
                or Path(directory).parts[-3:] != (project.project_id, 'runs', run)
                or (state in ('succeeded', run_states.ADOPTED)) != (product is not None)
                or (product is not None and (product != os.path.join(directory, 'output') or not digest))):
            raise ValueError('Check recorded run paths and product identities before backing up.')
    return [_Attempt(*row) for row in rows]


def _copy_run(row, target, saves):
    from . import launcher

    run, ref, _, source, _, _, partial, product, digest, _ = row
    if not product and launcher.strays(run):
        raise ProjectError(f'Run {run} still has live processes.', 'busy')
    path = Path(source)
    if path.parent.is_symlink() or path.parent.parent.is_symlink():
        raise ValueError(f'Linked storage for run {run}.')
    opened = os.open(source, folder.DIRECTORY_FLAGS)
    try:
        saved_products._copy(opened, target)
    finally:
        os.close(opened)
    output = target / 'output'
    if (digest or partial) and integrity.tree_digest(output) != (digest or partial):
        raise ValueError(f'Output differs from its recorded digest for run {run}.')
    expected = {}
    if not product and ref.startswith('recipes/') and output.exists():
        for item in checkpoints.discover(output):
            if item.run_id != run:
                raise ValueError(f'Foreign checkpoint in run {run}.')
            expected['output/' + item.path] = item.sha256
            saves.add((run, item.step, item.identity))
    if integrity.tree_digest(target, expected_files=expected) != integrity.tree_digest(source):
        raise ValueError(f'Run {run} changed during the copy.')


def _publish(target, report):
    """A private directory is incomplete until every file and the final receipt are synced."""
    from .store import _sync_directory

    for root, _, files in os.walk(target, topdown=False):
        for name in files:
            with open(Path(root) / name, 'rb') as stream:
                os.fsync(stream.fileno())
        _sync_directory(root)
    pending = target / '.pending'
    raw = (json.dumps(report, indent=2) + '\n').encode()
    if len(raw) > RECEIPT_LIMIT:
        raise ValueError('The verification receipt exceeds 1 MiB.')
    with pending.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(pending, target / RECEIPT)
    pending.unlink()
    _sync_directory(target)
    _sync_directory(target.parent)


def backup(root, project_id, destination, dsn, *, library=None):
    import psycopg
    from . import desktop_git, local, store

    try:
        branch = _active_branch(root)
        top, prefix, revision, read, warnings, _ = desktop_git._check_export(root)
        if read.project.document['id'] != project_id:
            raise ValueError('Project identity changed.')
        if library is not None:
            raw, metadata = _library(Path(library), project_id, revision)
        target = Path(destination)
        target = target.parent.resolve(strict=True) / target.name
        with store.lock_project(project_id, dsn) as project:
            state = project._state() if project._schema_exists() else None
            if not state or state['folder'] != root:
                raise ValueError('Use the checkout bound to this project database.')
            with project._connection.transaction():
                project._execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                rows = _runs(project)
                protected = {Path(top), Path(local.projects_home()).resolve()}
                protected.update(Path(row.directory).parents[1].resolve() for row in rows)
                if any(target.is_relative_to(p) for p in protected):
                    raise ValueError('Choose a new directory outside Git and project storage.')
                target.mkdir(mode=0o700)
                payload = target / 'payload'
                payload.mkdir(mode=0o700)
                if library is not None:
                    with (payload / LIBRARY).open('xb') as stream:
                        stream.write(raw)
                _dump(project, payload / 'history.dump')
            if any(row.scratch for row in rows):
                warnings.append('Scratch run files are included. Their uncommitted source may be unavailable.')
            commits = {row.commit for row in rows if row.commit and not row.scratch}
            _bundle(top, revision, commits, payload / 'project.bundle', branch)
            runs = payload / 'products' / project_id / 'runs'
            runs.mkdir(parents=True)
            saves = set()
            for row in rows:
                _copy_run(row, runs / row.id, saves)
            for row in rows:
                if row.selection is not None:
                    choice = row.selection
                    if (not isinstance(choice, dict) or not isinstance(choice.get('run'), str)
                            or type(choice.get('step')) is not int or not isinstance(choice.get('identity'), str)
                            or (choice['run'], choice['step'], choice['identity']) not in saves):
                        raise ValueError(f'The parent checkpoint selected by run {row.id} is missing or changed.')
            if snapshot.head(top) != revision or _active_branch(top) != branch or _runs(project) != rows:
                raise ValueError('Project changed during backup.')
            report = dict(format=FORMAT, project=project_id, folder=prefix or '.', revision=revision, branch=branch,
                          runs=len(rows), products=sum(bool(row.product) for row in rows), checkpoints=len(saves),
                          warnings=warnings, payload_sha256=integrity.tree_digest(payload))
            if library is not None:
                report['library'] = metadata
            report = _seal(report)
            _publish(target, report)
            return report
    except psycopg.Error as exc:
        raise ProjectError('Cannot read this project database. Check the local profile.', 'unavailable') from exc
    except (OSError, RecursionError, folder.Unsafe, ValueError, snapshot.SnapshotError) as exc:
        raise ProjectError(f'Cannot back up this project. {exc}', 'invalid') from exc
