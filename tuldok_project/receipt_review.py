"""Read one portable comparison without consulting the workspace or claiming verification."""
import hashlib
import os

from . import case_notes, documents, folder, operations, replay, snapshot
from .store import ProjectError


def discover(directory, project_id, *, note=None, include_handoff=False):
    """Prefer a saved decision. Only a missing default can fall back to the Git handoff."""
    if include_handoff and note is not None:
        raise ProjectError('Choose a named study or discover the default with its handoff.', 'invalid')
    found = case_notes.read_saved(directory, note)
    if found is not None:
        return case_notes.saved_record(project_id, **found)
    result = dict(path=case_notes.SAVED_PATH, decision=None)
    if include_handoff and (handoff := _handoff(directory, project_id)):
        result['handoff'] = handoff
    return result


def _handoff(directory, project_id):
    """A fixed Git document for a local reader. No working-tree paths come from the author."""
    try:
        bundle = snapshot.project_documents(
            directory, {folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {'HANDOFF.md': operations.RECEIPT_LIMIT})
        if bundle is None:
            return None
        commit, prefix, files = bundle
        project = documents.decode(next(files)[1])
        if (documents.schema_problems('project', project) or project['id'] != project_id
                or os.path.normpath(os.path.join(prefix, project.get('code_root', '.'))) != '.'):
            return None
        raw = next(files)[1]
    except snapshot.SnapshotError as exc:
        if exc.code in ('not-in-git', 'no-commit'):
            return None
        return dict(problem='Could not read the committed handoff. Check Git and the document size.')
    except (documents.DocumentError, RecursionError):
        return None
    try:
        text = raw.decode('utf-8')
        if any(not c.isprintable() and c not in '\n\t' for c in text.replace('\r\n', '\n')):
            raise ValueError
    except ValueError:
        return dict(problem='Use plain UTF-8 text for HANDOFF.md.')
    item = dict(commit=commit, text=text, state='unchecked')
    if replay.FENCE in text.splitlines():
        try:
            saved, _, _, _ = read(project_id, raw)
        except ProjectError:
            item['problem'] = 'The embedded receipt is invalid for this project. Review the original document.'
        else:
            item.update(validation=saved['validation'], final=saved['final'])
    return item


def read(project_id, raw):
    saved, links, prerequisites = case_notes.delivery(project_id, raw)
    replay.validate_citations(saved)
    return saved, links, prerequisites, hashlib.sha256(raw).hexdigest()


def describe(saved, digest, *, files=False):
    runs = {key: dict(run=row['run'], commit=row['commit']) for key, row in saved['runs'].items()}
    for ref, match in replay.trial_matches(saved).items():
        runs[ref].update(match)
    result = dict(sha256=digest, validation=saved['validation'], final=saved['final'], runs=runs)
    if 'counts' in saved:
        result['counts'] = saved['counts']
    if files:
        for key, row in runs.items():
            row['files'] = saved['runs'][key]['files']
    return result


def count_line(item):
    return (f"{item['benchmark']}#{item['subject']} · {item['metric']} > {item['above']} · "
            f"recorded {item['count']}/{item['cases']}")


def lines(item, *, files=False):
    for count in item.get('counts', ()):
        yield '  Unchecked count · ' + count_line(count)
    producers = {}
    for key, row in item['runs'].items():
        producers.setdefault(key.partition('#')[0], []).append((key, row))
    for panel in ('validation', 'final'):
        if not item[panel]:
            yield '  Final · undeclared'
        for ref in item[panel]:
            for key, row in producers[ref]:
                yield f"  {panel.capitalize()} · {key} · run {row['run']}"
                suffix = f" · revision {row['source']}" if 'source' in row else ''
                yield f"    Git {row['commit']}{suffix}"
                if 'trial' in row:
                    yield f"    Trial {row['trial']} · author recorded matching files"
                if files:
                    for name, digest in row['files'].items():
                        yield f"    {name} · SHA-256 {digest}"
