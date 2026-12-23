"""Decide quickly that a value satisfies a JSON Schema; jsonschema still explains every refusal.

Nearly every document and request is valid, and jsonschema takes milliseconds to
say so. Validator compiles the Draft 2020-12 keywords this package uses into
plain functions that follow jsonschema's own rules (a bool is not a number, 1.0
is an integer, patterns are searched). A value they accept has no errors. Any
other value, any schema with a keyword not listed here and any comparison not
decided here goes to jsonschema, which is imported only then, so the errors and
their order are its own.
"""
import re

_ANNOTATIONS = frozenset(('$schema', '$defs', '$comment', 'title', 'description', 'default', 'examples'))


class _Unsupported(Exception):
    """The schema uses something this module does not compile."""


def _equality_key(value):
    """Equal for every two JSON values jsonschema calls equal: 1 and 1.0 are, 1 and true are not."""
    if isinstance(value, bool) or value is None:
        return 'constant', value
    if isinstance(value, str):
        return 'text', value
    if isinstance(value, (int, float)):
        return 'number', value
    if isinstance(value, list):
        return 'list', tuple(map(_equality_key, value))
    if isinstance(value, dict):
        return 'object', frozenset((name, _equality_key(item)) for name, item in value.items())
    raise _Undecided


class _Undecided(Exception):
    """This value needs jsonschema's own comparison."""


class Validator:
    """The part of a jsonschema validator this package uses: is_valid, iter_errors and schema."""

    def __init__(self, schema, *, check=False):
        """check has jsonschema verify the schema itself before it is first used to explain a refusal."""
        self.schema = schema
        self._check = check
        self._full = None
        try:
            self._matches = _Compiler(schema).matches
        except _Unsupported:
            self._matches = None

    def _accepts(self, value):
        if self._matches is None:
            return False
        try:
            return self._matches(value)
        except _Undecided:
            return False

    def full(self):
        """The jsonschema validator of the same schema."""
        if self._full is None:
            from jsonschema import Draft202012Validator
            if self._check:
                Draft202012Validator.check_schema(self.schema)
            self._full = Draft202012Validator(self.schema)
        return self._full

    def is_valid(self, value):
        return self._accepts(value) or self.full().is_valid(value)

    def iter_errors(self, value):
        return iter(()) if self._accepts(value) else self.full().iter_errors(value)


_constants = {}     # id of a schema constant -> its Validator, which keeps the schema and so the id


def validator(schema):
    """The one Validator of a schema that is a constant of its module, such as an operation's arguments."""
    found = _constants.get(id(schema))
    if found is None:
        found = _constants.setdefault(id(schema), Validator(schema))
    return found


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value):
    return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and value.is_integer())


_TYPES = {
    'string': lambda value: isinstance(value, str),
    'object': lambda value: isinstance(value, dict),
    'array': lambda value: isinstance(value, list),
    'boolean': lambda value: isinstance(value, bool),
    'null': lambda value: value is None,
    'number': _is_number,
    'integer': _is_integer,
}


def _equal(value, expected):
    """jsonschema's equality for scalars: numbers by value, booleans only with booleans."""
    if isinstance(value, (list, dict, tuple)) and isinstance(expected, (list, dict, tuple)):
        raise _Undecided
    if isinstance(value, bool) or isinstance(expected, bool):
        return value is expected
    return value == expected


def _accept(value):
    return True


def _refuse(value):
    return False


class _Compiler:
    def __init__(self, schema):
        self.root = schema
        self.references = {}
        self.matches = self.compile(schema, root=True)

    def compile(self, schema, *, root=False):
        """One function of a value for all keywords of schema."""
        if schema is True:
            return _accept
        if schema is False:
            return _refuse
        if not isinstance(schema, dict):
            raise _Unsupported
        checks = []
        for keyword, argument in schema.items():
            if keyword in _ANNOTATIONS or (keyword == '$id' and root):
                continue
            build = getattr(self, '_' + keyword.replace('$', 'dollar_'), None) if keyword in _KEYWORDS else None
            if build is None:
                raise _Unsupported
            check = build(argument, schema)
            if check is not None:
                checks.append(check)
        if not checks:
            return _accept
        if len(checks) == 1:
            return checks[0]
        first, second, *rest = checks
        if not rest:
            return lambda value: first(value) and second(value)

        def every(value):
            for check in checks:
                if not check(value):
                    return False
            return True
        return every

    # Each method returns a function of a value, or None when the keyword asks nothing by itself.

    def _dollar_ref(self, target, schema):
        if target not in self.references:
            if not isinstance(target, str) or not re.fullmatch(r'#/\$defs/[A-Za-z0-9_-]+', target):
                raise _Unsupported
            try:
                found = self.root['$defs'][target.removeprefix('#/$defs/')]
            except (KeyError, TypeError):
                raise _Unsupported from None
            self.references[target] = None      # a definition may refer to itself
            self.references[target] = self.compile(found)
        if self.references[target] is not None:
            return self.references[target]
        references = self.references
        return lambda value: references[target](value)

    def _type(self, names, schema):
        try:
            tests = [_TYPES[name] for name in ([names] if isinstance(names, str) else names)]
        except KeyError:
            raise _Unsupported from None
        if len(tests) == 1:
            return tests[0]
        return lambda value: any(test(value) for test in tests)

    def _const(self, expected, schema):
        return lambda value: _equal(value, expected)

    def _enum(self, choices, schema):
        if all(isinstance(choice, str) for choice in choices):
            known = frozenset(choices)
            return lambda value: isinstance(value, str) and value in known
        return lambda value: any(_equal(value, choice) for choice in choices)

    def _pattern(self, pattern, schema):
        search = re.compile(pattern).search
        return lambda value: not isinstance(value, str) or search(value) is not None

    def _minLength(self, least, schema):
        return lambda value: not isinstance(value, str) or len(value) >= least

    def _maxLength(self, most, schema):
        return lambda value: not isinstance(value, str) or len(value) <= most

    def _minimum(self, least, schema):
        return lambda value: not _is_number(value) or not value < least

    def _maximum(self, most, schema):
        return lambda value: not _is_number(value) or not value > most

    def _exclusiveMinimum(self, bound, schema):
        return lambda value: not _is_number(value) or not value <= bound

    def _exclusiveMaximum(self, bound, schema):
        return lambda value: not _is_number(value) or not value >= bound

    def _minItems(self, least, schema):
        return lambda value: not isinstance(value, list) or len(value) >= least

    def _maxItems(self, most, schema):
        return lambda value: not isinstance(value, list) or len(value) <= most

    def _uniqueItems(self, unique, schema):
        if not unique:
            return None

        def distinct(value):
            if not isinstance(value, list) or len(value) < 2:
                return True
            if all(isinstance(item, str) for item in value):
                return len(set(value)) == len(value)
            return len(set(map(_equality_key, value))) == len(value)
        return distinct

    def _prefixItems(self, schemas, schema):
        tests = [self.compile(item) for item in schemas]
        return lambda value: not isinstance(value, list) or all(test(item) for test, item in zip(tests, value))

    def _items(self, item_schema, schema):
        test, prefix = self.compile(item_schema), len(schema.get('prefixItems', ()))

        def each(value):
            if isinstance(value, list):
                for item in value[prefix:] if prefix else value:
                    if not test(item):
                        return False
            return True
        return each

    def _contains(self, item_schema, schema):
        test = self.compile(item_schema)
        least, most = schema.get('minContains', 1), schema.get('maxContains')

        def enough(value):
            if not isinstance(value, list):
                return True
            count = sum(1 for item in value if test(item))
            return count >= least and (most is None or count <= most)
        return enough

    def _minContains(self, least, schema):
        return None     # read by contains

    _maxContains = _minContains

    def _required(self, names, schema):
        def present(value):
            if isinstance(value, dict):
                for name in names:
                    if name not in value:
                        return False
            return True
        return present

    def _minProperties(self, least, schema):
        return lambda value: not isinstance(value, dict) or len(value) >= least

    def _maxProperties(self, most, schema):
        return lambda value: not isinstance(value, dict) or len(value) <= most

    def _properties(self, properties, schema):
        tests = {name: self.compile(item) for name, item in properties.items()}

        def each(value):
            if isinstance(value, dict):
                for name, item in value.items():
                    test = tests.get(name)
                    if test is not None and not test(item):
                        return False
            return True
        return each

    def _additionalProperties(self, extra_schema, schema):
        known, test = frozenset(schema.get('properties', ())), self.compile(extra_schema)

        def each(value):
            if isinstance(value, dict):
                for name, item in value.items():
                    if name not in known and not test(item):
                        return False
            return True
        return each

    def _propertyNames(self, name_schema, schema):
        test = self.compile(name_schema)
        return lambda value: not isinstance(value, dict) or all(test(name) for name in value)

    def _dependentSchemas(self, schemas, schema):
        tests = {name: self.compile(item) for name, item in schemas.items()}
        return lambda value: not isinstance(value, dict) or all(
            test(value) for name, test in tests.items() if name in value)

    def _dependentRequired(self, names, schema):
        return lambda value: not isinstance(value, dict) or all(
            other in value for name, others in names.items() if name in value for other in others)

    def _not(self, refused, schema):
        test = self.compile(refused)
        return lambda value: not test(value)

    def _if(self, condition, schema):
        test = self.compile(condition)
        then, otherwise = self.compile(schema.get('then', True)), self.compile(schema.get('else', True))
        return lambda value: then(value) if test(value) else otherwise(value)

    def _then(self, branch, schema):
        return None     # read by if

    _else = _then

    def _allOf(self, schemas, schema):
        tests = [self.compile(item) for item in schemas]
        return lambda value: all(test(value) for test in tests)

    def _anyOf(self, schemas, schema):
        tests = [self.compile(item) for item in schemas]
        return lambda value: any(test(value) for test in tests)

    def _oneOf(self, schemas, schema):
        tests = [self.compile(item) for item in schemas]
        return lambda value: sum(1 for test in tests if test(value)) == 1


# patternProperties, format, multipleOf and the rest are left to jsonschema.
_KEYWORDS = frozenset((
    '$ref', 'type', 'const', 'enum', 'pattern', 'minLength', 'maxLength', 'minimum', 'maximum', 'exclusiveMinimum',
    'exclusiveMaximum', 'minItems', 'maxItems', 'uniqueItems', 'prefixItems', 'items', 'contains', 'minContains',
    'maxContains', 'required', 'minProperties', 'maxProperties', 'properties', 'additionalProperties',
    'propertyNames', 'dependentSchemas', 'dependentRequired', 'not', 'if', 'then', 'else', 'allOf', 'anyOf', 'oneOf'))
