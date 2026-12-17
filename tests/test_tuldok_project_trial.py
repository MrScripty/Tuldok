"""Ordinary code first run, with a real local interpreter and disposable profile."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import builds, local, store, v1


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class FirstTrial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        home = patch.dict('os.environ', {local.HOME_VARIABLE: str(self.root / 'private')})
        home.start()
        self.addCleanup(home.stop)
        self.folder = self.root / 'project'
        self.addCleanup(self.drop)
        self.file = self.root / 'fit.py'
        self.file.write_text("""import os, pathlib, sys
assert os.environ['DATA'] == 'local-only'
pathlib.Path(sys.argv[1]).write_text('id,true,prediction\\n1095,4,9\\n')
print('one miss')
""")
        self.command = ['python', 'fit.py', '{output}/cases.csv']

    def drop(self):
        manifest = self.folder / 'tuldok.json'
        if manifest.exists():
            store.drop_project(json.loads(manifest.read_bytes())['id'])

    def trial(self, *args, **kw):
        return run('trial', '--cpu', sys.executable, '--use', 'jsonschema', '--output', 'cases=cases.csv',
                   '--env', 'DATA=local-only', *args, self.folder, 'control', '--', *self.command, **kw)

    def rows(self):
        with store.open_project(self.folder) as project:
            return builds.runs(project)

    def test_one_command_without_git_and_no_silent_repeat(self):
        result = self.trial('--yes')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('one miss', result.stdout)
        self.assertIn('tu check-trials', result.stdout)
        self.assertIn('--control', result.stdout)
        self.assertNotIn('--recover', result.stdout)
        self.assertIn('Exploratory', result.stdout)
        self.assertIn('steps/control', result.stdout)
        self.assertIn('cases.csv', result.stdout)
        self.assertNotIn('local-only', result.stdout)
        self.assertEqual(len(self.rows()), 1)
        self.assertTrue(self.rows()[0]['scratch'])
        for path in self.folder.rglob('*.json'):
            self.assertNotIn('local-only', path.read_text())
            self.assertNotIn(sys.executable, path.read_text())
        self.assertNotEqual(self.trial('--yes').returncode, 0)
        self.assertEqual(len(self.rows()), 1)

    def test_decline_saves_portable_definitions_without_executing(self):
        result = self.trial(stdin='')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.rows(), [])
        self.assertTrue((self.folder / 'steps/control.json').is_file())
        accepted = run('build', self.folder, 'steps/control', '--scratch', '--yes', '--env', 'DATA=local-only')
        self.assertEqual(accepted.returncode, 0, accepted.stderr)

    def test_python_review_sees_pins_limits_and_product_of_this_run(self):
        reviews = []
        def accept(review):
            reviews.append(review)
            return True

        answer = v1.trial(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                          interpreter=sys.executable, use=['jsonschema'], seconds=12,
                          extra_env={'DATA': 'local-only'}, confirm=accept)
        self.assertEqual(len(reviews), 1)
        spec = v1.capabilities()['local_trial']
        self.assertNotIn('trial', v1.capabilities()['operations'])
        self.assertEqual(set(answer), set(spec['result_keys']))
        self.assertEqual(set(reviews[0]), set(spec['review_keys']))
        self.assertEqual(set(answer['stdout']), set(spec['log_keys']))
        self.assertIn(answer['state'], spec['states'])
        self.assertIsNone(answer['problem'])
        self.assertGreater(answer['seconds'], 0)
        self.assertEqual(reviews[0]['seconds'], 12)
        self.assertEqual(reviews[0]['variables'], ['DATA'])
        self.assertEqual(reviews[0]['sources'], ['fit.py'])
        self.assertIn('jsonschema', reviews[0]['packages'])
        self.assertNotIn('local-only', json.dumps(reviews))
        self.assertEqual(answer['state'], 'succeeded')
        self.assertEqual(answer['run'], self.rows()[0]['id'])
        self.assertIn('1095,4,9', Path(answer['outputs']['cases']).read_text())
        self.assertIn('one miss', answer['stdout']['text'])

    def test_reviewed_import_is_in_the_plan_and_checked_at_approval(self):
        self.file.write_text('import helper\n' + self.file.read_text())
        helper = self.root / 'helper.py'
        helper.write_text('value = 1')
        review = v1.sources(self.root, self.command)
        path = self.root / 'private-review.json'
        path.write_text(json.dumps(review))
        result = self.trial('--sources-from', path, stdin='')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('helper.py', result.stdout)

        def edited(plan):
            self.assertEqual(plan['sources'], ['fit.py', 'helper.py'])
            helper.write_text('value = 2')
            return True

        with self.assertRaises(v1.Error) as refused:
            v1.trial(self.folder, 'variant', self.command, outputs={'cases': 'cases.csv'},
                     sources=review['sources'], confirm=edited)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertEqual(self.rows(), [])

    def test_edited_source_at_approval_is_stale(self):
        def edited(_):
            self.file.write_text('raise RuntimeError("do not run")')
            return True

        with self.assertRaises(v1.Error) as refused:
            v1.trial(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                     interpreter=sys.executable, use=['jsonschema'], confirm=edited)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertEqual(self.rows(), [])

    def test_argument_binds_only_the_explicit_file_and_never_records_the_path_in_git(self):
        data = self.root / 'personal {data}.csv'
        data.write_text('input')
        self.file.write_text("import pathlib,sys\npathlib.Path(sys.argv[2]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes())")
        args = ['trial', '--cpu', sys.executable, '--use', 'jsonschema', '--output', 'cases=cases.csv',
                '--env', f'DATA={data}', self.folder, 'control', '--', 'python', '-B', 'fit.py',
                '{env.DATA}', '{output}/cases.csv']
        result = run(*args, stdin='y\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = (self.folder / 'steps/control.json').read_text()
        digest = hashlib.sha256(b'input').hexdigest()
        self.assertEqual(json.loads(saved)['run']['local_inputs'], {'DATA': 'file:' + digest})
        self.assertIn(digest, result.stdout)
        self.assertNotIn(str(data), saved + result.stdout)
        data.write_text('changed')
        again = run('build', self.folder, 'steps/control', '--scratch', '--yes', '--env', f'DATA={data}')
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(len(self.rows()), 1)

    def test_directory_argument_requires_same_tree_at_approval_and_on_acceptance(self):
        bank = self.root / 'training'
        bank.mkdir()
        case = bank / 'case'
        case.write_text('one')
        self.file.write_text("import pathlib,sys\np=pathlib.Path(sys.argv[1])/'case'\n"
                             "pathlib.Path(sys.argv[2]).write_bytes(p.read_bytes())\np.write_text('changed')")
        command = ['python', '-m', 'fit', '{env.DATA}', '{output}/cases.csv']
        options = dict(interpreter=sys.executable, use=['jsonschema'], extra_env={'DATA': str(bank)},
                       outputs={'cases': 'cases.csv'})

        def replace_input(review):
            self.assertNotIn(str(bank), json.dumps(review))
            case.write_text('two')
            return True

        with self.assertRaisesRegex(v1.Error, 'DATA'):
            v1.trial(self.folder, 'control', command, **options, confirm=replace_input)
        self.assertEqual(self.rows(), [])
        case.write_text('one')
        failed = run('build', self.folder, 'steps/control', '--scratch', '--yes', '--env', 'DATA=' + str(bank))
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(case.read_text(), 'changed')
        self.assertEqual(self.rows()[0]['state'], 'failed')
        self.assertIn('DATA', failed.stdout + failed.stderr)

    def test_no_ambient_binding_or_unsafe_path_or_program(self):
        link = self.root / 'link'
        link.symlink_to(self.file)
        cmd = ['python', 'fit.py', '{env.DATA}', '{output}/cases.csv']
        for command, values in [(cmd, {}), (cmd, {'DATA': 'relative'}), (cmd, {'DATA': str(link)}),
                                (['python', '{env.DATA}'], {'DATA': str(self.file)}),
                                (['python', '-m', '{env.DATA}'], {'DATA': str(self.file)}),
                                (['python', 'fit.py', 'x{env.DATA}'], {'DATA': str(self.file)})]:
            with self.subTest(command=command, values=values), patch.dict('os.environ', DATA=str(self.file)):
                with self.assertRaises(v1.Error):
                    v1.trial(self.folder, 'control', command, outputs={'cases': 'cases.csv'},
                             interpreter=sys.executable, use=['jsonschema'], extra_env=values,
                             confirm=lambda _: self.fail('invalid argument reached approval'))
        self.assertFalse((self.folder / 'steps/control.json').exists())

    def test_error_keeps_the_attempt_and_diagnostic(self):
        self.file.write_text('raise RuntimeError("diagnostic preserved")')
        result = self.trial('--yes')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('diagnostic preserved', result.stderr)
        self.assertEqual(self.rows()[0]['state'], 'failed')

    def test_unbuilt_prerequisite_requires_its_own_review(self):
        self.trial(stdin='n\n')
        with self.assertRaisesRegex(v1.Error, 'steps/control'):
            v1.trial(self.folder, 'variant', self.command, outputs={'cases': 'cases.csv'},
                     inputs={'earlier': ('steps/control', 'cases')}, confirm=lambda _: True)
        self.assertEqual(self.rows(), [])

    def test_missing_package_refused_before_writing_anything(self):
        with self.assertRaisesRegex(v1.Error, 'missing-study-package'):
            v1.trial(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                     interpreter=sys.executable, use=['missing-study-package'], confirm=lambda _: True)
        self.assertFalse(self.folder.exists())

    def test_connect_during_build_never_replaces_a_different_interpreter(self):
        self.trial(stdin='n\n')
        self.assertEqual(run('disconnect', self.folder, 'cpu').returncode, 0)
        command = ('build', self.folder, 'steps/control', '--scratch', '--connect')
        first = run(*command, 'cpu=' + sys.executable, stdin='')
        self.assertEqual(first.returncode, 1, first.stderr)
        self.assertIn('Nothing was built', first.stdout)
        other = self.root / 'other'
        other.symlink_to(sys.executable)
        refused = run(*command, 'cpu=' + str(other), '--yes')
        self.assertIn('already uses another', refused.stderr)
        self.assertEqual(self.rows(), [])
        accepted = run(*command, 'cpu=' + sys.executable, '--yes', '--env', 'DATA=local-only')
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(len(self.rows()), 1)

    def test_binding_change_before_execution_refuses_the_new_interpreter(self):
        from tuldok_project import environments, plan
        self.trial(stdin='')
        other = self.root / 'other'
        other.symlink_to(sys.executable)
        with store.open_project(self.folder) as project:
            runtime = environments.show(project, 'cpu')
            made = plan.review(project, ['steps/control'], working_files=True, runtime=runtime)
            environments.connect(project, 'cpu', str(other))
        with self.assertRaisesRegex(v1.Error, 'changed after review'):
            builds.execute(self.folder, made, confirm=lambda _: True, scratch=True)
        self.assertFalse(self.rows())
