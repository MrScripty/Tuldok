"""Project code dependencies as delivered to the command, independent of checkout location."""
from dataclasses import dataclass
import hashlib
import json
import os
import re
import stat

from . import documents, integrity, local, snapshot, steps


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


def _module_files(root, module, pythonpath, committed_kind):
    """Find local -m files without importing code or using the worker's sys.path."""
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
    search = {''}
    for entry in pythonpath.split(os.pathsep):
        if entry:
            if not _literal(entry) or '..' in entry.split('/'):
                raise _invalid(entry)
            directory = os.path.normpath(entry)
            if directory != '.':
                search.add(directory)
    # Include candidates in every declared root. Namespace packages can span
    # multiple directories and an earlier package can shadow a later module.
    entry_found = False
    missing = None
    for directory in sorted(search):
        archive = archive_path(directory) if directory else None
        if archive:
            entry_found = True
            yield archive
            continue
        stem = os.path.join(directory, *parts)
        if kind(os.path.join(directory, parts[0])) == 'directory':
            missing = stem + ('/__main__.py' if kind(stem) == 'directory' else '.py')
        for name in (stem + '.py', stem + '/__main__.py'):
            if kind(name) == 'file':
                entry_found = True
                yield name
        for i in range(1, len(parts) + 1):
            name = os.path.join(directory, *parts[:i], '__init__.py')
            if kind(name) == 'file':
                yield name
    if missing and not entry_found:
        raise _invalid(missing)


def _python_files(args, root, pythonpath, committed_kind):
    # CPython allows combined options and attached arguments, including
    # -Bmfoo, -Bm foo and -Xdev. -c, stdin and flags have no script operand.
    words = iter(args)
    for word in words:
        if word == '--':
            word = next(words, '')
        elif word == '-':
            return
        elif word == '--check-hash-based-pycs':
            next(words, None)
            continue
        elif word.startswith('--'):
            continue
        elif word.startswith('-'):
            for i, flag in enumerate(word[1:], 2):
                if flag == 'c':
                    return
                if flag in 'mWX':
                    argument = word[i:] or next(words, '')
                    if flag == 'm':
                        yield from _module_files(root, argument, pythonpath, committed_kind)
                        return
                    break
            continue
        if _literal(word):
            name = word.removeprefix('./')
            yield name + '/__main__.py' if os.path.isdir(os.path.join(root, name)) else name
        return


def _env_command(args, pythonpath):
    """Consume env options before assignments. Refuse ambiguous cwd or split-string wrappers."""
    options = True
    words = iter(args)
    for word in words:
        if options and word == '--':
            options = False
        elif options and word in ('-', '-i', '--ignore-environment'):
            pythonpath = ''
        elif options and word in ('-u', '--unset'):
            if next(words, None) == 'PYTHONPATH':
                pythonpath = ''
        elif options and word.startswith(('-u', '--unset=')):
            if word in ('-uPYTHONPATH', '--unset=PYTHONPATH'):
                pythonpath = ''
        elif options and word.startswith('-'):
            raise _invalid('env ' + word)
        elif '=' in word:
            options = False
            key, value = word.split('=', 1)
            if key == 'PYTHONPATH':
                pythonpath = value
        else:
            return [word, *words], pythonpath
    raise _invalid('env')


def command_files(command, root, pythonpath='', *, committed_kind=None):
    """Literal project entry points shared by run capture and archive preflight."""
    if not command:
        return
    program, *args = command
    if '/' in program and _literal(program):
        yield program.removeprefix('./')
    interpreter = os.path.basename(program)
    if interpreter == 'env':
        wrapped, path = _env_command(args, pythonpath)
        yield from command_files(wrapped, root, path, committed_kind=committed_kind)
    elif re.fullmatch(r'(?:python|pypy)(?:[0-9]+(?:\.[0-9]+)*)?[dt]?', interpreter):
        yield from _python_files(args, root, pythonpath, committed_kind)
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


def sources(document, root, *, estimate=False, serving=False, committed_kind=None):
    """The paths owned by one definition in this operation."""
    for path in declared_paths(document):
        if not path.imported and path.serving == serving:
            yield path.name, path.directory
    if not serving:
        run = document.get('run', {})
        command = (run.get('estimate', {}) if estimate else run).get('command')
        # A module or package initializer omitted by the archive would
        # otherwise look indistinguishable from an installed dependency.
        path = (run.get('env') or {}).get('PYTHONPATH', '')
        for name in command_files(command, root, path, committed_kind=committed_kind):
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


def fingerprint(value):
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('ascii')).hexdigest()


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


def capture(document, definitions, code, *, edits=None, estimate=False, serving=False):
    """Versioned, local evidence. Return dirty dependencies separately from committed bytes."""
    files, consumed, changed = {}, {}, set()
    lookup = code.committed_kind if code.checkout else None
    required = set(sources(document, code.code_root, estimate=estimate, serving=serving, committed_kind=lookup))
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
    return evidence, changed


def difference(before, now, dirty):
    if not isinstance(before, dict) or before.get('version') != now['version']:
        return 'dependency evidence is missing or unknown. Review the plan and rebuild'
    for key in ('files', 'definitions'):
        if not isinstance(before.get(key), dict):
            return 'dependency evidence is incomplete. Review the plan and rebuild'
    if before.get('machine') != now['machine']:
        return 'its endpoint or embedder settings changed. Review the settings and rebuild'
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
