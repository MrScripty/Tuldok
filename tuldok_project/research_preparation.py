"""Replay trusted preparation functions against private copies of saved runs."""
import hashlib
import inspect
import os
from pathlib import Path, PurePosixPath
import tempfile

from . import documents, folder, saved_products, snapshot

FILE_LIMIT = 256 << 20
RUN_LIMIT = 4096


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _step(ref):
    parsed = documents.parse_reference(ref)
    return parsed and parsed[0] == 'steps'


def validate(study):
    if 'preparations' not in study:
        return
    records = study['preparations']
    sources = study.get('inventorySources')
    if not isinstance(records, list) or not records or not isinstance(sources, list):
        raise ValueError('Expected preparation records and committed inventories.')
    inventories = {}
    for src in sources:
        if (not isinstance(src, dict) or not saved_products._hex(src.get('sha256'), 64)
                or not saved_products._hex(src.get('project'), 32) or not isinstance(src.get('revisions'), list)):
            raise ValueError('Invalid preparation inventory.')
        inventories[src['sha256']] = src['revisions']
    count = 0
    for record in records:
        if (not isinstance(record, dict) or record.keys() != {
                'project', 'revision', 'analysisDigest', 'step', 'sha256', 'scriptSha256', 'runs'}
                or any(record[k] != study.get(k) for k in ('project', 'revision', 'analysisDigest'))
                or not saved_products._hex(record['project'], 32) or not _step(record['step'])
                or not isinstance(record['revision'], str) or not snapshot._COMMIT.fullmatch(record['revision'])
                or not all(saved_products._hex(record[k], 64) for k in ('analysisDigest','sha256','scriptSha256'))
                or not isinstance(record['runs'], list) or not record['runs']):
            raise ValueError('Invalid preparation record for this analysis.')
        seen = set()
        for row in record['runs']:
            count += 1
            if (count > RUN_LIMIT or not isinstance(row, dict)
                    or row.keys() != {'inventory', 'revision', 'run', 'reference', 'subject'}
                    or not isinstance(row['inventory'], str) or row['inventory'] not in inventories
                    or not isinstance(row['revision'], str) or not snapshot._COMMIT.fullmatch(row['revision'])
                    or row['revision'] not in inventories[row['inventory']]
                    or not saved_products._hex(row['run'], 32) or not documents.parse_reference(row['reference'])
                    or not (row['subject'] == '' or documents.is_name(row['subject']))
                    or (row['inventory'], row['run']) in seen):
                raise ValueError('Invalid or excessive preparation run list.')
            seen.add((row['inventory'], row['run']))


def _analysis(studies, project, revision, step, outputs):
    from . import research_collection as maps

    if not _step(step) or not isinstance(outputs, dict) or not 1 <= len(outputs) <= 64:
        raise ValueError('Choose a step and 1 to 64 input files to reproduce.')
    tree = snapshot.ProjectDocuments(project, commit=revision)
    snapshot.require_commit(tree.top, revision, exact=True)
    contents = tree.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT, step+'.json': folder.DEFINITION_LIMIT}, {})
    if contents is None:
        raise ValueError('The project or requested step is missing from this revision.')
    manifest, definition = map(documents.decode, contents)
    found = [analysis for _, item, _, analysis, _ in maps._projects(Path(tree.top), revision)
             if item == manifest and analysis]
    if len(found) != 1:
        raise ValueError('Choose one committed analysis project with no recipes.')
    matches = [s for s in studies if s.get('project') == manifest['id'] and s.get('revision') == revision
               and all(s.get(k) == v for k, v in found[0].items())]
    if len(matches) != 1:
        raise ValueError('Refresh the Map with this exact analysis revision and check for duplicate entries.')
    code = snapshot.committed_code_root(tree.prefix, manifest.get('code_root', '.'))
    sources = {PurePosixPath(name) for name in definition['run'].get('sources', [])}
    paths = []
    for name, callback in outputs.items():
        if (code is None or documents.relative_path_problem(name) or not callable(callback)
                or not sources.intersection((PurePosixPath(name), *PurePosixPath(name).parents))):
            raise ValueError('Each output must be a declared source path paired with a trusted function.')
        paths.append(str(PurePosixPath(code)/name))
    return matches[0], [_digest(raw) for raw in tree.required_regular(paths, FILE_LIMIT)]


def _exports(products, study, library):
    if not isinstance(products, dict) or not 1 <= len(products) <= 64:
        raise ValueError('Supply the saved inventories declared by the analysis.')
    exports = {}
    for alias, pair in products.items():
        if not documents.is_name(alias) or not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError('Name each saved directory and its expected inventory digest.')
        root, expected = Path(pair[0]), pair[1]
        if library.resolve().is_relative_to(root.resolve()):
            raise ValueError('Keep the Map outside saved products.')
        raw = folder.read_relative(root, saved_products.MANIFEST, saved_products.LIMIT)
        if _digest(raw) != expected or saved_products.verify(root) != documents.decode(raw):
            raise ValueError(f'Check the saved inventory and products for {alias}.')
        runs = {(r['reference'],r['subject']): r for r in documents.decode(raw)['products']}
        exports[alias] = root, expected, runs
    if {h for _,h,_ in exports.values()} != {s['sha256'] for s in study['inventorySources']}:
        raise ValueError('Supply exactly the inventories declared by the analysis.')
    return exports


def _script(callback):
    source = Path(inspect.getsourcefile(callback))
    return _digest(folder.read_relative(source.parent, source.name, 16 << 20))


def _generate(exports, callback, expected, root):
    requested = {}

    def select(alias, reference, subject=''):
        if alias not in exports or (reference, subject) not in exports[alias][2]:
            raise ValueError(f'Unknown preparation input {alias} {reference} {subject}.')
        source, digest, runs = exports[alias]
        item = runs[reference, subject]
        key = digest, item['run_id']
        if key not in requested:
            if item['scratch'] or item['adopted'] or len(requested) >= RUN_LIMIT:
                raise ValueError('Select at most 4096 committed runs.')
            private = root/digest
            private.mkdir(exist_ok=True)
            fd = os.open(source/item['run_id'], folder.DIRECTORY_FLAGS)
            try:
                saved_products._copy(fd, private/item['run_id'])
            finally:
                os.close(fd)
            saved_products._verify_run(private, item)
            requested[key] = item
        return root/digest/item['run_id']

    script = _script(callback)
    callback(select, root/'output')
    if not requested or _script(callback) != script:
        raise ValueError('Select saved runs and keep the preparation file unchanged during replay.')
    if _digest(folder.read_relative(root, 'output', FILE_LIMIT)) != expected:
        raise ValueError('The regenerated file differs from the committed analysis input.')
    rows = []
    for (digest, run), item in sorted(requested.items()):
        saved_products._verify_run(root/digest, item)
        rows.append(dict(inventory=digest, revision=item['commit'], run=run,
                         reference=item['reference'], subject=item['subject']))
    return dict(sha256=expected, scriptSha256=script, runs=rows)


def replay(collection, project, revision, step, products, outputs, check):
    from . import research_collection as maps

    path = Path(collection)
    if path.suffix != '.json' or type(check) is not bool:
        raise ValueError('Choose a private Map JSON and a boolean check option.')
    before = folder.read_relative(path.parent, path.name, maps.MAP_LIMIT)
    data = maps._load(before)
    study, expected = _analysis(data['studies'], project, revision, step, outputs)
    exports = _exports(products, study, path)
    records = study.setdefault('preparations', [])
    results = []
    updated = False
    for callback, digest in zip(tuple(outputs.values()), expected, strict=True):
        with tempfile.TemporaryDirectory() as root:
            fields = _generate(exports, callback, digest, Path(root))
        record = dict(project=study['project'], revision=revision, analysisDigest=study['analysisDigest'],
                      step=step, **fields)
        results.append(record)
        if record not in records:
            records.append(record)
            updated = True
    validate(study)
    if _exports(products, study, path) != exports:
        raise ValueError('Saved products changed during preparation.')
    with maps._locked(path.parent) as fd:
        if maps._read(fd, path.name) != before:
            raise ValueError('The research Map changed during replay. Check it and retry.')
        if updated:
            maps._save(path, fd, before, data, check)
    return dict(study=study['id'], preparations=results, updated=updated, check=check)
