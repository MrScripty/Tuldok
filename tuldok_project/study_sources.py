"""Restore a pinned local research checkout without attaching a database or executing its code."""
import hashlib
import os
from pathlib import Path
import re
import tempfile

from . import check, documents, folder, research_collection, snapshot


def _entry(collection, study):
    path = Path(collection).absolute()
    raw = folder.read_relative(path.parent, path.name, research_collection.MAP_LIMIT)
    studies = research_collection._load(raw)['studies']
    entry = next((item for item in studies if item['id'] == study), None)
    if not entry:
        raise ValueError('Choose a study ID from the saved map.')
    revision = entry.get('revision')
    if not entry.get('project') or not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('This entry needs a recorded project ID and full Git revision.')
    return entry


def _checkout(root, bundle, revision):
    def git(action, *args):
        return snapshot._git(root, action, '-c', 'core.hooksPath=/dev/null', *args, isolated=True)

    git('start the local checkout', 'init', '--quiet', '--template=', '--initial-branch=study')
    git('read the complete local study bundle', 'bundle', 'unbundle', bundle)
    if git('find the saved revision in this bundle', 'cat-file', '-t', revision) != b'commit\n':
        raise ValueError('The saved revision must identify a commit.')
    with tempfile.TemporaryFile() as stream:
        snapshot._git(root, 'inspect the saved source tree', 'ls-tree', '-rz', revision,
                      isolated=True, stdout=stream)
        stream.seek(0)
        listing = stream.read((32 << 20) + 1)
    if len(listing) > 32 << 20:
        raise ValueError('The Git file listing exceeds 32 MiB.')
    manifests = []
    for item in listing.split(b'\0'):
        if not item:
            continue
        metadata, name = item.split(b'\t', 1)
        if metadata.split()[0] not in (b'100644', b'100755'):
            raise ValueError('Use Git directly for a study containing links or submodules.')
        if name.split(b'/')[-1] == b'tuldok.json':
            manifests.append(root / os.fsdecode(name))
    git('check out the selected commit', 'checkout', '--quiet', '-b', 'study', revision)
    if git('check for local changes', 'status', '--porcelain'):
        raise ValueError('The checkout differs from its saved revision.')
    return manifests


def _verify(root, manifests, entry, index):
    paths = []
    for path in manifests:
        raw = folder.read_relative(root, path.relative_to(root).as_posix(), folder.PROJECT_LIMIT)
        if documents.decode(raw).get('id') == entry['project']:
            paths.append(path)
    if len(paths) != 1:
        raise ValueError('Expected exactly one manifest for the recorded project ID in this revision.')
    manifest = paths[0]
    project = folder.read_project_file(manifest.parent)
    if project is None:
        raise ValueError('Check the saved project manifest.')
    code = (manifest.parent / project.get('code_root', '.')).resolve()
    if not code.is_relative_to(root):
        raise ValueError('The study code root must be inside the restored repository.')
    report = check.check_folder(manifest.parent)
    if not report.ok:
        error = next(p for p in report.problems if p.severity == 'error')
        raise ValueError(f'Check the saved project at {error.path}. {error.message}')
    # Use the same committed definitions and inventory digests as a fresh library scan.
    research_collection.refresh(index, [root])
    restored = _entry_for_project(index, entry['project'])
    if restored['revision'] != entry['revision'] or _definitions(entry) != _definitions(restored):
        raise ValueError('The saved recipes or analysis do not match the recorded revision.')
    for key, digest in _definitions(entry)[0]:
        raw = folder.read_relative(manifest.parent, key + '.json', folder.DEFINITION_LIMIT)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('The checked-out recipe bytes differ from the saved map.')
    return manifest.relative_to(root)


def _entry_for_project(index, project):
    for study in research_collection._load(index.read_bytes())['studies']:
        if study.get('project') == project:
            return study
    raise ValueError('The saved project has no mapped recipes or analysis.')


def _definitions(entry):
    recipes = sorted((m['id'], m.get('sha256')) for m in entry['models'] if m['id'].startswith('recipes/'))
    return recipes, entry.get('analysisDigest')


def restore(collection, study, bundle, destination):
    """Trust only explicit local files. A map never supplies a clone URL or destination."""
    entry = _entry(collection, study)
    bundle = Path(bundle).absolute()
    if bundle.is_symlink() or not bundle.is_file():
        raise ValueError('Choose a local regular Git bundle.')
    target = Path(destination).absolute()
    target = target.parent.resolve(strict=True) / target.name
    if target.exists() or target.is_symlink():
        raise ValueError('Choose a new folder for the restored checkout.')
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        checkout = Path(temp)/'source'
        checkout.mkdir(mode=0o700)
        manifests = _checkout(checkout, bundle, entry['revision'])
        manifest = _verify(checkout, manifests, entry, Path(temp)/'index.json')
        # Claim the new name exclusively, including when someone created an empty folder during verification.
        target.mkdir(mode=0o700)
        checkout.replace(target)
    return dict(study=study, project=entry['project'], revision=entry['revision'], manifest=str(target/manifest))
