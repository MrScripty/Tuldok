"""A copied evaluator remains a benchmark with its own review and build."""
import json

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, v1


class Variants(BuildCase):
    parent = 'benchmarks/score'
    options = dict(replace={'validation': 'matched'}, title='Matched conditions', cases=6)

    def setUp(self):
        super().setUp()
        self.original = self.folder / 'benchmarks/score.json'
        self.target = self.folder / 'benchmarks/matched.json'
        doc = json.loads(self.original.read_text())
        doc['run']['command'].extend(['--panel', 'validation'])
        doc['run']['settings'] = {'seed': 9007199254740993, 'schedule': 'tokens'}
        doc['assessment'] = {'tolerances': {'error': {'absolute': 0, 'relative': 0.001}}}
        self.text = json.dumps(doc).replace('"tokens"', '[-0, 1.00, 0.123456789123456789]')
        self.original.write_text(self.text)
        code = self.code / 'score.py'
        script = code.read_text().replace('arguments = parser.parse_args()',
                        "parser.add_argument('--panel', choices=['validation', 'matched'])\narguments = parser.parse_args()")
        code.write_text(script.replace("'benchmark': 'score'", "'benchmark': 'score' if arguments.panel == 'validation' else arguments.panel"))
        self.commit('An evaluator with two panels.')

    def preview(self, **kwargs):
        return v1.preview_variant(self.folder, self.parent, 'matched', **dict(self.options, **kwargs))

    def test_bind_a_literal_result_name_once_then_change_only_the_panel(self):
        doc = json.loads(self.text)
        doc['run']['command'].extend(['--result', 'score'])
        self.original.write_text(self.text.replace('"--panel", "validation"',
                                                   '"--panel", "validation", "--result", "score"'))
        score = self.code / 'score.py'
        code = score.read_text().replace('arguments = parser.parse_args()',
                                         "parser.add_argument('--result')\narguments = parser.parse_args()")
        score.write_text(code.replace("'score' if arguments.panel == 'validation' else arguments.panel",
                                      'arguments.result'))
        self.commit('Use a separate result name and panel.')
        self.assertTrue(self.build(self.parent)['ok'])
        proposal = v1.preview_variant(self.folder, self.parent, 'first', replace={'score': '{benchmark.name}'})
        cli = run('vary', self.folder, self.parent, 'first', '--replace', 'score={benchmark.name}', '--preview')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), proposal)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.benchmark_variant(self.parent, 'first', replace={'score': '{benchmark.name}'}),
                             proposal)
        settings = json.loads(proposal['text'], parse_int=str, parse_float=str)['run']['settings']
        self.assertEqual(settings, dict(seed='9007199254740993', schedule=['-0', '1.00', '0.123456789123456789']))
        self.assertTrue(v1.capabilities()['benchmark_name_placeholder'])
        tampered = dict(proposal, text=proposal['text'].replace('{benchmark.name}', 'first'))
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=tampered)
        v1.save_variant(self.folder, proposal=proposal)
        first = 'benchmarks/first'
        for edits in [dict(drop=['{benchmark.name}']), dict(replace={'{benchmark.name}': 'other'}),
                      dict(replace={'validation': 'x{benchmark.name}'}), dict(append=['{subject.name}'])]:
            with self.subTest(edits=edits), self.assertRaises(v1.Error):
                v1.preview_variant(self.folder, first, 'bad', **edits)
        second = v1.save_variant(self.folder, first, 'second', replace={'validation': 'matched'})
        self.assertEqual(json.loads(second['text'])['run']['command'][-4:],
                         ['--panel', 'matched', '--result', '{benchmark.name}'])
        self.assertEqual(json.loads(self.original.read_text()), doc)
        self.commit('Review both new benchmark commands.')
        targets = (first, 'benchmarks/second')
        done = self.build(*targets)
        self.assertTrue(done['ok'], done)
        self.assertEqual(len(done['steps']), 4)
        for ref, panel in zip(targets, ('validation', 'matched')):
            runs = self.runs(ref)
            self.assertEqual({r['subject'] for r in runs}, {'fit-a', 'zero'})
            for item in runs:
                self.assertEqual(item['argv'][-4:], ['--panel', panel, '--result', ref.split('/')[1]])
        self.assertEqual(self.plan(self.parent, *targets)['counts']['build'], 0)

    def test_estimate_and_environment_use_the_definition_name_without_a_subject(self):
        self.write_code('check_name.py', '''import json, os, sys
assert os.environ['EVALUATOR'] == 'score' == sys.argv[1]
assert sys.argv[2] == '{benchmark.name}'
print(json.dumps({'items': 6}))
''')
        doc = json.loads(self.text)
        doc['run'].update(env={'EVALUATOR': '{benchmark.name}'},
                          estimate={'command': ['python', 'check_name.py', '{benchmark.name}', '{{benchmark.name}}']})
        self.original.write_text(json.dumps(doc))
        self.commit('Check the estimate before a subject is selected.')
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        measured = builds.estimate(self.folder, [self.parent])['steps'][-1]
        self.assertEqual(measured['result'], 'measured', measured)
        self.assertEqual(measured['values']['items'], 6)
        self.assertFalse(self.runs(self.parent))

    def test_review_description_without_changing_the_command_or_old_proposal(self):
        previous = 'Registered original evaluation.'
        updated = 'Exploratory validation on four reused waves.'
        self.original.write_text(self.text.replace('"kind":', '"description": "' + previous + '", "kind":'))
        legacy = self.preview()
        self.assertNotIn('description', legacy['edits'])
        self.assertEqual(json.loads(legacy['text'])['description'], previous)
        revised = self.preview(description=updated)
        self.assertIn(dict(field='description', before=previous, after=updated), revised['changes'])
        self.assertEqual(revised['text'], legacy['text'].replace(previous, updated))
        self.assertNotEqual(revised['review'], legacy['review'])
        cli = run('vary', self.folder, self.parent, 'matched', '--replace', 'validation=matched',
                  '--title', self.options['title'], '--cases', '6', '--description', updated, '--preview')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), revised)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.benchmark_variant(self.parent, 'matched', **self.options, description=updated),
                             revised)
        self.assertEqual(json.loads(self.preview(description='')['text'])['description'], '')
        for value in [True, 'x' * 4001]:
            with self.subTest(value=str(value)[:4]), self.assertRaises(v1.Error):
                self.preview(description=value)
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=legacy, description=updated)
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=dict(revised, text=legacy['text']))
        with self.assertRaises(v1.Error):
            v1.preview_variant(self.folder, 'steps/gpu-one', 'new', append=['--x'], description=updated)
        self.assertFalse(self.target.exists())
        self.assertEqual(v1.save_variant(self.folder, proposal=legacy), legacy)
        self.commit('Keep the earlier preview unchanged.')
        self.assertTrue(self.build('benchmarks/matched')['ok'])
        self.target.write_text(revised['text'])
        self.commit('Correct the description only.')
        self.assertEqual(self.plan('benchmarks/matched')['counts']['build'], 0)

    def test_cli_python_and_agent_agree_and_only_a_separate_build_runs(self):
        proposal = self.preview()
        result = run('vary', self.folder, self.parent, 'matched', '--replace', 'validation=matched',
                     '--title', self.options['title'], '--cases', '6', '--preview')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), proposal)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.benchmark_variant(self.parent, 'matched', **self.options), proposal)
        self.assertFalse(self.target.exists())
        saved = run('vary', self.folder, '--from-preview', '-', '--save-only', stdin=json.dumps(proposal))
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertEqual(json.loads(saved.stdout), proposal)
        self.assertEqual(self.original.read_text(), self.text)
        self.assertEqual(self.target.read_text(), proposal['text'])
        def read(text):
            return json.loads(text, parse_int=str, parse_float=str)
        expected = read(self.text)
        expected['run']['command'][-1] = 'matched'
        expected['title'] = self.options['title']
        self.assertEqual(read(self.target.read_text()), expected)
        self.assertEqual(self.runs(), [])
        self.commit('Review the new panel before execution.')
        done = self.build('benchmarks/matched')
        self.assertTrue(done['ok'], done)
        self.assertEqual(len(self.runs('benchmarks/matched')), 2)
        self.assertEqual(self.runs(self.parent), [])
        self.assertEqual(self.plan('benchmarks/matched')['counts']['build'], 0)

    def test_separate_module_preserves_frozen_results_and_only_runs_new_subjects(self):
        self.assertTrue(self.build(self.parent)['ok'])
        original_runs = self.runs()
        with v1.Project(self.folder) as client:
            receipt = client.evidence([self.parent])
        package = self.code / 'experiment'
        package.mkdir()
        (package / '__init__.py').write_text('')
        module = package / 'model.py'
        module.write_text('import score\n')
        options = dict(self.options, module='experiment.model')
        preview = self.preview(**options)
        shown = run('vary', self.folder, self.parent, 'matched', '--module', 'experiment.model',
                    '--replace', 'validation=matched', '--title', self.options['title'], '--cases', '6', '--preview')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertEqual(json.loads(shown.stdout), preview)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.benchmark_variant(self.parent, 'matched', **options), preview)
        def read(text):
            return json.loads(text, parse_int=str, parse_float=str)
        expected = read(self.text)
        expected['title'] = self.options['title']
        command = expected['run']['command']
        command[1:2] = ['-m', 'experiment.model']
        command[-1] = 'matched'
        old = expected['run']['sources']
        sources = ['experiment/__init__.py', 'experiment/model.py', *old]
        expected['run']['sources'] = sources
        self.assertIn(dict(field='run.sources', before=old, after=sources), preview['changes'])
        self.assertEqual(read(preview['text']), expected)
        self.assertFalse(self.target.exists())
        saved = run('vary', self.folder, '--from-preview', '-', '--save-only', stdin=shown.stdout)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertEqual(json.loads(saved.stdout), preview)
        self.assertEqual(self.runs(), original_runs)
        self.assertEqual(self.original.read_text(), self.text)
        self.commit('Add an independent validation module.')
        done = self.build('benchmarks/matched')
        self.assertTrue(done['ok'], done)
        self.assertEqual([step['reference'] for step in done['steps']], ['benchmarks/matched'] * 2)
        self.assertEqual(self.plan('benchmarks/matched')['counts']['build'], 0)
        module.write_text('import score\n# New experiment only\n')
        self.commit('Change only the new evaluator.')
        self.assertGreater(self.plan('benchmarks/matched')['counts']['build'], 0)
        with v1.Project(self.folder) as client:
            checked = client.resume(receipt)
        self.assertTrue(checked['receipt_check']['all_files_matched'])
        companion = self.temporary / 'study.json'
        companion.write_text(json.dumps(receipt))
        guidance = run('resume', self.folder, companion).stdout
        self.assertIn('tu vary PROJECT benchmarks/PARENT NAME --module NAME.model', guidance)
        self.assertEqual(checked['plan']['counts']['build'], 0)
        self.assertEqual({f['producer'] for f in checked['files']}, {'cited-run'})

    def test_file_entry_requires_a_separate_regular_evaluator_and_rechecks_the_review(self):
        other = self.code / 'alternative.py'
        other.write_text('raise AssertionError("preview must never import me")')
        proposal = self.preview(script=other.name)
        self.assertEqual(json.loads(proposal['text'])['run']['sources'], ['alternative.py', 'score.py', 'common.py'])
        other.unlink()
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=proposal)
        other.symlink_to(self.code / 'score.py')
        for edit in [dict(script=other.name), dict(script='score.py'), dict(script='../escape.py'),
                     dict(module='common'), dict(module='missing'), dict(module='os'),
                     dict(module='alternative'), dict(module='score', script=other.name)]:
            with self.subTest(edit=edit), self.assertRaises(v1.Error):
                self.preview(**edit)
        other.unlink()
        other.write_text('import score')
        v1.save_variant(self.folder, proposal=proposal)
        self.assertEqual(self.runs(), [])

    def test_module_parent_changes_entry_only_and_keeps_implicit_sources(self):
        doc = json.loads(self.text)
        doc['run']['command'][1] = '-Bmscore'
        del doc['run']['sources']
        self.original.write_text(json.dumps(doc))
        self.write_code('alternative.py', 'import score')
        proposal = v1.preview_variant(self.folder, self.parent, 'matched', module='alternative')
        changed = json.loads(proposal['text'])['run']
        self.assertEqual(changed['command'], ['python', '-Bmalternative', *doc['run']['command'][2:]])
        self.assertEqual(changed['sources'], ['alternative.py', 'score.py'])
        with self.assertRaises(v1.Error):
            self.preview(script='alternative.py')
        doc['run']['sources'] = ['extensions']
        self.original.write_text(json.dumps(doc))
        (self.code / 'extensions').mkdir()
        self.write_code('extensions/other.py', 'import score')
        with self.assertRaisesRegex(v1.Error, 'outside'):
            self.preview(module='extensions.other')

    def test_benchmark_cannot_be_run_as_a_step_or_saved_from_a_modified_preview(self):
        proposal = self.preview(cases=3)
        self.assertEqual(json.loads(proposal['text'])['cases']['count'], 3)
        self.assertEqual(proposal['changes'][-1], {'field': 'cases.count', 'before': 6, 'after': 3})
        for args in (dict(proposal=proposal), dict(parent=self.parent, name='matched', replace=self.options['replace'])):
            with self.assertRaisesRegex(v1.Error, 'save-only'):
                v1.vary(self.folder, confirm=lambda _: self.fail('no approval for an implicit run'), **args)
        self.assertNotEqual(run('vary', self.folder, '--from-preview', '-', '--yes',
                                stdin=json.dumps(proposal)).returncode, 0)
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=dict(proposal, text=self.text))
        self.original.write_text(self.text.replace('0.123456789123456789', '0.123456789123456788'))
        with self.assertRaises(v1.Error) as stale:
            v1.save_variant(self.folder, proposal=proposal)
        self.assertEqual(stale.exception.code, 'stale')
        self.assertFalse(self.target.exists())
        self.assertEqual(self.runs(), [])

    def test_carries_controls_without_a_published_result_or_card(self):
        from project_compare_browser_fixture import retained_evidence
        doc = json.loads(self.text)
        doc['evidence'] = retained_evidence(self.folder)
        doc['card'] = 'notes/original.md'
        (self.folder / doc['card']).write_text('Prior observations')
        doc['subjects'][1]['argument'] = '  first\\nsecond  '
        self.original.write_text(json.dumps(doc))
        proposal = self.preview()
        made = json.loads(proposal['text'])
        self.assertEqual({c['field'] for c in proposal['changes'] if c.get('removed')}, {'card', 'evidence'})
        self.assertNotIn('evidence', made)
        self.assertNotIn('card', made)
        self.assertEqual(made['subjects'], doc['subjects'])
        self.assertEqual(made['assessment'], doc['assessment'])

    def test_wrong_benchmark_identity_still_refuses_results(self):
        v1.save_variant(self.folder, self.parent, 'matched', **self.options)
        v1.save_variant(self.folder, self.parent, 'different', **self.options)
        self.commit('An evaluator that reports a different benchmark name.')
        done = self.build('benchmarks/different')
        self.assertFalse(done['ok'])
        self.assertIn("the file is for benchmark 'matched'", done['steps'][-1]['problem'])
        self.assertFalse(self.products('benchmarks/different'))

    def test_preserves_bindings_and_refuses_ambiguous_edits(self):
        for edit in [dict(replace={'{subject}': 'matched'}), dict(replace={'score.py': 'other.py'}),
                     dict(replace={'validation': '{output}'}), dict(replace={'missing': 'a'}),
                     dict(cases=True), dict(cases=-1), dict(script='new.py'), dict(outputs={'results': 'y'})]:
            with self.subTest(edit=edit), self.assertRaises(v1.Error):
                self.preview(**edit)
        self.original.write_text(self.text.replace('"validation"', '"validation", "validation"'))
        with self.assertRaisesRegex(v1.Error, 'one exact'):
            self.preview()
        self.assertFalse(self.target.exists())

    def test_review_cannot_overwrite_a_competing_variant(self):
        proposal = self.preview()
        saved = v1.save_variant(self.folder, self.parent, 'matched', review=proposal['review'], **self.options)
        self.assertEqual(saved, proposal)
        with self.assertRaises(v1.Error) as refused:
            v1.save_variant(self.folder, proposal=proposal)
        self.assertEqual(refused.exception.code, 'exists')
        self.assertEqual(self.target.read_text(), proposal['text'])
