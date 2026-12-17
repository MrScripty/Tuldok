"""Local desktop Git actions. Never exposed by the project HTTP service."""
import hashlib
import os
import tempfile

from . import documents, folder, snapshot


def initialize(directory):
    """Start a fresh local repository for a desktop project."""
    snapshot._git(directory, 'initialize the repository', 'init', '--initial-branch=main', '--quiet')


def project_changes(directory):
    """Review only saved research files. Code and other changes belong in the user's Git client."""
    _, prefix = snapshot._repository(directory)
    fields = snapshot._git(directory, 'list project changes', 'status', '--porcelain=v1', '-z',
                           '--no-renames', '--untracked-files=all', '--', '.').split(b'\0')
    changes = []
    for field in fields:
        if not field:
            continue
        path = os.fsdecode(field[3:])
        if prefix:
            path = path.removeprefix(prefix + '/')
        parts = path.split('/')
        if (not path or any(part in ('', '.', '..') or not part.isprintable() for part in parts)
                or not (path in (folder.PROJECT_FILE, 'README.md')
                        or len(parts) == 2 and parts[0] in documents.KINDS and path.endswith('.json')
                        or len(parts) == 2 and parts[0] == 'results' and path.endswith('.csv')
                        or len(parts) == 2 and parts[0] == 'annotations' and path.endswith('.jsonl')
                        or parts[0] == 'notes' and path.endswith('.md'))):
            raise ValueError('The project has other changed files. Review and commit them with Git first.')
        if field[:2] not in (b' M', b' D', b'??'):
            raise ValueError('Review staged or conflicting changes using Git first.')
        digest = None
        if field[:2] != b' D':
            # A fresh descriptor walk refuses links, including a replaced parent.
            fd = os.open(directory, folder.DIRECTORY_FLAGS)
            try:
                for part in parts[:-1]:
                    child = os.open(part, folder.DIRECTORY_FLAGS, dir_fd=fd)
                    os.close(fd)
                    fd = child
                digest = hashlib.sha256(folder.read(fd, parts[-1], folder.LINES_LIMIT)).hexdigest()
            finally:
                os.close(fd)
        changes.append((path, digest))
    return sorted(changes)


def commit_project(directory, reviewed, message):
    """Only the paths and bytes reviewed on this machine may enter the commit."""
    if not message.strip() or not reviewed or project_changes(directory) != reviewed:
        raise ValueError('Review the current changes and give the commit a message.')
    paths = [path for path, _ in reviewed]
    snapshot._git(directory, 'identify the author', 'var', 'GIT_AUTHOR_IDENT')
    snapshot._git(directory, 'stage project changes', 'add', '--', *paths)
    snapshot._git(directory, 'commit project changes', 'commit', '--only', '-m', message, '--', *paths)
    return snapshot.head(directory)


def _current_tree(top, temporary):
    """Reference local objects from a private repo. The source refs and index stay untouched."""
    revision = snapshot.head(top)
    tree = snapshot._text(snapshot._git(top, 'find the committed tree', 'rev-parse', revision + '^{tree}'))
    objects = os.fsdecode(snapshot._git(top, 'find local objects', 'rev-parse', '--path-format=absolute',
                                       '--git-path', 'objects')).removesuffix('\n')
    if not os.path.isabs(objects) or '\n' in objects or '\r' in objects:
        raise ValueError('Cannot export this repository object path.')
    private = os.path.join(temporary, 'snapshot.git')
    snapshot._git(top, 'prepare the snapshot', 'init', '--bare', '--quiet', '--initial-branch=main',
                  '--object-format=' + ('sha256' if len(tree) == 64 else 'sha1'), private)
    with open(os.path.join(private, 'objects', 'info', 'alternates'), 'xb') as stream:
        stream.write(os.fsencode(objects) + b'\n')
    commit = snapshot._text(snapshot._git(private, 'record the snapshot', '-c', 'user.name=Tuldok',
                                          '-c', 'user.email=snapshot@example.invalid', 'commit-tree', tree,
                                          '-m', 'Research snapshot of ' + revision))
    snapshot._git(private, 'set the snapshot branch', 'update-ref', 'refs/heads/main', commit)
    return private


def bundle(directory, destination, *, current_only=False):
    """Export a standalone snapshot or the complete history of HEAD to a new local file."""
    if not current_only and snapshot._text(snapshot._git(
            directory, 'check repository history', 'rev-parse', '--is-shallow-repository')) == 'true':
        raise ValueError('This clone has incomplete history. Export a snapshot or use a full clone for history.')
    top, _ = snapshot._repository(directory)
    destination = os.path.abspath(destination)
    if os.path.commonpath([top, os.path.realpath(destination)]) == top:
        raise ValueError('Save the bundle outside the repository.')
    if snapshot._git(top, 'check saved work', 'status', '--porcelain=v1', '--untracked-files=normal'):
        raise ValueError('Commit or set aside outstanding changes before exporting.')
    # A temporary neighbour keeps partial archives invisible at the chosen name.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(destination)) as temporary:
        source = _current_tree(top, temporary) if current_only else top
        branch = snapshot._text(snapshot._git(source, 'read the current branch', 'branch', '--show-current'))
        refs = ['HEAD'] + (['refs/heads/' + branch] if branch else [])
        archive = os.path.join(temporary, 'project.bundle')
        with open(archive, 'xb') as handle:
            os.fchmod(handle.fileno(), 0o600)
            snapshot._git(source, 'export committed history', 'bundle', 'create', '-', *refs,
                          stdout=handle, seconds=snapshot.ARCHIVE_SECONDS)
        snapshot._git(top, 'verify the bundle', 'bundle', 'verify', archive, seconds=snapshot.ARCHIVE_SECONDS)
        os.link(archive, destination)
