"""Exercise folder checks and plan/receipt input parity without launching work."""
import ast
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
import sys
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch

import tuldok_project
from tuldok_project import documents, graph, v1
from tuldok_project.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests' / 'fixtures' / 'tuldok_project' / 'buildable'
CONSUMER = 'recipes/fit-a'
PRODUCER = 'datasets/numbers'


class RunInputParity(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        tree = Path(directory) / 'buildable'
        copytree(FIXTURE, tree)
        self.project = tree / 'project'
        self.definition = self.project / (CONSUMER + '.json')
        self.original = documents.decode(self.definition.read_bytes())

    def select(self, declaration):
        self.original['run']['inputs']['data'] = declaration
        self.definition.write_text(json.dumps(self.original), encoding='utf-8')
        self.definitions = {f'{path.parent.name}/{path.stem}': documents.decode(path.read_bytes())
                            for path in self.project.glob('*/*.json')}

    def check_cli(self):
        with redirect_stdout(StringIO()) as output:
            status = main(['check', str(self.project), '--json'])
        report = json.loads(output.getvalue())
        problems = [problem for problem in report['problems'] if problem['severity'] == 'error']
        return status, problems

    def plan_and_recorded(self, output):
        # Run the exact pure functions, using an inert module seam for the store
        # import; don't accidentally import any PG driver or open a project.
        store = ModuleType('tuldok_project.store')
        store.ProjectError = v1.Error
        with (patch.dict(sys.modules, {'tuldok_project.store': store}),
              patch.object(tuldok_project, 'store', store, create=True)):
            from tuldok_project import plan
            reviewed = plan.make_plan(self.definitions, [CONSUMER],
                                      local={'environments/test-python': 'ready'})

        # builds imports a required driver even for its pure receipt predicate.
        # Execute only the production function bodies against their real documents helpers.
        path = ROOT / 'tuldok_project' / 'builds.py'
        functions = {node.name: node for node in ast.parse(path.read_text()).body
                     if isinstance(node, ast.FunctionDef)}
        names = ('_run_block', '_declared_inputs', 'recorded_inputs')
        scope = dict(documents=documents)
        exec(compile(ast.Module(body=[functions[name] for name in names], type_ignores=[]), str(path), 'exec'), scope)
        predicate = scope['recorded_inputs']
        record = dict(data=dict(reference=PRODUCER, output=output, run_id='a' * 32))
        return reviewed, predicate(self.original, '', record), predicate(
            self.original, '', dict(data={**record['data'], 'output': 'other'}))

    def test_valid_shorthand_and_named_output_match_graph_plan_and_recorded_dependency(self):
        for declaration, output, pointer in (
                (PRODUCER, None, '/run/inputs/data'),
                ({'from': PRODUCER, 'output': 'data'}, 'data', '/run/inputs/data/from')):
            with self.subTest(output=output):
                self.select(declaration)
                self.assertEqual(self.check_cli(), (0, []))
                [dependency] = [use for use in graph.uses(self.original) if use.role == 'input:data']
                self.assertEqual((dependency.target, dependency.output, dependency.pointer),
                                 (PRODUCER, output, pointer))
                review, accepted, mismatch = self.plan_and_recorded(output)
                self.assertEqual([row['reference'] for row in review['steps']],
                                 ['environments/test-python', PRODUCER, CONSUMER])
                self.assertEqual(review['steps'][-1]['inputs'], {'data': {'reference': PRODUCER, 'output': output}})
                self.assertTrue(accepted)
                self.assertFalse(mismatch)

    def test_malformed_or_undefined_named_output_retains_existing_refusal_and_no_defaulting(self):
        for output, pointer in ((2, '/run/inputs/data'), ('unknown', '/run/inputs/data/output')):
            with self.subTest(output=output):
                self.select({'from': PRODUCER, 'output': output})
                code, problems = self.check_cli()
                self.assertEqual(code, 1)
                self.assertEqual([(p['path'], p['pointer']) for p in problems], [(CONSUMER + '.json', pointer)])
                review, defaulted, mismatched = self.plan_and_recorded(None)
                self.assertEqual(review['steps'][-1]['inputs']['data']['output'], output)
                self.assertFalse(defaulted)
                self.assertFalse(mismatched)
                [dependency] = [use for use in graph.uses(self.original) if use.role == 'input:data']
                self.assertEqual(dependency.output, None if output == 2 else output)
        self.select({'from': 2, 'output': 'data'})
        self.assertEqual(self.check_cli()[0], 1)
        self.assertFalse([use for use in graph.uses(self.original) if use.role == 'input:data'])
