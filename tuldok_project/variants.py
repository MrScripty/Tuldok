"""Review Python command edits before saving a new step or benchmark."""
from itertools import zip_longest
import json
import re

from . import dependencies, documents, folder, scripts
from .errors import ProjectError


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


def _replace_path(text, keys, value):
    if not keys:
        return json.dumps(value, ensure_ascii=False)
    start, end = _value_span(text, keys[0])
    return text[:start] + _replace_path(text[start:end], keys[1:], value) + text[end:]


def copy_step(original, parent, title, description, command, outputs=None, *, sources=None):
    """Only the generation and the run belong to the new question. Do not inherit earlier findings."""
    start, end = _value_span(original, 'run')
    run = original[start:end]
    run = _replace_path(run, ('command',), command)
    if sources is not None:
        if 'sources' in parent['run']:
            run = _replace_path(run, ('sources',), sources)
        else:
            run = '{"sources": ' + json.dumps(sources, ensure_ascii=False) + ', ' + run[1:]
    for key, path in (outputs or {}).items():
        run = _replace_path(run, ('outputs', key, 'path'), path)
    metadata = dict(format=parent['format'], kind='step', title=title, description=description)
    if 'generation' in parent:
        metadata['generation'] = parent['generation']
    text = json.dumps(metadata, indent=2, ensure_ascii=False)[:-2] + ',\n  "run": ' + run + '\n}\n'
    return _bounded_text(text, 'step')


def _bounded_text(text, kind):
    try:
        size = len(text.encode())
    except UnicodeError:
        raise ProjectError('Use UTF-8 text in the command and question.', 'invalid') from None
    if size > folder.DEFINITION_LIMIT:
        raise ProjectError(f'Shorten the proposed {kind} to fit the project definition limit.', 'invalid')
    return text


def changes(previous, command):
    changes = [dict(index=i, before=old, after=new) for i, (old, new) in enumerate(zip_longest(previous, command))
               if old != new]
    if not changes:
        raise ProjectError('Change at least one command argument before reviewing a variant.', 'invalid')
    return changes


def _script_sources(run, entry, script, *, project=None):
    """Keep the previous entry as a dependency even when it was only implicit."""
    previous = entry[1].removeprefix('./')
    if (entry[0] != 'script' or documents.relative_path_problem(previous)
            or not previous.endswith('.py') or '{' in previous):
        raise ProjectError('Use --script with a Python file parent. For a module, use --module.', 'invalid')
    if (documents.relative_path_problem(script) or not script.endswith('.py') or script.startswith('-')
            or any(char in script for char in '{}\\')):
        raise ProjectError('Supply a relative Python file such as alternative.py.', 'invalid')
    # File-based steps can name a planned script. Benchmark proposals require a local evaluator.
    if project is not None:
        return _local_sources(project, run, entry, ('script', script, entry[2], entry[3]))
    return _separate_sources(run, [previous], [script])


def _separate_sources(run, previous, selected):
    sources = [*run.get('sources', []), *previous]
    if any(selected[-1] == path or selected[-1].startswith(path + '/') for path in sources):
        raise ProjectError('Choose an entry outside the original sources to preserve replay.', 'invalid')
    return list(dict.fromkeys([*selected, *sources]))


def _local_sources(project, run, entry, target):
    from . import builds, source_review

    previous, selected = source_review.local_entries(builds._code_root(project), run.get('env', {}), entry, target)
    return _separate_sources(run, previous, selected)


def _module_sources(project, run, entry, updated, module):
    if not isinstance(module, str) or not all(part.isidentifier() for part in module.split('.')):
        raise ProjectError('Supply a local module name such as experiment.model.', 'invalid')
    mode, argument, _, index = entry
    if mode == 'module':
        updated[index] = updated[index].removesuffix(argument) + module
    else:
        updated[index:index + 1] = ['-m', module]
    target = documents.python_entry(updated[1:])
    if not target or target[:2] != ('module', module):
        raise ProjectError('Cannot keep the interpreter options. Declare a new trial.', 'invalid')
    return _local_sources(project, run, entry, target)


def _edits(project, run, replace, drop, append, outputs, script=None, module=None, *, benchmark=False):
    """Match the original argument vector once. Never substitute inside another value."""
    if not all(isinstance(words, (tuple, list)) for words in (drop, append)) or not all(
            isinstance(mapping, dict) for mapping in (replace, outputs)):
        raise ProjectError('Supply lists for drop and append, mappings for replace and outputs.', 'invalid')
    previous = [*replace, *drop]
    proposed = [*replace.values(), *append]
    if any(not isinstance(word, str) or '\0' in word for word in (*previous, *proposed, *outputs, *outputs.values())):
        raise ProjectError('Use text arguments without NUL characters.', 'invalid')
    if benchmark:
        # Only a new whole argument may opt into the definition's identity.
        # Existing placeholders, including an inherited name, stay protected.
        binding = '{' + documents.BENCHMARK_NAME + '}'
        literals = previous + [word for word in proposed if word != binding]
        if any('{' in word or '}' in word for word in literals):
            raise ProjectError(f'Keep benchmark placeholders unchanged. Only add {binding} as a whole argument.',
                               'invalid')
    command = run['command']
    entry = documents.python_entry(command[1:])
    if not entry or not entry[1]:
        raise ProjectError('Choose a Python script or module step.', 'invalid')
    first = entry[3] + 1
    args = command[first:]
    edits = dict(replace)
    for word in drop:
        if word in edits:
            raise ProjectError('Change each argument at most once.', 'invalid')
        edits[word] = None
    for spec in run.get('outputs', {}).values():
        if '{output}/' + spec['path'] in edits:
            raise ProjectError('Change an output path only through its output name.', 'invalid')
    for key, path in outputs.items():
        spec = run.get('outputs', {}).get(key)
        if not spec or 'path' not in spec:
            raise ProjectError('Use an existing output name with a relative path.', 'invalid')
        old = '{output}/' + spec['path']
        if old in edits:
            raise ProjectError('Use distinct output arguments or declare a new trial.', 'invalid')
        edits[old] = '{output}/' + path
    for word in edits:
        if args.count(word) != 1:
            advice = 'For other changes declare a new trial.'
            if benchmark:
                advice = ('Inspect the saved evaluator command, then preview the benchmark variant again '
                          'with an edit matching exactly one current argument.')
            raise ProjectError(f'Expected one exact application argument {word!r}. {advice}', 'invalid')
    edited = (edits.get(word, word) for word in args)
    updated = command[:first] + [word for word in edited if word is not None]
    updated.extend(append)
    sources = None
    if module is not None:
        if script is not None:
            raise ProjectError('Choose either a script or a module.', 'invalid')
        sources = _module_sources(project, run, entry, updated, module)
    elif script is not None:
        sources = _script_sources(run, entry, script, project=project if benchmark else None)
        updated[entry[3]] = script
    scripts.require_portable_command(updated)
    return updated, sources


def is_benchmark(parent):
    return isinstance(parent, str) and parent.startswith('benchmarks/')


def _metadata(doc, edits, diff):
    values = {}
    for field in ('title', 'description'):
        if field not in edits:
            continue
        value = edits[field]
        if not isinstance(value, str) or (field == 'title' and not value.strip()):
            raise ProjectError(f'Supply a valid variant {field}.', 'invalid')
        if doc.get(field) != value:
            diff.append(dict(field=field, before=doc.get(field), after=value))
        values[field] = value
    return values


def _benchmark_text(original, command, sources, edits, diff):
    # Carry the protocol, never the parent's recorded findings or presentation links.
    doc = documents.decode(original['text'], preserve_numbers=True)
    for key in ('card', 'labels', 'earlier_work', 'evidence'):
        if key in doc:
            del doc[key]
            diff.append(dict(field=key, removed=True))
    doc.update(_metadata(doc, edits, diff))
    doc['run']['command'] = command
    if sources is not None:
        diff.append(dict(field='run.sources', before=doc['run'].get('sources', []), after=sources))
        doc['run']['sources'] = sources
    cases = edits['cases']
    if cases is not None:
        if type(cases) is not int or cases < 0:
            raise ProjectError('Use a nonnegative integer for the case count.', 'invalid')
        before = original['document'].get('cases', {}).get('count')
        if cases != before:
            diff.append(dict(field='cases.count', before=before, after=cases))
            doc.setdefault('cases', {})['count'] = cases
    return _bounded_text(documents.render_copy(doc), 'benchmark')


def _can_explain_missing_step_limit(project, run):
    resources, outputs = run.get('resources', {}), run.get('outputs')
    command, environment = run.get('command'), documents.parse_reference(run.get('environment'))
    if (not isinstance(resources, dict) or 'wall_hours' in resources
            or not isinstance(outputs, dict) or not outputs
            or not environment or environment[0] != 'environments'
            or not documents.is_python_command(command)):
        return False
    entry = documents.python_entry(command[1:])
    if not entry or not entry[1] or any('\0' in word for word in command):
        return False
    try:
        scripts.require_portable_command(command)
        runtime = project.definition_record(run['environment'])
    except ProjectError:
        return False  # Keep the generic refusal if the saved runtime cannot be verified.
    return not (runtime['removed'] or runtime['unsaved']) and (
        runtime['document'].get('device') == ('cuda' if resources.get('gpu') else 'cpu'))


def propose(project, parent, name, *, replace=None, drop=(), append=(), outputs=None, script=None, module=None,
            title=None, description=None, cases=None):
    """Derive a new command from the saved definition. No product or run selection is implied."""
    benchmark = is_benchmark(parent)
    directory = 'benchmarks' if benchmark else 'steps'
    source = documents.bare_name(parent, directory)
    if not documents.is_name(source) or not documents.is_name(name):
        raise ProjectError('Choose a saved step or benchmarks/NAME and a new name.', 'invalid')
    ref = directory + '/' + source
    original = project.definition_record(ref)
    if original['removed'] or original['unsaved']:
        raise ProjectError('Save or resolve pending changes to the parent first.', 'conflict')
    doc = original['document']
    run = doc.get('run', {})
    if benchmark:
        if not documents.is_python_command(run.get('command')) or not run.get('environment'):
            raise ProjectError('Choose a benchmark with a Python evaluator and an environment.', 'invalid')
        if outputs:
            raise ProjectError('Keep the outputs fixed when varying a benchmark.', 'invalid')
    elif cases is not None:
        raise ProjectError('Use cases only with benchmarks/NAME.', 'invalid')
    elif (not documents.is_python_command(run.get('command')) or not run.get('environment')
          or not run.get('resources', {}).get('wall_hours') or not run.get('outputs')):
        if _can_explain_missing_step_limit(project, run):
            raise ProjectError('This baseline has no wall limit. Keep it unchanged. Save a new baseline with '
                               'the same command and inputs and an explicit wall limit, then vary the new name. '
                               'If you created the original with tu script, use --seconds N when saving the new one.',
                               'invalid')
        raise ProjectError('Choose a Python step with an environment, named outputs and a wall limit.', 'invalid')
    runtime = project.definition_record(run['environment'])
    if not benchmark and runtime['document']['device'] == 'cuda' and not run['resources'].get('gpu'):
        raise ProjectError('A CUDA variant needs a parent with run.resources.gpu set to true.', 'invalid')
    outputs = {} if outputs is None else outputs
    edits = dict(replace={} if replace is None else replace, drop=drop, append=append, outputs=outputs)
    if script is not None:
        edits['script'] = script
    if module is not None:
        edits['module'] = module
    command, sources = _edits(project, run, benchmark=benchmark, **edits)
    edits.update(drop=list(drop), append=list(append))
    diff = changes(run['command'], command)
    if benchmark:
        edits.update(title=name if title is None else title, cases=cases)
    elif title is not None:
        edits['title'] = title
    if description is not None:
        edits['description'] = description
    if benchmark:
        text = _benchmark_text(original, command, sources, edits, diff)
    else:
        labels = _metadata(doc, edits, diff)
        text = copy_step(original['text'], doc, labels.get('title', name),
                         labels.get('description', 'Variant of ' + ref + '.'), command, outputs, sources=sources)
    proposal = dict(parent=ref, target=directory + '/' + name, edits=edits, changes=diff, text=text)
    proposal['review'] = dependencies.fingerprint([project.project_id, original['text'], runtime['text'], proposal])
    return proposal


def preview(project, parent, name, **edits):
    proposal = propose(project, parent, name, **edits)
    project.preview_creation(proposal['target'], proposal['text'])
    return proposal


def stage(project, proposal, review):
    if review is not None and review != proposal['review']:
        raise ProjectError('The variant or its parent changed. Preview the proposal again.', 'stale')
    project.create_definitions({proposal['target']: proposal['text']})
    return {'reference': proposal['target'], 'unsaved': True}


def reopen(project, saved):
    """Only replay validated edits. Never trust a file to supply the definition to write."""
    benchmark = isinstance(saved, dict) and is_benchmark(saved.get('parent'))
    optional = {'script', 'module', 'title', 'description'}
    if benchmark:
        optional.add('cases')
    if (not isinstance(saved, dict) or not isinstance(saved.get('edits'), dict)
            or saved['edits'].keys() - optional != {'replace', 'drop', 'append', 'outputs'}):
        raise ProjectError('Use the complete variant preview. For an older preview, repeat the edits.', 'invalid')
    name = documents.bare_name(saved.get('target'), 'benchmarks' if benchmark else 'steps')
    current = propose(project, saved.get('parent'), name, **saved['edits'])
    if current != saved:
        raise ProjectError('The preview or its inputs changed. Preview the variant again.', 'stale')
    return current
