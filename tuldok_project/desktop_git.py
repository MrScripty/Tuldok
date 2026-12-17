"""Local desktop Git actions. Never exposed by the project HTTP service."""
import hashlib
import os
import tempfile

from . import check, documents, folder, results, snapshot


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


def sharing_review(directory, *, current_only=False):
    """Review the clean HEAD that would travel, including files hidden by ignore rules."""
    top, prefix = snapshot._repository(directory)
    revision = snapshot.head(top)
    if snapshot._git(top, 'check saved work', 'status', '--porcelain=v1', '--untracked-files=normal'):
        raise ValueError('Commit or set aside outstanding changes before exporting.')
    report = check.check_folder(directory)
    if not report.ok:
        first = next(p for p in report.problems if p.severity == 'error')
        raise ValueError(f'Check {first.path} {first.pointer} before sharing. {first.message}')
    warnings = []
    if report.problems:
        warnings.append(f'Review {len(report.problems)} project warnings, including any historical dependencies.')
    # Consider regular blobs only. A submodule pointer or a symlink does not supply the declared bytes.
    present = set()
    tree = snapshot._git(top, 'list committed files', 'ls-tree', '-r', '-z', revision)
    for entry in tree.split(b'\0'):
        if not entry.startswith(b'100'):
            continue
        path = os.fsdecode(entry.split(b'\t', 1)[1])
        while path and path not in present:
            present.add(path)
            path = os.path.dirname(path)
    read = folder.read_folder(directory)
    if read.project is None:
        raise ValueError('The project manifest changed. Reopen the project before sharing.')
    required = {f.path for f in [read.project, *read.definitions, *read.annotations, *read.results]}
    required.update(read.notes)
    required.update(f'annotations/{task}/{name}' for task, files in read.sidecars.items() for name in files)
    missing = {path for path in required if os.path.join(prefix, path) not in present}
    if missing:
        raise ValueError('Saved project files absent from Git include ' + ', '.join(sorted(missing)[:5]))
    root = os.path.realpath(os.path.join(directory, report.project.get('code_root', '.')))
    if os.path.commonpath([root, top]) != top:
        warnings.append('The code root is outside this repository. Document how to obtain the code and inputs.')
    else:
        base = os.path.relpath(root, top)
        selection = report.project.get('code_paths', [])
        for definition in report.definitions.values():
            doc = definition.document
            run = doc.get('run', {})
            if run.get('step') == 'import' and os.path.isabs(run['settings']['source']):
                warnings.append(f'{definition.reference} needs external data. Document acquisition and permissions.')
            if 'earlier_work' in doc:
                continue
            for _, source in check._code_paths(doc):
                if os.path.normpath(os.path.join(base, source)) not in present:
                    warnings.append(f'{definition.reference} needs {source}, absent from the committed tree.')
                elif selection and not any(source == p or source.startswith(p + '/') for p in selection):
                    warnings.append(f'{definition.reference} needs {source}, outside the selected code paths.')
    cited, uncited = set(), []
    for file in read.results:
        commits = {row.commit for row in results.read_results(file.raw.decode('utf-8'))}
        if '' in commits:
            uncited.append(file.path)
        cited.update(commits - {''})
    if uncited:
        warnings.append(f'{len(uncited)} summaries include rows without a source revision, including {uncited[0]}.')
    if cited:
        if current_only:
            warnings.insert(0, 'A snapshot omits cited revisions. Export Git history to preserve source links.')
        else:
            history = snapshot._git(top, 'check source history', 'rev-list', revision)
            absent = cited.difference(history.decode('ascii').splitlines())
            if absent:
                warnings.insert(0, f'{len(absent)} cited revisions unavailable in this history, including '
                                + ', '.join(sorted(absent)[:3]) + '. Supply the source separately.')
    return revision, warnings


def _current_tree(top, temporary, revision):
    """Reference local objects from a private repo. The source refs and index stay untouched."""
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


def bundle(directory, destination, *, current_only=False, reviewed_revision=None):
    """Export a standalone snapshot or the complete history of HEAD to a new local file."""
    if not current_only and snapshot._text(snapshot._git(
            directory, 'check repository history', 'rev-parse', '--is-shallow-repository')) == 'true':
        raise ValueError('This clone has incomplete history. Export a snapshot or use a full clone for history.')
    top, _ = snapshot._repository(directory)
    if reviewed_revision and snapshot.head(top) != reviewed_revision:
        raise ValueError('The revision changed. Review the project again before exporting.')
    destination = os.path.abspath(destination)
    if os.path.commonpath([top, os.path.realpath(destination)]) == top:
        raise ValueError('Save the bundle outside the repository.')
    if snapshot._git(top, 'check saved work', 'status', '--porcelain=v1', '--untracked-files=normal'):
        raise ValueError('Commit or set aside outstanding changes before exporting.')
    # A temporary neighbour keeps partial archives invisible at the chosen name.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(destination)) as temporary:
        source = _current_tree(top, temporary, reviewed_revision or snapshot.head(top)) if current_only else top
        branch = snapshot._text(snapshot._git(source, 'read the current branch', 'branch', '--show-current'))
        refs = ['HEAD'] + (['refs/heads/' + branch] if branch else [])
        archive = os.path.join(temporary, 'project.bundle')
        with open(archive, 'xb') as handle:
            os.fchmod(handle.fileno(), 0o600)
            snapshot._git(source, 'export committed history', 'bundle', 'create', '-', *refs,
                          stdout=handle, seconds=snapshot.ARCHIVE_SECONDS)
        snapshot._git(top, 'verify the bundle', 'bundle', 'verify', archive, seconds=snapshot.ARCHIVE_SECONDS)
        if reviewed_revision:
            heads = snapshot._git(top, 'check reviewed export', 'bundle', 'list-heads', archive, 'HEAD')
            expected = snapshot.head(source) if current_only else reviewed_revision
            if not heads.startswith(expected.encode('ascii') + b' ') or snapshot.head(top) != reviewed_revision:
                raise ValueError('The revision changed. Review the project again before exporting.')
        os.link(archive, destination)
