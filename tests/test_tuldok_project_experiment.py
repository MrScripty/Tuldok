"""One experiment name across ordinary code, tests, notes and a managed step."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import documents, scripts, store, v1


class Experiment(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli(self, *args):
        return run('experiment', '--code-root', self.root, *args, database=False)

    def check_layout(self, layout):
        name = layout['name']
        self.assertTrue(documents.is_name(name))
        self.assertTrue(name.isidentifier())
        self.assertEqual(layout, dict(name=name, target='steps/' + name, model=name + '/model.py',
                                      test=name + '/test_model.py', note=name + '/README.md',
                                      command=['python', '-m', name + '.model']))
        self.assertEqual(list((self.root / name).iterdir()), [])

    def test_suggest_only_a_discoverable_experiment_study(self):
        self.assertIsNone(scripts.experiment_study('baseline'))
        self.assertIsNone(scripts.experiment_study('exp_' + 'a' * 114))
        name = 'exp_' + 'a' * 113
        self.assertEqual(scripts.experiment_study(name), name + '.md')

    def test_shell_python_and_json_use_the_same_directory_as_the_identity(self):
        label = '2.mixed-term'
        result = self.cli(label, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        cli = json.loads(result.stdout)
        python = v1.experiment(self.root, label)
        for layout in (cli, python):
            self.check_layout(layout)
            self.assertEqual(set(layout), set(v1.capabilities()['experiment_keys']))
        shell = self.cli(label, '--name-only')
        self.assertEqual(shell.returncode, 0, shell.stderr)
        name = shell.stdout.strip()
        self.assertTrue((self.root / name).is_dir())
        self.assertEqual(len({cli['name'], python['name'], name}), 3)
        shown = self.cli(label)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('tu script', shown.stdout)
        self.assertRegex(shown.stdout, r'tu vary PROJECT PARENT (\w+) --module \1\.model --preview')
        self.assertRegex(shown.stdout, r'tu vary PROJECT benchmarks/PARENT (\w+) --module \1\.model --preview')
        self.assertIn("--replace 'OLD={benchmark.name}'", shown.stdout)
        self.assertIn('README.md', shown.stdout)
        displayed = shown.stdout.split()[1].rstrip('/')
        self.assertIn('--note ' + displayed + '.md', shown.stdout)
        self.assertIn('PROJECT/notes/' + displayed + '.md', shown.stdout)
        self.assertNotIn('--note', self.cli('a' * 99).stdout)

    def test_bad_label_and_project_folder_never_receive_new_files(self):
        for label in ('', '.', '../escape', 'a/b', 'x\x00', 'a b', 'a' * 120, None, 1):
            with self.subTest(label=label), self.assertRaises(v1.Error) as error:
                v1.experiment(self.root, label)
            self.assertEqual(error.exception.code, 'invalid')
        self.assertNotEqual(self.cli('../escape').returncode, 0)
        self.assertEqual(list(self.root.iterdir()), [])
        with self.assertRaises(v1.Error):
            v1.experiment(self.root / 'absent', 'mixed')
        item = v1.experiment(self.root, 'a' * 99)
        self.assertEqual(len(item['name']), 120)
        (self.root / item['name']).rmdir()
        v1.initialize(self.root, 'Study')
        with self.assertRaisesRegex(v1.Error, 'code root'):
            v1.experiment(self.root, 'model')
        self.assertEqual(list(self.root.iterdir()), [self.root / 'tuldok.json'])

    def test_collision_never_replaces_an_existing_directory_or_link(self):
        with patch('secrets.token_hex', return_value='a' * 16):
            entry = v1.experiment(self.root, 'mixed')
            path = self.root / entry['name']
            saved = self.root / entry['note']
            saved.write_text('First result')
            with self.assertRaises(v1.Error) as error:
                v1.experiment(self.root, 'mixed')
            self.assertEqual(error.exception.code, 'exists')
            self.assertEqual(saved.read_text(), 'First result')
            path.rename(self.root / 'other')
            path.symlink_to(self.root / 'other', target_is_directory=True)
            with self.assertRaises(v1.Error):
                v1.experiment(self.root, 'mixed')
            self.assertTrue(path.is_symlink())
            self.assertEqual(saved.read_text(), 'First result')

    def test_same_label_can_be_used_concurrently(self):
        with ThreadPoolExecutor(max_workers=4) as workers:
            items = list(workers.map(lambda _: v1.experiment(self.root, 'mixed'), range(12)))
        self.assertEqual(len({item['name'] for item in items}), 12)
        for item in items:
            self.check_layout(item)

    @unittest.skipUnless(DATABASE, 'Use a disposable project database.')
    def test_registration_uses_the_normal_module_and_preserves_input(self):
        project = self.root / 'project'
        manifest = v1.initialize(project, 'Shared')
        self.addCleanup(store.drop_project, manifest['id'])
        (self.root / 'fit.py').write_text('raise AssertionError("must not run")')
        v1.script(project, 'base', ['python', 'fit.py', '{output}/fit.json'], packages={},
                  outputs={'model': 'fit.json'}, seconds=15)
        item = v1.experiment(self.root, 'mixed')
        (self.root / item['model']).write_text('import fit')
        (self.root / item['note']).write_text('Hold the fitted coefficients fixed.')
        command = [*item['command'], '{inputs.fit}', '{output}/new.json']
        sources = v1.sources(self.root, command)['sources']
        self.assertEqual(set(sources), {item['model'], 'fit.py'})
        saved = v1.script(project, item['name'], command, inputs={'fit': ('steps/base', 'model')},
                          outputs={'report': 'new.json'}, sources=sources, seconds=16)
        self.assertEqual(saved['target'], item['target'])
        run_spec = saved['definition']['run']
        self.assertEqual(run_spec['command'], command)
        self.assertEqual(run_spec['inputs']['fit'], {'from': 'steps/base', 'output': 'model'})
        self.assertEqual(set(run_spec['sources']), set(sources))
        with self.assertRaises(v1.Error) as error:
            v1.script(project, item['name'], command, outputs={'report': 'other.json'})
        self.assertEqual(error.exception.code, 'exists')

    @unittest.skipUnless(DATABASE, 'Use a disposable project database.')
    def test_independent_git_branches_build_together_and_reuse_inputs(self):
        import subprocess
        import sys
        from tuldok_project import local

        project = self.root / 'project'
        manifest = v1.initialize(project, 'Shared')
        self.addCleanup(store.drop_project, manifest['id'])
        self.enterContext(patch.dict('os.environ', {local.HOME_VARIABLE: str(self.root / 'private')}))

        def git(*args):
            return subprocess.check_output(['git', '-c', 'user.name=Example', '-c', 'user.email=test@example.invalid',
                                            '-c', 'commit.gpgsign=false', *args], cwd=self.root, text=True).strip()

        def command(*args):
            result = run(*args)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            return result.stdout

        git('init', '-q')
        (self.root / 'base.py').write_text("import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('7')")
        v1.script(project, 'baseline', ['python', 'base.py', '{output}/fit.json'], packages={},
                  outputs={'report': 'fit.json'}, seconds=15)
        git('add', 'project', 'base.py')
        git('commit', '-qm', 'Keep the baseline')
        base = git('rev-parse', 'HEAD')
        items = []
        for branch in ('first', 'second'):
            git('switch', '-qc', branch, base)
            item = v1.experiment(self.root, 'mixed')
            items.append(item)
            (self.root / item['model']).write_text(
                "import pathlib, sys\nassert pathlib.Path(sys.argv[1]).read_text() == '7'\n"
                f"pathlib.Path(sys.argv[2]).write_text('{branch}')")
            (self.root / item['note']).write_text(branch)
            (self.root / item['test']).write_text(f'# Check {branch}')
            command('script', '--environment', 'cpu', '--seconds', '60', '--input', 'data=steps/baseline:report',
                    '--output', 'report=new.json', project, item['name'], '--', *item['command'],
                    '{inputs.data}', '{output}/new.json')
            git('add', item['name'], 'project')
            git('commit', '-qm', branch)
        git('merge', '-q', '--no-edit', 'first')
        targets = [item['target'] for item in items]
        command('build', project, *targets, '--connect', 'cpu=' + sys.executable, '--yes')

        runs = {r['reference']: r for r in json.loads(command('runs', project, '--json'))}
        for target, expected in zip(targets, ('first', 'second')):
            output = Path(runs[target]['directory']) / 'output/new.json'
            self.assertEqual(output.read_text(), expected)

        def jobs():
            plan = json.loads(command('plan', project, *targets, '--json'))
            return [s['reference'] for s in plan['steps'] if s['action'] == 'build']

        self.assertEqual(jobs(), [])
        first = items[0]
        (self.root / first['note']).write_text('A finding')
        git('commit', '-qm', 'Record the outcome', first['note'])
        self.assertEqual(jobs(), [])
        model = self.root / first['model']
        model.write_text(model.read_text() + '\n# change only this model\n')
        git('commit', '-qm', 'Edit one method', first['model'])
        self.assertEqual(jobs(), [first['target']])
