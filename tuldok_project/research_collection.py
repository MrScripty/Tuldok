"""Append newly observed Git recipe sets to a private research library snapshot."""
from contextlib import closing, contextmanager
import fcntl
from graphlib import TopologicalSorter
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath
import tempfile

from . import documents, folder, graph, research_preparation, research_results, saved_products, snapshot

FORMAT = 'tuldok_research_map_v1'
MAP_LIMIT = 8 << 20  # The workspace file picker accepts up to 8 MiB.


def _walk_error(error):
    raise error


def _checkouts(root):
    """Look ahead on slow directory walks. Only the caller reads Git or edits the Map."""
    if (root / '.git').exists():
        yield root
        return

    from concurrent.futures import ThreadPoolExecutor
    from queue import Full, Queue
    from threading import Event

    pending = Queue(maxsize=128)
    stopped = Event()

    def send(path):
        while not stopped.is_set():
            try:
                pending.put(path, timeout=0.05)
                return
            except Full:
                pass

    def discover():
        try:
            for current, directories, files in os.walk(root, onerror=_walk_error):
                if stopped.is_set():
                    return
                if '.git' in directories or '.git' in files:
                    directories.clear()
                    send(Path(current))
                else:
                    directories[:] = sorted(d for d in directories if not d.startswith('.'))
        finally:
            send(None)

    with ThreadPoolExecutor(1, thread_name_prefix='tuldok-map') as pool:
        walk = pool.submit(discover)
        try:
            yield from iter(pending.get, None)
            walk.result()
        finally:
            stopped.set()


def _repositories(roots):
    seen = set()
    for root in roots:
        if root.is_symlink() or not root.is_dir():
            raise ValueError(f'Choose a trusted directory, not a link or missing path: {root}')
        with closing(_checkouts(root.resolve())) as paths:
            for path in paths:
                if (path / '.git').is_symlink() or path.resolve() != path:
                    raise ValueError(f'Cannot inspect a linked .git entry at {path}.')
                if not (path / '.git').exists():
                    raise ValueError(f'Checkout disappeared during discovery at {path}.')
                if path not in seen:
                    seen.add(path)
                    yield path


def _branch_names(repository):
    """Pin local heads before reading definitions. Group aliases by object ID."""
    tips = {}
    with tempfile.TemporaryFile() as stream:
        snapshot._git(repository, 'list local experiment branches', 'for-each-ref', '--count=65',
                      '--sort=refname', '--format=%(objectname) %(refname:strip=2)', 'refs/heads/', stdout=stream)
        stream.seek(0)
        raw = stream.read(65537)
    if len(raw) > 65536 or raw.count(b'\n') > 64:
        raise ValueError(f'Choose a checkout with up to 64 local branches and 64 KiB of refs: {repository}')
    for line in raw.decode('utf-8').split('\n'):
        if line:
            revision, name = line.split(' ', 1)
            tips.setdefault(revision, []).append(name)
    return tips


def _tips(repository):
    tips = {snapshot.head(repository): [], **_branch_names(repository)}
    for revision, names in tips.items():
        yield revision, _history(repository, revision, names)


def _history(repository, revision, names):
    raw = snapshot._git(repository, 'read Git parent commits', 'log', '--first-parent', '-65',
                        '--no-show-signature', '--no-notes', '--format=%H %P', revision)
    lines = [line.split() for line in raw.decode('ascii').splitlines()]
    if not lines or lines[0][0] != revision:
        raise ValueError('Choose the full object ID of a local Git commit.')
    return dict(gitBranches=names, gitParents=lines[0][1:], gitFirstParentPath=[row[0] for row in lines[1:]])


def _definitions(repository, revision):
    """Inspect definitions and declared inventory sources from one commit."""
    tree = snapshot.ProjectDocuments(repository, commit=revision)
    if tree.prefix or Path(tree.top).resolve() != repository:
        raise ValueError(f'Git identified a different working tree for {repository}.')
    with tempfile.TemporaryFile() as stream:
        snapshot._git(tree.top, 'list study definitions', 'ls-tree', '-rz', tree.commit, stdout=stream)
        stream.seek(0)
        listing = stream.read((32 << 20) + 1)
    if len(listing) > (32 << 20):
        raise ValueError(f'Git file listing exceeds 32 MiB in {repository}.')
    manifests, recipes, steps, benchmarks, inventories, blocked = {}, {}, {}, {}, {}, set()
    for entry in listing.split(b'\0'):
        mode, _, name = entry.partition(b'\t')
        if name.split(b'/')[-1] in (b'recipes', b'steps', b'benchmarks'):
            blocked.add(PurePosixPath(os.fsdecode(name)).parent)
        if not name.endswith(b'.json'):
            continue
        path = PurePosixPath(os.fsdecode(name))
        regular = mode.startswith((b'100644 blob ', b'100755 blob '))
        if path.name == saved_products.MANIFEST or path.name.endswith('-products.json'):
            inventories[path] = regular
        if path.name == folder.PROJECT_FILE:
            manifests[path.parent] = regular
        elif path.parent.name == 'recipes':
            recipes.setdefault(path.parent.parent, {})[path] = regular
        elif path.parent.name == 'steps':
            steps.setdefault(path.parent.parent, {})[path] = regular
        elif path.parent.name == 'benchmarks':
            benchmarks.setdefault(path.parent.parent, {})[path] = regular
    for base, regular in manifests.items():
        if base in blocked:
            raise ValueError(f'Expected regular definition directories at {repository / base}.')
        files = recipes.get(base) or (steps.get(base, {}) | benchmarks.get(base, {}))
        if not files:
            continue
        manifest = base / folder.PROJECT_FILE
        limits = {str(manifest): folder.PROJECT_LIMIT}
        limits.update((str(path), folder.DEFINITION_LIMIT) for path in files)
        if not regular or not all(files.values()) or any(documents.relative_path_problem(p) for p in limits):
            raise ValueError(f'Expected regular project and definition files under {repository / base}.')
        contents = tree.required({}, limits)
        if contents is None:
            raise ValueError(f'Cannot read all committed definitions at {repository / base}.')
        project = documents.decode(next(contents))
        if documents.schema_problems('project', project):
            raise ValueError(f'Invalid project manifest at {repository / manifest}.')
        yield tree, listing, base, project, dict(zip(files, contents, strict=True)), inventories, base in recipes


def _projects(repository, revision=None):
    for tree, _, base, project, files, inventories, training in _definitions(repository, revision):
        if training:
            yield tree.commit, project, _models(tree, base, project, files.items()), {}, None
            continue
        analysis, prior, _, _ = _analysis(tree, base, project, files.items(), inventories)
        previous = [prior] if prior else []
        # Earlier versions only scanned steps when a study also contained benchmarks.
        steps = [(path, raw) for path, raw in files.items() if path.parent.name == 'steps']
        if steps and len(steps) != len(files):
            old, older, _, _ = _analysis(tree, base, project, steps, inventories)
            previous.append(old)
            if older:
                previous.append(older)
        yield tree.commit, project, [], analysis, previous


def _analysis(tree, base, project, definitions, inventories):
    """Keep analyses at study level. Inventory membership is not proof of use."""
    code = snapshot.committed_code_root(str(base), project.get('code_root', '.'))
    sources, hashes = set(), []
    for path, raw in definitions:
        kind = 'step' if path.parent.name == 'steps' else 'benchmark'
        definition = documents.decode(raw)
        if (not documents.is_name(path.stem) or definition.get('kind') != kind
                or documents.schema_problems(kind, definition)):
            raise ValueError(f'Invalid {kind} at {path}.')
        hashes.append((path.name, hashlib.sha256(raw).hexdigest()))
        if code is not None:
            for name in definition.get('run', {}).get('sources', []):
                if documents.relative_path_problem(name):
                    raise ValueError(f'Invalid source path at {path}.')
                sources.add(PurePosixPath(code) / name)
    selected = [p for p in inventories if p in sources or any(parent in sources for parent in p.parents)]
    evidence, original, manifests_used = [], [], set()
    if selected:
        if len(selected) > 64 or any(not inventories[p] or documents.relative_path_problem(str(p)) for p in selected):
            raise ValueError('Expected up to 64 regular product inventories per analysis.')
        contents = tree.required({}, {str(p): saved_products.LIMIT for p in selected})
        if contents is None:
            raise ValueError('Cannot read a committed product inventory.')
        for path, raw in zip(selected, contents, strict=True):
            record = documents.decode(raw)
            if record.get('format') not in saved_products.FORMATS:
                continue
            saved_products._check(record)
            manifests_used.add(path)
            revisions = sorted({r['commit'] for r in record['products'] if not r['scratch'] and not r['adopted']})
            source = dict(project=record['project_id'], revisions=revisions, sha256=hashlib.sha256(raw).hexdigest())
            evidence.append(source)
            if record['format'] == saved_products.FORMAT:
                original.append(source)

    def metadata(sources):
        digest = hashlib.sha256(json.dumps([hashes, sources]).encode()).hexdigest()
        return dict(analysisDigest=digest, inventorySources=sources)

    # Prior releases omitted inventories with input history, including in mixed selections.
    prior = metadata(original) if len(original) != len(evidence) else None
    return metadata(evidence), prior, sources, manifests_used


def _link_analyses(studies, repaired):
    """Resolve again after discovery so a later scan can supply a missing project."""
    by_project = {}
    for study in studies:
        by_project.setdefault(study.get('project'), []).append(study)
    changed = []
    for study in studies:
        if 'analysisDigest' not in study:
            continue
        sources = study.get('inventorySources')
        if not isinstance(sources, list) or not isinstance(study['analysisDigest'], str):
            raise ValueError('Invalid analysis metadata.')
        roles = ('Inventory project only', 'Inventory revision')
        links = {k: v for k, v in study['links'].items() if v not in ([roles[0]], [roles[1]])}
        for source in sources:
            if (not isinstance(source, dict) or not isinstance(source.get('project'), str)
                    or not isinstance(source.get('revisions'), list)
                    or not all(isinstance(r, str) and r for r in source['revisions'])):
                raise ValueError('Invalid analysis source metadata.')
            if source['project'] == study.get('project'):
                continue
            candidates = by_project.get(source['project'], [])
            exact = False
            for revision in source['revisions']:
                matches = [s for s in candidates if s.get('revision') == revision]
                if len(matches) == 1:
                    links.setdefault(matches[0]['id'], [roles[1]])
                    exact = True
            if not exact and len(candidates) == 1:
                links.setdefault(candidates[0]['id'], [roles[0]])
        if links != study['links'] or study['id'] in repaired:
            study['links'] = links
            changed.append(study['title'])
    _check(studies)
    return changed


def _models(tree, base, project, definitions):
    """Resolve regular settings alongside the recipes from the same committed tree."""
    requests = {}
    models = [_model(path, raw, settings_files=requests) for path, raw in definitions]
    code = snapshot.committed_code_root(str(base), project.get('code_root', '.'))
    if code is None or not requests:
        return models
    paths = {str(PurePosixPath(code) / file): rows for file, rows in requests.items()}
    names = list(paths)
    for start in range(0, len(names), 8):
        selected, _ = tree.optional(names[start:start+8], count=8, per_file=folder.DEFINITION_LIMIT,
                                    budget=8 * folder.DEFINITION_LIMIT)
        for name, raw in selected.items():
            if raw is None:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            try:
                seed = documents.decode(raw).get('seed')
            except (ValueError, RecursionError):
                # Arbitrary trainers can use non-JSON formats. Never run a parser supplied by the project.
                seed = None
            for model in paths[name]:
                model['settingsSha256'] = digest
                if type(seed) is int:
                    model['seed'] = seed
    return models


def _model(path, raw, *, settings_files=None):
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
    run = recipe.get('run', {})
    settings = run.get('settings')
    file = run.get('settings_file')
    if settings_files is not None and 'settings' not in run and not documents.relative_path_problem(file):
        settings_files.setdefault(file, []).append(row)
    if isinstance(settings, dict) and type(settings.get('seed')) is int:
        row['seed'] = settings['seed']
    return row


def _identity(project, models, analysis=None):
    if analysis is not None:
        if not isinstance(analysis, str):
            raise ValueError('Invalid analysis digest.')
        return project, analysis

    def key(row):
        recipe = row['id'], row.get('sha256')
        return (*recipe, row['settingsSha256']) if 'settingsSha256' in row else recipe

    return project, tuple(sorted(key(m) for m in models if m['id'].startswith('recipes/')))


def _identities(studies):
    return {_identity(s.get('project'), s['models'], s.get('analysisDigest')) for s in studies}


def _study_id(identity, studies, analysis):
    key = 'git-' + hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    # A repaired analysis keeps its original ID, which can also be the hash of
    # a later genuine v1-only snapshot. Give the new entry its own stable key.
    if analysis and any(s['id'] == key and s.get('project') == identity[0] and 'analysisDigest' in s
                        for s in studies):
        key = 'git-' + hashlib.sha256(json.dumps(['analysis', identity]).encode()).hexdigest()
    return key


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


_BACKUP_COUNTS = ('runs', 'products', 'checkpoints')
_BACKUP_FIELDS = ('project', 'revision', 'sha256', *_BACKUP_COUNTS)


def _check_backups(study):
    records = study.get('projectBackups', [])
    seen = set()
    if not isinstance(records, list):
        raise ValueError('Expected a list of project backups.')
    for record in records:
        if (not isinstance(record, dict) or record.keys() != set(_BACKUP_FIELDS)
                or not all(isinstance(record[k], str) for k in ('project', 'revision', 'sha256'))
                or not re.fullmatch('[0-9a-f]{32}', record['project'])
                or not snapshot._COMMIT.fullmatch(record['revision'])
                or (record['project'], record['revision']) != (study.get('project'), study.get('revision'))
                or not re.fullmatch('[0-9a-f]{64}', record['sha256']) or record['sha256'] in seen
                or any(type(record[k]) is not int or not 0 <= record[k] < 2**53 for k in _BACKUP_COUNTS)
                or record['products'] > record['runs']):
            raise ValueError(f"Invalid project backup record for {study['id']}.")
        seen.add(record['sha256'])
    totals = study.get('publishedCheckpoints', {})
    if not isinstance(totals, dict) or not totals.keys() <= seen:
        raise ValueError(f"Expected published checkpoint counts by backup digest for {study['id']}.")
    for record in records:
        count = totals.get(record['sha256'], record['checkpoints'])
        if type(count) is not int or not record['checkpoints'] <= count < 2**53:
            raise ValueError(f"Invalid published checkpoint count for {study['id']}.")


def _load(raw):
    from . import study_review

    if raw is None:
        return dict(format=FORMAT, studies=[])
    data = documents.decode(raw, preserve_numbers=True)
    if data.get('format') != FORMAT or not isinstance(data.get('studies'), list):
        raise ValueError('Choose a Tuldok research map JSON file or a new filename.')
    _check(data['studies'])
    for entry in data['studies']:
        research_results.validate(entry)
        research_preparation.validate(entry)
        if (not isinstance(entry.get('models'), list) or not isinstance(entry.get('project', ''), str)
                or any(not isinstance(m, dict) or not isinstance(m.get('sha256', ''), str)
                       or not isinstance(m.get('settingsSha256', ''), str)
                       for m in entry['models'])):
            raise ValueError('Invalid study in the saved collection.')
        _check(entry['models'])
        _check_backups(entry)
    research_results.check_graphs(data['studies'])
    study_review.exclusions(data['studies'])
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


def _observations(repository, branches, revisions, with_branch_names):
    if revisions:
        names = _branch_names(repository) if with_branch_names else {}
        for revision in dict.fromkeys(revisions):
            tip = _history(repository, revision, names.get(revision, []))
            projects = list(_projects(repository, revision))
            if not projects:
                raise ValueError(f'No committed Tuldok recipes, steps or benchmarks found at {revision}.')
            for project in projects:
                yield project, tip
        return
    if not branches:
        for project in _projects(repository):
            yield project, None
        return
    for revision, tip in _tips(repository):
        for project in _projects(repository, revision):
            yield project, tip


def _add_settings(study, models):
    """Fill gaps left by older readers without replacing curated models or links."""
    saved = {m['id']: m for m in study['models']}
    changed = False
    for model in models:
        row = saved.get(model['id'])
        if 'settingsSha256' not in model or not row or row.get('sha256') != model['sha256']:
            continue
        for field in ('settingsSha256', 'seed'):
            if field not in model:
                continue
            if row.get(field) is None:
                row[field] = model[field]
                changed = True
            elif type(row[field]) is not type(model[field]) or row[field] != model[field]:
                raise ValueError(f"Check {field} for {row['id']} in {study['title']}. "
                                 "The saved value disagrees with the committed settings.")
    return changed


def _record_tip(study, tip):
    names = study.get('gitBranches', [])
    if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
        raise ValueError('Invalid saved Git branch names.')
    observed = dict(tip, gitBranches=sorted(set(names).union(tip['gitBranches'])))
    # A shallow checkout can omit parents already seen in a full clone.
    for key in ('gitParents', 'gitFirstParentPath'):
        saved = study.get(key, [])
        if not isinstance(saved, list) or not all(isinstance(c, str) and c for c in saved):
            raise ValueError('Invalid saved Git revision list.')
        if len(saved) > len(observed[key]) and saved[:len(observed[key])] == observed[key]:
            observed[key] = saved
    if all(study.get(k) == v for k, v in observed.items()):
        return False
    study.update(observed)
    return True


def map_backups(destination, backups, *, check=False, checkpoints=False):
    """Record verified receipts for exact project revisions, without persisting local paths."""
    from . import project_backup
    from .errors import ProjectError

    path = Path(destination)
    if path.suffix != '.json' or not backups:
        raise ValueError('Choose an existing .json research library and at least one backup.')
    before = folder.read_relative(path.parent, path.name, MAP_LIMIT)
    data = _load(before)
    by_identity = {}
    for study in data['studies']:
        if isinstance(study.get('revision'), str):
            by_identity.setdefault((study.get('project'), study['revision']), []).append(study)
    matched, unmatched, changed = set(), set(), set()
    for number, (directory, digest) in enumerate(backups, 1):
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError(f'Backup {number} requires a separately recorded SHA-256.')
        try:
            if checkpoints:
                inventory = project_backup.verify(directory, digest, include_checkpoints=True)
                report = inventory['backup']
                total = len(inventory['output_checkpoints'])
            else:
                report = project_backup.verify(directory, digest)
        except ProjectError as exc:
            raise ValueError(f'Cannot verify backup {number}. {exc}') from exc
        targets = by_identity.get((report['project'], report['revision']))
        if not targets:
            unmatched.add(digest)
            continue
        matched.add(digest)
        record = {key: report[key] for key in _BACKUP_FIELDS}
        for study in targets:
            records = study.setdefault('projectBackups', [])
            previous = next((r for r in records if r['sha256'] == digest), None)
            if previous is None:
                records.append(record)
                changed.add(study['id'])
            elif previous != record:
                raise ValueError(f"Saved backup counts conflict with the receipt for {study['id']}.")
            if checkpoints:
                counts = study.setdefault('publishedCheckpoints', {})
                if digest not in counts:
                    counts[digest] = total
                    changed.add(study['id'])
                elif counts[digest] != total:
                    raise ValueError(f"Published checkpoint counts conflict for {study['id']}.")
    updated = []
    for study in data['studies']:
        if study['id'] in changed:
            _check_backups(study)
            study['projectBackups'].sort(key=lambda r: r['sha256'])
            updated.append(study['id'])
    # Hashing large archives must not hold up unrelated library refreshes.
    with _locked(path.parent) as fd:
        if _read(fd, path.name) != before:
            raise ValueError('The research map changed during backup verification. Check it and retry.')
        if updated:
            _save(path, fd, before, data, check)
    return dict(matched=len(matched), unmatched=sorted(unmatched), updated=updated, check=check)


def review_study(collection, project, revision, *, exclude=None):
    """Read exclusions or atomically record one in the chosen private library."""
    from . import study_review

    path = Path(collection)
    with _locked(path.parent) as fd:
        before = _read(fd, path.name)
        data = _load(before)
        result = study_review.review(data['studies'], project, revision, exclude)
        if result['updated']:
            _save(path, fd, before, data, False)
    return result


def _save(path, fd, before, data, check):
    # A compact Map has one trailing newline. Avoid rebuilding a discarded indented copy.
    compact = before and before.endswith(b'\n') and before.find(b'\n') == len(before) - 1
    encoded = None if compact else documents.render_copy(data).encode()
    if encoded is None or len(encoded) > MAP_LIMIT:
        encoded = documents.render_copy(data, indent=None).encode()
    if len(encoded) > MAP_LIMIT:
        raise ValueError('Map exceeds 8 MiB. Choose a separate collection for these projects.')
    if not check:
        _publish(path, fd, before, encoded)


def refresh(destination, roots, *, check=False, branches=False, revisions=(), with_branch_names=False):
    """Append new snapshots and resolve inventory links against all known projects."""
    path = Path(destination)
    if path.suffix != '.json':
        raise ValueError('Choose a .json file for the research library.')
    if with_branch_names and not revisions:
        raise ValueError('Use --with-branch-names with --revision to select specific commits.')
    if revisions:
        roots = list(roots)
        if branches or len(roots) != 1 or not (Path(roots[0]) / '.git').exists():
            raise ValueError('Choose one Git checkout and omit --branches when selecting revisions.')
        if (not isinstance(revisions, (list, tuple)) or len(revisions) > 64
                or not all(isinstance(r, str) and snapshot._COMMIT.fullmatch(r) for r in revisions)):
            raise ValueError('Choose up to 64 full Git commit IDs.')
    with _locked(path.parent) as fd, closing(_repositories(map(Path, roots))) as checkouts:
        before = _read(fd, path.name)
        data = _load(before)
        studies = data['studies']
        known = _identities(studies)
        ids = {s['id'] for s in studies}
        repaired = set()
        updated = []
        added, repositories, projects = [], 0, 0
        for repository in checkouts:
            repositories += 1
            observations = _observations(repository, branches, revisions, with_branch_names)
            for (revision, project, models, analysis, prior), tip in observations:
                projects += 1
                _check(models)
                identity = _identity(project['id'], models, analysis.get('analysisDigest'))
                has_settings = any('settingsSha256' in m for m in models)
                if analysis or tip or has_settings:
                    existing = [s for s in studies if s.get('project') == project['id']
                                and s.get('revision') == revision and bool(s['models']) == bool(models)]
                    if existing:
                        for study in existing:
                            enriched = has_settings and _add_settings(study, models)
                            if enriched:
                                known = _identities(studies)
                            if (tip and _record_tip(study, tip)) or enriched:
                                updated.append(study['title'])
                        # Only repair an exact match to the previous scanner's output.
                        # Preserve curated entries and stable IDs used by reports and other links.
                        if prior and len(existing) == 1 and any(
                                all(existing[0].get(k) == v for k, v in version.items()) for version in prior):
                            existing[0].update(analysis)
                            repaired.add(existing[0]['id'])
                            known = _identities(studies)
                        continue
                if identity in known and not tip:
                    continue
                key = _study_id((identity, revision) if tip else identity, studies, analysis)
                if key in ids:
                    raise ValueError('Conflicting study IDs in the saved map.')
                label = 'Analysis' if analysis else 'Git snapshot'
                title = f"{label} · {project['name']} · {revision[:10]}"
                studies.append(dict(id=key, title=title, project=project['id'], revision=revision,
                                    links={}, models=models, **analysis, **(tip or {})))
                added.append(title)
                ids.add(key)
                known.add(identity)
        if not projects:
            raise ValueError('No committed Tuldok recipes, steps or benchmarks found. Choose a Git checkout or its directory.')
        linked = _link_analyses(studies, repaired)
        if added or linked or updated:
            _save(path, fd, before, data, check)
        result = dict(repositories=repositories, projects=projects, studies=len(studies), added=added, linked=linked, check=check)
        if branches or updated:
            result['updated'] = updated
        return result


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
