"""Existing static checks must not require a database client or execute project code."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import documents, sweep_definition

ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempts = []
class UnavailableDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] == 'psycopg':
            attempts.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, UnavailableDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg'
else:
    raise AssertionError('Driver-unavailable positive control failed')
assert attempts == ['psycopg']
attempts.clear()
def forbidden(*args, **kwargs):
    raise AssertionError('Static checking must not connect or launch a process')
socket.socket.connect = forbidden
subprocess.Popen = forbidden
if sys.argv[1] == 'api':
    from tuldok_project.check import check_folder
    r = check_folder(sys.argv[2])
    print(json.dumps(dict(folder=r.folder, ok=r.ok, errors=r.count('error'),
                         warnings=r.count('warning'), problems=[p.as_dict() for p in r.problems])))
    status = 0 if r.ok else 1
else:
    from tuldok_project.__main__ import main
    status = main(['check', sys.argv[2], '--json'])
assert not attempts
assert not any(n == 'psycopg' or n.startswith('psycopg.') for n in sys.modules)
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.sweeps'} & sys.modules.keys()
sys.exit(status)
'''


class OfflineCheck(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        (self.root / 'fit.py').write_text("raise AssertionError('Do not execute the project')\n")
        self.put('tuldok.json', dict(format='tuldok_project_v1', id='a' * 32,
                                     name='Synthetic offline check', code_root='..'))

    def put(self, path, value):
        target = self.project / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if 'kind' in value:
            value.setdefault('title', 'Synthetic definition')
        target.write_text(json.dumps(value))

    def inventory(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}

    def check(self):
        before = self.inventory()
        results = []
        env = {k: v for k, v in os.environ.items() if not k.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        for mode in ('api', 'cli'):
            r = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, str(self.project)],
                               cwd=self.root, env=env, capture_output=True, text=True)
            self.assertIn(r.returncode, (0, 1), r.stderr)
            self.assertEqual(r.stderr, '')
            result = json.loads(r.stdout)
            self.assertEqual(r.returncode, 0 if result['ok'] else 1)
            results.append(result)
        self.assertEqual(results[0], results[1])
        self.assertEqual(before, self.inventory())
        return results[0]

    def sweep(self, **changes):
        self.put('environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
                                              python='3.12', device='cpu', packages={}))
        run = dict(command=['python', 'fit.py', '{settings}', '{output}'],
                   environment='environments/cpu', settings=dict(width=1), sources=['fit.py'],
                   outputs=dict(weights=dict(path='weights.json', role='weights')))
        self.put('recipes/base.json', dict(format='tuldok_definition_v1', kind='recipe', run=run))
        d = dict(format='tuldok_definition_v1', kind='sweep', recipe='recipes/base',
                 parameters=[dict(path='width', low=1, high=2, integer=True, count=5)],
                 strategy=dict(kind='grid'), objectives=[dict(metric='loss', better='lower')],
                 budget=dict(trials=1))
        d.update(changes)
        self.put('sweeps/width.json', d)

    def test_new_project_and_existing_mapped_project_stay_driver_free(self):
        self.assertTrue(self.check()['ok'])
        shutil.rmtree(self.project)
        shutil.copytree(ROOT / 'tests/fixtures/tuldok_project/minimal', self.root, dirs_exist_ok=True)
        result = self.check()
        self.assertTrue(result['ok'])
        self.assertEqual(result['problems'], [])

    def test_integer_collapsed_grid_uses_distinct_points_and_keeps_warning(self):
        self.sweep()
        result = self.check()
        self.assertTrue(result['ok'])
        self.assertEqual(result['problems'], [dict(severity='warning', path='sweeps/width.json',
            pointer='/budget/trials', message='The grid has 2 points and the budget 1; the first 1 in order are run.')])

    def test_sweep_validation_is_not_skipped_when_project_has_no_map(self):
        self.sweep(parameters=[dict(path='absent.width', values=[1, 2])])
        result = self.check()
        self.assertFalse(result['ok'])
        self.assertTrue(any(p['pointer'] == '/parameters/0/path' and 'not in the recipe' in p['message']
                            for p in result['problems']))
        self.sweep(parameters=[dict(path='width', values=[1, 1])])
        self.assertTrue(any('values repeat' in p['message'] for p in self.check()['problems']))

    def test_dataset_view_address_rules_remain_enforced(self):
        self.sweep()
        run = dict(command=['python', 'fit.py', '{output}'], environment='environments/cpu',
                   outputs=dict(data=dict(path='data', role='data')), sources=['fit.py'])
        view = dict(files='a.zip!samples/*.npz', kind='array')
        dataset = dict(format='tuldok_definition_v1', kind='dataset', run=run, view=view)
        self.put('datasets/views.json', dataset)
        self.assertTrue(self.check()['ok'])
        view['files'] = 'a.zip!b.zip!data.npy'
        self.put('datasets/views.json', dataset)
        problems = self.check()['problems']
        self.assertTrue(any(p['path'] == 'datasets/views.json' and p['pointer'] == '/view/files'
                            for p in problems))

    def test_pure_schedule_and_canonical_values_keep_existing_rules(self):
        self.assertEqual(documents.canonical_value(1), documents.canonical_value(1.0))
        self.assertNotEqual(documents.canonical_value(True), documents.canonical_value(1))
        self.assertEqual(documents.canonical_value(dict(b=2, a=1)),
                         documents.canonical_value(dict(a=1, b=2)))
        d = dict(parameters=[dict(path='width', low=1, high=2, integer=True, count=5),
                             dict(path='kind', values=[True, 1, '1'])], strategy=dict(kind='grid'))
        self.assertEqual(list(sweep_definition.schedule(d)),
                         [dict(width=w, kind=k) for w in (1, 2) for k in (True, 1, '1')])
        settings = dict(layers=[dict(width=2)])
        self.assertIsNone(sweep_definition.path_problem(settings, 'layers.0.width'))
        sweep_definition.set_path(settings, 'layers.0.width', 4)
        self.assertEqual(settings['layers'][0]['width'], 4)
        self.assertIn('not in the recipe', sweep_definition.path_problem(settings, 'layers.1.width'))
        self.assertIn('past its end', sweep_definition.path_problem(settings, 'layers.1'))

    @unittest.skipUnless(importlib.util.find_spec('psycopg'), 'configured database client unavailable')
    def test_runtime_reexports_the_same_checks_schedule_and_canonical_value(self):
        from tuldok_project import comparing, sweeps
        for name in ('check_sweeps', 'schedule', 'path_problem', 'set_path', 'rounded'):
            self.assertIs(getattr(sweeps, name), getattr(sweep_definition, name))
        self.assertIs(comparing._canon, documents.canonical_value)
