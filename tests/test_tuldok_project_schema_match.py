"""The quick schema check agrees with jsonschema on every schema of the project format and every operation."""
import copy
import json
from pathlib import Path
import random
import unittest

import jsonschema

from tuldok_project import documents, operations, schema_match

REPOSITORY = Path(__file__).resolve().parent.parent
ODD_VALUES = (None, True, False, 0, 1, -1, 1.0, 1.5, 10 ** 12, '', 'x', 'X y', 'datasets/x', 'recipes/x', 'a' * 5000,
              'notes/a.md', '/x', '..', [], [1], [1, 1], ['a', 'a'], ['a', 'b'], [True, 1], {}, {'x': 1},
              {'from': 'datasets/x'}, {'recipe': 'recipes/x', 'name': 'x'})


def definitions():
    """(schema name, document) of the example and fixture projects."""
    for path in sorted((*REPOSITORY.glob('examples/**/*.json'), *REPOSITORY.glob('tests/fixtures/tuldok_project/**/*.json'))):
        try:
            document = json.loads(path.read_text())
        except ValueError:
            continue
        if isinstance(document, dict) and path.name == 'tuldok.json':
            yield 'project', document
        elif isinstance(document, dict) and document.get('kind') in documents.DIRECTORIES:
            yield document['kind'], document


def changed(document, choose):
    """A copy of document with one to three values, keys or items replaced, removed or added."""
    document = copy.deepcopy(document)
    for _ in range(choose.randint(1, 3)):
        holders = [document]
        for holder in holders:
            holders.extend(item for item in (holder.values() if isinstance(holder, dict) else holder)
                           if isinstance(item, (dict, list)) and item)
        holder = choose.choice(holders)
        if not holder:
            break
        key = choose.choice(list(holder)) if isinstance(holder, dict) else choose.randrange(len(holder))
        action = choose.randrange(4)
        if action == 0:
            del holder[key]
        elif action == 1 and isinstance(holder, dict):
            holder[choose.choice(('title', 'run', 'extra', 'subjects', 'Bad Key', 'group'))] = copy.deepcopy(choose.choice(ODD_VALUES))
        elif action == 1:
            holder.append(copy.deepcopy(choose.choice((holder[key], *ODD_VALUES))))
        else:
            holder[key] = copy.deepcopy(choose.choice(ODD_VALUES))
    return document


def arguments_like(schema, choose, depth=0):
    """A value shaped by schema, valid or nearly so."""
    if not isinstance(schema, dict) or choose.random() < 0.08 or depth > 5:
        return copy.deepcopy(choose.choice(ODD_VALUES))
    if 'const' in schema:
        return schema['const']
    if 'enum' in schema:
        return choose.choice(schema['enum'])
    for key in ('oneOf', 'anyOf'):
        if key in schema and 'type' not in schema:
            return arguments_like(choose.choice(schema[key]), choose, depth + 1)
    kind = schema.get('type')
    kind = choose.choice(kind) if isinstance(kind, list) else kind
    if kind == 'object':
        required = schema.get('required', ())
        return {name: arguments_like(item, choose, depth + 1) for name, item in schema.get('properties', {}).items()
                if name in required or choose.random() < 0.3}
    if kind == 'array':
        return [arguments_like(schema.get('items', True), choose, depth + 1) for _ in range(choose.randint(0, 3))]
    if kind == 'integer':
        return choose.choice((schema.get('minimum', 0), schema.get('maximum', 5), 3, 3.0, True))
    if kind == 'number':
        return choose.choice((0, 0.5, 1, -1.0))
    if kind == 'boolean':
        return choose.random() < 0.5
    return choose.choice(('x', 'steps/x', 'recipes/x', 'a' * 32, 'f' * 40, '0' * 64, ''))


class Agreement(unittest.TestCase):
    def assertAgrees(self, quick, full, value):
        self.assertIsNotNone(quick._matches, 'the schema uses a keyword schema_match does not compile')
        try:
            found = quick._matches(value)
        except schema_match._Undecided:
            return None
        self.assertEqual(found, full.is_valid(value), json.dumps(value)[:2000])
        return found

    def test_project_definitions_and_thousands_of_damaged_copies(self):
        choose = random.Random(20261222)
        seen = {True: 0, False: 0, None: 0}
        kinds = set()
        for name, document in definitions():
            kinds.add(name)
            quick, full = documents.validator(name), documents.validator(name).full()
            seen[self.assertAgrees(quick, full, document)] += 1
            for _ in range(60):
                seen[self.assertAgrees(quick, full, changed(document, choose))] += 1
        self.assertLessEqual({'project', 'dataset', 'recipe', 'benchmark', 'step', 'environment', 'chart'}, kinds)
        self.assertGreater(min(seen[True], seen[False]), 200, seen)

    def test_every_operation_and_command_schema(self):
        choose = random.Random(20261223)
        schemas = [operation.arguments for operation in operations.OPERATIONS]
        schemas += [value for name, value in vars(operations).items()
                    if name.isupper() and isinstance(value, dict) and value.get('type') == 'object']
        accepted = 0
        for schema in schemas:
            quick, full = schema_match.Validator(schema), jsonschema.Draft202012Validator(schema)
            for _ in range(80):
                accepted += self.assertAgrees(quick, full, arguments_like(schema, choose)) is True
        self.assertGreater(accepted, 500)

    def test_refusals_are_jsonschema_errors_in_its_order(self):
        for name, document in definitions():
            broken = {**document, 'extra': 1, 'title': 3}
            self.assertEqual([error.message for error in documents.validator(name).iter_errors(broken)],
                             [error.message for error in documents.validator(name).full().iter_errors(broken)])

    def test_unique_items_agree_with_jsonschema(self):
        choose, schema = random.Random(4), {'uniqueItems': True}
        quick, full = schema_match.Validator(schema), jsonschema.Draft202012Validator(schema)

        def value(depth):
            kind = choose.randrange(7 if depth else 5)
            if kind == 5:
                return [value(depth - 1) for _ in range(choose.randrange(3))]
            if kind == 6:
                return {name: value(depth - 1) for name in 'ab' if choose.random() < .6}
            return choose.choice([None, True, False, 0, 1, 0.0, 1.0, 'a', 'b'])

        seen = {True: 0, False: 0}
        for _ in range(4000):
            items = [value(2) for _ in range(choose.randrange(2, 5))]
            expected = full.is_valid(items)
            self.assertEqual(quick.is_valid(items), expected, items)
            seen[expected] += 1
        self.assertGreater(min(seen.values()), 500, seen)

    def test_scalars_follow_json_schema_and_not_python(self):
        for schema, good, bad in (({'const': 1}, 1.0, True), ({'enum': [False, 'a']}, False, 0),
                                  ({'type': 'integer'}, 2.0, True), ({'type': 'number'}, 1, False),
                                  ({'pattern': 'b'}, 'abc', 'ac'), ({'uniqueItems': True}, ['a', 'b'], ['a', 'a'])):
            validator = schema_match.Validator(schema)
            self.assertTrue(validator._accepts(good), schema)
            self.assertFalse(validator.is_valid(bad), schema)

    def test_what_is_not_compiled_or_compared_here_is_left_to_jsonschema(self):
        for schema, good, bad in (({'patternProperties': {'^a': {'type': 'string'}}}, {'a': 'x'}, {'a': 1}),
                                  ({'const': [1]}, [1], [True]),
                                  ({'not': {'const': [1]}}, [2], [1]), ({'multipleOf': 2}, 4, 3)):
            validator = schema_match.Validator(schema)
            self.assertFalse(validator._accepts(good), schema)
            self.assertTrue(validator.is_valid(good), schema)
            self.assertFalse(validator.is_valid(bad), schema)
            self.assertEqual(len(list(validator.iter_errors(bad))), 1)

    def test_a_schema_may_refer_to_itself(self):
        schema = {'$defs': {'tree': {'type': 'array', 'items': {'$ref': '#/$defs/tree'}}}, '$ref': '#/$defs/tree'}
        validator = schema_match.Validator(schema)
        self.assertTrue(validator._accepts([[], [[]]]))
        self.assertFalse(validator.is_valid([[], [[1]]]))


if __name__ == '__main__':
    unittest.main()
