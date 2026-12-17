"""Compose display data under one project lock. Never retain a check across reads.

Only the ordinary project-wide build state belongs here. An observation may
need stricter, committed evidence. A display cannot authorize an action.
"""
from . import builds


def read(project, *, summary=False, definitions=False, kind=None, project_map=None):
    """Materialize the requested projections. Only display values escape this call."""
    if not (summary or definitions or project_map):
        return {}
    status = builds.status(project)
    local = project._local_states(checked=status)
    answer = project._summary(local) if summary else {}
    if definitions:
        answer['definitions'] = project._definitions(kind, local)
    if project_map:
        answer['map'] = project_map(project, status, local)
    return answer
