"""Guard metadata consumers against pulling a verified view just to throw it away."""
import ast
from pathlib import Path
import unittest


class DisplayArchitecture(unittest.TestCase):
    def test_metadata_never_selects_a_field_from_a_complete_display(self):
        root = Path(__file__).resolve().parents[1] / 'tuldok_project'
        violations = []
        # This narrow check catches accidental inline reads. Runtime budgets
        # at the service and report interfaces also catch indirect checking.
        for path in sorted(root.rglob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Subscript) or not isinstance(node.value, ast.Call):
                    continue
                func = node.value.func
                if not isinstance(func, ast.Attribute) or func.attr not in ('summary', 'definition'):
                    continue
                if not isinstance(node.slice, ast.Constant) or node.slice.value not in (
                        'code_root', 'project_id', 'folder', 'title', 'document', 'text', 'kind', 'removed'):
                    continue
                violations.append(f'{path.name} line {node.lineno} reads {node.slice.value} via {func.attr}')
        self.assertFalse(violations, f'Use the stored record for metadata only. {violations}')
