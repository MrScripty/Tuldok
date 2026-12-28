"""Opt-in import matching for a saveable declaration. Never used during a build."""
import json
import os
import re
import subprocess
import tempfile

from . import documents, folder, scripts, source_review
from .errors import ProjectError


# Run only in the explicitly chosen, trusted Python. Do not import the
# project, resolve imports via find_spec, or return an environment inventory.
_QUERY = r'''
import json, sys
from importlib import metadata

imports, explicit = json.load(sys.stdin)
owners = metadata.packages_distributions() if imports else {}
matches = {}
selected = set(explicit)
for name in imports:
    if name in sys.stdlib_module_names:
        matches[name] = None
        continue
    names = sorted(set(owners.get(name, ())))
    matches[name] = names
    if len(names) == 1:
        selected.add(names[0])
pins = {}
for name in sorted(selected):
    try:
        pins[name] = metadata.version(name)
    except metadata.PackageNotFoundError:
        pins[name] = None
print(json.dumps(["%d.%d" % sys.version_info[:2], matches, pins]))
'''


def _distribution(name):
    return isinstance(name, str) and re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9._-]{0,198}[a-zA-Z0-9])?', name)


def _metadata(interpreter, imports, explicit):
    if (not isinstance(interpreter, str) or not os.path.isabs(interpreter) or '\0' in interpreter
            or not os.path.isfile(interpreter) or not os.access(interpreter, os.X_OK)):
        raise ProjectError('Choose a trusted Python interpreter by its absolute executable path.', 'invalid')
    request = json.dumps([imports, sorted(explicit)]).encode('ascii')
    if len(request) > folder.DEFINITION_LIMIT:
        raise ProjectError('Too many import details. Declare packages manually.', 'invalid')
    try:
        with tempfile.TemporaryDirectory(prefix='tuldok-capture-') as scratch, tempfile.TemporaryFile() as report:
            subprocess.run([interpreter, '-I', '-B', '-c', _QUERY], input=request, cwd=scratch,
                           env={'HOME': scratch, 'LANG': 'C.UTF-8', 'PATH': '/usr/bin:/bin', 'CUDA_VISIBLE_DEVICES': ''},
                           stdout=report, stderr=subprocess.DEVNULL, timeout=30, check=True)
            report.seek(0)
            raw = report.read(folder.DEFINITION_LIMIT + 1)
        if len(raw) > folder.DEFINITION_LIMIT:
            raise ValueError
        python, matches, pins = json.loads(raw.decode('utf-8'))
        if (not isinstance(python, str) or not re.fullmatch(r'3\.\d+', python)
                or not isinstance(matches, dict) or matches.keys() != set(imports)
                or not isinstance(pins, dict)):
            raise ValueError
        expected = set(explicit)
        for names in matches.values():
            if names is None:
                continue
            if not isinstance(names, list) or not all(_distribution(name) for name in names):
                raise ValueError
            if len(names) == 1:
                expected.add(names[0])
        if pins.keys() != expected or not all(version is None or isinstance(version, str) for version in pins.values()):
            raise ValueError
        return python, matches, pins
    except (OSError, ValueError, TypeError, RecursionError, subprocess.SubprocessError):
        raise ProjectError('Could not read package metadata within 30 seconds. Check the trusted Python '
                           'interpreter (3.10+) or use script --preview with explicit pins.', 'not-ready') from None


def _requirements(interpreter, external, use, mapping, ignore, notes):
    if (not isinstance(mapping, dict) or not isinstance(ignore, (list, tuple)) or not isinstance(use, (list, tuple))
            or not all(_distribution(item) for item in [*use, *mapping.values()])
            or not all(isinstance(name, str) for name in ignore)):
        raise ProjectError('Supply distribution names in use, a mapping of imports to distributions and '
                           'a list of imports to ignore.', 'invalid')
    if (not mapping.keys() <= external.keys() or not set(ignore) <= external.keys()
            or set(ignore).intersection(mapping) or len(set(ignore)) != len(ignore)):
        raise ProjectError('Map or ignore each nonlocal top-level import only once. Check import names.', 'invalid')
    names = sorted(external.keys() - mapping.keys() - set(ignore))
    python, matches, packages = _metadata(interpreter, names, set(use).union(mapping.values()))
    problems = []
    for name, source in sorted(external.items()):
        if name in ignore:
            notes.append(f'Ignored import {name} in {source} by request. Verify it is optional.')
        elif name in mapping:
            notes.append(f'Mapped {name} in {source} to {mapping[name]} by request. Check the mapping.')
        elif matches[name] is not None:
            candidates = matches[name]
            if len(candidates) == 1:
                notes.append(f'Import {name} in {source} matched {candidates[0]}.')
            else:
                reason = 'no distribution found' if not candidates else 'multiple distributions including ' + ', '.join(
                    candidates[:4])
                problems.append(f'{name} in {source} ({reason})')
    if problems:
        raise ProjectError('Review imports: ' + ', '.join(problems[:8]) + '. Check the selected environment, '
                           'use --map IMPORT=DISTRIBUTION or --ignore-import IMPORT for an unused branch.', 'not-ready')
    missing = [name for name, version in packages.items() if not version]
    if missing:
        raise ProjectError('Choose an interpreter with versions for ' + ', '.join(missing) + '.', 'not-ready')
    canonical = {re.sub('[-_.]+', '-', key.lower()) for key in packages}
    if len(canonical) != len(packages):
        raise ProjectError('The same distribution has multiple spellings. Review --use and --map.', 'invalid')
    return python, packages


def capture(directory, name, command, *, interpreter, use, mapping, ignore, **options):
    target, definition = scripts.declare(name, command, **options)
    code_root, manifest = scripts.preview_root(directory, for_save=True)
    run = definition['run']
    external = {}
    review = source_review.review(code_root, run['command'], external=external)
    run['sources'] = list(dict.fromkeys([*review['sources'], *run.get('sources', ())]))
    notes = review['notes']
    notes.append('Read metadata in the selected Python with CUDA hidden. No project command, device check, '
                 'database access or save. Review direct import pins and add plugins with --use. '
                 'The command preserves explicit settings. Check defaults, data and other files separately.')
    python, packages = _requirements(interpreter, external, use, mapping, ignore, notes)
    if packages and 'S' in documents.python_entry(run['command'][1:])[2]:
        raise ProjectError('Python -S disables site packages. Review manually with script --preview.', 'invalid')
    return scripts.preview(directory, target, definition, python=python, packages=packages,
                           for_save=True, capture_notes=notes, expected_manifest=manifest)
