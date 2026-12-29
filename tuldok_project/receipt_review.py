"""Read one portable comparison without consulting the workspace or claiming verification."""
from dataclasses import dataclass
import hashlib
import os
import posixpath

from . import case_notes, documents, folder, operations, replay, scripts, snapshot
from .errors import ProjectError


def discover(directory, project_id, *, note=None, include_handoff=False, summary_hints=False):
    """Prefer a saved decision. Only a missing default can fall back to the Git handoff."""
    if include_handoff and note is not None:
        raise ProjectError('Choose a named study or discover the default with its handoff.', 'invalid')
    found = case_notes.read_saved(directory, note)
    if found is not None:
        return case_notes.saved_record(project_id, **found, summary_hint=summary_hints)
    result = dict(path=case_notes.SAVED_PATH, decision=None)
    if include_handoff and (handoff := _handoff(directory, project_id, hint=summary_hints)):
        result['handoff'] = handoff
    return result


def research_summary(directory, project_id, *, note=None):
    """Read a single unchecked decision, leaving product inspection to a pinned saved_case call."""
    found = discover(directory, project_id, note=note, summary_hints=True)
    study = found.get('study')
    record = study or found['decision']
    if record is None:
        return dict(path=found['path'], state='absent')
    result = dict(path=found['path'], state='unchecked', validation=record['validation'],
                  verify=dict(note=found['path'], check=record['checksum']))
    if study:
        result.update(kind='study', cited_run_count=len(study['cited_runs']),
                      author={key: study[key] for key in operations.STUDY_NOTE['required']})
        if 'study_citation_problem' in found:
            result['study_citation_problem'] = found['study_citation_problem']
    else:
        selection = record['selection']
        reports = record['followups']
        result.update(kind='case', observation=record['observation'], followup_count=len(reports),
                      author={key: selection[key] for key in ('case', 'reasoning', 'limitation', 'next_experiment')})
        if reports:
            result['latest_followup'] = {key: reports[-1][key] for key in operations.CASE_FOLLOWUP['required']}
    return result


def _code_root(revision, raw, project_id):
    project = documents.decode(raw)
    if documents.schema_problems('project', project) or project['id'] != project_id:
        return None
    return snapshot.committed_code_root(revision.prefix, project.get('code_root', '.'))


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


def study_protocol(directory, project_id, *, note, protocol):
    """Compare one explicit protocol at delivery with the versions at cited validation commits."""
    filename = case_notes.note_path(note)
    if protocol is None or case_notes.note_path(protocol) == filename:
        raise ProjectError('Select a separate Markdown protocol under notes/.', 'invalid')
    try:
        revision = snapshot.ProjectDocuments(directory)
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT,
                                   folder.NOTES + '/' + filename: operations.RECEIPT_LIMIT}, {})
        if files is None or _code_root(revision, next(files), project_id) is None:
            raise ProjectError('Commit the matching manifest and the selected study in this project.', 'invalid')
        _, study, _ = case_notes.delivery(project_id, next(files))
        if not study:
            raise ProjectError('Choose a validation study with cited runs.', 'invalid')
        commits = sorted({row['commit'] for row in study['cited_runs'].values()})
        if len(commits) > 16:
            raise ProjectError('Compare protocols for at most 16 cited revisions per study.', 'invalid')
        versions = {}
        budget = 256 * 1024

        def capture(at):
            nonlocal budget
            entry = at.required({folder.NOTES + '/' + protocol: min(65536, budget)}, {})
            if entry is None:
                return None
            raw = next(entry)
            digest = hashlib.sha256(raw).hexdigest()
            versions[digest] = _plain_text(raw)
            budget -= len(raw)
            return digest

        current = capture(revision)
        if current is None:
            raise ProjectError('Commit the selected protocol as a regular file under notes/.', 'not-found')
        history = {}
        for commit in commits:
            if commit == revision.commit:
                stored = current
            else:
                snapshot.require_commit(revision.top, commit, exact=True)
                snapshot._git(revision.top, 'check study history', 'merge-base', '--is-ancestor', commit, revision.commit)
                at = snapshot.ProjectDocuments(directory, commit=commit)
                manifest = at.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {})
                if not manifest or _code_root(at, next(manifest), project_id) is None:
                    raise ProjectError('Check project identity and location at each cited commit.', 'invalid')
                stored = capture(at)
            state = 'no-regular-file' if stored is None else ('same' if stored == current else 'different')
            history[commit] = dict(sha256=stored, state=state)
    except snapshot.SnapshotError as exc:
        if exc.code == 'too-large':
            raise ProjectError('Keep each protocol within 64 KiB and the combined read within 256 KiB. '
                               'Check the study and manifest sizes too.', exc.code) from None
        raise ProjectError('Use local Git history containing every cited commit as an ancestor of delivery.',
                           exc.code) from None
    except (ValueError, RecursionError) as exc:
        raise ProjectError('Check the project manifest and use plain UTF-8 text in each protocol.', 'invalid') from exc
    return dict(path=filename, decision=None, study=study, commit=revision.commit,
                protocol=dict(path=protocol, sha256=current, history=history, versions=versions,
                              scope='Unchecked author text. Presence in Git does not establish preregistration, '
                                    'execution, compliance with the protocol or scientific validity.'))


def request_experiment(project, covered, plan):
    """Read only fixed experiment paths at the already matched request commit."""
    if not covered['commit'] or len(covered['targets']) != 1 or covered['every']:
        return None
    target, = covered['targets']
    kind, _, name = target.partition('/')
    if kind not in ('benchmarks', 'steps') or not scripts.is_experiment_name(name) or not name.isidentifier():
        return None
    layout = scripts.experiment_layout(name)
    step = next((s for s in plan['steps'] if s['reference'] == target and s['action'] == 'build'), None)
    if not step or (step['command'] or [])[:3] != layout['command']:
        return None
    result = dict(commit=covered['commit'], target=target)
    from . import builds
    state = project._state()
    try:
        revision = snapshot.ProjectDocuments(state['folder'], commit=result['commit'])
        manifest = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {})
        root = _code_root(revision, next(manifest), project.project_id) if manifest else None
        current = builds._code_root(project, state=state)
        if root is None or os.path.normpath(os.path.join(revision.top, root)) != current:
            return dict(result, problem='Check the project and code root at the requested revision.')
        paths = dict(definition=posixpath.join(revision.prefix, target + '.json'),
                     model=posixpath.join(root, layout['model']), note=posixpath.join(root, layout['note']))
        raw, _ = revision.optional(list(paths.values()), count=len(paths), per_file=65536,
                                   budget=operations.RECEIPT_LIMIT)
    except (snapshot.SnapshotError, documents.DocumentError, RecursionError):
        return dict(result, problem='Cannot read the requested revision. Review it in Git.')
    definition = raw.get(paths['definition'])
    if definition is None or hashlib.sha256(definition).hexdigest() != covered['definitions'].get(target):
        return dict(result, problem='No matching committed definition within the reading limit. Check the request in Git.')
    files = {}
    for role, path in paths.items():
        data = raw.get(path)
        if data is None:
            files[role] = dict(path=path, problem='No regular file within the 64 KiB limit.')
            continue
        try:
            files[role] = dict(path=path, text=_plain_text(data))
        except ValueError:
            files[role] = dict(path=path, problem='Review this file separately. It is not plain UTF-8 text.')
    return dict(result, files=files)


def _experiment_documents(revision, root):
    targets, studies, definitions = {}, set(), set()
    for path in revision.regular_names(('steps', 'benchmarks')):
        kind, _, file = path.partition('/')
        name = file.removesuffix('.json')
        if not (kind in ('steps', 'benchmarks') and file.endswith('.json') and documents.is_name(name)):
            continue
        target = documents.reference(kind, name)
        definitions.add(target)
        if not scripts.is_experiment_name(name):
            continue
        note = posixpath.join(root, scripts.experiment_layout(name)['note'])
        targets.setdefault(note, []).append(target)
        if filename := scripts.experiment_study(name):
            study = posixpath.join(revision.prefix, folder.NOTES, filename)
            targets.setdefault(study, []).append(target)
            studies.add(study)
    return targets, studies, definitions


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
            name = posixpath.basename(path).removesuffix('.md')
            if scripts.is_experiment_name(name) and replay.FENCE not in text:
                note = scripts.experiment_layout(name)['note']
                return dict(**item, problem=f'Use {note} under the code root for a protocol or findings. '
                            'Reserve this path for a validation study with its receipt.')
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
        targets, studies, definitions = _experiment_documents(revision, root)
        # Give named reports their existing budget first. The Overview note can also
        # be a case decision or an unrelated study, so only offer a matching study.
        paths = sorted(targets)
        decision = posixpath.join(revision.prefix, folder.NOTES, case_notes.SAVED_PATH)
        if definitions:
            paths.append(decision)
            targets[decision] = definitions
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


def _handoff(directory, project_id, *, hint=False):
    """Keep legacy root behavior, then try a receipt bound to the selected project."""
    try:
        revision = snapshot.ProjectDocuments(directory)
    except snapshot.SnapshotError as exc:
        if exc.code in ('not-in-git', 'no-commit'):
            return None
        return dict(problem='Could not read the committed handoff. Check Git and the document size.')
    root = _root_handoff(revision, project_id, hint=hint)
    if 'validation' in (root or {}) or not revision.prefix:
        return root  # Preserve the matching root receipt, including its previous response shape.
    return _selected_handoff(revision, project_id) or root


def _root_handoff(revision, project_id, *, hint):
    try:
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT}, {'HANDOFF.md': operations.RECEIPT_LIMIT})
        if files is None:
            return None
        code_root = _code_root(revision, next(files), project_id)
        if code_root is None:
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
        return None if code_root else dict(problem='Use plain UTF-8 text for HANDOFF.md.')
    item = dict(commit=revision.commit, text=text, state='unchecked')
    if replay.FENCE in text.splitlines():
        try:
            saved = read(project_id, raw).saved
        except ProjectError:
            if code_root:
                return None  # A separate code root needs a receipt that names this project.
            item['problem'] = 'The embedded receipt is invalid for this project. Review the original document.'
        else:
            item.update(validation=saved['validation'], final=saved['final'])
            if code_root and hint:
                item['split_code_root'] = True  # Human summary only, not a receipt field.
    elif code_root:
        return None  # Preserve the existing scope for unbound repository-root prose.
    return item


def _selected_handoff(revision, project_id):
    # Only this project's literal, printable repository path can be cited.
    path = posixpath.join(revision.prefix, 'HANDOFF.md')
    if documents.relative_path_problem(path) or not path.isprintable() or '\\' in path:
        return None
    try:
        files = revision.required({folder.PROJECT_FILE: folder.PROJECT_LIMIT,
                                   'HANDOFF.md': operations.RECEIPT_LIMIT}, {})
        if files is None or _code_root(revision, next(files), project_id) is None:
            return None
        raw = next(files)
        text = _plain_text(raw)
        if replay.FENCE not in text.splitlines():
            return None
        saved = read(project_id, raw).saved
    except (snapshot.SnapshotError, ProjectError, ValueError, RecursionError):
        return None
    return dict(path=path, commit=revision.commit, text=text, state='unchecked',
                validation=saved['validation'], final=saved['final'])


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
