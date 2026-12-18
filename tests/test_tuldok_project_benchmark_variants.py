"""A copied evaluator remains a benchmark with its own review and build."""
import json

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import v1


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
