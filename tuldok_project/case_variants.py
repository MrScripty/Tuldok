"""Create-only command variants of a matched validation comparison."""
from . import case_notes, dependencies, documents, variants
from .errors import ProjectError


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
    changes = variants.changes(previous, command)

    def origin(source):
        return {key: source[key] for key in ('reference', 'run', 'output', 'commit')}

    parent = origin(opened['page']['source'])
    control = origin(opened['page']['baseline'])
    description = (f"From {parent['reference']} at {parent['commit']}. Control {control['reference']} "
                   f"at {control['commit']}.\nCase note {opened['checksum']}.\n{question}")
    original = inspection.texts[parent['reference']]
    text = variants.copy_step(original, inspection.definitions[parent['reference']], parsed[1], description, command)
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
