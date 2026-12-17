"""Read one portable comparison without consulting the workspace or claiming verification."""
from dataclasses import dataclass
import hashlib
import posixpath

from . import case_notes, documents, folder, operations, replay, scripts, snapshot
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


def _code_root(revision, raw, project_id):
    project = documents.decode(raw)
    if documents.schema_problems('project', project) or project['id'] != project_id:
        return None
    root = posixpath.normpath(posixpath.join(revision.prefix, project.get('code_root', '.')))
    if root.startswith(('/', '../')) or root == '..' or not root.isprintable() or '\\' in root:
        return None
    return '' if root == '.' else root


def followup_from_study(directory, project_id, receipt, from_study, check=None):
    """Read the named study and manifest at one commit. No workspace or products are needed."""
    name = posixpath.join(folder.NOTES, case_notes.note_path(from_study))
    try:
        revision = snapshot.ProjectDocuments(directory)
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT, name: operations.RECEIPT_LIMIT}, {})
        if files is None:
            raise ProjectError('Commit the original project manifest and study as regular files.', 'not-found')
        root = _code_root(revision, next(files), project_id)
        if root is None:
            raise ProjectError('Check the committed project identity and code root.', 'invalid')
        path = posixpath.relpath(posixpath.join(revision.prefix, name), root or '.')
        if path.startswith('../'):
            raise ProjectError('The study is outside the code root. Keep the project notes under the code root '
                               'or write a report with a separate validation receipt.', 'invalid')
        path = case_notes.comparison_path(path)
        linked = case_notes.comparison_document(project_id, path, revision.commit, next(files))
    except (snapshot.SnapshotError, documents.DocumentError, RecursionError) as exc:
        raise ProjectError('Cannot read the committed study. Check the project and Git history.', 'invalid') from exc
    case_notes.study_reference(linked.study, dict(note=from_study, check=check))
    return case_notes.followup(project_id, receipt, linked=linked)


def _plain_text(raw):
    text = raw.decode('utf-8')
    if any(not c.isprintable() and c not in '\n\t' for c in text.replace('\r\n', '\n')):
        raise ValueError
    return text


def _experiment_documents(revision, root):
    targets, studies = {}, set()
    for path in revision.regular_names(('steps', 'benchmarks')):
        kind, _, file = path.partition('/')
        name = file.removesuffix('.json')
        if not (kind in ('steps', 'benchmarks') and file.endswith('.json')
                and scripts.is_experiment_name(name)):
            continue
        target = documents.reference(kind, name)
        note = posixpath.join(root, scripts.experiment_layout(name)['note'])
        targets.setdefault(note, []).append(target)
        if filename := scripts.experiment_study(name):
            study = posixpath.join(revision.prefix, folder.NOTES, filename)
            targets.setdefault(study, []).append(target)
            studies.add(study)
    return targets, studies


def _experiment_document(project_id, path, raw, targets, study):
    item = dict(path=path, targets=sorted(targets))
    if raw is None:
        return dict(**item, problem='Note exceeds the reading limit. Review it in Git.')
    try:
        text = _plain_text(raw)
    except ValueError:
        return dict(**item, problem='Use plain UTF-8 text for this note.')
    if study:
        try:
            _, record, _ = case_notes.delivery(project_id, raw)
        except ProjectError:
            return dict(**item, problem='Check the original validation study and its receipt for this project.')
        matching = sorted(set(targets).intersection(record.get('validation', ())))
        if not matching:
            return dict(**item, problem='Use a validation study that cites this experiment.')
        item.update(study=record, targets=matching)
    return dict(**item, text=text)


def experiment_notes(directory, project_id):
    """Read only committed experiment reports alongside this project's named definitions."""
    try:
        revision = snapshot.ProjectDocuments(directory)
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {})
        root = _code_root(revision, next(files), project_id) if files else None
        if root is None:
            raise ProjectError('Check the committed project identity and code root in this repository.', 'invalid')
        targets, studies = _experiment_documents(revision, root)
        # Give named reports their existing budget first. The Overview note can also
        # be a case decision or an unrelated study, so only offer a matching study.
        paths = sorted(targets)
        decision = posixpath.join(revision.prefix, folder.NOTES, case_notes.SAVED_PATH)
        if paths:
            paths.append(decision)
            targets[decision] = {ref for refs in targets.values() for ref in refs}
            studies.add(decision)
        contents, omitted = revision.optional(paths, count=32, per_file=65536, budget=operations.RECEIPT_LIMIT)
    except (snapshot.SnapshotError, documents.DocumentError, RecursionError) as exc:
        raise ProjectError('Cannot read the experiment notes. Check the committed project and Git history.',
                           'invalid') from exc
    notes = []
    for path, raw in sorted(contents.items()):
        item = _experiment_document(project_id, path, raw, targets[path], path in studies)
        if path == decision:
            if 'study' not in item:
                continue
            item['overview'] = True
        notes.append(item)
    return dict(commit=revision.commit, state='unchecked', notes=notes, omitted=omitted)


def _handoff(directory, project_id):
    """A fixed Git document for a local reader. No working-tree paths come from the author."""
    try:
        revision = snapshot.ProjectDocuments(directory)
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {'HANDOFF.md': operations.RECEIPT_LIMIT})
        if files is None or _code_root(revision, next(files), project_id) != '':
            return None
        raw = next(files)
    except snapshot.SnapshotError as exc:
        if exc.code in ('not-in-git', 'no-commit'):
            return None
        return dict(problem='Could not read the committed handoff. Check Git and the document size.')
    except (documents.DocumentError, RecursionError):
        return None
    try:
        text = _plain_text(raw)
    except ValueError:
        return dict(problem='Use plain UTF-8 text for HANDOFF.md.')
    item = dict(commit=revision.commit, text=text, state='unchecked')
    if replay.FENCE in text.splitlines():
        try:
            saved = read(project_id, raw).saved
        except ProjectError:
            item['problem'] = 'The embedded receipt is invalid for this project. Review the original document.'
        else:
            item.update(validation=saved['validation'], final=saved['final'])
    return item


@dataclass(frozen=True)
class Receipt:
    saved: dict
    study: dict
    links: dict
    studies: list
    digest: str

    @property
    def prerequisites(self):
        return self.study.get('prerequisites', {})


def read(project_id, raw):
    saved, study, case = case_notes.delivery(project_id, raw)
    reports = case['followups'] if case else ()
    links = {n: row['comparison'] for n, row in enumerate(reports, 1) if 'comparison' in row}
    studies = case['selection'].get('studies', []) if case else []
    return Receipt(saved, study, links, studies, hashlib.sha256(raw).hexdigest())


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
