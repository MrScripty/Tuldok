"""Local research exclusions. Only recorded inventory identities carry source warnings."""
from collections import defaultdict, deque
import re


def _identity(project, revision):
    if (not isinstance(project, str) or not re.fullmatch('[0-9a-f]{32}', project)
            or not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', revision)):
        raise ValueError('A study exclusion requires a project ID and full Git revision.')
    return project, revision


def _reason(text):
    if not isinstance(text, str) or not text.strip() or not text.isprintable() or len(text) > 500:
        raise ValueError('Give the exclusion a printable reason of 1 to 500 characters.')
    return text


def exclusions(studies):
    """Aliases for a revision must agree. An exclusion cannot move to a replacement study."""
    records = {}
    for row in studies:
        if 'exclusion' not in row:
            continue
        record = row['exclusion']
        key = _identity(row.get('project'), row.get('revision'))
        if (not isinstance(record, dict) or set(record) != {'project', 'revision', 'reason'}
                or key != (record['project'], record['revision']) or records.setdefault(key, record) != record):
            raise ValueError('Invalid or conflicting study exclusion in the research library.')
        _reason(record['reason'])
    return records


def _affected(studies, records):
    """Find one nearest excluded source, including across analyses with more than one name."""
    downstream = defaultdict(list)
    for row in studies:
        if not row.get('revision'):
            continue
        target = row.get('project'), row['revision']
        sources = row.get('inventorySources', [])
        if not isinstance(sources, list):
            raise ValueError('Invalid inventory sources in the research library.')
        for source in sources:
            if not isinstance(source, dict) or not isinstance(source.get('revisions'), list):
                raise ValueError('Invalid inventory source in the research library.')
            for rev in source['revisions']:
                downstream[_identity(source.get('project'), rev)].append(_identity(*target))
    affected = {key: (record, 0) for key, record in records.items()}
    pending = deque(affected)
    while pending:
        key = pending.popleft()
        record, distance = affected[key]
        for target in downstream.get(key, ()):
            if target not in affected:
                affected[target] = record, distance + 1
                pending.append(target)
    return affected


def review(studies, project, revision, exclude):
    key = _identity(project, revision)
    matches = [s for s in studies if (s.get('project'), s.get('revision')) == key]
    if not matches:
        raise ValueError('No matching project and revision. Refresh the library or check the identity.')
    records = exclusions(studies)
    updated = False
    if exclude is not None:
        record = dict(project=project, revision=revision, reason=_reason(exclude))
        if key in records and records[key] != record:
            raise ValueError('This revision already has a different exclusion. Review the existing reason.')
        for row in matches:
            if 'exclusion' not in row:
                row['exclusion'] = record
                updated = True
        records[key] = record
    source, distance = _affected(studies, records).get(key, (None, None))
    status = 'no-exclusion' if source is None else 'excluded' if distance == 0 else 'review-source'
    return dict(project=project, revision=revision, updated=updated, status=status, exclusion=source, distance=distance)
