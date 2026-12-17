"""Carry one exploratory classification decision alongside an ordinary validation receipt."""
import jsonschema

from . import builds, dependencies, operations, output_tables, replay
from .store import ProjectError

SAVED_PATH = 'validation-case.md'
_FENCE = '```tuldok-case-v1'
_FOLLOWUP = '```tuldok-followup-v1'
_DESCRIPTION = """## Validation decision

Exploratory classification by exact text. Review the reasoning, limitation
and next experiment below. The observation is the author's recorded result.
Use Train → Open case note to check it against local evidence. If evidence
is missing, review the project prerequisites and preview with
`tu resume PROJECT NOTE.md` before considering a validation build.
"""


def _capture(refs, selection):
    return builds.FileCapture({(refs[0], selection['output']), (refs[-1], selection['control'])}, output_tables.BYTES)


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
    if not entries:
        return
    validator = jsonschema.Draft202012Validator(operations.CASE_FOLLOWUP)
    try:
        for entry in entries:
            note['checksum'] = _verify(note['checksum'], entry)
            if not validator.is_valid(entry):
                raise ValueError
    except (KeyError, ValueError, RecursionError):
        raise ProjectError('Restore the follow-ups in order with their original case note.', 'invalid') from None


def followup(project_id, receipt, **entry):
    """Append author text only. The citation is never opened or run."""
    note, _ = recorded(project_id, receipt)
    if entry in note['followups']:
        raise ProjectError('This follow-up is already in the case note.', 'conflict')
    block = replay.block(_FOLLOWUP, _entry(note['checksum'], entry))
    return _draft(receipt + '\n\n### Follow-up · author report, check the cited evidence separately\n\n' + block)


def recorded(project_id, text):
    # No project opening or product access is needed for an author's observation.
    saved, blocks = replay.read_handoff(project_id, text, _FENCE, _FOLLOWUP)
    note = _read(blocks[_FENCE], saved)
    _followups(blocks[_FOLLOWUP], note)
    return dict(**note, validation=saved['validation']), saved


def open_note(project, text):
    return inspect_note(project, text)[0]


def inspect_note(project, text, *, expected=None):
    note, saved = recorded(project.project_id, text)
    if expected is not None and note['checksum'] != expected:
        raise ProjectError('The saved decision changed. Return to Overview and review it again.', 'stale')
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
