"""Carry one exploratory classification decision alongside an ordinary validation receipt."""
import hashlib
import os
import re

import jsonschema

from . import dependencies, documents, operations, output_tables, replay, snapshot
from .store import ProjectError

SAVED_PATH = 'validation-case.md'
_FENCE = '```tuldok-case-v1'
_FOLLOWUP = '```tuldok-followup-v1'
_LINK = '```tuldok-case-link-v1'
_DESCRIPTION = """## Validation decision

Exploratory classification by exact text. Review the reasoning, limitation
and next experiment below. The observation is the author's recorded result.
Use Train → Open case note to check it against local evidence. If evidence
is missing, review the project prerequisites and preview with
`tu resume PROJECT NOTE.md` before considering a validation build.
"""


def _capture(refs, selection):
    return replay.FileCapture(refs, {(refs[0], selection['output']), (refs[-1], selection['control'])}, output_tables.BYTES)


def _observation(page):
    if page['total'] != 1 or page['rows'][0][-1] == 'unpaired':
        raise ProjectError('Choose one case ID shared by both validation outputs.', 'invalid')
    stats = page['summary']
    return dict(outcome=page['rows'][0][-1], paired=stats['matched'], unpaired=page['counts']['unpaired'],
                baseline_errors=stats['baseline_errors'], selected_errors=stats['selected_errors'])


def _checksum(parent, content):
    return dependencies.fingerprint([parent, content])


def _entry(parent, content):
    return dict(**content, checksum=_checksum(parent, content))


def _verify(parent, block):
    # Checksums bind adjacent blocks against accidental mixing. Git review establishes authorship.
    checksum = block.pop('checksum')
    if checksum != _checksum(parent, block):
        raise ValueError
    return checksum


def draft(project, args):
    sources = output_tables.sources(project, args)
    if any(not run['current'] or not replay.committed_run(run) for run, _, _ in sources):
        raise ProjectError('Select current validation runs built from Git. Working files and adopted outputs '
                           'can still be explored locally.', 'stale')
    refs = list(dict.fromkeys(run['reference'] for run, _, _ in sources))
    compare = args['compare']
    selection = {k: v for k, v in args.items() if k not in ('run', 'compare')}
    selection.update(control=compare['output'], **{k: v for k, v in compare.items() if k not in ('run', 'output')})
    capture = _capture(refs, selection)
    saved, _ = replay.capture_evidence(project, refs, [], capture=capture)
    page = output_tables.inspect(sources, args, captured=capture.data)
    content = _entry(saved, dict(selection=selection, observation=_observation(page)))
    markdown = '\n'.join([_DESCRIPTION, replay.block(_FENCE, content), '### Original runs and file checks', '',
                          replay.block(replay.FENCE, saved)])
    return _draft(markdown)


def _draft(markdown):
    if len(markdown.encode('utf-8')) > operations.RECEIPT_LIMIT:
        raise ProjectError('Shorten the note or select fewer files.', 'invalid')
    return {'markdown': markdown, 'path': SAVED_PATH}


def _read(decisions, saved):
    try:
        note, = decisions
        checksum = _verify(saved, note)
        if (set(note) != {'selection', 'observation'}
                or not jsonschema.Draft202012Validator(operations.CASE_SELECTION).is_valid(note['selection'])):
            raise ValueError
        observation = note['observation']
        if (not isinstance(observation, dict) or set(observation) != {
                'outcome', 'paired', 'unpaired', 'baseline_errors', 'selected_errors'}
                or observation['outcome'] not in operations.TABLE_OUTCOMES or observation['outcome'] == 'unpaired'
                or any(type(v) is not int or v < 0 for k, v in observation.items() if k != 'outcome')):
            raise ValueError
        refs = saved['validation']
        if (saved['final'] or len(refs) > 2 or set(refs) != set(saved['runs'])
                or not all(ref.startswith('steps/') for ref in refs)):
            raise ValueError
        return dict(**note, checksum=checksum)
    except (ValueError, KeyError, RecursionError):
        raise ProjectError('Use one intact validation case note and its original replay block.', 'invalid') from None


def _followups(entries, note):
    """Each entry commits to its predecessor, starting at the original case checksum."""
    note['followups'] = entries
    parents = []
    validator = jsonschema.Draft202012Validator(operations.CASE_FOLLOWUP)
    try:
        for entry in entries:
            note['checksum'] = _verify(note['checksum'], entry)
            parents.append(note['checksum'])
            if not validator.is_valid(entry):
                raise ValueError
    except (KeyError, ValueError, RecursionError):
        raise ProjectError('Restore the follow-ups in order with their original case note.', 'invalid') from None
    return parents


def followup(project_id, receipt, *, comparison=None, project=None, **entry):
    """Append author text and optionally bind a separate, explicit Git receipt."""
    note, _, parents = _parse(project_id, receipt)
    if any(all(old[k] == v for k, v in entry.items()) for old in note['followups']):
        raise ProjectError('This follow-up is already in the case note.', 'conflict')
    # A link can be added after any report. Keep the original v1 prose chain readable.
    report = _entry(parents[-1] if parents else note['checksum'], entry)
    block = replay.block(_FOLLOWUP, report)
    text = receipt + '\n\n### Follow-up · author report, check the cited evidence separately\n\n' + block
    if comparison is None:
        return _draft(text)
    return _append_link(project, text, len(parents) + 1, report['checksum'], comparison)


def _report(note, number):
    if type(number) is not int or not 1 <= number <= len(note['followups']):
        raise ProjectError('Choose an existing follow-up number, starting at 1.', 'invalid')
    return note['followups'][number - 1]


def _path(path):
    # Only literal Git paths. Never interpret prose, URLs, pathspecs or local file links.
    if (documents.relative_path_problem(path) or len(path) > 512 or not path.isprintable()
            or not path.endswith(('.json', '.md')) or any(c in path for c in ':*?[]\\')):
        raise ProjectError('Choose a committed .json or .md receipt relative to the code root.', 'invalid')
    return path


def _parse(project_id, text):
    saved, blocks = replay.read_handoff(project_id, text, _FENCE, _FOLLOWUP, _LINK)
    note = _read(blocks[_FENCE], saved)
    parents = _followups(blocks[_FOLLOWUP], note)
    links = blocks[_LINK]
    try:
        for block in links:
            number = block['followup']
            entry = _report(note, number)
            _verify(parents[number - 1], block)
            if (set(block) != {'followup', 'path', 'sha256'} or 'comparison' in entry
                    or not re.fullmatch('[0-9a-f]{64}', block['sha256'])):
                raise ValueError
            entry['comparison'] = dict(path=_path(block['path']), sha256=block['sha256'])
    except (KeyError, TypeError, ValueError, RecursionError):
        raise ProjectError('Restore the comparison links with their original follow-ups.', 'invalid') from None
    if links:
        note['checksum'] = _checksum(note['checksum'], links)
    return dict(**note, validation=saved['validation']), saved, parents


def recorded(project_id, text, *, expected=None):
    # No project opening or product access is needed for an author's observation.
    note, saved, _ = _parse(project_id, text)
    if expected is not None and note['checksum'] != expected:
        raise ProjectError('The saved decision changed. Return to Overview and review it again.', 'stale')
    return note, saved


def _comparison(project, path, expected=None):
    path = _path(path)
    state = project._state()
    root = os.path.join(state['folder'], state['code_root'])
    try:
        revision = snapshot.head(root)
        blob = snapshot.file_at(root, revision, path, operations.RECEIPT_LIMIT, regular_only=True)
    except snapshot.SnapshotError as exc:
        raise ProjectError(str(exc), exc.code) from exc
    saved, digest = _read_comparison(project.project_id, blob)
    if expected is not None:
        _require_digest(digest, expected)
    return saved, digest, revision


def _require_digest(digest, expected):
    if digest != expected:
        raise ProjectError('The cited receipt changed. Restore the reviewed file from Git.', 'stale')


def _read_comparison(project_id, blob):
    if blob is None:
        raise ProjectError('Restore the cited receipt in Git before checking this report.', 'not-found')
    raw = blob[1]
    digest = hashlib.sha256(raw).hexdigest()
    saved = replay.read_receipt(project_id, raw)
    if saved['final']:
        raise ProjectError('Choose a validation-only receipt for a follow-up.', 'invalid')
    return saved, digest


def review_links(project_id, directory, root, revision, warnings):
    """Check the note and its unique committed receipts at the export revision, without opening products."""
    commits = set()
    try:
        entry = snapshot.file_at(directory, revision, 'notes/' + SAVED_PATH, operations.RECEIPT_LIMIT, regular_only=True)
        if not entry or _LINK.encode() not in entry[1]:
            return commits
        note, _ = recorded(project_id, entry[1])
        by_path = {}
        for n, report in enumerate(note['followups'], 1):
            if link := report.get('comparison'):
                by_path.setdefault(link['path'], []).append((n, link['sha256']))
        limits = dict.fromkeys(by_path, operations.RECEIPT_LIMIT)
        selected = snapshot.files_at(root, revision, limits, regular_only=True)
        for references, blob in zip(by_path.values(), selected):
            try:
                saved, digest = _read_comparison(project_id, blob)
            except ProjectError as exc:
                warnings.extend(f'Check follow-up {n} in {SAVED_PATH}. {exc}' for n, _ in references)
                continue
            for n, expected in references:
                try:
                    _require_digest(digest, expected)
                except ProjectError as exc:
                    warnings.append(f'Check follow-up {n} in {SAVED_PATH}. {exc}')
                else:
                    commits.update(run['commit'] for run in saved['runs'].values())
    except (ProjectError, snapshot.SnapshotError) as exc:
        warnings.append(f'Could not check the comparison links in {SAVED_PATH}. {exc}')
    return commits


def link(project, receipt, followup, path):
    """Bind an existing report to a committed receipt. No evidence is checked here."""
    note, _, parents = _parse(project.project_id, receipt)
    if 'comparison' in _report(note, followup):
        raise ProjectError('This report already has a comparison. Add a new follow-up for new work.', 'conflict')
    return _append_link(project, receipt, followup, parents[followup - 1], path)


def _append_link(project, receipt, followup, checksum, path):
    saved, digest, _ = _comparison(project, path)
    content = dict(followup=followup, path=path, sha256=digest)
    block = replay.block(_LINK, _entry(checksum, content))
    draft = _draft(receipt + f'\n\n### Comparison for follow-up {followup} · validation only\n\n' + block)
    return dict(**draft, validation=saved['validation'], runs=saved['runs'])


def check_link(project, note, number, *, connect=None):
    citation = _report(note, number).get('comparison')
    if not citation:
        raise ProjectError('This report has no linked comparison. Review its citation separately.', 'invalid')
    saved, _, revision = _comparison(project, citation['path'], citation['sha256'])
    result, inspection = replay.inspect_comparison(project, saved, False, runtime=connect() if connect else None)
    if result['plan'].review['commit'] != revision:
        raise ProjectError('The project changed while reading the citation. Review the comparison again.', 'stale')
    studies = {}
    for report in result['assessments']:
        name = report['benchmark']
        doc = inspection.definitions['benchmarks/' + name]
        studies[name] = dict(name=name, title=doc['title'], metrics=doc['metrics'])
    result['citation'] = dict(**citation, followup=number, runs=saved['runs'], revision=revision, studies=studies)
    return result


def open_note(project, text):
    return inspect_note(project, text)[0]


def inspect_note(project, text, *, expected=None, followup=None):
    note, saved = recorded(project.project_id, text, expected=expected)
    if followup is not None:
        return dict(**note, state='unchecked', comparison=check_link(project, note, followup)), None
    selection, refs = note['selection'], saved['validation']
    capture = _capture(refs, selection)
    result, inspection = replay.inspect_comparison(project, saved, False, capture=capture)
    page = command = None
    if result['state'] == 'matched':
        def selected(ref, name):
            product = inspection.products[ref, '']
            return output_tables.source(dict(product, id=product['run_id'], current=True), name)

        sources = [selected(refs[0], selection['output']), selected(refs[-1], selection['control'])]
        columns = {key: selection[key] for key in ('key', 'truth', 'prediction', 'baseline')}
        args = dict(case=selection['case'], compare=columns)
        page = output_tables.inspect(sources, args, captured=capture.data)
        if _observation(page) != note['observation']:
            raise ProjectError('The local comparison disagrees with the recorded observation.', 'conflict')
        command = inspection.definitions[refs[0]]['run']['command']
    # Replay already reviewed the exact validation pair under this lock.
    rebuild = result['plan'] if result['state'] == 'needs-build' else None
    return dict(**note, state=result['state'], page=page, command=command, rebuild=rebuild), inspection
