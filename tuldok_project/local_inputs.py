"""Bind explicit local data arguments to portable content identities."""
import os
import re
import stat

from . import documents, folder, integrity
from .errors import ProjectError


PROJECT_FILE_PIN_LIMIT = 16 * 1024 * 1024


def bindings(steps):
    """Group identical pins without reading any data. Reuse a pin only within a decision."""
    groups = {}
    for step in steps:
        for name, digest in step.get('local_inputs', {}).items():
            groups.setdefault((name, digest), []).append(step)
    return groups


def needed(groups, supplied=()):
    """Only jobs to run need data. Also check any explicit input on reuse."""
    for (name, digest), steps in groups.items():
        if name in supplied or any(step['action'] == 'build' for step in steps):
            yield name, digest


def prerequisites(groups, variables=()):
    """Publish names and kinds only. An author hint can never replace a definition pin."""
    kinds = dict.fromkeys(variables, 'author')
    for name, digest in groups:
        if kinds.get(name, 'author') != 'author':
            kinds[name] = 'multiple'
        else:
            kinds[name] = digest.split(':', 1)[0]
    return kinds


def valid_name(name):
    return isinstance(name, str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,199}', name) is not None


CHECKS = {
    'author': 'the author requests this value. Tuldok has no digest for it. Review the project code.',
    'file': 'Tuldok checks the file digest from the step definition when rebuilding. Supply an absolute file path.',
    'tree': 'Tuldok checks the directory digest from the step definition when rebuilding. Supply an absolute directory path.',
    'multiple': 'different pins use this name. Review each step and supply matching paths separately.',
}


def advice(required):
    return [f'Local input {name} · {CHECKS[kind]}' for name, kind in required.items()]


def _file_pin(digest):
    return 'file:' + digest.hex()


def pin_project_file(root, relative):
    """Pin an authored fixture selected explicitly beneath the trusted project code root."""
    invalid = 'Select a readable regular file under the project code root (up to 16 MiB, without links).'
    if (documents.relative_path_problem(relative) or len(relative) > 512 or
            not relative.isprintable() or '\\' in relative):
        raise ProjectError(invalid, 'invalid')
    try:
        relative.encode('utf-8')
        *parts, filename = relative.split('/')
        fd = os.open(root, folder.DIRECTORY_FLAGS)
        try:
            for part in parts:
                child = os.open(part, folder.DIRECTORY_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
            return _file_pin(integrity.bounded_file_digest(fd, filename, limit=PROJECT_FILE_PIN_LIMIT))
        finally:
            os.close(fd)
    except (OSError, ValueError, TypeError):
        raise ProjectError(invalid, 'invalid') from None


def _identity(name, value, *, checking_pin=False):
    if not value or not os.path.isabs(value):
        raise ProjectError(f'Supply --env {name}=ABSOLUTE_PATH for the local input {{env.{name}}}.', 'invalid')
    try:
        mode = os.lstat(value.rstrip('/') or '/').st_mode
        if stat.S_ISREG(mode):
            return _file_pin(integrity.file_digest(value))
        if stat.S_ISDIR(mode):
            return 'tree:' + integrity.tree_digest(value)
    except (OSError, ValueError, RecursionError):
        pass
    message = f'Check {name}. Use a readable regular file or directory without symbolic links.'
    if checking_pin:
        message += ' On the authorized machine, reselect an absolute path with the same pinned contents.'
    raise ProjectError(message, 'invalid')


def pin(command, variables):
    """Only author-supplied trial arguments can initiate a new data read."""
    return {name: _identity(name, variables.get(name)) for name in documents.local_arguments(command)}


def verify(expected, variables):
    """Never resolve a project name against the host process environment."""
    for name, digest in expected.items():
        if _identity(name, variables.get(name), checking_pin=True) != digest:
            raise ProjectError(f'Local input {name} differs. Restore the pinned data or start a new trial.', 'stale')


def verify_selection(steps, variables):
    """Preflight once per binding before any job. With no build, check only explicitly supplied paths."""
    for name, digest in needed(bindings(steps), variables):
        verify({name: digest}, variables)
