"""Project code dependencies as delivered to the command, independent of checkout location."""
from dataclasses import dataclass
import hashlib
import json
import os
import re
import stat
import zipfile

from . import documents, freeze_groups, image_pixels, integrity, local, snapshot, steps


@dataclass(frozen=True)
class DeclaredPath:
    pointer: str
    name: str
    directory: bool = False
    serving: bool = False
    imported: bool = False


def declared_paths(document):
    """Classify each dependency where it is declared, independently of its diagnostic pointer."""
    def sources(holder, *prefix):
        if isinstance(holder.get('sources'), list):
            for index, value in enumerate(holder['sources']):
                yield DeclaredPath(documents.pointer(*prefix, 'sources', index), value, directory=True)

    run = document.get('run')
    if isinstance(run, dict):
        if 'settings_file' in run:
            yield DeclaredPath('/run/settings_file', run['settings_file'])
        yield from sources(run, 'run')
        settings = run.get('settings')
        source = settings.get('source') if run.get('step') == 'import' and isinstance(settings, dict) else None
        if isinstance(source, str) and source and not source.startswith('/'):
            yield DeclaredPath('/run/settings/source', source, imported=True)
    serve = document.get('serve')
    if isinstance(serve, dict) and 'module_file' in serve:
        yield DeclaredPath('/serve/module_file', serve['module_file'], serving=True)
    if 'config_file' in document:
        yield DeclaredPath('/config_file', document['config_file'])
    yield from sources(document)
    install = document.get('install')
    if isinstance(install, dict) and 'requirements' in install:
        yield DeclaredPath('/install/requirements', install['requirements'])


def _literal(word):
    return bool(word) and not os.path.isabs(word) and '{' not in word


def python_search(env, flags, *, directory=''):
    # -I implies both -E and -P. Safe path removes the implicit cwd only.
    # A literal dot or empty component in a nonempty PYTHONPATH still names it.
    if flags.intersection('EI'):
        env = {}
    search = [] if flags.intersection('IP') or env.get('PYTHONSAFEPATH') else [directory]
    path = env.get('PYTHONPATH')
    for entry in path.split(os.pathsep) if path else ():
        if entry and (not _literal(entry) or '..' in entry.split('/')):
            raise _invalid(entry)
        directory = os.path.normpath(entry)
        directory = '' if directory == '.' else directory
        if directory not in search:
            search.append(directory)
    return search


def module_files(root, module, search, committed_kind, *, entry=True, allow_archives=True):
    """Resolve imports and -m identically. Only an entry package needs __main__."""
    def kind(name):
        if committed_kind:
            try:
                return committed_kind(name)
            except snapshot.SnapshotError as exc:
                raise _invalid(name) from exc
        path = os.path.join(root, name)
        if os.path.isdir(path):
            return 'directory'
        return 'file' if os.path.lexists(path) else None

    def archive_path(directory):
        # zipimport accepts paths inside archives regardless of filename.
        # Bind the first file on the path, including linked archives.
        prefix = ''
        for part in directory.split('/'):
            prefix = os.path.join(prefix, part)
            if kind(prefix) == 'file':
                return prefix
        return None

    parts = module.split('.')
    # runpy accepts names such as "make-data". Only path boundaries matter here.
    if any(not part or '/' in part or '{' in part for part in parts):
        raise _invalid(module)
    # Keep every archive dependency, even when it contains no candidate.
    # Use its delivered directory table without importing or extracting code.
    archives = {}
    locations = []
    for directory in search:
        archive = archive_path(directory) if directory else None
        if archive and archive not in archives:
            if not allow_archives:
                raise _invalid(archive)
            yield archive
            path = os.path.realpath(os.path.join(root, archive))
            base = os.path.realpath(root)
            if os.path.commonpath([base, path]) != base or not os.path.isfile(path):
                raise _invalid(archive)
            try:
                with zipfile.ZipFile(path) as source:
                    archives[archive] = set(source.namelist())
            except (OSError, ValueError, zipfile.BadZipFile) as exc:
                raise _invalid(archive) from exc
        locations.append((directory, archive))

    def exists(path, archive, *, directory=False):
        if archive:
            member = path[len(archive) + 1:]
            return (member + '/' if directory else member) in archives[archive]
        return kind(path) == ('directory' if directory else 'file')

    # A regular package stops the search at this level. Only namespace
    # packages combine portions from multiple roots. A later package cannot
    # contribute __main__ (or a submodule) to an earlier regular package.
    for index, part in enumerate(parts):
        portions = []
        for prefix, archive in locations:
            path = os.path.join(prefix, part)
            initializer = path + '/__init__.py'
            if exists(initializer, archive):
                if not archive:
                    yield initializer
                locations = [(path, archive)]
                break
            if exists(path + '.py', archive):
                if index != len(parts) - 1:
                    raise _invalid(path + '/' + parts[index + 1] + '.py')
                if not archive:
                    yield path + '.py'
                return
            if exists(path, archive, directory=True):
                portions.append((path, archive))
        else:
            if not portions:
                if index == 0:
                    # ZIP member names alone do not create a namespace
                    # portion. zipimport needs an explicit directory entry.
                    for prefix, archive in locations:
                        if archive:
                            path = os.path.join(prefix, part)
                            member = path[len(archive) + 1:] + '/'
                            if any(name.startswith(member) for name in archives[archive]):
                                raise _invalid(path)
                    return  # No local package. Installed modules belong to the environment.
                raise _invalid(os.path.join(locations[0][0], part + '.py'))
            locations = portions

    if not entry:
        return
    for prefix, archive in locations:
        main = prefix + '/__main__.py'
        if exists(prefix + '/__main__/__init__.py', archive):
            raise _invalid(main)
        if exists(main, archive):
            if not archive:
                yield main
            return
    raise _invalid(locations[0][0] + '/__main__.py')


def python_files(entry, root, env, committed_kind, actual, *, allow_archives=True):
    if not entry:
        return
    kind, argument, flags, _ = entry
    if kind == 'module':
        search = python_search(env, flags)
        if actual is not None and search != python_search(actual, flags):
            raise snapshot.SnapshotError('The Python module search differs from the project. '
                                         'Declare PYTHONPATH and PYTHONSAFEPATH in run.env.', 'invalid')
        yield from module_files(root, argument, search, committed_kind, allow_archives=allow_archives)
    elif _literal(argument):
        name = argument.removeprefix('./')
        yield name + '/__main__.py' if os.path.isdir(os.path.join(root, name)) else name


def _env_command(args, env):
    """Consume env options before assignments. Refuse ambiguous cwd or split-string wrappers."""
    options = True
    words = iter(args)
    for word in words:
        if options and word == '--':
            options = False
        elif options and word in ('-', '-i', '--ignore-environment'):
            env.clear()
        elif options and word in ('-u', '--unset'):
            env.pop(next(words, None), None)
        elif options and word.startswith(('-u', '--unset=')):
            env.pop(word[2:] if word.startswith('-u') else word[8:], None)
        elif options and word.startswith('-'):
            raise _invalid('env ' + word)
        elif '=' in word:
            options = False
            key, value = word.split('=', 1)
            env[key] = value
        else:
            return [word, *words]
    raise _invalid('env')


def command_files(command, root, pythonpath='', *, safe_path='', committed_kind=None, runtime_env=None):
    """Literal project entry points shared by run capture and archive preflight."""
    if not command:
        return
    env = {'PYTHONPATH': pythonpath, 'PYTHONSAFEPATH': safe_path}
    actual = None if runtime_env is None else {key: runtime_env.get(key) for key in env}
    program, *args = command
    while True:
        if '/' in program and _literal(program):
            yield program.removeprefix('./')
        interpreter = os.path.basename(program)
        if interpreter != 'env':
            break
        if actual is not None:
            _env_command(args, actual)
        program, *args = _env_command(args, env)
    if re.fullmatch(r'(?:python|pypy)(?:[0-9]+(?:\.[0-9]+)*)?[dt]?', interpreter):
        yield from python_files(documents.python_entry(args), root, env, committed_kind, actual)
    elif interpreter in ('sh', 'bash', 'dash', 'zsh'):
        words = iter(args)
        for word in words:
            if word == '--':
                word = next(words, '')
            elif word in ('-o', '+o', '-O', '+O'):
                next(words, None)
                continue
            elif word.startswith('-'):
                if word == '-' or 'c' in word or 's' in word:
                    return
                continue
            if _literal(word):
                yield word.removeprefix('./')
            return


def _invalid(path):
    return snapshot.SnapshotError(f'Cannot verify {path} in the build snapshot. Check code_paths, '
                                  'export-ignore, links and required files.', 'invalid', files=[path])


def source(root, name, *, directory=False, edits=None):
    """Bind logical and physical paths, executable mode, membership and bytes.

    Follow linked subtrees, rejecting cycles and paths outside the supplied root.
    A digest per declared source keeps the local record small even for large trees.
    """
    if documents.relative_path_problem(name):
        raise _invalid(name)
    root = os.path.realpath(root)
    digest = hashlib.sha256(b'tuldok-source-v1\0')
    count = 0
    edited = set()

    def visit(logical, parents):
        nonlocal count
        path = os.path.realpath(os.path.join(root, logical), strict=True)
        if os.path.commonpath([root, path]) != root or path in parents:
            raise _invalid(name)
        relative = os.path.relpath(path, root)
        if edits and edits[1].realpath(os.path.join(edits[1].root, logical)) != os.path.join(edits[1].root, relative):
            edited.add(logical)
        for edit in edits[1].edits if edits else ():
            if any(edit == p or edit.startswith(p + '/') or p.startswith(edit + '/') for p in (logical, relative)):
                edited.add(edit)
        mode = os.lstat(path).st_mode
        digest.update(os.fsencode(logical) + b'\0' + os.fsencode(relative) + b'\0')
        if stat.S_ISDIR(mode) and directory:
            digest.update(b'd')
            for child in sorted(os.listdir(path), key=os.fsencode):
                visit(logical + '/' + child, parents | {path})
        elif stat.S_ISREG(mode):
            digest.update(b'x' if mode & stat.S_IXUSR else b'f')
            digest.update(integrity.file_digest(path))
            count += 1
        else:
            raise _invalid(name)
        return relative

    try:
        resolved = visit(name, set())
        if not count:
            raise _invalid(name)
        return {'target': resolved, 'sha256': digest.hexdigest()}, edited
    except (OSError, RecursionError) as exc:
        raise _invalid(name) from exc


def sources(document, root, *, estimate=False, serving=False, committed_kind=None, runtime_env=None):
    """The paths owned by one definition in this operation."""
    for path in declared_paths(document):
        if not path.imported and path.serving == serving:
            yield path.name, path.directory
    if not serving:
        run = document.get('run', {})
        command = (run.get('estimate', {}) if estimate else run).get('command')
        # A module or package initializer omitted by the archive would
        # otherwise look indistinguishable from an installed dependency.
        env = run.get('env') or {}
        for name in command_files(command, root, env.get('PYTHONPATH'), safe_path=env.get('PYTHONSAFEPATH'),
                                  committed_kind=committed_kind, runtime_env=runtime_env):
            yield name, False


def verify_export(document, delivered, committed_kind):
    """Check the recipient's selection, including entry points inside declared directories."""
    run = document.get('run', {})
    required = set(sources(document, delivered, committed_kind=committed_kind))
    required.update(sources(document, delivered, serving=True))
    if 'estimate' in run:
        required.update(sources(document, delivered, estimate=True, committed_kind=committed_kind))
    for name, directory in sorted(required):
        source(delivered, name, directory=directory)
    if run.get('step') == 'import':
        settings = run['settings']
        name = settings['source']
        if not os.path.isabs(name):
            try:
                if not steps._verified_files(settings, delivered):
                    raise _invalid(name)
            except (OSError, steps.StepError) as exc:
                raise _invalid(name) from exc


def references(document, *, serving=False):
    """Other definitions read by this execution, excluding product edges."""
    run = document.get('run', {})
    environment = run.get('environment')
    if serving:
        environment = document['serve'].get('environment', environment)
    elif run.get('step') in ('annotate', 'freeze'):
        yield from run['annotations']
    if environment:
        yield environment
    if not serving and document.get('model'):
        yield document['model']


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'))


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode('ascii')).hexdigest()


def machine(document):
    """Capture local routing choices without contacting an endpoint while planning."""
    run = document.get('run', {})
    step = run.get('step')
    if step in ('embed', 'generate') or (step == 'annotate' and not run.get('command')):
        choices = {}
        if step == 'embed':
            settings = run.get('settings', {})
            defaults = local.embedder_settings()
            if not settings.get('model'):
                choices.update(model=defaults['model'], profile=defaults['profile'])
            if 'prefix' not in settings:
                choices['prefix'] = defaults['prefix']
        return fingerprint([local.pumas_endpoint(), choices])
    return None


def split_policy(document):
    """Bind record placement, source constraints and split rules to the produced dataset."""
    run = document.get('run', {})
    if run.get('step') == 'freeze':
        settings = run.get('settings', {})
        pixels = image_pixels.POLICY if settings.get('image_pixels', True) else 'bytes-only'
        links = '+' + freeze_groups.IMAGE_LINKS_POLICY if 'image_links' in settings else ''
        return freeze_groups.policy(settings) + '+' + pixels + links
    if run.get('step') == 'select':
        return 'record-paths-v1'
    return None


def capture(document, definitions, code, *, edits=None, estimate=False, serving=False, runtime_env=None,
            exact_settings=None):
    """Return declared evidence and dirty dependencies separately.

    A recorded runtime can reject a conflicting module search. It must never
    change the resulting evidence for a successfully checked command.
    """
    files, consumed, changed = {}, {}, set()
    lookup = code.committed_kind if code.checkout else None
    required = set(sources(document, code.code_root, estimate=estimate, serving=serving,
                           committed_kind=lookup, runtime_env=runtime_env))
    for ref in references(document, serving=serving):
        other = definitions.get(ref)
        if not other:
            raise _invalid(ref)
        if other['kind'] == 'model':
            keys = ('entry', 'config', 'config_file', 'sources')
        elif other['kind'] == 'environment':
            keys = ('python', 'device', 'packages', 'install')
        else:
            keys = tuple(key for key in other if key not in ('title', 'description', 'card'))
        consumed[ref] = fingerprint({key: other[key] for key in keys if key in other})
        required.update(sources(other, code.code_root))
    for name, directory in sorted(required):
        files[name], dirty = source(code.code_root, name, directory=directory, edits=edits)
        changed.update(dirty)
    evidence = {'version': 1, 'files': files, 'definitions': consumed,
                'root': code.prefix if files else None, 'machine': None if serving else machine(document)}
    if policy := split_policy(document):
        evidence['split_policy'] = policy
    return with_settings(evidence, exact_settings), changed


def with_settings(evidence, exact_settings):
    """A sweep changes only the inline settings of the reviewed recipe command."""
    if exact_settings is None and 'settings_sha256' not in evidence:
        return evidence
    selected = dict(evidence)
    if exact_settings is not None:
        selected['settings_sha256'] = hashlib.sha256(exact_settings.encode('utf-8')).hexdigest()
    else:
        selected.pop('settings_sha256', None)
    return selected


def difference(before, now, dirty):
    if not isinstance(before, dict) or before.get('version') != now['version']:
        return 'dependency evidence is missing or unknown. Review the plan and rebuild'
    for key in ('files', 'definitions'):
        if not isinstance(before.get(key), dict):
            return 'dependency evidence is incomplete. Review the plan and rebuild'
    if before.get('settings_sha256') != now.get('settings_sha256'):
        return 'its exact inline settings changed or were not recorded. Review the settings and rebuild'
    if before.get('working') != now.get('working'):
        return 'its working directory or environment overrides changed. Review the plan and rebuild'
    if before.get('machine') != now['machine']:
        return 'its endpoint or embedder settings changed. Review the settings and rebuild'
    if before.get('split_policy') != now.get('split_policy'):
        return 'its record placement or split policy changed or was not recorded. Review the dataset and rebuild'
    for ref in sorted(before['definitions'].keys() | now['definitions'].keys()):
        if before['definitions'].get(ref) != now['definitions'].get(ref):
            return f'its dependency {ref} changed. Review the definition and rebuild'
    paths = sorted(dirty | {path for path in before['files'].keys() | now['files'].keys()
                            if before['files'].get(path) != now['files'].get(path)})
    if before.get('root') != now['root']:
        paths.insert(0, 'code_root')
    if paths:
        return paths
    if before != now:
        return 'dependency evidence is inconsistent. Review the plan and rebuild'
    return None
