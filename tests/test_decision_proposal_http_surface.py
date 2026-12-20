"""Driver-free tests for the additive authenticated proposal read contract."""
import unittest
import jsonschema
from tuldok_project import operations

class DecisionProposalSurface(unittest.TestCase):
    def test_inspect_only_closed_git_selector(self):
        op = operations.by_name('decision_review_proposal')
        self.assertEqual(op.who, 'inspect')
        self.assertIs(op.mutation, False)
        self.assertIs(op.arguments['additionalProperties'], False)
        base = {'name': 'review', 'revision': 'a' * 40}
        jsonschema.validate(base, op.arguments)
        jsonschema.validate({**base, 'compare_to': 'b' * 40}, op.arguments)
        jsonschema.validate({**base, 'revision': 'a' * 64, 'compare_to': 'b' * 64}, op.arguments)
        for update in ({'name': '../review'}, {'name': 'notes/review'}, {'revision': 'HEAD'},
                       {'compare_to': 'short'}, {'compare_to': 'b' * 63}, {'revision': 'a' * 41}, {'directory': '/outside'}, {'note': '/outside'},
                       {'name': 'review\n'}, {'revision': 'a' * 40 + '\n'},
                       {'run': {'id': 'spoofed'}}, {'name': 'x' * 81}):
            with self.subTest(update=update), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate({**base, **update}, op.arguments)

if __name__ == '__main__': unittest.main()
