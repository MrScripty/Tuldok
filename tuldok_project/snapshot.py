"""The code a run sees: a read-only copy of one commit, or the code root in place for a scratch run.

Owns section 2 of docs/plans/definition-first-projects/spec-m6.md. prepare()
finds the commit the code root is at, refuses a tree whose tracked files under
the code paths differ from that commit (unless a scratch run was asked for),
and caches one copy per commit, root and selection under <local home>/code/.
Git's archive supplies the bytes. The archive is extracted into
a temporary directory beside it, made read-only, then renamed into place, so a
directory under that name is always a complete snapshot of exactly those paths
and is shared by every run at that commit with those paths. The snapshot keeps the repository's layout; the
snapshot's code root is <snapshot>/<prefix of the code root in the
repository>. changed_since() lists what changed under the code root since a
commit, for the out-of-date state. The source repository is only read. Every
call is `git -C <dir>` with a fixed argument list, no shell, optional locks
off, literal pathspecs and a time limit.
"""
import copy
from dataclasses import dataclass
from functools import cached_property, lru_cache, partial
import hashlib
import os
import posixpath
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile

from . import documents, integrity, usage

CODE = 'code'
GIT_SECONDS = 60
ARCHIVE_SECONDS = 600
DIGEST_CHARACTERS = 12
MAX_CODE_PATHS = 64
NAMED_CHANGES = 10
_COMMIT = re.compile(r'^(?:[0-9a-f]{40}|[0-9a-f]{64})$')
_PREVIEW_NAME = re.compile(rf'(?:[0-9a-f]{{40}}|[0-9a-f]{{64}})(?:-[0-9a-f]{{{DIGEST_CHARACTERS}}})?')
_PARTIAL = '.partial-'
# Re-extract earlier archives once. Their substitutions could depend on
# wall time (unversioned) or the contents of the local object database (v2).
_RECEIPT_VERSION = b'v3:'
# Variables that would point Git at another repository, index or object store than the one under -C.
_REPOSITORY_VARIABLES = (
    'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    'GIT_COMMON_DIR', 'GIT_NAMESPACE', 'GIT_PREFIX', 'GIT_IMPLICIT_WORK_TREE', 'GIT_GRAFT_FILE',
    'GIT_REPLACE_REF_BASE', 'GIT_NO_REPLACE_OBJECTS', 'GIT_SHALLOW_FILE', 'GIT_QUARANTINE_PATH',
    'GIT_CONFIG', 'GIT_CONFIG_PARAMETERS', 'GIT_CONFIG_COUNT', 'GIT_GLOB_PATHSPECS', 'GIT_NOGLOB_PATHSPECS',
    'GIT_ICASE_PATHSPECS',
)


class SnapshotError(Exception):
    """The code for a run could not be prepared or compared; nothing was left half-made.

    code is one of: not-in-git (the code root is not inside a Git work tree;
    only a scratch run can use it), no-commit (the repository has no commit
    yet), dirty (tracked files under the code paths differ from the commit;
    files names them, relative to the code root), unknown-commit (Git no longer
    has the commit), invalid (bad code paths or commit id), git-failed (a Git command failed or timed out), unsafe-archive
    (the archive held an entry that would land outside the snapshot).
    """

    def __init__(self, message, code, *, files=(), detail=''):
        super().__init__(message)
        self.code = code
        self.files = list(files)
        self.detail = detail


@dataclass(frozen=True)
class Snapshot:
    """The code one run sees.

    code_root is the directory the command runs in: <directory>/<prefix> for a
    clean run, the code root itself for a scratch run. directory is
    <local home>/code/<snapshot_name> for a clean run and None for a scratch run.
    A locked inspection may instead use the replaceable code-previews directory.
    commit is the selected revision, normally HEAD, or '' for a scratch run
    outside Git. prefix is the code root's path inside the repository ('' at its top).
    """
    commit: str
    scratch: bool
    code_root: str
    directory: str | None
    prefix: str
    checkout: str | None = None

    @cached_property
    def committed_files(self):
        """Only module discovery needs the unfiltered tree, including paths omitted by the archive."""
        return CommitFiles(self.checkout, self.commit, None)

    def committed_kind(self, name):
        return self.committed_files.kind(name)


# ------------------------------------------------------------------- Git

def _environment():
    environment = {key: value for key, value in os.environ.items() if key not in _REPOSITORY_VARIABLES}
    # Every operation, including history lookups, must read the named objects.
    environment['GIT_NO_REPLACE_OBJECTS'] = '1'
    # Inspections and build inputs must come from bytes already available locally.
    environment['GIT_NO_LAZY_FETCH'] = '1'
    environment['GIT_OPTIONAL_LOCKS'] = '0'
    environment['GIT_LITERAL_PATHSPECS'] = '1'
    environment['GIT_TERMINAL_PROMPT'] = '0'
    environment['LC_ALL'] = 'C'
    return environment


def _git(directory, purpose, *arguments, stdout=None, code='git-failed', seconds=GIT_SECONDS, isolated=False,
         clock=None, input_data=None, private_index=None):
    """Run `git -C directory arguments...` and return its standard output (bytes, or None when stdout is a file).

    purpose completes the sentence "Git could not ..." in the error raised on failure.
    """
    environment = _environment()
    if isolated:
        environment = {k: v for k, v in environment.items() if not k.startswith('GIT_TEST_')}
        if clock is not None:
            environment['GIT_TEST_DATE_NOW'] = str(clock)
        environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GIT_ATTR_NOSYSTEM='1',
                           TZ='UTC')
    if private_index is not None:
        environment['GIT_INDEX_FILE'] = private_index
        arguments = ('-c', 'core.splitIndex=false', '-c', 'core.sparseCheckout=false', '-c', 'core.ignoreStat=false',
                     '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=' + os.devnull, *arguments)
    command = ['git', '-C', os.fspath(directory), *arguments]
    try:
        with usage.stage('git'):
            done = subprocess.run(command, stdin=subprocess.DEVNULL if input_data is None else None,
                                  input=input_data, stdout=stdout or subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=environment, timeout=seconds, check=False)
    except FileNotFoundError:
        raise SnapshotError(f'Git could not {purpose}: the git program was not found on PATH.', 'git-failed') from None
    except subprocess.TimeoutExpired:
        raise SnapshotError(f'Git could not {purpose}: it did not finish within {seconds} seconds.',
                            'git-failed') from None
    if done.returncode != 0:
        lines = done.stderr.decode('utf-8', 'replace').strip().splitlines()
        first = lines[0].strip() if lines else f'exit status {done.returncode}'
        raise SnapshotError(f'Git could not {purpose} in {directory}: {first}', code, detail=first)
    return done.stdout


def _text(output):
    return output.decode('utf-8', 'surrogateescape').rstrip('\n')


def _repository(code_root):
    """Return (top level, prefix) of the work tree holding code_root; prefix is '' or ends without '/'."""
    try:
        inside, top, prefix, end = _text(_git(
            code_root, 'find the repository of the code root', 'rev-parse', '--is-inside-work-tree',
            '--show-toplevel', '--show-prefix') + b'.').split('\n')
        if inside == 'true' and end == '.':
            return top, prefix.rstrip('/')
    except (SnapshotError, ValueError):
        pass    # not a work tree, or a path with line breaks: one question at a time says which
    try:
        inside = _text(_git(code_root, 'tell whether the code root is in a work tree', 'rev-parse', '--is-inside-work-tree'))
    except SnapshotError as exc:
        inside, reason = 'false', exc.detail or str(exc)
    else:
        reason = 'it is inside a Git directory, not a work tree'
    if inside != 'true':
        raise SnapshotError(f'The code root {code_root} is not inside a Git work tree ({reason}); '
                            f'only a scratch run can use it.', 'not-in-git')
    top = _text(_git(code_root, 'find the top of the repository', 'rev-parse', '--show-toplevel'))
    prefix = _text(_git(code_root, "find the code root's place in the repository", 'rev-parse', '--show-prefix'))
    return top, prefix.rstrip('/')


def head(code_root):
    """Resolve HEAD once so multiple reads can name the same commit."""
    output = _git(code_root, 'read the commit HEAD names', 'rev-parse', '--verify', '--end-of-options', 'HEAD^{commit}',
                  code='no-commit')
    return _text(output)


def located(code_root):
    """_repository(code_root) and head(code_root) as (top, prefix, commit), asked of Git together when it can answer both."""
    try:
        inside, top, prefix, commit, end = _text(_git(
            code_root, 'find the repository of the code root', 'rev-parse', '--is-inside-work-tree',
            '--show-toplevel', '--show-prefix', 'HEAD^{commit}') + b'.').split('\n')
        if inside == 'true' and end == '.':
            return top, prefix.rstrip('/'), commit
    except (SnapshotError, ValueError):
        pass    # asked separately, the one that failed says why
    return *_repository(code_root), head(code_root)


@lru_cache(maxsize=32)
def _may_hide_edits(code_root, paths, index_stamp):
    """Cache only the need for extra checks, never a working file or a verdict about it."""
    listing = _git(code_root, 'check tracked file flags', 'ls-files', '-v', '-z', '--', *paths)
    return bool(re.search(rb'(?:^|\0)[a-zS] ', listing))


def _hidden_changes(code_root, pathspecs, top):
    """Check files Git status may skip, without changing the user's flags or refreshing their index."""
    # Only ordinary checkouts have this index location. For linked worktrees and
    # missing indexes ask Git directly. Git replaces the index when flags change.
    if top is not None:
        try:
            info = os.lstat(os.path.join(top, '.git', 'index'))
        except OSError:
            pass
        else:
            stamp = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if stat.S_ISREG(info.st_mode) and not _may_hide_edits(code_root, tuple(pathspecs), stamp):
                return []
    records = _git(code_root, 'read flagged paths', 'ls-files', '-v', '--stage', '--full-name', '-z', '--', *pathspecs)
    # With -v, lowercase means assume-unchanged and S/s means skip-worktree.
    flagged = [row for row in records.split(b'\0') if row and (row[:1].islower() or row[:1] == b'S')]
    if not flagged:
        return []
    sparse = {row.split(b'\t', 1)[1] for row in flagged if row[:1] in (b'S', b's')}
    # A new index has no cached timestamps. Let Git handle modes, links and line endings.
    with tempfile.TemporaryDirectory() as directory:
        index = os.path.join(directory, 'index')
        _git(code_root, 'prepare a private index', 'update-index', '-z', '--index-info', private_index=index,
             input_data=b''.join(row[2:] + b'\0' for row in flagged))
        changes = _git(code_root, 'compare tracked files with hidden edits', 'diff', '--no-relative', '--name-status',
                       '--no-ext-diff', '--no-textconv', '--no-renames', '--ignore-submodules=none', '-z',
                       '--', *pathspecs, private_index=index)
    # An absent skip-worktree file is normal in a sparse checkout.
    entries = iter(changes.split(b'\0')[:-1])
    return [os.fsdecode(path) for status, path in zip(entries, entries, strict=True)
            if not (status == b'D' and path in sparse)]


def _changed_tracked(code_root, pathspecs, *, top=None):
    """Return the repository-relative paths of tracked files under pathspecs that differ from HEAD (staged or not)."""
    output = _git(code_root, 'list changed tracked files', 'status', '--porcelain=v1', '-z', '--untracked-files=no',
                  '--no-renames', '--ignore-submodules=none', '--', *pathspecs)
    entries = output.decode('utf-8', 'surrogateescape').split('\0')
    paths, index = [], 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in 'RC':  # only without --no-renames; the original path follows
            paths.append(entries[index])
            index += 1
    try:
        hidden = _hidden_changes(code_root, pathspecs, top)
    except OSError as exc:
        raise SnapshotError(f'Cannot check hidden tracked edits. Check temporary storage and retry. {exc}',
                            'git-failed') from exc
    return list(dict.fromkeys([*paths, *hidden])) if hidden else paths


def _under(prefix, path):
    """path (repository-relative) relative to the code root at prefix, or None when it is outside."""
    if not prefix:
        return path
    return path[len(prefix) + 1:] if path.startswith(prefix + '/') else None


# -------------------------------------------------------------- prepare

def _validated(code_paths):
    if code_paths is None:
        return None
    paths = list(code_paths)
    if not 1 <= len(paths) <= MAX_CODE_PATHS:
        raise SnapshotError(f'code_paths must list 1 to {MAX_CODE_PATHS} paths; it lists {len(paths)}.', 'invalid')
    for value in paths:
        wrong = documents.relative_path_problem(value)
        if wrong:
            raise SnapshotError(f'The code path {value!r} {wrong}.', 'invalid')
    if len(set(paths)) != len(paths):
        raise SnapshotError('code_paths names a path more than once; list each path once.', 'invalid')
    return paths


def prepare(code_root, code_paths=None, *, home, scratch=False, inspection=False):
    """Return the Snapshot a run at code_root sees; code_paths (relative to the code root) limits it, None is all.

    home is the project's local home (local.home). A clean run reuses or makes
    <home>/code/<snapshot_name(commit, code_paths, prefix)>/. A scratch run uses code_root in place and writes nothing.
    Only a reader holding the project lock may request inspection. Its returned paths expire at
    the next inspection. Execution and serving always require the default durable archive.
    Raises SnapshotError when the code cannot be prepared.
    """
    code_root = os.path.abspath(os.fspath(code_root))
    paths = _validated(code_paths)
    if scratch:
        try:
            commit = located(code_root)[2]
        except SnapshotError:
            commit = ''  # a scratch run needs no commit; outside Git it simply has none
        return Snapshot(commit, True, code_root, None, '')

    return _materialize(*_selection(code_root, paths), home, inspection=inspection)


def _selection(code_root, paths):
    top, prefix, commit = located(code_root)
    require_clean(code_root, prefix, paths, top=top)
    return top, prefix, commit, paths


def _original(code_root, commit):
    top, prefix = _repository(code_root)
    require_commit(code_root, commit, exact=True)
    return top, prefix, commit


def reserve(code_root, code_paths, *, home, scratch=False, parent_commit=None):
    """Select under the project lock. Call the result outside it to verify or extract execution code."""
    if parent_commit is not None:
        if scratch:
            raise SnapshotError('Choose a committed run for continuation.', 'invalid')
        selected = (*_original(code_root, parent_commit), _validated(code_paths))
    elif scratch or not os.path.lexists(os.path.join(home, 'code-previews')):
        return partial(prepare, code_root, code_paths, home=home, scratch=scratch)
    else:
        selected = _selection(os.path.abspath(code_root), _validated(code_paths))
    _, prefix, commit, paths = selected
    try:
        _claim_preview(home, snapshot_name(commit, paths, prefix))
    except OSError as exc:
        raise SnapshotError('Cannot retain the preview. Check local storage and try again.', 'invalid') from exc
    return partial(_materialize, *selected, home)


def require_clean(code_root, prefix, paths, *, top=None):
    """Check mutable checkout state independently of reading a pinned archive."""
    changed = _changed_tracked(code_root, paths or ['.'], top=top)
    if changed:
        shown = [_under(prefix, path) or path for path in changed]
        listed = ', '.join(shown[:NAMED_CHANGES]) + (f' and {len(shown) - NAMED_CHANGES} more' if len(shown) > NAMED_CHANGES else '')
        raise SnapshotError(f'The code has changes that are not committed: {listed}. '
                            f'Commit or discard them, or ask for a scratch run.', 'dirty', files=shown)


def proposed(code_root, code_paths, home, *, inspection=False, executed=None, parent_commit=None):
    """Read the delivered archive and tracked edits without repairing a damaged execution archive."""
    paths = _validated(code_paths)
    top, prefix, commit = _original(code_root, parent_commit) if parent_commit is not None else located(code_root)
    if executed is not None:
        if parent_commit is not None and executed.commit != parent_commit:
            raise SnapshotError('The executed commit differs from the interrupted run.', 'stale')
        expected, _ = _execution_paths(home, snapshot_name(executed.commit, paths, prefix))
        if executed.directory != expected or executed.checkout != os.path.join(top, prefix):
            raise SnapshotError('The executed source selection changed. Review a fresh plan.', 'stale')
        verify_cache(executed, home)
        if executed.commit != commit:
            require_commit(code_root, executed.commit)
    if executed is not None and executed.commit == commit:
        code = executed
    else:
        code = _materialize(top, prefix, commit, paths, home, inspection=inspection)
    if parent_commit is not None:
        return code, None
    edits = _changed_tracked(code_root, paths or ['.'], top=top)
    if not edits:
        return code, None
    tree = CommitFiles(code_root, commit, paths)
    return code, (tree, tree.with_tracked_edits(edits))


def verify_route(folder, declared, code_root, commit):
    """A tracked code-root link must select the same tree for a fresh checkout."""
    route = os.path.normpath(os.path.join(folder, declared))
    if route == code_root:
        return
    top, _ = _repository(code_root)
    if os.path.commonpath([top, route]) == top:
        tree = CommitFiles(top, commit, None)
        if tree.realpath(route) != code_root:
            raise SnapshotError('The code_root link differs from the commit. Commit the link and retry.', 'dirty')


def cited(folder, commit, declared, code_paths, home):
    """Materialize the original project route and archive without moving the checkout."""
    top, prefix = _repository(folder)
    tree = CommitFiles(top, commit, None)
    route = tree.realpath(os.path.join(top, prefix, declared))
    if not tree.isdir(route) or os.path.realpath(route) != route:
        raise SnapshotError('The historical code root cannot be established.', 'invalid')
    prefix = os.path.relpath(route, top)
    return _materialize(top, '' if prefix == '.' else prefix, commit, _validated(code_paths), home)


def verify_cache(code, home):
    receipt = os.path.join(home, 'code-integrity', os.path.basename(code.directory))
    if not _intact(code.directory, receipt):
        raise SnapshotError('The cached code changed. Review a fresh plan to restore the committed files.', 'invalid')


def _preview_paths(home, name):
    root = os.path.join(home, 'code-previews')
    os.makedirs(root, mode=0o700, exist_ok=True)
    directory = os.path.join(root, name)
    receipt = directory + '.receipt'
    for path, check in ((root, stat.S_ISDIR), (directory, stat.S_ISDIR), (receipt, stat.S_ISREG)):
        if os.path.lexists(path) and not check(os.lstat(path).st_mode):
            raise SnapshotError('Check the local preview cache. Expected ordinary directories and receipts.', 'invalid')
    return directory, receipt


def _retire_previews(current):
    """Called under the project lock after installation. Leave unknown entries alone."""
    root = os.path.dirname(current)
    with os.scandir(root) as entries:
        for entry in entries:
            if (entry.path == current or not entry.is_dir(follow_symlinks=False)
                    or not _PREVIEW_NAME.fullmatch(entry.name)):
                continue
            receipt = entry.path + '.receipt'
            if not os.path.lexists(receipt) or not stat.S_ISREG(os.lstat(receipt).st_mode):
                continue
            with open(receipt, 'rb') as stream:
                marker = stream.read(len(_RECEIPT_VERSION) + 65)
            if marker.startswith(_RECEIPT_VERSION) and re.fullmatch(b'[0-9a-f]{64}', marker[len(_RECEIPT_VERSION):]):
                _remove(entry.path)
                os.unlink(receipt)


def _execution_paths(home, name):
    return os.path.join(home, CODE, name), os.path.join(home, 'code-integrity', name)


def _claim_preview(home, name):
    """Move a candidate under the project lock. The caller still verifies it as an execution archive."""
    if not os.path.lexists(os.path.join(home, 'code-previews', name)):
        return
    directory, receipt = _execution_paths(home, name)
    source, marker = _preview_paths(home, name)
    if os.path.lexists(directory) or not os.path.exists(source) or not os.path.exists(marker):
        return
    os.makedirs(os.path.dirname(directory), exist_ok=True)
    os.makedirs(os.path.dirname(receipt), exist_ok=True)
    # A missing or mismatched receipt after interruption triggers the ordinary repair.
    # Moving a directory between parents updates its '..' entry. Permit that on
    # the root alone and restore its mode before publishing the receipt.
    descriptor = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fchmod(descriptor, 0o755)
        try:
            os.rename(source, directory)
        finally:
            os.fchmod(descriptor, 0o555)
    finally:
        os.close(descriptor)
    os.replace(marker, receipt)


def _materialize(top, prefix, commit, paths, home, *, inspection=False):
    name = snapshot_name(commit, paths, prefix)
    directory, receipt = _execution_paths(home, name)
    pathspecs = _pathspecs(prefix, paths)
    # A previous import may share an inode with a product. A read-only bit
    # cannot establish that this tree still contains the delivered bytes.
    preview = inspection and not os.path.lexists(directory)
    try:
        if preview:
            directory, receipt = _preview_paths(home, name)
        if _intact(directory, receipt):
            _require_paths(directory, pathspecs)
        else:
            # extract_code checks required paths before publishing a new snapshot.
            _build(top, commit, pathspecs, directory, receipt)
            if preview:
                _retire_previews(directory)
    except (OSError, RecursionError) as exc:
        raise SnapshotError(f'Cannot verify the cached code for {commit[:12]}. Check local storage.',
                            'invalid') from exc
    snapshot_root = os.path.join(directory, prefix) if prefix else directory
    return Snapshot(commit, False, snapshot_root, directory, prefix, os.path.join(top, prefix))


def snapshot_name(commit, code_paths, prefix=''):
    """Keep different roots distinct even if HEAD and the relative selection agree."""
    if not prefix and code_paths is None:
        return commit
    selection = '\n'.join(sorted(code_paths or []))
    if prefix:
        selection = prefix + '\0' + selection
    digest = hashlib.sha256(os.fsencode(selection)).hexdigest()
    return f'{commit}-{digest[:DIGEST_CHARACTERS]}'


def _pathspecs(prefix, paths):
    """Repository-relative pathspecs for git archive run at the top level."""
    if paths is None:
        return [prefix] if prefix else []
    return [f'{prefix}/{path}' if prefix else path for path in paths]


def _require_paths(directory, paths):
    for path in paths:
        target = os.path.join(directory, path)
        if not os.path.exists(target):
            raise SnapshotError(f'The build snapshot lacks {path}. Check export-ignore in .gitattributes '
                                'and commit the shareable file and any required link targets.', 'invalid', files=[path])


def object_repository(top, temporary, revision):
    """Expose objects, never the checkout's attributes, refs, index or config."""
    objects = os.fsdecode(_git(top, 'find local objects', 'rev-parse', '--path-format=absolute',
                               '--git-path', 'objects')).removesuffix('\n')
    if not os.path.isabs(objects) or '\n' in objects or '\r' in objects:
        raise SnapshotError('Cannot archive this repository object path.', 'invalid')
    private = os.path.join(temporary, 'snapshot.git')
    _git(top, 'prepare the snapshot', 'init', '--bare', '--template=', '--quiet', '--initial-branch=main',
         '--object-format=' + ('sha256' if len(revision) == 64 else 'sha1'), private, isolated=True)
    with open(os.path.join(private, 'objects', 'info', 'alternates'), 'xb') as stream:
        stream.write(os.fsencode(objects) + b'\n')
    return private


def _intact(directory, receipt):
    try:
        with open(receipt, 'rb') as stream:
            expected = stream.read(len(_RECEIPT_VERSION) + 65)
        return (expected.startswith(_RECEIPT_VERSION) and os.lstat(directory).st_mode == stat.S_IFDIR | 0o555
                and _RECEIPT_VERSION + integrity.tree_digest(directory, snapshot=True).encode('ascii') == expected)
    except OSError:
        return False


def _archive_clock(private, commit):
    """Anchor relative and human dates to the committer time, including for export-subst.

    Git's date override is an internal interface. Check both sides of the
    commit date with this Git before trusting it, even for a very recent commit.
    """
    def date(clock):
        return _git(private, 'verify the archive clock', 'log', '-1', '--no-walk', '--no-show-signature',
                    '--format=%ct%x00%cr', commit, '--', isolated=True, clock=clock).rstrip(b'\n')

    stamp, _, relative = date(0).partition(b'\0')
    if stamp.isdigit():
        timestamp = int(stamp)
        expected = b'in the future' if timestamp else b'0 seconds ago'
        if relative == expected and date(timestamp + 1) == stamp + b'\x001 second ago':
            return timestamp
    raise SnapshotError('Git cannot fix the archive clock for reproducible date substitutions. '
                        'Use a Git version that supports GIT_TEST_DATE_NOW and retry.', 'git-failed')


def extract_code(top, commit, pathspecs, destination, *, required=()):
    """Use the same Git attributes, path selection and safe extraction for builds and sharing review."""
    with tempfile.TemporaryDirectory() as temporary, tempfile.TemporaryFile(dir=os.path.dirname(destination)) as archive:
        private = object_repository(top, temporary, commit)
        _git(private, f'archive commit {commit}', '-c', 'core.attributesFile=' + os.devnull,
             # %h, %t and %p must not depend on unrelated objects sharing a prefix.
             '-c', 'core.abbrev=no', 'archive', '--format=tar', commit, '--', *pathspecs,
             stdout=archive, seconds=ARCHIVE_SECONDS, isolated=True, clock=_archive_clock(private, commit))
        archive.seek(0)
        _extract(archive, destination)
    _require_paths(destination, pathspecs)
    _require_paths(destination, required)


def _build(top, commit, pathspecs, directory, receipt):
    """Make directory from `git archive commit -- pathspecs`, atomically; a concurrent build's result wins quietly."""
    parent = os.path.dirname(directory)
    os.makedirs(parent, exist_ok=True)
    os.makedirs(os.path.dirname(receipt), exist_ok=True)
    replace = os.path.lexists(directory)
    # Partial names start with '.', so they are never a snapshot name (<commit> or <commit>-<digest>).
    partial = tempfile.mkdtemp(prefix=f'{_PARTIAL}{os.path.basename(directory)}-', dir=parent)
    try:
        extract_code(top, commit, pathspecs, partial)
        _make_read_only(partial)
        expected = integrity.tree_digest(partial, snapshot=True).encode('ascii')
        # Stage the complete replacement before moving a damaged or legacy
        # cache aside. Never follow a replaced root or modify linked files.
        with tempfile.TemporaryDirectory(dir=parent) as staging:
            if replace and os.path.lexists(directory):
                if stat.S_ISDIR(os.lstat(directory).st_mode):
                    # Keep the same parent so renaming a read-only directory
                    # does not require changing its '..' entry.
                    old = tempfile.mkdtemp(prefix=_PARTIAL, dir=parent)
                    os.rename(directory, old)
                    _remove(old)
                else:
                    os.rename(directory, os.path.join(staging, 'old'))
            try:
                os.rename(partial, directory)
            except OSError:
                if integrity.tree_digest(directory, snapshot=True).encode('ascii') != expected:
                    raise
            else:
                partial = None
            marker = os.path.join(staging, 'receipt')
            with open(marker, 'xb') as stream:
                stream.write(_RECEIPT_VERSION + expected)
            os.replace(marker, receipt)
    finally:
        if partial is not None:
            _remove(partial)


def _safe_member(member, destination):
    """tarfile filter: the data filter (nothing outside, no devices, links inside only), and no absolute names at all."""
    if member.name.startswith('/') or os.path.isabs(member.name):
        raise tarfile.AbsolutePathError(member)  # the data filter would strip the '/'; an archive of a commit never has one
    if not (member.isfile() or member.isdir() or member.issym()):
        raise tarfile.SpecialFileError(member)
    return tarfile.data_filter(member, destination)


def _extract(archive, destination):
    try:
        with tarfile.open(fileobj=archive, mode='r:') as tar:
            tar.extractall(destination, filter=_safe_member)
    except tarfile.FilterError as exc:
        raise SnapshotError(f'The archive of the commit holds an entry Tuldok will not extract: {exc}.',
                            'unsafe-archive') from None
    except tarfile.TarError as exc:
        raise SnapshotError(f'The archive of the commit could not be read: {exc}.', 'git-failed') from None


def _make_read_only(root):
    """Directories 0555; files 0444, or 0555 when the owner may execute them; links are left alone."""
    for current, directories, files in os.walk(root, topdown=False):
        for name in files:
            path = os.path.join(current, name)
            mode = os.lstat(path).st_mode
            if stat.S_ISREG(mode):
                os.chmod(path, 0o555 if mode & stat.S_IXUSR else 0o444)
        for name in directories:
            path = os.path.join(current, name)
            if not os.path.islink(path):
                os.chmod(path, 0o555)
    os.chmod(root, 0o555)


def _remove(root):
    """Remove a (possibly read-only) directory tree that this module made."""
    if not os.path.lexists(root):
        return
    os.chmod(root, 0o755)
    for current, directories, _files in os.walk(root):
        for name in directories:
            path = os.path.join(current, name)
            if not os.path.islink(path):
                os.chmod(path, 0o755)
    shutil.rmtree(root)


class CommitFiles:
    """Read paths like a snapshot without extracting or reading regular files.

    Only symlinks need their blob contents. Resolve them component by component
    in the committed tree, never against the author's filesystem.
    """

    def __init__(self, code_root, commit, paths, *, inventory=None):
        self.root = os.path.realpath(code_root)
        self.files = {}
        self.links = {}
        flags = '-rz' if inventory is None else '-rzl'
        listed = _git(code_root, 'list committed inputs', 'ls-tree', flags, commit, '--', *(_validated(paths) or ['.']))
        for entry in listed.split(b'\0'):
            if not entry:
                continue
            header, name = entry.split(b'\t', 1)
            mode, kind, blob, *size = header.split()
            if inventory is not None:
                inventory[os.fsdecode(name)] = (mode, blob.decode('ascii'), int(size[0]) if kind == b'blob' else None)
            if kind != b'blob':
                continue
            path = os.path.join(self.root, os.fsdecode(name))
            self.files[path] = blob
            if mode == b'120000':
                self.links[path] = None
        self._directories()

    def _directories(self):
        self.directories = {self.root}
        for path in self.files:
            parent = os.path.dirname(path)
            while parent not in self.directories:
                self.directories.add(parent)
                parent = os.path.dirname(parent)

    def with_tracked_edits(self, edits):
        """Overlay only tracked edits. A dirty file gets a distinct identity without reading its bytes."""
        top, _ = _repository(self.root)
        view = copy.copy(self)
        view.edits = {os.path.relpath(os.path.join(top, name), self.root) for name in edits}
        view.files, view.links = self.files.copy(), self.links.copy()
        for name in edits:
            path = os.path.join(top, name)
            if os.path.commonpath([path, self.root]) != self.root:
                raise SnapshotError(f'Changed path {name} leaves the code root.', 'invalid')
            view.files.pop(path, None)
            view.links.pop(path, None)
            parent = os.path.dirname(path)
            if os.path.realpath(parent) != parent:
                continue  # a directory was replaced by a link
            try:
                mode = os.lstat(path).st_mode
            except (FileNotFoundError, NotADirectoryError):
                continue
            if stat.S_ISREG(mode) or stat.S_ISLNK(mode):
                view.files[path] = None
            if stat.S_ISLNK(mode):
                view.links[path] = os.readlink(path)
        view._directories()
        return view

    def realpath(self, path, *, missing_ok=False):
        # Keep .. components until any preceding links have been resolved.
        if path != self.root and not path.startswith(self.root + os.sep):
            raise SnapshotError(f'{path} leaves the code root.', 'unsafe-archive')
        pending = path[len(self.root):].split(os.sep)[::-1]
        current = self.root
        followed = 0
        while pending:
            name = pending.pop()
            if current not in self.directories:
                if missing_ok:
                    return None
                raise SnapshotError(f'Cannot follow {path} through {current}.', 'invalid')
            if name in ('', '.'):
                continue
            if name == '..':
                if current == self.root:
                    raise SnapshotError(f'{path} leaves the code root.', 'unsafe-archive')
                current = os.path.dirname(current)
                continue
            child = os.path.join(current, name)
            if child not in self.links:
                current = child
                continue
            followed += 1
            if followed > 40:
                raise SnapshotError(f'Too many links in {path}.', 'invalid')
            if self.links[child] is None:
                self.links[child] = os.fsdecode(_git(self.root, 'read a committed link', 'cat-file', 'blob',
                                                      self.files[child].decode('ascii')))
            target = self.links[child]
            if not target or os.path.isabs(target):
                raise SnapshotError(f'{child} needs a relative link.', 'unsafe-archive')
            pending.extend(reversed(target.split(os.sep)))
        return current

    def kind(self, name):
        path = self.realpath(os.path.join(self.root, name), missing_ok=True)
        if path in self.directories:
            return 'directory'
        return 'file' if path in self.files else None

    def isdir(self, path):
        return path in self.directories

    def islink(self, path):
        return path in self.links

    def regular(self, path):
        if path not in self.files and path not in self.directories:
            raise FileNotFoundError(path)
        return path in self.files and path not in self.links

    def candidates(self, root, counts):
        return (name for name in self.files if name.startswith(root + os.sep))


# --------------------------------------------------------- changed_since

def require_commit(code_root, commit, *, exact=False):
    """Refuse absent revisions. Exact mode also refuses aliases and Git abbreviations."""
    matches = _COMMIT.fullmatch if exact else _COMMIT.match
    if not isinstance(commit, str) or not matches(commit):
        raise SnapshotError(f'{commit!r} is not a full commit id.', 'invalid')
    try:
        resolved = _git(code_root, f'find commit {commit}', 'rev-parse', '--verify', '--quiet', '--end-of-options',
                        f'{commit}^{{commit}}')
    except SnapshotError:
        raise SnapshotError(f'The repository of {code_root} no longer has commit {commit} (a rebase or clean-up '
                            f'may have removed it), so Tuldok cannot tell what changed since it.',
                            'unknown-commit') from None
    if exact and resolved.strip() != commit.encode('ascii'):
        raise SnapshotError('Choose the full object ID of the exact commit.', 'invalid')


class RevisionChanges:
    """One inspection's comparisons to a fixed commit. Keep no history between reads."""

    def __init__(self, code_root, revision, commits):
        self.code_root = code_root
        self.revision = revision
        self.paths = {}
        if not revision or not _COMMIT.fullmatch(revision):
            return
        older = sorted(c for c in commits if isinstance(c, str) and len(c) == len(revision)
                       and _COMMIT.fullmatch(c) and c != revision)
        if older:
            self.paths = self._batch(older)

    def _batch(self, older):
        # Each input line supplies the commit and its one comparison parent. Require
        # Git to echo both IDs, even for identical trees. A final self-comparison
        # distinguishes an empty last diff from output cut off after a header.
        pairs = [f'{c} {self.revision}'.encode('ascii') for c in (*older, self.revision)]
        try:
            raw = _git(self.code_root, 'compare producer commits', 'diff-tree', '--stdin', '--parents',
                       '--always', '--no-abbrev', '--name-status', '--no-renames', '--relative', '-r', '-z',
                       input_data=b'\n'.join(pairs)+b'\n')
        except SnapshotError:
            return {}
        fields = iter(raw.split(b'\0'))
        header = next(fields)
        found = {}
        for commit, expected in zip(older, pairs[:-1], strict=True):
            if header != expected:
                return {}
            paths = set()
            header = next(fields, None)
            while header in (b'A', b'D', b'M', b'T'):
                # Paths can themselves be status letters or look like headers.
                path = next(fields, None)
                if not path:
                    return {}
                paths.add(path.decode('utf-8', 'surrogateescape'))
                header = next(fields, None)
            found[commit] = paths
        return found if header == pairs[-1] and list(fields) == [b''] else {}

    def since(self, commit):
        if commit in self.paths:
            return self.paths[commit]
        # A missing object or unsupported batch format must not invalidate
        # unrelated producers or turn a failed lookup into an empty diff.
        return committed_changes(self.code_root, commit, self.revision)


class WorkTree:
    """What is asked once however many commits one read compares: where the code root and HEAD are, and the uncommitted edits."""

    def __init__(self, code_root, *, commits=()):
        self.code_root = os.path.abspath(os.fspath(code_root))
        self.commits = commits

    @cached_property
    def revisions(self):
        return RevisionChanges(self.code_root, self.head, self.commits)

    @cached_property
    def _place(self):
        try:
            return located(self.code_root)
        except SnapshotError as exc:
            if exc.code != 'no-commit':
                raise
            return *_repository(self.code_root), None

    @property
    def prefix(self):
        return self._place[1]

    @property
    def head(self):
        """The commit HEAD named, or None in a repository without one."""
        return self._place[2]

    @cached_property
    def changed(self):
        edits = _changed_tracked(self.code_root, ['.'], top=self._place[0])
        inside = (_under(self.prefix, path) for path in edits)
        return frozenset(path for path in inside if path)


def changed_since(code_root, commit, *, tree=None):
    """Return the paths, relative to code_root, changed since commit: committed up to HEAD, or not yet committed.

    Only tracked files count. Raises SnapshotError (unknown-commit) when Git
    no longer has the commit. tree is a WorkTree shared by the comparisons of one read.
    """
    tree = tree or WorkTree(code_root)
    code_root = tree.code_root
    if commit == tree.head:     # also refuses a code root outside Git before anything is said of the commit
        return set(tree.changed)
    if tree.head is None:
        require_commit(code_root, commit)
        raise SnapshotError('The work tree has no commit to compare.', 'no-commit')
    return tree.revisions.since(commit) | tree.changed


def committed_changes(code_root, commit, revision):
    """Compare the producer and proposed revisions without consulting the working tree."""
    require_commit(code_root, commit)
    if commit == revision:
        return set()
    committed = _git(code_root, f'compare commit {commit} with {revision}', 'diff', '--name-only', '--no-renames', '-z',
                     '--relative', '--end-of-options', commit, revision, '--')
    return {path for path in committed.decode('utf-8', 'surrogateescape').split('\0') if path}


# ------------------------------------------------------------- file_at

def file_at(directory, commit, path, limit, *, regular_only=False):
    """(blob id, bytes) of path, relative to directory, in commit of directory's repository; None when it has no such file.

    The blob id alone is returned with None for the bytes when limit is None
    (to compare without reading). With regular_only, a symlink counts as absent.
    Raises SnapshotError: not-in-git,
    git-failed, and too-large when the file is over limit bytes.
    """
    return next(files_at(directory, commit, {path: limit}, regular_only=regular_only))


def files_at(directory, commit, limits, *, regular_only=False):
    """Yield file_at answers in request order. List bounded groups and read one verified blob at a time."""
    directory = os.path.abspath(os.fspath(directory))
    _repository(directory)
    yield from _files_from_location(directory, commit, limits, regular_only=regular_only)


def _files_from_location(directory, commit, limits, *, regular_only):
    for entry in _file_entries(directory, commit, limits, regular_only=regular_only):
        yield _read_entry(directory, entry)


def committed_code_root(prefix, declaration):
    """Resolve a declared Git-relative route lexically; never follow a working-tree or Git link."""
    root = posixpath.normpath(posixpath.join(prefix, declaration))
    if root.startswith(('/', '../')) or root == '..' or not root.isprintable() or '\\' in root:
        return None
    return '' if root == '.' else root


def _exact_repository(directory, commit):
    """Locate a project and check its unaliased commit with a single Git process."""
    if not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
        raise SnapshotError(f'{commit!r} is not a full commit id.', 'invalid')
    try:
        data = _git(directory, 'locate the project revision', 'rev-parse', '--is-inside-work-tree',
                    '--show-toplevel', '--show-prefix', '--verify', '--quiet', '--end-of-options',
                    f'{commit}^{{commit}}')
        inside, top, prefix, resolved = _text(data).split('\n')
        if inside == 'true' and resolved == commit:
            return top, prefix.rstrip('/')
    except (SnapshotError, ValueError):
        pass
    # Preserve diagnostics and the fallback for directory names containing newlines.
    top, prefix = _repository(directory)
    require_commit(top, commit, exact=True)
    return top, prefix


class ProjectDocuments:
    """One Git revision for a project manifest, its definitions and accompanying reports."""

    def __init__(self, directory, *, commit=None, exact=False):
        self.top, self.prefix = _exact_repository(directory, commit) if exact else _repository(directory)
        self._following = {}
        self.commit = head(self.top) if commit is None else commit

    def read_regular(self, limits):
        """Read normal repository-relative paths at this already located revision."""
        if any(documents.relative_path_problem(path) for path in limits):
            raise SnapshotError('Choose normal repository-relative paths.', 'invalid')
        yield from _files_from_location(self.top, self.commit, limits, regular_only=True)

    def required_regular(self, paths, limit):
        """Read regular repository files in request order, including repeated paths."""
        paths = tuple(paths)
        limits = dict.fromkeys(paths, limit)
        if any(documents.relative_path_problem(path) for path in limits):
            raise SnapshotError('Choose normal repository-relative paths.', 'invalid')
        entries = {}
        for path, entry in zip(limits, _file_entries(self.top, self.commit, limits, regular_only=True), strict=True):
            if entry is None:
                raise SnapshotError(f'Restore {path} as a regular file at {self.commit}.', 'invalid')
            entries[path] = entry
        return _required_contents(self.top, [entries[path] for path in paths])

    def required(self, local, root, *, following=None, report_missing=False):
        """Read required files in order. Optional hints describe the next local request only."""
        limits = {self._local(name): size for name, size in local.items()}
        limits.update(root)
        ready, self._following = self._following, {}
        if ready and ready.keys() == limits.items():
            return (ready[key] for key in limits.items())
        hints = {}
        if following and len(limits) + len(following) <= 64:
            hints = {self._local(name): size for name, size in following.items()}
            if not hints.keys().isdisjoint(limits):
                hints = {}
        # Look up hint metadata without requiring those files or applying their limits yet.
        paths = limits | dict.fromkeys(hints)
        entries = list(_file_entries(self.top, self.commit, paths, regular_only=True))
        required, extra = entries[:len(limits)], entries[len(limits):]
        if None in required:
            if report_missing:
                path = list(limits)[required.index(None)]
                raise SnapshotError(f'Restore {path} as a regular file at {self.commit}.', 'invalid')
            return None
        if (not extra or None in extra or sum(size for _, size, _ in entries) > 1 << 20
                or any(size > limit for (_, size, _), limit in zip(extra, hints.values(), strict=True))):
            return _required_contents(self.top, required)
        pending = [(blob, size, limit) for (blob, size, _), limit in zip(extra, hints.values(), strict=True)]
        bodies = _required_contents(self.top, required + pending)
        result = [next(bodies) for _ in required]
        self._following = dict(zip(hints.items(), bodies, strict=True))
        return iter(result)

    def _local(self, name):
        return f'{self.prefix}/{name}' if self.prefix else name

    def regular_names(self, directories):
        """List immediate regular files only. Do not follow symlinks or descend into subtrees."""
        paths = [self._local(name) + '/' for name in directories]
        listed = _git(self.top, 'list project documents', 'ls-tree', '-z', self.commit, '--', *paths)
        for line in listed.split(b'\0'):
            header, _, name = line.partition(b'\t')
            if header.startswith((b'100644 blob ', b'100755 blob ')):
                yield os.fsdecode(name).removeprefix(self._local(''))

    def optional(self, paths, *, count, per_file, budget):
        """Read bounded regular documents together. None means present but over the byte budget."""
        entries = _file_entries(self.top, self.commit, dict.fromkeys(paths), regular_only=True)
        selected, sizes = {}, {}
        omitted = 0
        for path, entry in zip(paths, entries):
            if entry is None:
                continue
            if len(selected) >= count:
                omitted += 1
                continue
            blob, size, _ = entry
            if size > min(per_file, budget):
                selected[path] = None
            else:
                selected[path] = blob
                sizes[blob] = size
                budget -= size
        data = dict(read_blobs(self.top, sizes))
        return {path: data.get(blob) for path, blob in selected.items()}, omitted


def _required_contents(directory, entries):
    """Prefetch at most 64 documents and 1 MiB of distinct bodies per group."""
    for offset in range(0, len(entries), 64):
        group = entries[offset:offset + 64]
        sizes = {blob: size for blob, size, limit in group if limit is not None}
        if len(group) == 1 or sum(sizes.values()) > 1 << 20:
            for entry in group:
                yield _read_entry(directory, entry)[1]
            continue
        bodies = dict(read_blobs(directory, sizes))
        for blob, _, limit in group:
            yield None if limit is None else bodies[blob]
        del bodies


def _read_entry(directory, entry):
    if entry is None:
        return None
    blob, size, limit = entry
    return blob, None if limit is None else _read_blob(directory, blob, size)


def file_identity_at(directory, commit, path, limit):
    """Resolve the path in this commit even when we already know the blob's SHA-256."""
    directory = os.path.abspath(os.fspath(directory))
    _repository(directory)
    entry = next(_file_entries(directory, commit, {path: limit}))
    if entry is None:
        return None, None
    blob, size, _ = entry
    return blob, _blob_sha256(directory, blob, size)


@lru_cache(maxsize=256)
def _blob_sha256(directory, blob, size):
    """Cache only digests computed from Git bytes, never run records or whole files."""
    return hashlib.sha256(_read_blob(directory, blob, size)).hexdigest()


def _read_blob(directory, blob, size):
    data = _git(directory, f'read blob {blob}', 'cat-file', 'blob', blob)
    return _verified_blob(blob, size, data)


def read_blobs(directory, sizes):
    """Batch bounded committed objects by ID. Verify the same header and bytes as a single read."""
    if not sizes:
        return
    requests = ''.join(blob + '\n' for blob in sizes).encode('ascii')
    raw = _git(directory, 'read comparison files', 'cat-file', '--batch', input_data=requests)
    start = 0
    for blob, size in sizes.items():
        header = f'{blob} blob {size}\n'.encode('ascii')
        if not raw.startswith(header, start):
            raise SnapshotError(f'Cannot read Git blob {blob} at its reviewed size.', 'git-failed')
        start += len(header)
        end = start + size
        if raw[end:end + 1] != b'\n':
            raise SnapshotError(f'Missing Git record delimiter for blob {blob}.', 'git-failed')
        yield blob, _verified_blob(blob, size, raw[start:end])
        start = end + 1
    if start != len(raw):
        raise SnapshotError('Unexpected data after the requested Git blobs.', 'git-failed')


def _verified_blob(blob, size, data):
    identifier = hashlib.sha1(usedforsecurity=False) if len(blob) == 40 else hashlib.sha256()
    identifier.update(f'blob {size}\0'.encode('ascii'))
    identifier.update(data)
    if len(data) != size or identifier.hexdigest() != blob:
        raise SnapshotError(f'The contents of Git blob {blob} do not match its identifier.', 'git-failed')
    return data


def _file_entries(directory, commit, limits, *, regular_only=False):
    if not isinstance(commit, str) or not _COMMIT.match(commit):
        raise SnapshotError(f'{commit!r} is not a full commit id.', 'invalid')
    paths = list(limits)
    # Bound argument space even for a long chain of dependencies.
    for offset in range(0, len(paths), 64):
        group = paths[offset:offset + 64]
        listed = _git(directory, f'list files in commit {commit[:12]}', 'ls-tree', '-z', '-l', commit, '--', *group)
        entries = {}
        for entry in listed.split(b'\0'):
            head, _, name = entry.partition(b'\t')
            if name:
                entries[name.decode('utf-8', 'surrogateescape')] = head.split()
        for path in group:
            words = entries.get(path, ())
            if len(words) != 4 or words[1] != b'blob' or (regular_only and words[0] not in (b'100644', b'100755')):
                yield None
                continue
            limit = limits[path]
            if not words[3].isdigit():
                raise SnapshotError(f'Cannot read the size of {path} in commit {commit[:12]}.', 'git-failed')
            size = int(words[3])
            if limit is not None and size > limit:
                raise SnapshotError(f'{path} is {size} bytes in commit {commit[:12]}; at most {limit} are read.',
                                    'too-large')
            yield words[2].decode('ascii'), size, limit
