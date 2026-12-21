"""Exercise the ordinary script interface through the same folder as a local CLI user."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import store, v1


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class Script(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.folder = root / 'study'
        self.addCleanup(self.drop)
        (root / 'fit.py').write_text('raise AssertionError("authoring must never execute this")\n')
        self.command = ['python', '-B', 'fit.py', '--label', 'a b', '--save', '{output}/cases.csv']

    def drop(self):
        manifest = self.folder / 'tuldok.json'
        if manifest.exists():
            store.drop_project(json.loads(manifest.read_text())['id'])

    def create(self):
        result = run('script', '--package', 'numpy=2.5.4', '--output', 'cases=cases.csv',
                     '--seconds', '60', self.folder, 'control', '--', *self.command)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_explicit_standard_library_does_not_replace_or_infer_pins(self):
        import sys
        from tuldok_project import documents, environments

        options = dict(outputs={'cases': 'cases.csv'})
        with self.assertRaisesRegex(v1.Error, 'stdlib'):
            v1.script(self.folder, 'control', self.command, **options)
        self.assertFalse(self.folder.exists())
        for operation, flag, value in [('script', '--package', 'numpy=1'), ('trial', '--use', 'numpy')]:
            invalid = run(operation, '--stdlib', flag, value, '--output', 'cases=cases.csv',
                          self.folder, 'control', '--', *self.command)
            self.assertEqual(invalid.returncode, 2)
        self.assertFalse(self.folder.exists())
        result = run('script', '--stdlib', '--output', 'cases=cases.csv', self.folder, 'control', '--', *self.command)
        self.assertEqual(result.returncode, 0, result.stderr)
        env = json.loads((self.folder / 'environments/cpu.json').read_text())
        self.assertEqual(env['packages'], {})
        self.assertEqual(env['python'], f'{sys.version_info.major}.{sys.version_info.minor}')
        self.assertFalse(environments.compare(env, dict(python='3.0.0', packages={}))[0])
        validator = documents.validator('environment')
        self.assertTrue(validator.is_valid(env))
        self.assertFalse(validator.is_valid(dict(env, device='cuda')))
        self.assertFalse(validator.is_valid(dict(env, install={'requirements': 'requirements.txt'})))
        with self.assertRaises(v1.Error) as conflict:
            v1.script(self.folder, 'changed', self.command, packages={'numpy': '1'}, **options)
        self.assertEqual(conflict.exception.code, 'conflict')
        with v1.Project(self.folder, edit=True) as client:
            draft = client.call('draft_script', name='second', command=self.command, packages={},
                                environment='plain', **options)
            self.assertEqual(draft['environment'], 'environments/plain')
            self.assertEqual(client.call('runs')['runs'], [])
        self.assertTrue(v1.capabilities()['local_trial']['stdlib'])

    def test_standard_library_trial_checks_the_interpreter_and_still_needs_approval(self):
        import sys
        args = dict(outputs={'cases': 'cases.csv'}, interpreter=sys.executable, stdlib=True)
        with self.assertRaises(v1.Error):
            v1.trial(self.folder, 'control', self.command, confirm=lambda _: False, use=['jsonschema'], **args)
        self.assertFalse(self.folder.exists())
        reviews = []
        answer = v1.trial(self.folder, 'control', self.command, confirm=lambda r: reviews.append(r) or False, **args)
        self.assertEqual(answer['state'], 'declined')
        self.assertEqual(reviews[0]['packages'], {})
        self.assertEqual(reviews[0]['interpreter'], sys.executable)
        self.assertTrue(reviews[0]['python'].startswith(f'{sys.version_info.major}.{sys.version_info.minor}'))

    def test_cli_then_python_with_named_input(self):
        created = self.create()
        from tuldok_project import v1
        self.assertEqual(created['target'], 'steps/control')
        self.assertIn('imports', ' '.join(created['notes']))
        previous = self.folder / 'steps/control.json'
        original = previous.read_bytes()
        control = json.loads(original)['run']
        self.assertEqual(control['command'], self.command)
        self.assertEqual(control['sources'], ['fit.py'])
        self.assertEqual(control['resources']['wall_hours'] * 3600, 60)
        self.assertNotIn(str(self.folder.parent), original.decode())
        command = ['python', 'fit.py', '{inputs.control}', '{output}/report.json']
        result = v1.script(self.folder, 'compare', command, outputs={'report': 'report.json'},
                           inputs={'control': ('steps/control', 'cases')})
        self.assertEqual(result['target'], 'steps/compare')
        linked = json.loads((self.folder / 'steps/compare.json').read_text())
        self.assertEqual(linked['run']['inputs'], {'control': {'from': 'steps/control', 'output': 'cases'}})
        self.assertEqual(previous.read_bytes(), original)
        self.assertEqual(run('check', self.folder).returncode, 0)

    def test_save_bound_preview_through_cli_to_existing_create_only_store(self):
        root = self.folder.parent
        v1.initialize(self.folder, 'Ordinary research')
        private = root / 'heldout.csv'
        private.write_text('local held-out example\n')
        command = [*self.command, '{env.DATA}']
        preview = run('script', '--preview', '--for-save', '--stdlib', '--seconds', '90',
                      '--output', 'cases=cases.csv', '--pin-local-file', 'DATA', private.name,
                      self.folder, 'frozen', '--', *command)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertNotIn(private.name, preview.stdout)
        reviewed = json.loads(preview.stdout)
        target = self.folder / 'steps/frozen.json'
        self.assertFalse(target.exists())
        receipt = root / 'review.json'
        receipt.write_text(preview.stdout)

        def save():
            return run('script', self.folder, '--from-preview', receipt, '--pin-local-file', 'DATA', private.name)

        private.write_text('changed\n')
        denied = save()
        self.assertEqual(denied.returncode, 1, denied.stderr)
        self.assertNotIn(private.name, denied.stderr)
        self.assertFalse(target.exists())
        private.write_text('local held-out example\n')
        saved = save()
        self.assertEqual(saved.returncode, 0, saved.stderr)
        original = target.read_bytes()
        self.assertEqual(json.loads(original), reviewed['definition'])
        self.assertEqual(json.loads(saved.stdout)['definition'], reviewed['definition'])
        self.assertNotIn(private.name.encode(), original)
        environment = json.loads((self.folder / 'environments/cpu.json').read_text())
        self.assertEqual(environment['python'], reviewed['environment_request']['python'])
        self.assertEqual(environment['packages'], {})
        duplicate = save()
        self.assertIn('already exists', duplicate.stderr)
        self.assertEqual(duplicate.returncode, 1)
        self.assertEqual(target.read_bytes(), original)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.call('runs')['runs'], [])

    def test_pinned_data_is_the_same_in_drafts_python_and_cli_without_local_access(self):
        self.create()
        pin = 'file:' + '1' * 64
        command = ['python', '-B', 'fit.py', '{env.DATA}', '{output}/cases.csv']
        args = dict(name='shared', command=command, outputs={'cases': 'cases.csv'}, local_inputs={'DATA': pin})
        with patch('tuldok_project.local_inputs._identity', side_effect=AssertionError), \
                v1.Project(self.folder, edit=True) as project:
            draft = project.call('draft_script', **args)
            project.call('revert_definition', reference=draft['target'])
            saved = v1.script(self.folder, **args)
            self.assertEqual(saved['definition'], draft['definition'])
            for invalid in ({'OTHER': pin}, {'DATA': '/private/archive'}, {'DATA': 'file:abc'}):
                with self.assertRaises(v1.Error):
                    project.call('draft_script', **dict(args, name='bad', local_inputs=invalid))
            self.assertEqual(project.call('status')['unsaved'], [])
        cli = run('script', '--title', 'shared', '--output', 'cases=cases.csv', '--local-input',
                  'DATA=' + pin, self.folder, 'other', '--', *command)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)['definition'], saved['definition'])

    def test_one_declaration_for_cli_workspace_and_local_python(self):
        self.create()
        study = dict(subjects=[dict(name='control', argument=''), dict(name='new', argument='--a\n--b')],
                     metrics=[dict(id='loss', title='Loss', better='lower')], cases=dict(count=2),
                     summary=dict(statistics=['mean']), description='Validation only',
                     assessment=dict(tolerances=dict(loss=dict(absolute=1e-12, relative=0)),
                                     objectives=[dict(title='Improve', subject='new', metric='loss',
                                                      baseline='control', at_most=0.95)]))
        command = ['python', '-B', 'fit.py', '{subject}', '{inputs.data}', '{output}/values.json']
        args = dict(name='score', title='A question?', command=command, seconds=60, study=study,
                    outputs={'results': 'values.json', 'trace': 'trace.csv'}, inputs={'data': ['steps/control', 'cases']})
        ref = 'benchmarks/score'
        with v1.Project(self.folder, edit=True) as project:
            draft = project.call('draft_script', **args)
            self.assertEqual(draft['target'], ref)
            self.assertFalse((self.folder / (ref + '.json')).exists())
            self.assertEqual(project.call('status')['unsaved'], [ref])
            self.assertEqual(project.call('runs')['runs'], [])
            self.assertEqual(project.call('activity')['items'][0]['target'], ref)
            with self.assertRaises(v1.Error) as pending:
                v1.script(self.folder, 'another', command, outputs={'results': 'values.json'}, study=study)
            self.assertEqual(pending.exception.code, 'conflict')
            project.call('revert_definition', reference=ref)
        saved = v1.script(self.folder, **args)
        self.assertEqual(saved['definition'], draft['definition'])
        doc = saved['definition']
        self.assertEqual(doc['kind'], 'benchmark')
        self.assertEqual({field: doc[field] for field in study}, study)
        self.assertEqual(doc['run']['command'], command)
        self.assertEqual(doc['run']['sources'], ['fit.py'])
        self.assertEqual(doc['run']['outputs']['results']['role'], 'results')
        self.assertEqual(doc['run']['outputs']['trace']['role'], 'file')
        self.assertEqual(doc, json.loads((self.folder / (ref + '.json')).read_text()))
        cli = run('script', '--study', '-', '--title', args['title'], '--seconds', '60',
                  '--input', 'data=steps/control:cases', '--output', 'results=values.json', '--output', 'trace=trace.csv',
                  self.folder, 'other-score', '--', *command, stdin=json.dumps(study))
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)['definition'], doc)
        with self.assertRaises(v1.Error) as duplicate:
            v1.script(self.folder, **args)
        self.assertEqual(duplicate.exception.code, 'exists')
        self.assertEqual(run('check', self.folder).returncode, 0)

    def test_invalid_studies_cannot_become_steps_or_leave_partial_edits(self):
        study = dict(subjects=[dict(name='one')], metrics=[dict(id='loss', title='Loss', better='lower')])
        with self.assertRaises(v1.Error):
            v1.script(self.folder, 'bad', self.command, outputs={'results': 'cases.csv'}, study=dict(study, run={}),
                      packages={'numpy': '2.5.4'})
        self.assertFalse(self.folder.exists())
        self.create()
        for invalid in [{}, dict(study, subjects=[]), dict(study, kind='step'), dict(study, format='other'),
                        dict(study, cases=dict(count=1), assessment=dict(objectives=[
                            dict(title='Bound', metric='unknown', subject='one', at_most=0)]))]:
            with self.subTest(invalid=invalid), self.assertRaises(v1.Error) as refused:
                v1.script(self.folder, 'score', self.command, outputs={'results': 'values.json'}, study=invalid)
            self.assertEqual(refused.exception.code, 'invalid')
        with self.assertRaises(v1.Error):
            v1.script(self.folder, 'score', self.command, outputs={'paper': 'values.json'}, study=study)
        with self.assertRaises(v1.Error):
            v1.script(self.folder, 'score', self.command, outputs={'results': 'values.json'}, study=study,
                      inputs={'data': ('steps/missing', 'cases')}, environment='new', packages={'numpy': '2.5.4'})
        for invalid in [dict(sources=[[]]), dict(sources=None), dict(seconds=10**500)]:
            with self.assertRaises(v1.Error) as refused:
                v1.script(self.folder, 'score', self.command, outputs={'results': 'values.json'}, study=study, **invalid)
            self.assertEqual(refused.exception.code, 'invalid')
        for text in ['{"count":' + '9' * 5000 + '}', 'null', '{"metrics":[],"metrics":[]}', '[1]', '{"cases":{"count":1e999}}']:
            result = run('script', '--study', '-', '--output', 'results=values.json', self.folder, 'score', '--',
                         *self.command, stdin=text)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('Traceback', result.stderr)
        with store.open_project(self.folder) as project:
            self.assertEqual({d['reference'] for d in project.definitions()}, {'steps/control', 'environments/cpu'})
        ordinary = v1.script(self.folder, 'score', self.command, outputs={'results': 'cases.csv'})
        self.assertEqual(ordinary['definition']['run']['outputs']['results']['role'], 'file')

    def test_collisions_and_pending_edits_never_save_other_work(self):
        self.create()
        from tuldok_project import v1
        with self.assertRaises(v1.Error) as collision:
            v1.script(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'})
        self.assertEqual(collision.exception.code, 'exists')
        with store.open_project(self.folder) as project:
            document = project.definition('steps/control')['document']
            document['title'] = 'Unsaved work'
            project.set_definition('steps/control', json.dumps(document))
        with self.assertRaises(v1.Error) as pending:
            v1.script(self.folder, 'variant', self.command, outputs={'cases': 'cases.csv'})
        self.assertEqual(pending.exception.code, 'conflict')
        self.assertNotIn('Unsaved work', (self.folder / 'steps/control.json').read_text())
        with store.open_project(self.folder) as project:
            self.assertEqual(project.status()['unsaved'], ['steps/control'])

    def test_missing_source_rolls_back_environment_and_allows_retry(self):
        result = run('script', '--package', 'numpy=2.5.4', '--source', 'missing.py',
                     '--output', 'cases=cases.csv', self.folder, 'control', '--', *self.command)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('missing.py', result.stderr)
        with store.open_project(self.folder) as project:
            self.assertEqual(project.definitions(), [])
        self.create()

    def test_absolute_local_paths_stay_out_of_portable_commands(self):
        result = run('script', '--package', 'numpy=2.5.4', '--output', 'cases=cases.csv',
                     self.folder, 'control', '--', *self.command, '/local/digits.csv')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('absolute', result.stderr)
        self.assertFalse(self.folder.exists())

    def test_interrupted_save_keeps_both_definitions_for_explicit_retry(self):
        from tuldok_project import v1
        write = store._write_file
        completed = []

        def interrupt(root, reference, data):
            if completed:
                raise OSError('interrupted')
            write(root, reference, data)
            completed.append(reference)

        with patch.object(store, '_write_file', interrupt), self.assertRaisesRegex(OSError, 'interrupted'):
            v1.script(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                      packages={'numpy': '2.5.4'})
        self.assertEqual(len(completed), 1)
        with store.open_project(self.folder) as project:
            project.save()
            self.assertFalse(any(project.status().values()))
        self.assertTrue((self.folder / 'environments/cpu.json').is_file())
        self.assertTrue((self.folder / 'steps/control.json').is_file())
