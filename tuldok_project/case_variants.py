"""Create-only command variants of a matched validation comparison."""
from itertools import zip_longest
import json
import re

from . import case_notes, dependencies, documents, folder
from .store import ProjectError


_SPACE = re.compile(r'\s*')
_SEPARATOR = re.compile(r'\s*:\s*')


def _value_span(text, key):
    """Locate one member of a validated JSON object without re-encoding siblings or their numbers."""
    decoder = json.JSONDecoder()
    pos = text.index('{') + 1
    while True:
        pos = _SPACE.match(text, pos).end()
        name, pos = decoder.raw_decode(text, pos)
        start = _SEPARATOR.match(text, pos).end()
        _, pos = decoder.raw_decode(text, start)
        if name == key:
            return start, pos
        pos = text.index(',', pos) + 1


def _text(original, parent, name, description, command):
    """Only the generation and the run belong to the new question. Do not inherit earlier findings."""
    start, end = _value_span(original, 'run')
    run = original[start:end]
    start, end = _value_span(run, 'command')
    run = run[:start] + json.dumps(command, ensure_ascii=False) + run[end:]
    metadata = dict(format=parent['format'], kind='step', title=name, description=description)
    if 'generation' in parent:
        metadata['generation'] = parent['generation']
    return json.dumps(metadata, indent=2, ensure_ascii=False)[:-2] + ',\n  "run": ' + run + '\n}\n'


def _proposal(project, receipt, reference, question, command):
    parsed = documents.parse_reference(reference)
    if not parsed or parsed[0] != 'steps':
        raise ProjectError('Use a new step reference such as steps/variant.', 'invalid')
    if not command[0].strip():
        raise ProjectError('Supply a program name as the first command argument.', 'invalid')
    if any('\0' in word for word in [*command, question]):
        raise ProjectError('Remove NUL characters from the command and question.', 'invalid')
    opened, inspection = case_notes.inspect_note(project, receipt)
    if opened['state'] != 'matched':
        raise ProjectError('Reproduce the original case and control before branching. Check the case note.', 'stale')
    previous = opened['command']
    changes = [dict(index=i, before=old, after=new) for i, (old, new) in enumerate(zip_longest(previous, command))
               if old != new]
    if not changes:
        raise ProjectError('Change at least one command argument before reviewing a variant.', 'invalid')

    def origin(source):
        return {key: source[key] for key in ('reference', 'run', 'output', 'commit')}

    parent = origin(opened['page']['source'])
    control = origin(opened['page']['baseline'])
    description = (f"From {parent['reference']} at {parent['commit']}. Control {control['reference']} "
                   f"at {control['commit']}.\nCase note {opened['checksum']}.\n{question}")
    original = inspection.texts[parent['reference']]
    text = _text(original, inspection.definitions[parent['reference']], parsed[1], description, command)
    try:
        size = len(text.encode())
    except UnicodeError:
        raise ProjectError('Use UTF-8 text in the command and question.', 'invalid') from None
    if size > folder.DEFINITION_LIMIT:
        raise ProjectError('Shorten the proposed step to fit the project definition limit.', 'invalid')
    result = dict(reference=reference, parent=parent, control=control, changes=changes, text=text)
    result['review'] = dependencies.fingerprint([receipt, result])
    return result


def draft(project, receipt, reference, question, command):
    result = _proposal(project, receipt, reference, question, command)
    problems = project.preview_creation(reference, result['text'])
    return dict(**result, warnings=[p.as_dict() for p in problems])


def keep(project, receipt, reference, question, command, review):
    result = _proposal(project, receipt, reference, question, command)
    if review != result['review']:
        raise ProjectError('The proposal or evidence changed. Review the variant again.', 'stale')
    project.set_definition(reference, result['text'], create_only=True)
    return dict(reference=reference, unsaved=True)
