"""Compare bounded group declarations, never producer exposure or independence."""
import re

from . import documents, folder, saved_comparison, snapshot

FORMAT = 'tuldok_group_membership_v1'
LIMIT = 256 * 1024
GROUP_LIMIT = 4096
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}')
_FIELDS = {'format', 'role', 'namespace', 'unit', 'coverage', 'groups'}


class Refused(ValueError):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _identifier(value):
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def _printable_path(path):
    if documents.relative_path_problem(path) or not path.isprintable():
        return False
    try:
        path.encode('utf-8')
    except UnicodeEncodeError:
        return False
    return True


def _manifest(raw, role):
    try:
        value = documents.decode(raw)
    except (ValueError, RecursionError):
        raise Refused('invalid-manifest') from None
    if (set(value) != _FIELDS or value['format'] != FORMAT
            or value['role'] != role or not all(_identifier(value[key]) for key in ('namespace', 'unit'))):
        raise Refused('invalid-manifest')
    if value['coverage'] != 'declared-complete':
        raise Refused('coverage-not-declared-complete')
    groups = value['groups']
    if (not isinstance(groups, list) or not 1 <= len(groups) <= GROUP_LIMIT
            or not all(_identifier(group) for group in groups) or len(set(groups)) != len(groups)):
        raise Refused('invalid-group-list')
    return value, set(groups)


def inspect(directory, revision, calibration, evaluation, *, unit, comparison=None):
    """Compare explicitly supplied regular paths in one immutable project revision."""
    paths = (calibration, evaluation)
    for path in paths:
        if (not isinstance(path, str) or len(path) > 512 or path == folder.PROJECT_FILE
                or not _printable_path(path)):
            raise Refused('invalid-path')
    if calibration == evaluation:
        raise Refused('distinct-paths-required')
    if not _identifier(unit):
        raise Refused('declared-unit-required')

    try:
        project = snapshot.ProjectDocuments(directory, commit=revision)
        # Git can report repository-relative paths with control characters or raw non-UTF-8 bytes.
        if project.prefix and not _printable_path(project.prefix):
            raise Refused('invalid-project-path')
        prefix = project.prefix or '.'
        snapshot.require_commit(project.top, revision)
        kind = snapshot._git(project.top, 'verify the membership revision', 'cat-file', '-t', revision)
        if kind.strip() != b'commit':
            raise Refused('commit-required')
        if comparison is not None and (revision != comparison['revision'] or prefix != comparison['project_path']):
            raise Refused('comparison-revision-or-project-mismatch')
        limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT, calibration: LIMIT, evaluation: LIMIT}
        files = dict(zip(limits, snapshot.files_at(
            project.top, revision, {project._local(path): limit for path, limit in limits.items()},
            regular_only=True)))
        if any(file is None for file in files.values()):
            raise Refused('missing-regular-file')
        saved_comparison._document(files[folder.PROJECT_FILE][1], 'project', folder.PROJECT_FILE)
    except snapshot.SnapshotError as error:
        raise Refused(error.code) from None
    except OSError:
        raise Refused('local-git-read-failed') from None

    known, known_ids = _manifest(files[calibration][1], 'calibration')
    measured, measured_ids = _manifest(files[evaluation][1], 'evaluation')
    if known['namespace'] != measured['namespace']:
        raise Refused('namespace-mismatch')
    if known['unit'] != unit or measured['unit'] != unit:
        raise Refused('unit-mismatch')

    overlap = len(known_ids & measured_ids)

    def cite(path):
        return {'path': path, 'blob': files[path][0]}

    return {
        'state': 'overlap' if overlap else 'disjoint-in-supplied-manifests',
        'revision': revision, 'project_path': prefix, 'manifest': cite(folder.PROJECT_FILE),
        'unit': unit, 'namespace': known['namespace'], 'coverage': 'declared-complete',
        'calibration': {**cite(calibration), 'groups': len(known_ids)},
        'evaluation': {**cite(evaluation), 'groups': len(measured_ids)},
        'overlap_groups': overlap,
        'notice': 'Exact IDs in supplied declarations only. No verification of coverage, producer exposure, '
                  'independence, holdout or science.',
    }
