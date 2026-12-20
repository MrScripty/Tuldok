"""Driver-free contract checks; live managed browser acceptance is separate."""
import unittest
from pathlib import Path
import jsonschema
from tuldok_project import operations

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

    def test_same_core_no_paths_from_http(self):
        source = (Path(__file__).parents[1]/'tuldok_project/service.py').read_text()
        method = source.split('    def _decision_review(', 1)[1].split('\n    def ', 1)[0]
        self.assertIn('decision_review.read_project(project, **arguments)', method)
        self.assertIn('with self._open()', method)
        self.assertNotIn('input_check', method)
        self.assertIn('except decision_review.Refused', method)

if __name__ == '__main__': unittest.main()
