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


def _restore_branches(git, listing, revision, saved_branch):
    """Keep only local branches and tags. Never replace an original tip with the mapped commit."""
    refs = {}
    head = None
    for row in listing.splitlines():
        oid, name = row.split(b' ', 1)
        if name == b'HEAD':
            head = oid
        elif name.startswith((b'refs/heads/', b'refs/tags/')):
            if name in refs:
                raise ValueError('Repeated branch or tag in the bundle.')
            refs[name] = oid

    prefix = b'refs/heads/'
    taken = {name[len(prefix):].split(b'/')[0] for name in refs if name.startswith(prefix)}

    def add_branch(base, oid):
        name = base
        suffix = 1
        while name in taken:
            suffix += 1
            name = base + b'-' + str(suffix).encode()
        taken.add(name)
        refs[prefix + name] = oid
        return prefix + name

    selected = revision.encode()
    matches = sorted(name for name, oid in refs.items() if name.startswith(prefix) and oid == selected)
    # Empty means the source never recorded its active branch. None is a
    # recorded detached HEAD. Preserve it even if a branch has the same tip.
    if saved_branch != '':
        branch = prefix + saved_branch.encode() if saved_branch is not None else None
        if head != selected or (branch is not None and branch not in matches):
            raise ValueError('The recorded branch and revision do not match the saved history.')
    elif prefix + b'study' in matches:
        branch = prefix + b'study'
    elif matches:
        branch = matches[0]
    else:
        branch = add_branch(b'study', selected)
    if saved_branch == '' and head and all(oid != head for name, oid in refs.items() if name.startswith(prefix)):
        add_branch(b'bundle-head', head)
    # Git validates ref names, object types and namespace conflicts in one transaction.
    commands = b''.join(b'create ' + name + b'\0' + oid + b'\0' for name, oid in refs.items())
    git('restore local branches and tags', 'update-ref', '--stdin', '-z', input_data=commands)
    if branch is None:
        return None
    git('select the study branch', 'symbolic-ref', 'HEAD', os.fsdecode(branch))
    return os.fsdecode(branch[len(prefix):])


def _checkout(root, bundle, revision, *, keep_branches, saved_branch=''):
    def git(action, *args, input_data=None):
        return snapshot._git(root, action, '-c', 'core.hooksPath=/dev/null', *args, isolated=True,
                             input_data=input_data)

    git('start the local checkout', 'init', '--quiet', '--template=', '--initial-branch=study')
    refs = git('read the complete local study bundle', 'bundle', 'unbundle', bundle)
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
    branch = 'study'
    if keep_branches:
        git('check out the selected commit', 'checkout', '--quiet', '--detach', revision)
        branch = _restore_branches(git, refs, revision, saved_branch)
    else:
        git('check out the selected commit', 'checkout', '--quiet', '-b', branch, revision)
    if git('check for local changes', 'status', '--porcelain'):
        raise ValueError('The checkout differs from its saved revision.')
    return manifests, branch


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
    recorded = {m['id']: m for m in entry['models']}
    for model in restored['models']:
        if model['id'].startswith('recipes/'):
            _verify_recipe(manifest.parent, code, recorded[model['id']], model)
    return manifest.relative_to(root)


def _verify_recipe(project, code, saved, committed):
    """Match optional Map facts to Git, then check the actual files the recipient will use."""
    key = saved['id']
    seed = saved.get('seed')
    if seed is not None and (type(seed) is not int or seed != committed.get('seed')):
        raise ValueError(f'The saved seed for {key} disagrees with the recorded revision.')
    digest = committed.get('settingsSha256')
    if 'settingsSha256' in saved and saved['settingsSha256'] != digest:
        raise ValueError(f'The saved settings digest for {key} disagrees with the recorded revision.')
    raw = folder.read_relative(project, key + '.json', folder.DEFINITION_LIMIT)
    if hashlib.sha256(raw).hexdigest() != saved['sha256']:
        raise ValueError(f'The checked-out recipe bytes for {key} differ from the saved map.')
    if digest is not None:
        path = documents.decode(raw)['run']['settings_file']
        try:
            settings = folder.read_relative(code, path, folder.DEFINITION_LIMIT)
        except (OSError, folder.Unsafe) as exc:
            raise ValueError(f'Cannot read the checked-out settings file for {key}.') from exc
        if hashlib.sha256(settings).hexdigest() != digest:
            raise ValueError(f'The checked-out settings for {key} differ from the recorded revision.')


def _entry_for_project(index, project):
    for study in research_collection._load(index.read_bytes())['studies']:
        if study.get('project') == project:
            return study
    raise ValueError('The saved project has no mapped recipes or analysis.')


def _definitions(entry):
    recipes = sorted((m['id'], m.get('sha256')) for m in entry['models'] if m['id'].startswith('recipes/'))
    return recipes, entry.get('analysisDigest')


def _destination(destination):
    target = Path(destination).absolute()
    target = target.parent.resolve(strict=True) / target.name
    if target.exists() or target.is_symlink():
        raise ValueError('Choose a new folder for the restored checkout.')
    return target


def checkout_backup(checkout, bundle, report):
    """Select the same branch and validate the same manifest for both recovery modes."""
    from .errors import ProjectError

    _, branch = _checkout(checkout, bundle, report['revision'], keep_branches=True,
                          saved_branch=report.get('branch', ''))
    manifest = folder.read_project_file(checkout / report['folder'])
    if not manifest or manifest['id'] != report['project'] or snapshot.head(checkout) != report['revision']:
        raise ProjectError('The recovered checkout differs from the backup.', 'stale')
    warnings = list(report['warnings'])
    if 'branch' not in report:
        warnings.append('This backup did not record the active branch. Check the selected branch before editing.')
    return branch, warnings


def _copy_bundle(root, relative, target, expect):
    """Pass only the private, verified bytes to Git, even if the source is replaced."""
    from . import integrity, saved_products

    with folder.relative_parent(root, relative) as (fd, name):
        size = os.stat(name, dir_fd=fd, follow_symlinks=False).st_size
        saved_products.copy_file(fd, name, target, size)
    if integrity.file_digest(target).hex() != expect:
        raise ValueError('The bundle SHA-256 does not match. Check the archive and its separately saved digest.')


def recover_source(archive, destination, expect):
    """Recover only the verified Git bundle, without trusting the archived SQL."""
    from . import integrity, project_backup

    if not isinstance(expect, str) or not re.fullmatch('[0-9a-f]{64}', expect):
        raise ValueError('Supply the separately recorded backup SHA-256.')
    root = Path(archive).absolute()
    target = _destination(destination)
    if target.is_relative_to(root.resolve()):
        raise ValueError('Choose a new checkout outside the backup.')
    report = project_backup._read_receipt(root, expect)
    # Verify the whole payload and retain only the bundle digest. The private
    # copy must still match it before Git sees any bytes from the archive.
    digests = {'project.bundle': None}
    try:
        integrity.verified_files(root / 'payload', report['payload_sha256'], [], limit=0, digests=digests)
    except OSError as exc:
        raise ValueError('Cannot verify the backup payload. Check the original archive.') from exc
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        bundle = Path(temp) / 'project.bundle'
        _copy_bundle(root, 'payload/project.bundle', bundle, digests['project.bundle'])
        checkout = Path(temp) / 'source'
        checkout.mkdir(mode=0o700)
        branch, warnings = checkout_backup(checkout, bundle, report)
        target.mkdir(mode=0o700)
        checkout.replace(target)
    return dict(format='tuldok_source_recovery_v1', backup=expect, project=report['project'],
                revision=report['revision'], branch=branch, warnings=warnings,
                manifest=str(target / report['folder'] / folder.PROJECT_FILE))


def restore(collection, study, bundle, destination, *, keep_branches=False, expect=None):
    """Trust only explicit local files. A map never supplies a clone URL or destination."""
    if type(keep_branches) is not bool:
        raise ValueError('Choose true or false for keep_branches.')
    if expect is not None and (not isinstance(expect, str) or not re.fullmatch('[0-9a-f]{64}', expect)):
        raise ValueError('Supply the separately recorded bundle SHA-256 as 64 lowercase hex digits.')
    entry = _entry(collection, study)
    bundle = Path(bundle).absolute()
    if bundle.is_symlink() or not bundle.is_file():
        raise ValueError('Choose a local regular Git bundle.')
    target = _destination(destination)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        if expect is not None:
            verified = Path(temp)/'study.bundle'
            _copy_bundle(bundle.parent, bundle.name, verified, expect)
            bundle = verified
        checkout = Path(temp)/'source'
        checkout.mkdir(mode=0o700)
        manifests, branch = _checkout(checkout, bundle, entry['revision'], keep_branches=keep_branches)
        manifest = _verify(checkout, manifests, entry, Path(temp)/'index.json')
        # Claim the new name exclusively, including when someone created an empty folder during verification.
        target.mkdir(mode=0o700)
        checkout.replace(target)
    result = dict(study=study, project=entry['project'], revision=entry['revision'], manifest=str(target/manifest))
    if expect is not None:
        result['bundle_sha256'] = expect
    if keep_branches:
        result['branch'] = branch
    return result
