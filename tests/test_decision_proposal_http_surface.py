"""Driver-free tests for the additive authenticated proposal read contract."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
import jsonschema
from tuldok_project import decision_proposal, operations, snapshot
from tuldok_project.errors import ProjectError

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

    def test_current_project_index_is_inspect_only_and_accepts_no_selector(self):
        op = operations.by_name('decision_proposal_index')
        self.assertEqual((op.who, op.mutation), ('inspect', False))
        jsonschema.validate({}, op.arguments)
        for field in ('directory', 'revision', 'name', 'path', 'expected_project', 'target'):
            with self.subTest(field=field), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate({field: 'not-accepted'}, op.arguments)

    def test_service_binds_discovery_to_its_own_commit_and_rechecks_movement(self):
        file = Path(__file__).resolve().parents[1] / 'tuldok_project' / 'service.py'
        service = next(n for n in ast.parse(file.read_text()).body if isinstance(n, ast.ClassDef) and n.name == 'Service')
        method = next(n for n in service.body if isinstance(n, ast.FunctionDef) and n.name == '_decision_proposal_index')
        method.body = [stmt for stmt in method.body if not isinstance(stmt, ast.ImportFrom)]
        revision, project_id = 'a' * 40, 'b' * 32
        identity = {'id': project_id, 'path': 'project'}
        result = {'revision': revision, 'project': identity}
        core = Mock(return_value=result)
        head = SimpleNamespace(top='/repo', prefix='project', commit=revision)
        sources = Mock(return_value=head)
        scope = dict(snapshot=SimpleNamespace(ProjectDocuments=sources, SnapshotError=snapshot.SnapshotError),
                     decision_proposal=decision_proposal, decision_proposal_index=SimpleNamespace(list_proposals=core),
                     store=SimpleNamespace(ProjectError=ProjectError), os=os)
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(file), 'exec'), scope)
        read = scope[method.name]
        owner = SimpleNamespace(folder='/repo/project', project_id=project_id, _open=Mock())
        actor = {'kind': 'agent', 'scopes': ['inspect']}
        self.assertIs(read(owner, {}, actor), result)
        core.assert_called_once_with('/repo/project', revision=revision, expected_project=project_id)
        owner._open.assert_not_called()
        sources.side_effect = [head, SimpleNamespace(top='/repo', prefix='project', commit='c' * 40)]
        with self.assertRaises(ProjectError) as changed:
            read(owner, {}, actor)
        self.assertEqual(changed.exception.code, 'stale')
        sources.side_effect = None
        sources.return_value = head
        core.side_effect = snapshot.SnapshotError('Machine path /private/repo', 'git-failed')
        with self.assertRaises(ProjectError) as refused:
            read(owner, {}, actor)
        self.assertEqual(refused.exception.code, 'git-failed')
        self.assertNotIn('/private/', str(refused.exception))

if __name__ == '__main__': unittest.main()
