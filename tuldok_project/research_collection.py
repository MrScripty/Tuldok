"""Append newly observed Git recipe sets to a private research library snapshot."""
from contextlib import contextmanager
import fcntl
from graphlib import TopologicalSorter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tempfile

from . import documents, folder, graph, snapshot

FORMAT = 'tuldok_research_map_v1'
MAP_LIMIT = 8 << 20  # The workspace file picker accepts up to 8 MiB.


def _walk_error(error):
    raise error


def _repositories(roots):
    seen = set()
    for root in roots:
        if root.is_symlink() or not root.is_dir():
            raise ValueError(f'Choose a trusted directory, not a link or missing path: {root}')
        for current, directories, files in os.walk(root.resolve(), onerror=_walk_error):
            path = Path(current)
            if '.git' in directories or '.git' in files:
                directories.clear()
                if (path / '.git').is_symlink():
                    raise ValueError(f'Cannot inspect a linked .git entry at {path}.')
                if path not in seen:
                    seen.add(path)
                    yield path
            else:
                directories[:] = sorted(d for d in directories if not d.startswith('.'))


def _projects(repository):
    """Read only manifests and their immediate recipe files from a single observed commit."""
    tree = snapshot.ProjectDocuments(repository)
    if tree.prefix or Path(tree.top).resolve() != repository:
        raise ValueError(f'Git identified a different working tree for {repository}.')
    with tempfile.TemporaryFile() as stream:
        snapshot._git(tree.top, 'list study definitions', 'ls-tree', '-rz', tree.commit, stdout=stream)
        stream.seek(0)
        listing = stream.read((32 << 20) + 1)
    if len(listing) > (32 << 20):
        raise ValueError(f'Git file listing exceeds 32 MiB in {repository}.')
    manifests, recipes, blocked = {}, {}, set()
    for entry in listing.split(b'\0'):
        mode, _, name = entry.partition(b'\t')
        if name.split(b'/')[-1] == b'recipes':
            blocked.add(PurePosixPath(os.fsdecode(name)).parent)
        if not name.endswith(b'.json'):
            continue
        path = PurePosixPath(os.fsdecode(name))
        regular = mode.startswith((b'100644 blob ', b'100755 blob '))
        if path.name == folder.PROJECT_FILE:
            manifests[path.parent] = regular
        elif path.parent.name == 'recipes':
            recipes.setdefault(path.parent.parent, {})[path] = regular
    for base, regular in manifests.items():
        if base in blocked:
            raise ValueError(f'Expected a recipes directory at {repository / base}.')
        files = recipes.get(base, {})
        if not files:
            continue
        manifest = base / folder.PROJECT_FILE
        limits = {str(manifest): folder.PROJECT_LIMIT}
        limits.update((str(path), folder.DEFINITION_LIMIT) for path in files)
        if not regular or not all(files.values()) or any(documents.relative_path_problem(p) for p in limits):
            raise ValueError(f'Expected regular project and recipe files under {repository / base}.')
        contents = tree.required({}, limits)
        if contents is None:
            raise ValueError(f'Cannot read all committed definitions at {repository / base}.')
        project = documents.decode(next(contents))
        if documents.schema_problems('project', project):
            raise ValueError(f'Invalid project manifest at {repository / manifest}.')
        models = [_model(path, raw) for path, raw in zip(files, contents, strict=True)]
        yield tree.commit, project, models


def _model(path, raw):
    recipe = documents.decode(raw)
    if (not documents.is_name(path.stem) or recipe.get('kind') != 'recipe'
            or documents.schema_problems('recipe', recipe)):
        raise ValueError(f'Invalid recipe at {path}.')
    links, peers = {}, []
    for use in graph.uses(recipe):
        if use.role == 'compared':
            peers.append(use.target)
        elif use.role == 'derived':
            links.setdefault(use.target, []).insert(0, 'Design')
        elif use.role.startswith('input:') and use.target.startswith('recipes/'):
            links.setdefault(use.target, []).append('Input · ' + use.role[6:])
    row = dict(id='recipes/' + path.stem, title=recipe['title'], links=links,
               sha256=hashlib.sha256(raw).hexdigest())
    if peers:
        row['comparedWith'] = peers
    settings = recipe.get('run', {}).get('settings')
    if isinstance(settings, dict) and type(settings.get('seed')) is int:
        row['seed'] = settings['seed']
    return row


def _identity(project, models):
    return project, tuple(sorted((m['id'], m.get('sha256')) for m in models if m['id'].startswith('recipes/')))


def _check(rows):
    names = set()
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id']
                or not isinstance(row.get('title'), str) or not row['title']
                or not isinstance(row.get('links'), dict) or row['id'] in names):
            raise ValueError('Incomplete or duplicate entry in the research map.')
        names.add(row['id'])
    for row in rows:
        peers = row.get('comparedWith', [])
        if (not row['links'].keys() <= names
                or any(not isinstance(kinds, list) or not kinds or not all(isinstance(k, str) and k for k in kinds)
                       for kinds in row['links'].values())
                or not isinstance(peers, list) or len(peers) > 50
                or not all(isinstance(p, str) and p in names for p in peers)
                or row['id'] in peers or len(set(peers)) != len(peers)):
            raise ValueError(f"Review the parents and comparisons of {row['id']}.")
    TopologicalSorter({row['id']: row['links'] for row in rows}).prepare()


def _load(raw):
    if raw is None:
        return dict(format=FORMAT, studies=[])
    data = documents.decode(raw, preserve_numbers=True)
    if data.get('format') != FORMAT or not isinstance(data.get('studies'), list):
        raise ValueError('Choose a Tuldok research map JSON file or a new filename.')
    _check(data['studies'])
    for entry in data['studies']:
        if (not isinstance(entry.get('models'), list) or not isinstance(entry.get('project', ''), str)
                or any(not isinstance(m, dict) or not isinstance(m.get('sha256', ''), str)
                       for m in entry['models'])):
            raise ValueError('Invalid study in the saved collection.')
        _check(entry['models'])
    suppliers = {s['id']: (s.get('project'), {m['id'] for m in s['models']}) for s in data['studies']}
    for entry in data['studies']:
        for model in entry['models']:
            origin = model.get('origin')
            if origin is None:
                continue
            if not isinstance(origin, dict) or not all(isinstance(origin.get(key), str) and origin[key]
                    for key in ('study', 'project_id', 'reference', 'run_id', 'import_run_id')):
                raise ValueError('Incomplete import record in the saved map.')
            project, references = suppliers.get(origin['study'], (None, set()))
            if (origin['project_id'] != project or origin['reference'] not in references
                    or (entry['id'], model['id']) == (origin['study'], origin['reference'])):
                raise ValueError('Missing or invalid import source in the saved map.')
    return data


@contextmanager
def _locked(parent):
    fd = os.open(parent, folder.DIRECTORY_FLAGS)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another refresh is publishing in this directory. Try again.') from None
        yield fd
    finally:
        os.close(fd)


def _read(fd, name):
    try:
        return folder.read(fd, name, MAP_LIMIT)
    except folder.Missing:
        return None


def refresh(destination, roots, *, check=False):
    """Refresh is append-only. Identical recipes in separate projects keep separate identities."""
    path = Path(destination)
    if path.suffix != '.json':
        raise ValueError('Choose a .json file for the research library.')
    with _locked(path.parent) as fd:
        before = _read(fd, path.name)
        data = _load(before)
        studies = data['studies']
        known = {_identity(s.get('project'), s['models']) for s in studies}
        ids = {s['id'] for s in studies}
        added, repositories, projects = [], 0, 0
        for repository in _repositories(map(Path, roots)):
            repositories += 1
            for revision, project, models in _projects(repository):
                projects += 1
                _check(models)
                identity = _identity(project['id'], models)
                if identity in known:
                    continue
                key = 'git-' + hashlib.sha256(json.dumps(identity).encode()).hexdigest()
                if key in ids:
                    raise ValueError('Conflicting study IDs in the saved map.')
                title = f"Git snapshot · {project['name']} · {revision[:10]}"
                studies.append(dict(id=key, title=title, project=project['id'], revision=revision,
                                    links={}, models=models))
                added.append(title)
                ids.add(key)
                known.add(identity)
        if not projects:
            raise ValueError('No committed Tuldok recipes found. Choose a Git checkout or its containing directory.')
        if added:
            encoded = documents.render_copy(data).encode()
            if len(encoded) > MAP_LIMIT:
                raise ValueError('Map exceeds 8 MiB. Choose a separate collection for these projects.')
            if not check:
                _publish(path, fd, before, encoded)
        return dict(repositories=repositories, projects=projects, studies=len(studies), added=added, check=check)


def _publish(path, fd, before, encoded):
    target = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with target:
            target.write(encoded)
            target.flush()
            os.fsync(target.fileno())
        if _read(fd, path.name) != before:
            raise ValueError('The saved research map changed during refresh. Check it and retry.')
        os.replace(target.name, path)
    finally:
        Path(target.name).unlink(missing_ok=True)
