"""Local desktop Git actions. Never exposed by the project HTTP service."""
import hashlib
import os
import tempfile

from . import check, dependencies, documents, folder, local_inputs, results, snapshot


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
    review = review_export(directory, current_only=current_only)
    return review['revision'], review['warnings']


def _check_export(directory, inventory=None):
    """Check the clean HEAD that would travel, including files hidden by ignore rules."""
    top, prefix = snapshot._repository(directory)
    revision = snapshot.head(top)
    if snapshot._git(top, 'check saved work', 'status', '--porcelain=v1', '--untracked-files=normal'):
        raise ValueError('Commit or set aside outstanding changes before exporting.')
    read = folder.read_folder(directory)
    report = check.check_folder(read)
    if not report.ok:
        first = next(p for p in report.problems if p.severity == 'error')
        raise ValueError(f'Check {first.path} {first.pointer} before sharing. {first.message}')
    warnings = []
    if report.problems:
        warnings.append(f'Review {len(report.problems)} project warnings, including any historical dependencies.')
    # Saved project files must be regular blobs.
    tree = snapshot.CommitFiles(top, revision, None, inventory=inventory)
    present = {os.path.relpath(name, top) for name in tree.files if not tree.islink(name)}
    if read.project is None:
        raise ValueError('The project manifest changed. Reopen the project before sharing.')
    required = {f.path for f in [read.project, *read.definitions, *read.annotations, *read.results]}
    required.update(read.notes)
    required.update(f'annotations/{task}/{name}' for task, files in read.sidecars.items() for name in files)
    missing = {path for path in required if os.path.join(prefix, path) not in present}
    if missing:
        raise ValueError('Saved project files absent from Git include ' + ', '.join(sorted(missing)[:5]))
    manifest = snapshot._git(top, 'read the committed manifest', 'cat-file', 'blob',
                             revision + ':' + os.path.join(prefix, folder.PROJECT_FILE))
    if documents.decode(manifest.decode('utf-8')) != report.project:
        raise ValueError('The committed manifest differs from the reviewed project. Check tuldok.json.')
    declared = report.project.get('code_root', '.')
    route = os.path.join(top, prefix, declared)
    remedy = (f'tuldok.json code_root {declared!r} is unavailable in the committed tree. '
              'Commit the relative link and shareable code or name the tracked directory directly.')
    try:
        root = tree.realpath(route)
    except snapshot.SnapshotError as exc:
        raise ValueError(remedy) from exc
    if not tree.isdir(root) or root != os.path.realpath(route):
        raise ValueError(remedy)
    base = os.path.relpath(root, top)
    selection = report.project.get('code_paths', [])

    # A committed link can supply an entire directory. Check the logical names
    # inside the actual archive, where both the links and their targets must exist.
    sources = {}
    runnable = []
    inputs = (dict(reference=d.reference, local_inputs=d.document.get('run', {}).get('local_inputs', {}))
              for d in report.definitions.values())
    for (key, digest), users in local_inputs.bindings(inputs).items():
        refs = ', '.join(step['reference'] for step in users)
        kind = 'directory' if digest.startswith('tree:') else 'file'
        warnings.append(f'Supply local input {key} separately for {refs}. Tuldok checks the {kind} digest.')
    for definition in report.definitions.values():
        doc = definition.document
        run = doc.get('run', {})
        if run.get('step') == 'import' and os.path.isabs(run['settings']['source']):
            warnings.append(f'{definition.reference} needs external data. Document acquisition and permissions.')
        if doc.get('earlier_work', {}).get('rebuild') in ('no', 'needs-work'):
            continue
        runnable.append(definition)
        for declared in dependencies.declared_paths(doc):
            sources[os.path.normpath(os.path.join(base, declared.name))] = definition.reference

    def missing_source(path):
        return ValueError(f'{sources[path]} requires {path}, missing from the recipient build snapshot. '
                          'Check .gitignore, export-ignore and code_paths. Commit only shareable sources '
                          'and required link targets. Declare private data as an external import.')

    for path in selection:
        name = os.path.join(root, path)
        if name not in tree.files and not tree.isdir(name):
            relative = os.path.relpath(name, top)
            if relative in sources:
                raise missing_source(relative)
            raise ValueError(f'tuldok.json code_paths missing from the committed tree include {path}. '
                             'Commit the shareable code or remove the entry. '
                             'Keep private data separate and declare it as an external import.')
    if selection or runnable:
        # Use only the committed attributes. Local .git/info/attributes cannot travel with the bundle.
        with tempfile.TemporaryDirectory() as temporary:
            destination = os.path.join(temporary, 'build')
            os.mkdir(destination)
            code_prefix = '' if base == '.' else base
            try:
                snapshot.extract_code(top, revision, snapshot._pathspecs(code_prefix, selection or None),
                                      destination, required=sorted(sources))
            except snapshot.SnapshotError as exc:
                for path in exc.files:
                    for source in sources:
                        if source == path or source.startswith(path + '/'):
                            raise missing_source(source) from exc
                raise ValueError(str(exc)) from exc
            def committed_kind(name):
                return tree.kind(os.path.join(code_prefix, name))

            for definition in runnable:
                try:
                    dependencies.verify_export(definition.document, os.path.join(destination, code_prefix), committed_kind)
                except snapshot.SnapshotError as exc:
                    path = os.path.normpath(os.path.join(base, exc.files[0]))
                    sources[path] = definition.reference
                    raise missing_source(path) from exc
    return top, prefix, revision, read, warnings, base


def review_export(directory, *, current_only=False):
    """One committed inventory for the desktop, CLI and local Python callers."""
    from . import export_evidence
    inventory = {}
    top, prefix, revision, read, warnings, base = _check_export(directory, inventory)
    saved_reports, proposal_bases = [], []
    comparisons, incomplete = export_evidence.review(top, read.project.document['id'], inventory,
                                                     prefix, base, warnings, saved_reports=saved_reports,
                                                     proposal_bases=proposal_bases)
    cited = {run['commit'] for row in comparisons for run in row['runs'].values()}
    cited.update(row['revision'] for row in saved_reports)
    cited.update(row['revision'] for row in proposal_bases)
    uncited = []
    for file in read.results:
        commits = {row.commit for row in results.read_results(file.raw.decode('utf-8'))}
        if '' in commits:
            uncited.append(file.path)
        cited.update(commits - {''})
    if uncited:
        warnings.append(f'{len(uncited)} summaries include rows without a source revision, including {uncited[0]}.')
    absent = set()
    if cited:
        if current_only:
            warnings.insert(0, 'A snapshot omits cited revisions. Export Git history to preserve source links.')
        else:
            history = snapshot._git(top, 'check source history', 'rev-list', revision)
            absent = cited.difference(history.decode('ascii').splitlines())
            if absent:
                label = 'revision' if len(absent) == 1 else 'revisions'
                warnings.insert(0, f'{len(absent)} cited {label} unavailable in this history, including '
                                + ', '.join(sorted(absent)[:3]) + '. Supply the source separately.')
    for row in comparisons:
        for run in row['runs'].values():
            run['source'] = 'omitted' if current_only else 'unavailable' if run['commit'] in absent else 'included'
    for row in saved_reports:
        source = 'omitted' if current_only else 'unavailable' if row['revision'] in absent else 'included'
        consequence = ('A snapshot omits the pinned revision; its saved-report recheck needs the original Git history.'
                       if current_only else 'Supply the missing source history before a recipient recheck.'
                       if source == 'unavailable' else 'Git history carries the pinned revision; recheck the report separately.')
        warnings.append(f"Saved comparison {export_evidence.display(row['path'])} cites {row['revision']} "
                        f"· revision {source}. {consequence} Citation metadata only; report and values unchecked.")
    for row in proposal_bases:
        source = 'omitted' if current_only else 'unavailable' if row['revision'] in absent else 'included'
        remedy = ('Choose Git history to carry the proposal basis.' if current_only
                  else 'Supply the missing source history before reopening the proposal.' if source == 'unavailable'
                  else 'Reopen the proposal separately to check the cited files.')
        linked = (' Its linked comparison may require another evidence revision; '
                  'this preview did not check whether that revision will travel.'
                  if source == 'included' and row['linked_comparison'] else '')
        warnings.append(f"Decision proposal {export_evidence.display(row['path'])} cites {row['revision']} "
                        f"· basis revision {source}. {remedy} Citation metadata only; proposal and evidence unchecked."
                        f"{linked}")
    evidence = export_evidence.lines(comparisons, incomplete)
    text = _inventory(prefix, inventory, evidence, warnings, current_only)
    return dict(revision=revision, current_only=current_only, warnings=warnings, inventory=text,
                comparisons=comparisons, incomplete=incomplete)


def preview(directory, revision, warnings, *, current_only=False):
    """Format a file listing for callers with their own revision and warnings."""
    top, prefix = snapshot._repository(directory)
    inventory = {}
    snapshot.CommitFiles(top, revision, None, inventory=inventory)
    return _inventory(prefix, inventory, [], warnings, current_only)


def _inventory(prefix, inventory, evidence, warnings, current_only):
    from . import export_evidence
    paths, total = [], 0
    for path, (_, _, size) in inventory.items():
        total += size or 0
        paths.append((f'{size} B' if size is not None else 'Git link') + '   ' + export_evidence.display(path))
    scope = ('One new commit with the current tree. Choose Git history for the original revisions and contributions.'
             if current_only else 'Current tree and all earlier commits reachable from this revision. '
             'Older commits may include deleted files. Review history in Git before sharing.')
    notes = [scope, f'Project at {prefix or "."} · {len(paths):,} tracked entries · {total:,} bytes in current blobs',
             'Check every tracked path for private material. The bundle covers the whole repository tree.',
             'The recipient clones the bundle, opens the project and connects their own interpreter on Train. '
             'Review the study plan to regenerate local data, fits, case measurements and logs. '
             'The private product store, database and local runtime settings stay here.']
    notes[2:2] = evidence
    notes.extend(warnings)
    notes.append('Current revision · uncompressed sizes\n' + '\n'.join(paths))
    return '\n\n'.join(notes)


def _current_tree(top, temporary, revision):
    """Reference local objects from a private repo. The source refs and index stay untouched."""
    tree = snapshot._text(snapshot._git(top, 'find the committed tree', 'rev-parse', revision + '^{tree}'))
    private = snapshot.object_repository(top, temporary, revision)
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
    _, _, revision, _, _, _ = _check_export(directory)
    if reviewed_revision and revision != reviewed_revision:
        raise ValueError('The revision changed. Review the project again before exporting.')
    # A temporary neighbour keeps partial archives invisible at the chosen name.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(destination)) as temporary:
        source = _current_tree(top, temporary, revision) if current_only else top
        branch = snapshot._text(snapshot._git(source, 'read the current branch', 'branch', '--show-current'))
        refs = ['HEAD'] + (['refs/heads/' + branch] if branch else [])
        archive = os.path.join(temporary, 'project.bundle')
        with open(archive, 'xb') as handle:
            os.fchmod(handle.fileno(), 0o600)
            snapshot._git(source, 'export committed history', 'bundle', 'create', '-', *refs,
                          stdout=handle, seconds=snapshot.ARCHIVE_SECONDS)
        snapshot._git(top, 'verify the bundle', 'bundle', 'verify', archive, seconds=snapshot.ARCHIVE_SECONDS)
        heads = snapshot._git(top, 'check reviewed export', 'bundle', 'list-heads', archive, 'HEAD')
        expected = snapshot.head(source) if current_only else revision
        if not heads.startswith(expected.encode('ascii') + b' ') or snapshot.head(top) != revision:
            raise ValueError('The revision changed. Review the project again before exporting.')
        os.link(archive, destination)
