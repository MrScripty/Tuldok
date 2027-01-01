"""Single-document rules of the project folder format: JSON, names, references, placeholders, schemas.

Owns the rules that can be decided from one file alone (sections 2.1 to 2.7 of
docs/plans/definition-first-projects/spec-m1-m2.md): strict JSON decoding, the
name and reference syntax, the placeholder syntax of commands, the form of
relative paths, and validation against the JSON Schema files in schemas/,
whose errors it turns into a field pointer and one plain sentence. It also owns
Problem, the one shape every checker in this package reports.
"""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re

from . import schema_match


def canonical_value(value):
    """A value as it is compared: numbers by value (1 is 1.0), booleans apart from numbers."""
    if isinstance(value, bool):
        return ('b', value)
    if isinstance(value, (int, float)):
        return ('n', float(value))
    if isinstance(value, str):
        return ('s', value)
    if value is None:
        return ('z',)
    return ('j', json.dumps(value, sort_keys=True))


PROJECT_FORMAT = 'tuldok_project_v1'
DEFINITION_FORMAT = 'tuldok_definition_v1'

# Kind -> the directory that holds definitions of that kind.
DIRECTORIES = {
    'dataset': 'datasets',
    'model': 'models',
    'recipe': 'recipes',
    'benchmark': 'benchmarks',
    'step': 'steps',
    'environment': 'environments',
    'chart': 'charts',
    'annotation': 'annotations',
    'sweep': 'sweeps',   # docs/plans/training-and-curation/spec-t7.md section 2
}
KINDS = {directory: kind for kind, directory in DIRECTORIES.items()}

# Which directories each reference-taking field accepts (2.6, 2.7). The keys
# are the edge roles of 2.9 without their ":<name>" suffix, the role of an
# annotation task's dataset (spec-d4.md section 1), and the two roles
# of a recipe's place on the map (spec-w1.md section 1): derived_from and
# compared_with.
ACCEPTS = {
    'input': ('datasets', 'recipes', 'steps'),
    'environment': ('environments',),
    'model': ('models',),
    'subject': ('recipes',),
    'cases': ('datasets',),
    'benchmark': ('benchmarks',),
    'dataset': ('datasets',),
    'annotations': ('annotations',),
    'derived': ('recipes',),
    'compared': ('recipes',),
    'varies': ('recipes',),   # a sweep's recipe (spec-t7.md section 2)
    'sweep': ('sweeps',),     # a trial's sweep
}

STATISTICS = ('mean', 'median', 'p10', 'p90', 'min', 'max')

NAME = re.compile(r'^[a-z0-9][a-z0-9._-]{0,119}$')
_REFERENCE = re.compile(r'^([a-z]+)/([a-z0-9][a-z0-9._-]{0,119})$')
_SCHEMAS = Path(__file__).resolve().parent / 'schemas'


@dataclass(frozen=True)
class Problem:
    """One finding: severity is 'error' or 'warning'; path is relative to the project folder."""
    severity: str
    path: str
    pointer: str
    message: str

    def as_dict(self):
        return {'severity': self.severity, 'path': self.path,
                'pointer': self.pointer, 'message': self.message}


class DocumentError(ValueError):
    """A file is not a strict UTF-8 JSON object."""


# ---------------------------------------------------------------- JSON (2.2)

def _refuse_constant(name):
    raise DocumentError(f'The file contains {name}, which this format does not allow.')


def _finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise DocumentError(f'The number {text} is too large to represent; write a smaller number.')
    return value


def _unique_object(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise DocumentError(f'The key {key!r} appears twice in one object; keep only one.')
        seen[key] = value
    return seen


@dataclass(frozen=True)
class _Number:
    token: str


def _copy_float(token):
    value = _finite_float(token)
    # JSONB also normalizes negative zero and expands positive exponents to integers.
    if token != json.dumps(value) or (value == 0 and token.startswith('-')) or 'e+' in token:
        return _Number(token)
    return value


def _copy_int(token):
    return _Number(token) if token == '-0' else int(token)


def decode(raw, *, preserve_numbers=False):
    """Return the JSON object in raw (bytes or str); raise DocumentError on anything 2.2 refuses."""
    return _object(decode_value(raw, preserve_numbers=preserve_numbers))


def _object(value):
    if not isinstance(value, dict):
        raise DocumentError('The file must hold one JSON object, not a list or a single value.')
    return value


def object_reader():
    """Reuse one strict decoder for successive independent objects in a single read."""
    decoder = json.JSONDecoder(object_pairs_hook=_unique_object, parse_constant=_refuse_constant,
                               parse_float=_finite_float)

    def read(raw):
        return _object(_parse(raw, decoder=decoder))

    return read


def decode_value(raw, *, preserve_numbers=False):
    """Parse strict UTF-8 JSON with duplicate-key and non-finite number checks."""
    return _parse(raw, preserve_numbers)


def _parse(raw, preserve_numbers=False, *, decoder=None):
    if isinstance(raw, bytes):
        try:
            raw = raw.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise DocumentError(f'The file is not UTF-8 text (bad byte at offset {exc.start}).') from None
    try:
        if decoder is not None:
            return decoder.decode(raw)
        return json.loads(raw, object_pairs_hook=_unique_object,
                           parse_constant=_refuse_constant, parse_float=_copy_float if preserve_numbers else _finite_float,
                           parse_int=_copy_int if preserve_numbers else int)
    except json.JSONDecodeError as exc:
        raise DocumentError(f'The file is not valid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}.') from None


def render_copy(value, *, indent='  '):
    """Copy JSON with original number tokens from the strict parser. Use indent=None for compact output."""
    colon = ':' if indent is None else ': '

    def render(item, prefix):
        if isinstance(item, _Number):
            return item.token
        if not item or not isinstance(item, (list, dict)):
            return json.dumps(item, ensure_ascii=False, allow_nan=False)
        inner = prefix + (indent or '')
        if isinstance(item, dict):
            left, right = '{', '}'
            parts = (json.dumps(key, ensure_ascii=False) + colon + render(child, inner) for key, child in item.items())
        else:
            left, right = '[', ']'
            parts = (render(child, inner) for child in item)
        if indent is None:
            return left + ','.join(parts) + right
        return left + '\n' + ',\n'.join(inner + part for part in parts) + '\n' + prefix + right

    return render(value, '') + '\n'


def exact_settings(text):
    """Return an override only for inline settings that cannot round-trip through ordinary JSON storage."""
    settings = decode(text, preserve_numbers=True)['run']['settings']

    def needs_tokens(item):
        if isinstance(item, dict):
            return any(map(needs_tokens, item.values()))
        if isinstance(item, list):
            return any(map(needs_tokens, item))
        return isinstance(item, _Number)

    return render_copy(settings) if needs_tokens(settings) else None


# ------------------------------------------------------ names and references

def is_name(value):
    """True when value follows the name rule of 2.1."""
    return isinstance(value, str) and NAME.fullmatch(value) is not None


def execution_digest(document, subject=None):
    """Identity shared by local freshness checks and portable measurements.

    Ignore only known presentation fields. A setting named title is still
    an input, and sibling subjects do not participate in a subject's run.
    """
    value = {key: item for key, item in document.items() if key not in ('title', 'serve')}
    if isinstance(value.get('run'), dict):
        value['run'] = {k: v for k, v in value['run'].items() if k != 'estimate'}
    if value.get('kind') == 'benchmark':
        for field in ('assessment', 'description', 'card', 'evidence'):
            value.pop(field, None)
        value['subjects'] = [s for s in value.get('subjects', []) if s.get('name') == subject]
        for field in ('subjects', 'metrics'):
            ignored = ('title', 'better') if field == 'metrics' else ('title',)
            value[field] = [{k: v for k, v in item.items() if k not in ignored} for item in value.get(field, [])]
    data = json.dumps(value, sort_keys=True, separators=(',', ':')).encode('ascii')
    return hashlib.sha256(data).hexdigest()


def bare_name(value, directory):
    """Remove one matching directory prefix. Leave other values for the caller's validation."""
    return value.removeprefix(directory + '/') if isinstance(value, str) else value


def parse_reference(value):
    """Return (directory, name) for a reference string such as 'datasets/x', or None."""
    if not isinstance(value, str):
        return None
    match = _REFERENCE.fullmatch(value)
    if match is None or match.group(1) not in KINDS:
        return None
    return match.group(1), match.group(2)


def reference(directory, name):
    return f'{directory}/{name}'


def pointer(*parts):
    """Return the JSON pointer for these path parts (keys or list indexes)."""
    text = '/'.join(map(str, parts))
    if '~' not in text and text.count('/') == len(parts) - 1:   # nothing to escape, as nearly always
        return '/' + text
    return ''.join('/' + str(part).replace('~', '~0').replace('/', '~1') for part in parts)


RECIPE_INPUT = '{recipe}'   # the inputs key of a benchmark subject's recipe; never a valid input name


def run_input_entries(document):
    """Yield (name, target, output, object_form) in declaration order, without validating.

    Preserve invalid object fields for diagnostics. In particular, an invalid named
    output must not turn into the valid whole-product shorthand for execution.
    """
    run = document.get('run') if isinstance(document, dict) else None
    inputs = run.get('inputs') if isinstance(run, dict) else None
    if isinstance(inputs, dict):
        for name, value in inputs.items():
            if isinstance(value, str):
                yield name, value, None, False
            elif isinstance(value, dict):
                yield name, value.get('from'), value.get('output'), True


def declared_inputs(document):
    """{name: (reference, output or None)} of a definition's run.inputs."""
    return {name: (reference, output) for name, reference, output, _ in run_input_entries(document)}


def benchmark_subjects(document):
    subjects = document.get('subjects') if isinstance(document, dict) else None
    return [subject for subject in (subjects if isinstance(subjects, list) else ())
            if isinstance(subject, dict) and isinstance(subject.get('name'), str)]


def recorded_inputs(document, subject, inputs):
    """Check recorded links against the declared inputs and any subject recipe."""
    expected = declared_inputs(document)
    if subject:
        entry = next((s for s in benchmark_subjects(document) if s['name'] == subject), None)
        if not entry:
            return False
        if entry.get('recipe'):
            expected[RECIPE_INPUT] = (entry['recipe'], None)
    return (isinstance(inputs, dict) and inputs.keys() == expected.keys() and
            all(isinstance(item, dict) and isinstance(item.get('run_id'), str) and item['run_id'] and
                'output' in item and (item.get('reference'), item['output']) == expected[key]
                for key, item in inputs.items()))


# ------------------------------------------------------------- paths (2.6)

def relative_path_problem(value):
    """Return a sentence fragment when value is not a normal relative path, else None.

    Normal means: not empty, not absolute, no '..', and no empty or '.' parts
    (so no doubled or trailing '/').
    """
    if not isinstance(value, str) or not value:
        return 'must be a non-empty relative path'
    if '\x00' in value:
        return 'contains a NUL character'
    if value.startswith('/'):
        return 'is absolute; write it relative'
    parts = value.split('/')
    if '..' in parts:
        return "contains '..'; paths must stay inside their root"
    if any(part in ('', '.') for part in parts):
        return "is not in normal form; remove empty or '.' parts and any trailing '/'"
    return None


# ------------------------------------------------------- placeholders (2.6)

BENCHMARK_NAME = 'benchmark.name'


def placeholders(text):
    """Return the names written as {name} in text; raise ValueError on a brace with no partner.

    '{{' and '}}' are literal braces and are not returned.
    """
    names, index = [], 0
    if isinstance(text, str) and '{' not in text and '}' not in text:
        return names
    while index < len(text):
        char = text[index]
        if char == '{':
            if text.startswith('{{', index):
                index += 2
                continue
            end = text.find('}', index + 1)
            inner = text[index + 1:end] if end >= 0 else ''
            if end < 0 or '{' in inner:
                raise ValueError('has a "{" with no closing "}"; write "{{" for a literal brace')
            names.append(inner)
            index = end + 1
        elif char == '}':
            if text.startswith('}}', index):
                index += 2
                continue
            raise ValueError('has a "}" with no opening "{"; write "}}" for a literal brace')
        else:
            index += 1
    return names


def python_entry(args):
    """Locate the Python script or -m module, interpreter flags and first application argument."""
    flags = set()
    words = iter(enumerate(args))
    for index, word in words:
        if word == '--':
            index, word = next(words, (index, ''))
        elif word in ('-', '--version', '--help', '--help-env', '--help-xoptions', '--help-all'):
            return None  # These interpreter options do not reach a subsequent script or module.
        elif word == '--check-hash-based-pycs':
            next(words, None)
            continue
        elif word.startswith('--'):
            continue
        elif word.startswith('-'):
            # Combined and attached forms include -Bmfoo, -Bm foo and -Xdev.
            for i, flag in enumerate(word[1:], 2):
                flags.add(flag)
                if flag in 'ch?V':
                    return None
                if flag in 'mWX':
                    argument = word[i:]
                    if not argument:
                        index, argument = next(words, (index, ''))
                    if flag == 'm':
                        return 'module', argument, flags, index + 1
                    break
            continue
        return 'script', word, flags, index + 1
    return None


def is_python_command(command):
    return (isinstance(command, (list, tuple)) and bool(command) and command[0] == 'python'
            and all(isinstance(word, str) for word in command))


def local_arguments(command):
    """Only whole data arguments following a literal Python script or module."""
    if not is_python_command(command):
        return []
    entry = python_entry(command[1:])
    if not entry:
        return []
    _, name, _, offset = entry
    if not name or name.startswith('/') or any('{' in word for word in command[:offset + 1]):
        return []
    return list(dict.fromkeys(match[1] for word in command[offset + 1:]
                              if (match := re.fullmatch(r'\{env\.([A-Z_][A-Z0-9_]{0,199})\}', word))))


def command_placeholder_problems(text, *, inputs, has_settings, benchmark, local_inputs=()):
    """Return sentences for each placeholder in text that 2.6 does not allow here.

    inputs is the set of declared input names; has_settings says whether the run
    has settings or settings_file; benchmark permits benchmark and subject names and the subject argument.
    """
    try:
        names = placeholders(text)
    except ValueError as exc:
        return [f'The text {text!r} {exc}.']
    problems = []
    for name in names:
        if name.startswith('env.'):
            if name[4:] not in local_inputs or text != '{' + name + '}':
                problems.append('Use a pinned {env.NAME} as one Python data argument with trial --env NAME=PATH.')
            continue
        if name == 'output':
            continue
        if name == 'settings':
            if not has_settings:
                problems.append('{settings} is used but the run has neither settings nor settings_file; add one or remove the placeholder.')
            continue
        if name.startswith('inputs.'):
            if name[len('inputs.'):] not in inputs:
                problems.append(f'{{{name}}} names an input that run.inputs does not declare; declare it or fix the name.')
            continue
        if name in (BENCHMARK_NAME, 'subject', 'subject.name'):
            if not benchmark:
                problems.append(f'{{{name}}} is only allowed in a benchmark; remove it.')
            continue
        problems.append(f'{{{name}}} is not a known placeholder; use {{output}}, {{settings}}, {{inputs.<name>}}, or write "{{{{" for a literal brace.')
    return problems


def argument_placeholder_problems(text, *, has_recipe):
    """Return sentences for placeholders a benchmark subject's argument may not use (only {recipe})."""
    try:
        names = placeholders(text)
    except ValueError as exc:
        return [f'The text {text!r} {exc}.']
    problems = []
    for name in names:
        if name == 'recipe':
            if not has_recipe:
                problems.append('{recipe} is used but this subject has no recipe; add one or remove the placeholder.')
        else:
            problems.append(f'{{{name}}} is not allowed in a subject argument; only {{recipe}} is.')
    return problems


# ----------------------------------------------------------------- schemas

@lru_cache(maxsize=None)
def validator(name):
    """Return the cached Draft 2020-12 validator for schemas/<name>.schema.json ('project' or a kind)."""
    schema = json.loads((_SCHEMAS / f'{name}.schema.json').read_text(encoding='utf-8'))
    return schema_match.Validator(schema, check=True)


def _short(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 60 else text[:57] + '...'


def _translate(error):
    """Yield (pointer, message) for one jsonschema error."""
    at = list(error.absolute_path)
    where = pointer(*at)
    schema = error.schema if isinstance(error.schema, dict) else {}
    if error.validator == 'required':
        for field in error.validator_value:
            if isinstance(error.instance, dict) and field not in error.instance and error.message.startswith(repr(field)):
                yield pointer(*at, field), f'Add the required field {field!r}.'
        return
    if error.validator == 'additionalProperties' and schema.get('additionalProperties') is False:
        known = schema.get('properties', {})
        for field in sorted(error.instance):
            if field not in known:
                yield pointer(*at, field), f'Remove the unknown field {field!r}; this format does not define it here.'
        return
    description = schema.get('description')
    if 'propertyNames' in error.absolute_schema_path:
        # jsonschema reports a bad key at its object; point at the key instead.
        expected = f'; expected {description}' if description else ''
        yield pointer(*at, error.instance), f'The key {error.instance!r} is not valid here{expected}.'
        return
    if error.validator == 'const':
        yield where, f'The value must be {json.dumps(error.validator_value)}.'
        return
    if error.validator == 'not' and description:
        yield where, description
        return
    if description:
        yield where, f'The value {_short(error.instance)} is not valid here; expected {description}.'
        return
    message = error.message if len(error.message) <= 200 else error.message[:197] + '...'
    yield where, message[0].upper() + message[1:] + ('' if message.endswith('.') else '.')


def schema_problems(name, document):
    """Return (pointer, message) pairs for every way document breaks schemas/<name>.schema.json."""
    found = []
    for error in validator(name).iter_errors(document):
        found.extend(_translate(error))
    return sorted(set(found))
