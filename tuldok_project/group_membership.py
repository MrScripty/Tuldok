"""Compare bounded group IDs, never producer exposure or independence."""
import csv
import io
import posixpath
import re

from . import documents, folder, saved_comparison, snapshot

FORMAT = 'tuldok_group_membership_v1'
LIMIT = 256 * 1024
GROUP_LIMIT = 4096
CSV_ROW_LIMIT = 32768
CSV_COLUMN_LIMIT = 256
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


def _csv_column(value):
    return isinstance(value, str) and 1 <= len(value) <= 128 and value.isprintable() and value == value.strip()


def _csv_groups(raw, column):
    try:
        text = raw.decode('utf-8')
        if '\x00' in text:
            raise Refused('invalid-csv')
        records = csv.reader(io.StringIO(text, newline=''), strict=True)
        header = next(records, None)
        if (not header or len(header) > CSV_COLUMN_LIMIT or not all(_csv_column(name) for name in header)
                or len(set(header)) != len(header)):
            raise Refused('invalid-csv-header')
        if column not in header:
            raise Refused('group-column-not-found')
        index, rows, groups = header.index(column), 0, set()
        for rows, row in enumerate(records, 1):
            if rows > CSV_ROW_LIMIT:
                raise Refused('too-many-csv-rows')
            if len(row) != len(header) or not _identifier(row[index]):
                raise Refused('invalid-csv-row')
            groups.add(row[index])
            if len(groups) > GROUP_LIMIT:
                raise Refused('invalid-group-list')
        if not rows:
            raise Refused('empty-csv')
        return groups, rows
    except (UnicodeDecodeError, csv.Error):
        raise Refused('invalid-csv') from None


def _csv_paths(project, manifest, paths):
    declared = manifest.get('code_root', '.')
    # Refuse ambiguous routes such as link/../data. Normal leading parents are
    # permitted only in the committed manifest, never in a source operand.
    parts = declared.split('/')
    while parts and parts[0] == '..':
        parts.pop(0)
    if declared != '.' and any(part in ('', '.', '..') for part in parts):
        raise Refused('invalid-code-root')
    root = snapshot.committed_code_root(project.prefix, declared)
    if not declared.isprintable() or root is None or (root and not _printable_path(root)):
        raise Refused('invalid-code-root')
    selected = snapshot._validated(manifest.get('code_paths'))
    resolved = [posixpath.join(root, path) for path in paths]
    for path, name in zip(paths, resolved):
        inside = not project.prefix or name.startswith(project.prefix + '/')
        if not inside and (selected is None or path not in selected):
            raise Refused('external-source-not-listed')
        if selected is not None and not any(path == item or path.startswith(item + '/') for item in selected):
            raise Refused('source-outside-code-paths')
        if name == project._local(folder.PROJECT_FILE):
            raise Refused('invalid-path')
    return root, resolved


def inspect(directory, revision, calibration, evaluation, *, unit, comparison=None,
            csv_source=None):
    """Compare explicitly supplied regular paths in one immutable project revision."""
    paths = (calibration, evaluation)
    for path in paths:
        if (not isinstance(path, str) or len(path) > 512 or path == folder.PROJECT_FILE
                or not _printable_path(path)):
            raise Refused('invalid-path')
    csv_selected = csv_source is not None
    if csv_selected:
        if (not isinstance(csv_source, (tuple, list)) or len(csv_source) != 2
                or not _csv_column(csv_source[0]) or not _identifier(csv_source[1])):
            raise Refused('explicit-csv-column-and-namespace-required')
        csv_column, csv_namespace = csv_source
        if any('\\' in path for path in paths):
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
        manifest_path = project._local(folder.PROJECT_FILE)
        if csv_selected:
            manifest = snapshot.file_at(project.top, revision, manifest_path, folder.PROJECT_LIMIT, regular_only=True)
            if manifest is None:
                raise Refused('missing-regular-file')
            document = saved_comparison._document(manifest[1], 'project', folder.PROJECT_FILE)
            code_root, resolved = _csv_paths(project, document, paths)
            files = dict(zip(paths, snapshot.files_at(project.top, revision, dict.fromkeys(resolved, LIMIT),
                                                       regular_only=True)))
            files[folder.PROJECT_FILE] = manifest
        else:
            limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT, calibration: LIMIT, evaluation: LIMIT}
            files = dict(zip(limits, snapshot.files_at(
                project.top, revision, {project._local(path): limit for path, limit in limits.items()},
                regular_only=True)))
        if any(file is None for file in files.values()):
            raise Refused('missing-regular-file')
        if not csv_selected:
            saved_comparison._document(files[folder.PROJECT_FILE][1], 'project', folder.PROJECT_FILE)
    except snapshot.SnapshotError as error:
        raise Refused(error.code) from None
    except OSError:
        raise Refused('local-git-read-failed') from None

    def cite(path):
        return {'path': path, 'blob': files[path][0]}

    if csv_selected:
        known_ids, known_rows = _csv_groups(files[calibration][1], csv_column)
        measured_ids, measured_rows = _csv_groups(files[evaluation][1], csv_column)
        namespace = csv_namespace
        coverage = 'supplied-rows-only'
        disjoint = 'disjoint-in-supplied-inputs'
        extra = {'source_format': 'csv', 'code_root': code_root or '.', 'group_column': csv_column}
        row_counts = ({'rows': known_rows}, {'rows': measured_rows})
        notice = ('Exact IDs in the selected CSV column only. No verification of coverage, producer exposure, '
                  'evaluator inputs, independence, holdout or science.')
    else:
        known, known_ids = _manifest(files[calibration][1], 'calibration')
        measured, measured_ids = _manifest(files[evaluation][1], 'evaluation')
        if known['namespace'] != measured['namespace']:
            raise Refused('namespace-mismatch')
        if known['unit'] != unit or measured['unit'] != unit:
            raise Refused('unit-mismatch')
        namespace = known['namespace']
        coverage = 'declared-complete'
        disjoint = 'disjoint-in-supplied-manifests'
        extra = {}
        row_counts = ({}, {})
        notice = ('Exact IDs in supplied declarations only. No verification of coverage, producer exposure, '
                  'independence, holdout or science.')

    overlap = len(known_ids & measured_ids)
    return {
        'state': 'overlap' if overlap else disjoint,
        'revision': revision, 'project_path': prefix, 'manifest': cite(folder.PROJECT_FILE),
        'unit': unit, 'namespace': namespace, 'coverage': coverage,
        'calibration': {**cite(calibration), 'groups': len(known_ids), **row_counts[0]},
        'evaluation': {**cite(evaluation), 'groups': len(measured_ids), **row_counts[1]},
        'overlap_groups': overlap,
        'notice': notice, **extra,
    }
