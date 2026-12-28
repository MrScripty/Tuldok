"""Optional local authoring aid. Never consulted when checking a saved definition."""
import ast
from functools import cache
from pathlib import Path
import stat
import warnings

from . import dependencies, documents, folder, snapshot
from .errors import ProjectError


def _imports(node, package):
    if isinstance(node, ast.Import):
        for item in node.names:
            yield item.name, False
    elif isinstance(node, ast.ImportFrom):
        base = node.module or ''
        if node.level:
            if node.level > len(package):
                raise ValueError
            base = '.'.join([*package[:len(package) + 1 - node.level], *base.split('.')]).rstrip('.')
        yield base, False
        for item in node.names:
            if item.name != '*':
                yield base + '.' + item.name, True  # Might be an attribute instead.


def _adjacent_json(node):
    match node:
        case ast.Call(func=ast.Attribute(attr='with_name', value=ast.Call(
                func=ast.Name(id='Path'), args=[ast.Name(id='__file__')])),
                args=[ast.Constant(value=str(name))]) if name.endswith('.json'):
            return name
        case ast.BinOp(left=ast.Attribute(attr='parent', value=(
                ast.Call(func=ast.Name(id='Path'), args=[ast.Name(id='__file__')], keywords=[])
                | ast.Call(func=ast.Attribute(attr='resolve', value=ast.Call(
                    func=ast.Name(id='Path'), args=[ast.Name(id='__file__')], keywords=[])), args=[], keywords=[]))),
                op=ast.Div(), right=ast.Constant(value=str(name))) if name.endswith('.json'):
            return name
    return None


def _parse(path):
    with path.open('rb') as source:
        raw = source.read(folder.DEFINITION_LIMIT + 1)
    if len(raw) > folder.DEFINITION_LIMIT:
        raise ValueError
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', SyntaxWarning)
        return ast.parse(raw.decode('utf-8-sig'))


def _local_kind(root, notes=None, *, strict=False):
    """Cache one review only. Links and special files require manual review."""
    @cache
    def kind(name):
        if documents.relative_path_problem(name):
            raise ValueError
        if len(Path(name).parts) > 128:
            raise ProjectError('Source paths are too deep. Declare paths manually.', 'invalid')
        parent = Path(name).parent
        if parent != Path('.') and kind(str(parent)) != 'directory':
            return None
        try:
            bits = (root / name).lstat().st_mode
        except FileNotFoundError:
            return None
        except OSError:
            if strict:
                raise ProjectError(f'Cannot inspect {name}. Check permissions or declare manually.', 'invalid') from None
            if notes is None:
                raise
            notes[f'Cannot inspect {name}. Review manually.'] = None
            return None
        if stat.S_ISDIR(bits):
            return 'directory'
        if stat.S_ISREG(bits):
            return 'file'
        if strict:
            raise ProjectError(f'Cannot capture a link or special file at {name}. Declare manually.', 'invalid')
        if notes is None:
            raise ValueError
        notes[f'Skipped link or special file {name}. Review manually.'] = None
        return None

    return kind


def _entry_files(entry, root, env, kind):
    mode, argument, _, _ = entry
    try:
        if mode == 'script' and not kind(argument.removeprefix('./')):
            raise ValueError
        files = list(dependencies.python_files(entry, root, env, kind, None, allow_archives=False))
        if not files or any(kind(name) != 'file' for name in files):
            raise ValueError
        return files
    except (OSError, ValueError, RecursionError, snapshot.SnapshotError):
        raise ProjectError('Cannot resolve a regular local Python entry. Review the path and flags.', 'invalid') from None


def local_entries(root, env, *entries):
    """Select only entry files, without suggesting imports or loading code."""
    root = Path(root)
    kind = _local_kind(root)
    return [_entry_files(entry, root, env, kind) for entry in entries]


def review(root, command, *, external=None):
    """Suggest paths. Opt-in capture also needs complete, readable local modules and import origins."""
    python3 = (isinstance(command, (list, tuple)) and bool(command) and command[0] == 'python3'
               and all(isinstance(word, str) for word in command))
    if not python3 and not documents.is_python_command(command):
        raise ProjectError('For source review, supply an argument array beginning with python or python3.', 'invalid')
    args = command[1:]
    entry = documents.python_entry(args)
    if not entry:
        raise ProjectError('Choose a local Python script or -m module.', 'invalid')
    mode, argument, flags, offset = entry
    if python3:
        # Review the original argv in a small, explicit subset. Do not resolve PATH,
        # run an interpreter, or relax the canonical command used by saved steps.
        selector = list(args[:offset - 1])
        terminal = selector.pop() if selector and selector[-1] in ('-m', '--') else None
        if (argument == '-' or (mode == 'module' and terminal != '-m')
                or any(word not in {'-B', '-E', '-I', '-P', '-s', '-S', '-u'} for word in selector)):
            raise ProjectError('For python3 source review, use a script or -m module with only '
                               '-B, -E, -I, -P, -s, -S or -u before the entry.', 'invalid')
    paths = {}
    pending = []
    notes = {'Review conditional imports, dynamic paths, unrecognized configuration and package pins. '
             'Add missing sources and remove unrelated suggestions.': None}
    if python3:
        notes['No interpreter or version was selected. For a saved declaration, use python with '
              'the intended environment.'] = None

    kind = _local_kind(root, notes, strict=external is not None)

    def include(name, *, python=True):
        if name in paths:
            return
        if len(paths) >= 256:
            raise ProjectError('Too many sources to suggest. Declare paths manually.', 'invalid')
        paths[name] = None
        if python:
            pending.append(name)

    for name in _entry_files(entry, root, {}, kind):
        include(name)

    directory = Path(next(iter(paths))).parent if mode == 'script' else Path('.')
    search = dependencies.python_search({}, flags, directory='' if directory == Path('.') else str(directory))
    visited = set()
    local = set()

    def inspect_path(name, node):
        if isinstance(node, ast.Call):
            function = getattr(node.func, 'attr', None) or getattr(node.func, 'id', None)
            if function in ('__import__', 'import_module'):
                notes[f'Check dynamic imports in {name}.'] = None
        config = _adjacent_json(node)
        if not config:
            return
        if '/' in config or documents.relative_path_problem(config):
            notes[f'Check the configuration path in {name}.'] = None
            return
        adjacent = str(Path(name).with_name(config))
        if kind(adjacent) == 'file':
            include(adjacent, python=False)
        else:
            notes[f'Check adjacent configuration {adjacent} in {name}.'] = None

    def inspect_import(name, module, optional):
        if module not in visited:
            top = module.partition('.')[0]
            try:
                for path in dependencies.module_files(root, module, search, kind, entry=False):
                    include(path)
                    if external is not None:
                        # A namespace may only yield files for a later
                        # from-import member, after visiting the bare root.
                        local.add(top)
                        external.pop(top, None)
            except snapshot.SnapshotError:
                if not optional:
                    if external is not None:
                        raise ProjectError(f'Cannot resolve {module} in {name}. Check local packages or declare '
                                           'manually with script --preview.', 'invalid') from None
                    notes[f'Check import {module} in {name}.'] = None
                return
            visited.add(module)
        if external is not None and not optional:
            top = module.partition('.')[0]
            if top not in local:
                external.setdefault(top, name)
                if len(external) > 256:
                    raise ProjectError('Too many imports to capture. Declare packages manually.', 'invalid')

    for name in pending:
        package = Path(name).relative_to(directory).parent.parts
        try:
            tree = _parse(root / name)
        except (OSError, ValueError, SyntaxError, RecursionError):
            if external is not None:
                raise ProjectError(f'Cannot scan {name}. Check syntax, UTF-8 and the 1 MiB limit or declare '
                                   'manually with script --preview.', 'invalid') from None
            notes[f'Cannot parse {name}. Check syntax, UTF-8 and the 1 MiB limit.'] = None
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.Call, ast.BinOp)):
                inspect_path(name, node)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                try:
                    for module, optional in _imports(node, package):
                        inspect_import(name, module, optional)
                except ValueError:
                    if external is not None:
                        raise ProjectError(f'Check relative imports in {name} before capture.', 'invalid') from None
                    notes[f'Check relative imports in {name}.'] = None
    return {'sources': list(paths), 'notes': list(notes)}
