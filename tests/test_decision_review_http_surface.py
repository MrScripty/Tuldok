"""Driver-free contract checks; live managed browser acceptance is separate."""
import copy
from email.message import Message
import unittest
from pathlib import Path

import jsonschema

import agent_api
from tuldok_project import operations

NAME = 'project.decision_review'
ROUTE = '/api/project/decision_review'
CATALOG = 'a' * 32
V1_SHA256 = 'a0a3c8048e23f149e399cffd5234cf9c0ec0ed9624378e3332726cb62603fa8d'
V2_SHA256 = 'ca014259be661a7b2af6e1a0a152b304a2aca98e5d6af01607aa22166905c67b'


class DecisionSurface(unittest.TestCase):
    def test_read_only_inspect_and_explicit_step(self):
        op = operations.by_name('decision_review')
        self.assertEqual(op.who, 'inspect')
        self.assertFalse(op.mutation)
        schema = op.arguments
        jsonschema.validate({'reference': 'steps/baseline', 'next_step': 'Review evidence'}, schema)
        for args in ({'reference': 'models/a'}, {'reference':'steps/a','input_check': {'directory':'/tmp'}},
                     {'reference':'../a'}, {'reference':'steps/a','next_step':'x'*2001}):
            with self.subTest(args=args), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(args, schema)

    def test_negotiates_recipes_without_changing_installed_contracts(self):
        capabilities = agent_api.capabilities(CATALOG, profile='project_folder')
        offered = next(row['contracts'] for row in capabilities['operations'] if row['id'] == NAME)
        old, new, recipes = offered
        self.assertEqual(old, agent_api.contract(NAME, 1))
        self.assertEqual(old['sha256'], V1_SHA256)
        self.assertEqual(old['input_schema'], operations.by_name('decision_review').arguments)
        self.assertEqual(new['input_schema'], operations.by_name('decision_review', contract_version=2).arguments)
        self.assertEqual(new['sha256'], V2_SHA256)
        self.assertEqual(recipes['input_schema'], operations.by_name('decision_review', contract_version=3).arguments)
        for key in ('bounds', 'authority', 'effects', 'retry', 'scopes', 'output_schema'):
            self.assertEqual(old[key], new[key])
            self.assertEqual(new[key], recipes[key])
        for version in (1, 2, 3):
            compatible = copy.deepcopy(capabilities)
            next(row for row in compatible['operations'] if row['id'] == NAME)['contracts'] = offered[:version]
            self.assertEqual(agent_api.negotiate(compatible, CATALOG)[NAME], version)
        [old_tool], [new_tool] = (agent_api.tool_definitions({NAME: version}) for version in (1, 2))
        self.assertEqual(old_tool['name'], new_tool['name'])
        self.assertTrue(new_tool['annotations']['readOnlyHint'])
        self.assertEqual(set(new_tool['inputSchema']['properties']) - set(old_tool['inputSchema']['properties']),
                         {'expected_producer', 'expected_latest'})

    def test_selected_contract_only_accepts_exact_pins_no_file_or_authority_selectors(self):
        base = {'reference': 'steps/baseline'}
        valid = dict(base, expected_latest='a' * 32, expected_producer='b' * 32)
        with self.assertRaises(agent_api.AgentAPIError) as missing:
            agent_api.select_request(Message(), 'POST', ROUTE)
        self.assertEqual(missing.exception.code, 'contract_mismatch')
        for version in (1, 2, 3):
            headers = Message()
            headers[agent_api.CONTRACT_HEADER] = agent_api.selected_header(NAME, version)
            selected = agent_api.select_request(headers, 'POST', ROUTE)
            self.assertEqual(agent_api.validate_selected(selected, 'POST', ROUTE, base), base)
            recipe = dict(base, reference='recipes/fit-a')
            if version == 3:
                self.assertEqual(agent_api.validate_selected(selected, 'POST', ROUTE, recipe), recipe)
                for ref in ('recipes/', 'recipes/../x', 'recipes/a\n', 'recipes/' + 'x' * 121, 'benchmarks/a'):
                    with self.subTest(ref=ref), self.assertRaises(agent_api.AgentAPIError):
                        agent_api.validate_selected(selected, 'POST', ROUTE, dict(base, reference=ref))
            else:
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_selected(selected, 'POST', ROUTE, recipe)
            if version == 1:
                with self.assertRaises(agent_api.AgentAPIError) as old:
                    agent_api.validate_selected(selected, 'POST', ROUTE, valid)
                self.assertEqual(old.exception.code, 'invalid')
            else:
                self.assertEqual(agent_api.validate_selected(selected, 'POST', ROUTE, valid), valid)
                for key, value in [('expected_latest', 'abc123'), ('expected_latest', 'a' * 32 + '\n'),
                                   ('expected_latest', 'A' * 32), ('expected_producer', None),
                                   ('expected_producer', '/local/run'), ('input_check', {}),
                                   ('contract_version', 2), ('execute', True)]:
                    with self.subTest(key=key, value=value), self.assertRaises(agent_api.AgentAPIError):
                        agent_api.validate_selected(selected, 'POST', ROUTE, {**base, key: value})

    def test_same_core_no_paths_from_http(self):
        source = (Path(__file__).parents[1]/'tuldok_project/service.py').read_text()
        method = source.split('    def _decision_review(', 1)[1].split('\n    def ', 1)[0]
        self.assertIn('decision_review.read_project(project, **arguments)', method)
        self.assertIn('with self._open()', method)
        self.assertNotIn('input_check', method)
        self.assertIn('except decision_review.Refused', method)

if __name__ == '__main__': unittest.main()
