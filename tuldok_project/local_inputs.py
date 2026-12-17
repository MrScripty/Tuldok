"""Bind explicit local data arguments to portable content identities."""
import os
import stat

from . import documents, integrity


def _identity(name, value):
    from .store import ProjectError

    if not value or not os.path.isabs(value):
        raise ProjectError(f'Supply --env {name}=ABSOLUTE_PATH for the local input {{env.{name}}}.', 'invalid')
    try:
        mode = os.lstat(value.rstrip('/') or '/').st_mode
        if stat.S_ISREG(mode):
            return 'file:' + integrity.file_digest(value).hex()
        if stat.S_ISDIR(mode):
            return 'tree:' + integrity.tree_digest(value)
    except (OSError, ValueError, RecursionError):
        pass
    raise ProjectError(f'Check {name}. Use a readable regular file or directory without symbolic links.', 'invalid')


def pin(command, variables):
    """Only author-supplied trial arguments can initiate a new data read."""
    return {name: _identity(name, variables.get(name)) for name in documents.local_arguments(command)}


def verify(expected, variables):
    """Never resolve a project name against the host process environment."""
    from .store import ProjectError

    for name, digest in expected.items():
        if _identity(name, variables.get(name)) != digest:
            raise ProjectError(f'Local input {name} differs. Restore the pinned data or start a new trial.', 'stale')


def verify_selection(steps, variables):
    """Preflight once per binding before any job. With no build, check only explicitly supplied paths."""
    seen = set()
    for step in steps:
        for name, digest in step.get('local_inputs', {}).items():
            if (name, digest) not in seen and (step['action'] == 'build' or name in variables):
                verify({name: digest}, variables)
                seen.add((name, digest))
