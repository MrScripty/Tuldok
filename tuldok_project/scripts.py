"""Declare Python commands once for local saves and delegated project edits."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import TypedDict

from . import dependencies, documents, folder, operations, snapshot
from .errors import ProjectError

EXPERIMENT_PREFIX = 'exp_'
SAVE_IDENTITY_FORMAT = 'tuldok_script_save_identity_v1'
_PREVIEW_FIELDS = {'state', 'target', 'environment', 'definition', 'environment_request', 'notes'}
SOURCE_ADVICE = 'Review imports, data checks and package pins. Only entry points are added automatically.'


class Experiment(TypedDict):
    name: str
    target: str
    model: str
    test: str
    note: str
    command: list[str]


def is_experiment_name(name):
    return documents.is_name(name) and name.startswith(EXPERIMENT_PREFIX)


def experiment_study(name):
    """Optional filename under project notes. Older long experiment names may not fit."""
    filename = name + '.md'
    return filename if is_experiment_name(name) and documents.is_name(filename) else None


def experiment_layout(name: str) -> Experiment:
    """Describe one contribution without allocating a directory or opening a project."""
    return Experiment(name=name, target=documents.reference('steps', name), model=f'{name}/model.py',
                      test=f'{name}/test_model.py', note=f'{name}/README.md', command=['python', '-m', name + '.model'])


def require_portable_command(command):
    if not documents.is_python_command(command):
        raise ProjectError('Supply an argument array beginning with python.', 'invalid')
    if any(word.partition('=')[-1].startswith('/') or word.startswith('/') for word in command):
        raise ProjectError('Keep absolute paths local. Use named inputs or a checked local data adapter.', 'invalid')


def require_device(device, packages=None):
    if device not in ('cpu', 'cuda'):
        raise ProjectError('Choose cpu or cuda for the device.', 'invalid')
    if device == 'cuda' and packages is not None and (not isinstance(packages, dict)
                                                       or not ('torch' in packages or 'jax' in packages)):
        raise ProjectError('CUDA requires torch or jax. Use --use torch or --use jax for a first trial or '
                           'pin the selected package with --package NAME=VERSION for a script.', 'invalid')


def declare(name, command, *, outputs, sources=(), inputs=None, environment=None, device='cpu', seconds=None,
            title=None, study=None, local_inputs=None):
    """Construct a portable definition without opening a workspace or executing code."""
    require_device(device)
    if environment is None:
        environment = device
    if not documents.is_name(name) or not documents.is_name(environment):
        if (documents.is_name(name) and isinstance(environment, str)
                and re.fullmatch(r'[A-Z_][A-Z0-9_]*', environment.partition('=')[0])
                and '=' in environment):
            raise ProjectError('--environment selects a declared environment by name, not NAME=VALUE. '
                               'For non-secret runtime variables, use run.env in a full step definition.', 'invalid')
        raise ProjectError('Use a short lowercase script and environment name.', 'invalid')
    require_portable_command(command)
    try:
        paths = list(sources)
    except TypeError as exc:
        raise ProjectError('Supply sources as a sequence of paths.', 'invalid') from exc
    if (not isinstance(outputs, dict) or not outputs or isinstance(sources, (str, bytes, dict))
            or not all(isinstance(path, str) for path in paths)):
        raise ProjectError('Declare named outputs and supply sources as a sequence of paths.', 'invalid')
    if seconds is not None and (type(seconds) is not int or seconds < 1):
        raise ProjectError('Use a positive integer for the wall limit in seconds.', 'invalid')
    if inputs is not None and not isinstance(inputs, dict):
        raise ProjectError('Map input names to pairs of references and outputs.', 'invalid')
    links = {}
    for key, pair in (inputs or {}).items():
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ProjectError('Each input needs a reference and an output name.', 'invalid')
        links[key] = {'from': pair[0], 'output': pair[1]}
    kind = 'step'
    if study is not None:
        if not isinstance(study, dict) or study.keys() - operations.STUDY_FIELDS.keys():
            raise ProjectError('Use only these study fields: ' + ', '.join(operations.STUDY_FIELDS), 'invalid')
        if not study.get('subjects') or 'results' not in outputs:
            raise ProjectError('Declare at least one study subject and an output named results.', 'invalid')
        kind = 'benchmark'
    resources = {'cpu_threads': 1}
    if device == 'cuda':
        resources['gpu'] = True
        if seconds is None:
            seconds = 60
    if seconds is not None:
        try:
            resources['wall_hours'] = seconds / 3600
        except OverflowError as exc:
            raise ProjectError('The wall limit is too large.', 'invalid') from exc
    run = {'command': list(command), 'environment': 'environments/' + environment, 'resources': resources,
           'env': {'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'},
           'outputs': {key: {'path': path, 'role': 'results' if study is not None and key == 'results' else 'file'}
                       for key, path in outputs.items()}}
    if local_inputs is not None:
        run['local_inputs'] = local_inputs
    if paths:
        run['sources'] = paths
    if links:
        run['inputs'] = links
    definition = {'format': documents.DEFINITION_FORMAT, 'kind': kind, 'title': title or name,
                  'run': run, **(study or {})}
    return documents.DIRECTORIES[kind] + '/' + name, definition


def require_packages(packages):
    """A new runtime needs an explicit declaration. An empty map means Python alone."""
    if not isinstance(packages, dict):
        raise ProjectError('Supply package versions for the new CPU environment or explicitly select the standard '
                           'library alone (--stdlib or packages={}).', 'invalid')


def _new_environment(runtime, packages, python, device='cpu'):
    return {'format': documents.DEFINITION_FORMAT, 'kind': 'environment', 'title': runtime.split('/')[1],
            'python': python or f'{sys.version_info.major}.{sys.version_info.minor}',
            'device': device, 'packages': packages}


def _environment(project, runtime, packages, python, *, device, reviewed_preview=False):
    try:
        existing = project.definition_record(runtime)['document']
    except ProjectError as exc:
        if exc.code != 'not-found':
            raise
        if device == 'cuda' and packages is None:
            raise ProjectError('Supply package versions including torch or jax for a new CUDA environment.', 'invalid')
        require_packages(packages)
        return {runtime: _new_environment(runtime, packages, python, device)}
    if existing['device'] != device or (packages is not None and packages != existing['packages']):
        raise ProjectError(f'{runtime} differs. Select another environment or review its definition.', 'conflict')
    require_device(device, existing['packages'])
    if python is not None and python != existing['python']:
        if reviewed_preview:
            raise ProjectError('The environment definition’s Python version differs from this preview. Review its definition, '
                               'then make a fresh saveable preview with explicit --python MAJOR.MINOR.', 'conflict')
        raise ProjectError(f'{runtime} differs. Select another environment or review its definition.', 'conflict')
    return {}


def _text(doc):
    try:
        text = json.dumps(doc, indent=2, allow_nan=False) + '\n'
    except (ValueError, TypeError, RecursionError) as exc:
        raise ProjectError('Supply ordinary JSON fields and finite measurements.', 'invalid') from exc
    if len(text) > folder.DEFINITION_LIMIT:  # dumps uses ASCII escapes
        raise ProjectError('The generated definition exceeds the project file limit.', 'invalid')
    return text


def _static_definition(target, document, *, code_root=None):
    from . import check

    # The normal file encoding, size and single-definition rules still apply.
    raw = _text(document).encode('ascii')
    try:
        decoded = documents.decode(raw)
        json.dumps(decoded, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError, RecursionError) as exc:
        raise ProjectError('Supply an ordinary finite UTF-8 JSON definition.', 'invalid') from exc
    directory, name = target.split('/')
    kind = documents.KINDS[directory]
    definition = folder.Definition(target + '.json', raw, '', None, decoded, kind, name)
    problems = []

    def add(*values):
        problems.append(documents.Problem(*values))

    check.check_definition(definition, (), add)
    if code_root is not None:
        check.check_code_paths(definition, code_root, add)
    if problems:
        raise ProjectError('Review the command declaration.', 'invalid', problems=problems)
    return decoded


def _prepare_preview_file_selection(definition, local_files):
    run = definition['run']
    if (not isinstance(local_files, dict) or not all(isinstance(path, str) for path in local_files.values())):
        raise ProjectError('Map local input names to code-root-relative file paths.', 'invalid')
    if not local_files:
        return
    if definition['kind'] != 'step' or local_files.keys() - documents.local_arguments(run['command']):
        raise ProjectError('Pin files only for whole {env.NAME} arguments after an ordinary Python step entry.',
                           'invalid')
    manual = run.get('local_inputs', {})
    if not isinstance(manual, dict) or manual.keys() & local_files.keys():
        raise ProjectError('Supply either a file or a manual digest for each local input name, not both.', 'invalid')
    # Check the entire definition before reading selected fixture bytes. These temporary
    # schema-valid values cannot leave the preview; only actual content pins do.
    run['local_inputs'] = {**manual, **dict.fromkeys(local_files, 'file:' + '0' * 64)}


def _source_selection_advice(manifest, sources):
    """Name only validated declared sources certainly outside the explicit selection."""
    try:
        paths = snapshot._validated(manifest.get('code_paths'))
    except snapshot.SnapshotError:
        return None  # The normal project checker owns malformed selections.
    if paths is None:
        return None
    # A declared directory can have selected children. Only report disjoint paths;
    # Git attributes, links and archive contents are beyond this spelling check.
    excluded = [source for source in sources if not any(
        source == path or source.startswith(path + '/') or path.startswith(source + '/') for path in paths)]
    if not excluded:
        return None
    shown = ', '.join(json.dumps(path) for path in excluded[:3])
    if len(excluded) > 3:
        shown += f' and {len(excluded) - 3} more'
    return f'Declared sources outside code_paths: {shown}. Review the selection in tuldok.json before building.'


def preview_root(directory, *, for_save):
    try:
        root = Path(directory).absolute()
        manifest = folder.read_project_file(root)
        if manifest is None and (for_save or os.path.lexists(root / folder.PROJECT_FILE)):
            raise ProjectError('Choose a project with a valid tuldok.json manifest.', 'invalid')
        code_root = (root / manifest.get('code_root', '.') if manifest else root.parent).resolve(strict=True)
        if not code_root.is_dir():
            raise ValueError
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        raise ProjectError('Choose a project directory with an existing code root.', 'invalid') from exc
    return code_root, manifest


def preview(directory, target, definition, *, packages=None, python=None, local_files=None, for_save=False,
            capture_notes=None, expected_manifest=None):
    """Check an inert declaration without staging it or validating project-wide references."""
    from . import source_review

    code_root, manifest = preview_root(directory, for_save=for_save)
    if expected_manifest is not None and manifest != expected_manifest:
        raise ProjectError('The project changed during capture. Review a fresh declaration.', 'stale')
    # Find only the safe literal local entry point(s); never parse imports
    # or execute the script. The canonical checker inspects declared paths.
    run = definition['run']
    if any('\0' in word for word in run['command']):
        raise ProjectError('Command arguments cannot contain a NUL character.', 'invalid')
    entry = documents.python_entry(run['command'][1:])
    if not entry:
        raise ProjectError('Choose a local Python script or -m module.', 'invalid')
    try:
        entries, = source_review.local_entries(code_root, {}, entry)
    except ProjectError as exc:
        if for_save and entry[1]:
            # The parser reports the next index in argv without the interpreter;
            # that is the entry's index in the complete command.
            pointer = documents.pointer('run', 'command', entry[3])
            exc.problems.append(documents.Problem(
                'error', target + '.json', pointer,
                'Choose a project-local Python script or -m module under the code root and review '
                'the interpreter flags. Installed modules are not checked here.'))
        raise
    run['sources'] = list(dict.fromkeys([*entries, *run.get('sources', ())]))
    if local_files is not None:
        _prepare_preview_file_selection(definition, local_files)
    definition = _static_definition(target, definition, code_root=str(code_root))
    runtime = definition['run']['environment']
    device = 'cuda' if definition['run']['resources'].get('gpu') else 'cpu'
    require_device(device, packages)
    if device == 'cuda' and packages is None:
        raise ProjectError('Include --package torch=VERSION or --package jax=VERSION to preview CUDA offline.', 'invalid')
    if packages is not None or for_save:
        require_packages(packages)
    if python is not None and (not isinstance(python, str) or not python):
        raise ProjectError('Specify the requested Python version as major.minor.', 'invalid')
    requested = _new_environment(runtime, {} if packages is None else packages, python, device)
    requested = _static_definition(runtime, requested)
    notes = [SOURCE_ADVICE] if capture_notes is None else list(capture_notes)
    if local_files:
        from .local_inputs import pin_project_file

        for name, relative in local_files.items():
            definition['run']['local_inputs'][name] = pin_project_file(code_root, relative)
        notes.append('Selected files were read from the working code root; only their content pins were included. '
                     'Supply matching local input paths separately if you later request execution.')
    if capture_notes is None:
        notes.append('Nothing was saved or run. Git, project references, existing environments, '
                     'installed packages, reuse and approvals were not checked.')
    answer = {'state': 'declaration-only', 'target': target, 'environment': runtime,
              'definition': definition, 'environment_request': {
                  'python': requested['python'], 'packages': None if packages is None else requested['packages']},
              'notes': notes}
    if device == 'cuda':
        answer['environment_request']['device'] = device
    if for_save:
        if any(not pin.startswith('file:') for pin in definition['run'].get('local_inputs', {}).values()):
            raise ProjectError('Saveable previews support bounded local file pins, not tree pins.', 'invalid')
        answer['notes'].append('The save identity binds the declaration and project, not source bytes or approval. '
                               'Reselect each pinned file explicitly before saving.')
        answer['save_identity'] = _save_identity(manifest, answer)
    receipt_size = len(_text(answer)) if for_save else 0
    advice = _source_selection_advice(manifest, definition['run']['sources']) if manifest else None
    # Do not make a previously saveable receipt too large just to add advice.
    if advice is not None and receipt_size + len(json.dumps(advice)) + len(',\n    ') <= folder.DEFINITION_LIMIT:
        answer['notes'].append(advice)
    return answer


def _digest(value):
    data = json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data.encode('ascii')).hexdigest()


def _save_identity(manifest, draft):
    binding = {'format': SAVE_IDENTITY_FORMAT, 'project': manifest['id'], 'manifest_sha256': _digest(manifest)}
    return {**binding, 'declaration_sha256': _digest({**binding, **{
        key: draft[key] for key in ('target', 'environment', 'definition', 'environment_request')}})}


def reopen_preview(directory, draft, local_files):
    """Recheck an untrusted declaration receipt before opening the ordinary project store."""
    invalid = 'Supply the original saveable script preview from this project. Preview again to review changes.'
    if (type(draft) is not dict or draft.keys() != _PREVIEW_FIELDS | {'save_identity'}
            or draft['state'] != 'declaration-only' or not isinstance(draft['notes'], list)
            or not all(isinstance(note, str) for note in draft['notes'])):
        raise ProjectError(invalid, 'invalid')
    # Take a bounded independent copy. Nothing in the receipt starts a process or supplies a private path.
    draft = documents.decode(_text(draft))
    root = Path(directory)
    try:
        manifest = folder.read_project_file(root)
    except (ValueError, RecursionError):
        manifest = None
    if manifest is None:
        raise ProjectError('Choose an initialized project with a valid tuldok.json.', 'invalid')
    if draft['save_identity'] != _save_identity(manifest, draft):
        raise ProjectError('The preview declaration or project binding changed. Preview again before saving.', 'stale')
    reference = documents.parse_reference(draft['target'])
    env = documents.parse_reference(draft['environment'])
    request = draft['environment_request']
    if (reference is None or reference[0] not in ('steps', 'benchmarks') or env is None
            or env[0] != 'environments' or type(request) is not dict
            or request.keys() not in ({'python', 'packages'}, {'python', 'packages', 'device'})
            or ('device' in request and request['device'] != 'cuda')
            or not isinstance(request['python'], str) or not request['python'] or not isinstance(request['packages'], dict)):
        raise ProjectError(invalid, 'invalid')
    device = request.get('device', 'cpu')
    require_device(device, request['packages'])
    definition = _static_definition(draft['target'], draft['definition'])
    run = definition.get('run')
    if not isinstance(run, dict):
        raise ProjectError(invalid, 'invalid')
    command = run.get('command')
    require_portable_command(command)
    if not run.get('sources') or any('\0' in word for word in command):
        raise ProjectError(invalid, 'invalid')
    # Reconstruct the ordinary declaration, refusing extra runtime capabilities even with a recomputed digest.
    try:
        resources = run['resources']
        seconds = round(resources['wall_hours'] * 3600) if 'wall_hours' in resources else None
        study = {key: definition[key] for key in operations.STUDY_FIELDS if key in definition}
        _, made = declare(reference[1], run['command'], outputs={k: v['path'] for k, v in run['outputs'].items()},
                          sources=run['sources'], inputs={k: (v['from'], v['output'])
                                                         for k, v in run.get('inputs', {}).items()},
                          environment=env[1], device=device, seconds=seconds, title=definition['title'],
                          study=study if reference[0] == 'benchmarks' else None, local_inputs=run.get('local_inputs'))
    except (KeyError, TypeError, OverflowError, ValueError):
        raise ProjectError(invalid, 'invalid') from None
    if _digest(definition) != _digest(made):
        raise ProjectError(invalid, 'invalid')
    _static_definition(draft['environment'], _new_environment(draft['environment'], **request))
    pins = run.get('local_inputs', {})
    selection = {} if local_files is None else local_files
    if (type(selection) is not dict or not all(isinstance(path, str) for path in selection.values())
            or any(not pin.startswith('file:') for pin in pins.values())):
        raise ProjectError('Reselect every pinned file by name; saveable previews do not accept tree pins.', 'invalid')
    if selection.keys() != pins.keys():
        missing = sorted(pins.keys() - selection.keys())
        if missing:
            # The replayed declaration already checks these names against the exact {env.NAME} arguments.
            message = 'Reselect a file matching the reviewed pin for: ' + ', '.join(missing) + '.'
        else:
            message = 'Supply file selections only for names in the reviewed preview.'
        raise ProjectError(message, 'invalid')
    try:
        code = (root / manifest.get('code_root', '.')).resolve(strict=True)
    except (OSError, ValueError, RuntimeError):
        raise ProjectError('The project code root changed. Review a fresh preview.', 'stale') from None
    # Recheck entry and sources without reading code contents. Normal execution owns source-byte and reuse checks.
    entry = documents.python_entry(run['command'][1:])
    if entry is None:
        raise ProjectError(invalid, 'invalid')
    from . import source_review
    entries, = source_review.local_entries(code, {}, entry)
    if list(dict.fromkeys([*entries, *run['sources']])) != run['sources']:
        raise ProjectError('The local Python entry sources changed. Review a fresh preview.', 'stale')
    _static_definition(draft['target'], definition, code_root=str(code))
    if selection:
        from . import local_inputs
        for name, pin in pins.items():
            if local_inputs.pin_project_file(code, selection[name]) != pin:
                raise ProjectError(f'Local input {name} does not match the reviewed pin. Select matching contents '
                                   'to retry; make a new preview only if you intend to change this input.', 'stale')
    return manifest, draft['target'], definition, {key: request[key] for key in ('python', 'packages')}


def stage(project, target, definition, *, packages=None, python=None, exact_sources=False):
    """Use the ordinary create-only transaction and checker. Saving remains the caller's decision."""
    run = definition['run']
    runtime = run['environment']
    device = 'cuda' if run['resources'].get('gpu') else 'cpu'
    require_device(device, packages)
    additions = _environment(project, runtime, packages, python, device=device, reviewed_preview=exact_sources)
    state = project._state()
    code = Path(state['folder']) / state['code_root']
    try:
        paths = list(dict.fromkeys([*dependencies.command_files(run['command'], str(code)), *run.get('sources', [])]))
    except snapshot.SnapshotError as exc:
        raise ProjectError(str(exc), exc.code) from exc
    if exact_sources and paths != run['sources']:
        raise ProjectError('The local Python entry sources changed. Review a fresh preview.', 'stale')
    if paths and not exact_sources:
        run['sources'] = paths
    additions[target] = definition
    project.create_definitions({ref: _text(doc) for ref, doc in additions.items()})
    return {'target': target, 'environment': runtime, 'definition': definition,
            'notes': [SOURCE_ADVICE,
                      'Connect the local interpreter, commit sources and definitions, then plan before building.']}
