"""Research decisions must survive changing run IDs without becoming a second source of evidence."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, integrity, store, v1

SELECTED, CONTROL = 'steps/gpu-two', 'steps/gpu-one'
PROSE = dict(reasoning='Review this miss.\n```\n<script>no</script>', limitation='One split.',
             next_experiment='Vary the neighbourhood.')


class CaseNotes(BuildCase):
    def setUp(self):
        super().setUp()
        self.write_code('hold.py', """import os, pathlib, sys
pathlib.Path(sys.argv[2], 'cases.csv').write_text(
    'id,label,old,new\\n01,private,private,changed\\n1,hidden,other,hidden\\n' + os.environ.get('MORE', ''))
""")
        for ref in [SELECTED, CONTROL]:
            self.edit(ref, lambda doc: doc['run']['outputs']['times'].update(path='cases.csv'))
        self.commit('Produce a validation CSV.')
        self.assertTrue(self.build(SELECTED, CONTROL)['ok'])
        self.client = self.enterContext(v1.Project(self.folder))
        self.run_id = self.products(SELECTED)[0]['run_id']
        self.compare = dict(run=self.products(CONTROL)[0]['run_id'], output='times', key='id',
                            truth='label', prediction='new', baseline='old')
        self.args = dict(run=self.run_id, output='times', compare=self.compare, case='01', **PROSE)

    def test_saved_decision_needs_no_opening_then_checks_the_exact_note_once(self):
        text = self.client.case_note(**self.args)
        replacement = self.client.case_note(**dict(self.args, reasoning='A later decision.'))
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        self.commit('Record a decision.')
        with patch.object(builds, 'opened', side_effect=AssertionError), \
                patch.object(integrity, 'verified_files', side_effect=AssertionError):
            with ThreadPoolExecutor(max_workers=1) as pool, self.client._service._lock:
                recorded = pool.submit(self.client.saved_case).result(timeout=5)
        note = recorded['decision']
        self.assertEqual((recorded['path'], note['state']), ('validation-case.md', 'unchecked'))
        self.assertEqual(note['selection']['reasoning'], PROSE['reasoning'])
        self.assertEqual(note['validation'], [SELECTED, CONTROL])
        self.assertFalse(set(note) & {'command', 'page', 'receipt', 'rebuild'})
        self.assertEqual(json.loads(run('saved-case', self.folder).stdout), recorded)
        checksum = note['checksum']
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            checked = self.client.saved_case(check=checksum)
            self.assertEqual(reads.call_count, 2)
        self.assertEqual(checked['decision'], dict(**self.client.open_case_note(text), receipt=text))
        self.assertEqual(json.loads(run('saved-case', self.folder, '--check', checksum).stdout), checked)
        path.write_text(replacement)
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            with self.assertRaisesRegex(v1.Error, 'saved decision changed'):
                self.client.saved_case(check=checksum)
            self.assertNotEqual(self.client.saved_case()['decision']['checksum'], checksum)
        path.unlink()
        self.assertIsNone(self.client.saved_case()['decision'])
        with self.assertRaises(v1.Error):
            self.client.saved_case(check=checksum)
        self.assertEqual(len(self.runs()), 2)

    def test_followups_preserve_the_original_pair_and_do_not_authorize_other_work(self):
        base = self.client.case_note(**self.args)
        first = dict(outcome='Shared examples.', evidence='../LOG.md <script>never()</script>',
                     limitation='Two cases.', next_experiment='Add controls.')
        second = dict(first, outcome='No difference.', next_experiment='Keep the control.')
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(base)
        before = self.client.saved_case()['decision']
        self.assertEqual(before['followups'], [])
        with patch.object(builds, 'opened', side_effect=AssertionError), \
                patch.object(integrity, 'verified_files', side_effect=AssertionError):
            with ThreadPoolExecutor(max_workers=1) as pool, self.client._service._lock:
                one = pool.submit(self.client.case_followup, base, **first).result(timeout=5)
            two = self.client.case_followup(one, **second)
            self.assertTrue(two.startswith(one) and one.startswith(base))
            self.assertEqual(path.read_text(), base)
            path.write_text(two)
            recorded = self.client.saved_case()['decision']
            self.assertNotEqual(recorded['checksum'], before['checksum'])
            self.assertEqual(recorded['followups'], [first, second])
            self.assertEqual(recorded['selection'], before['selection'])
            self.assertEqual(recorded['observation'], before['observation'])
        result = run('case-followup', self.folder, path, '--outcome', first['outcome'],
                     '--evidence', first['evidence'], '--limitation', first['limitation'],
                     '--next-experiment', first['next_experiment'])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already', result.stderr)
        path.write_text(base)
        args = ['case-followup', self.folder, path]
        for key, value in first.items():
            args.extend(['--' + key.replace('_', '-'), value])
        cli = run(*args)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(cli.stdout, one)
        path.write_text(two)
        self.commit('Preserve the original comparison and later reports.')
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            with self.assertRaisesRegex(v1.Error, 'saved decision changed'):
                self.client.saved_case(check=before['checksum'])
        checked = self.client.saved_case(check=recorded['checksum'])['decision']
        self.assertEqual(checked['state'], 'matched')
        self.assertEqual(checked['followups'], [first, second])
        self.assertEqual(checked['validation'], [SELECTED, CONTROL])
        self.assertEqual(self.client.resume(two), self.client.resume(base))
        self.assertEqual(len(self.runs()), 2)

    def test_followup_refuses_tampering_mixing_and_overflow(self):
        base = self.client.case_note(**self.args)
        other = self.client.case_note(**dict(self.args, reasoning='Different case decision.'))
        args = dict(outcome='Shared examples.', evidence='Report in Git.',
                    limitation='Two cases.', next_experiment='Add controls.')
        one = self.client.case_followup(base, **args)
        two = self.client.case_followup(one, **dict(args, outcome='More.'))
        for bad in [one + one[len(base):], other + one[len(base):], base + two[len(one):],
                    one.replace('Two cases.', 'Ten cases.'), one[:-4]]:
            with self.assertRaises(v1.Error) as caught:
                self.client.open_case_note(bad)
            self.assertEqual(caught.exception.code, 'invalid')
        for key in args:
            with self.assertRaises(v1.Error):
                self.client.case_followup(base, **dict(args, **{key: ' '}))
        with self.assertRaisesRegex(v1.Error, 'Shorten'):
            self.client.case_followup(base + 'x' * (262140 - len(base.encode())), **args)

    def test_saved_decision_distinguishes_absence_from_invalid_and_unsafe_notes(self):
        text = self.client.case_note(**self.args)
        path = self.folder / 'notes/validation-case.md'
        self.assertIsNone(self.client.saved_case()['decision'])
        path.parent.mkdir(exist_ok=True)
        foreign = text.replace(self.client._service.project_id, 'f' * 32)
        with patch.object(builds, 'opened', side_effect=AssertionError):
            for raw in [foreign.encode(), (text + text).encode(), b'\xff', b'{}', b'x' * 270000]:
                path.write_bytes(raw)
                with self.assertRaises(v1.Error):
                    self.client.saved_case()
            path.unlink()
            other = self.root / 'other.md'
            other.write_text(text)
            path.symlink_to(other)
            with self.assertRaisesRegex(v1.Error, 'symbolic link'):
                self.client.saved_case()
            with self.assertRaises(store.ProjectError) as exc:
                self.client._service.call('saved_case', {}, dict(kind='agent', scopes=[]))
            self.assertEqual(exc.exception.code, 'forbidden')

    def test_missing_case_reuses_the_review_and_stale_submissions_do_not_run(self):
        text = self.client.case_note(**self.args)
        Path(self.products(CONTROL)[0]['directory'], 'cases.csv').unlink()
        with patch.object(builds, 'status', wraps=builds.status) as status:
            missing = self.client.open_case_note(text)
        self.assertEqual(status.call_count, 1)
        self.assertEqual(missing['state'], 'needs-build')
        plan = missing['rebuild']
        self.assertTrue(plan['recover'])
        self.assertEqual(plan['targets'], self.client.resume(text)['plan']['targets'])
        self.assertEqual(plan['review'], self.client.plan(SELECTED, CONTROL, recover=True)['review'])
        self.assertEqual([s['reference'] for s in plan['steps'] if s['action'] == 'build'], [CONTROL])
        self.assertEqual(plan['counts']['built'], 1)
        with self.assertRaises(v1.Error) as caught:
            self.client.submit(plan, key='b' * 32)
        self.assertEqual(caught.exception.code, 'forbidden')
        with v1.Project(self.folder, request=True) as agent:
            asked = agent.submit(plan, key='a' * 32)
            self.assertEqual(asked['state'], 'awaiting-approval')
            self.assertEqual(asked['covers']['products'][SELECTED], self.run_id)
            self.assertEqual(agent.submit(plan, key='a' * 32)['id'], asked['id'])
            self.write_code('hold.py', 'raise AssertionError("changed")')
            self.commit('Change the validation input before approval.')
            with self.assertRaises(v1.Error) as stale:
                agent.submit(plan, key='c' * 32)
            self.assertEqual(stale.exception.code, 'stale')
            with self.assertRaisesRegex(v1.Error, 'inputs changed'):
                agent.open_case_note(text)
            with self.assertRaises(store.ProjectError) as refusal:
                agent._service.call('approve_build', dict(request=asked['id']),
                                    dict(kind='owner', actor_id='owner', scopes=['approve-execution', 'inspect']))
            self.assertEqual(refusal.exception.code, 'stale')
            self.assertEqual(agent.status(asked['id'])['state'], 'declined')
        self.assertEqual(len(self.runs()), 2)

    def test_recover_after_rebuild_and_reuse_the_checked_files(self):
        with patch.object(builds, 'products', side_effect=AssertionError), \
                patch.object(builds, 'reap_orphans', wraps=builds.reap_orphans) as cleanup, \
                patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
            text = self.client.case_note(**self.args)
            self.assertEqual((cleanup.call_count, read.call_count), (1, 2))
            local = self.client.open_case_note(text)
            self.assertEqual((cleanup.call_count, read.call_count), (2, 4))
        for value in ['private', 'hidden', 'changed', str(self.root), 'times.csv']:
            self.assertNotIn(value, text)
        self.assertIn(self.run_id, text)
        self.assertEqual(local['page'], self.client.table(self.run_id, 'times', compare=self.compare, case='01'))
        self.assertEqual(local['observation']['outcome'], 'regressed')
        self.assertIsNone(local['rebuild'])
        self.assertEqual(self.client.resume(text)['state'], 'matched')
        for ref in (CONTROL, SELECTED):
            file = Path(self.products(ref)[0]['directory'], 'cases.csv')
            file.chmod(0o600)
            file.write_bytes(file.read_bytes().replace(b'private', b'altered'))
            missing = self.client.open_case_note(text)
            self.assertEqual(missing['state'], 'needs-build')
            self.assertIsNone(missing['page'])
            self.assertEqual(missing['selection']['reasoning'], PROSE['reasoning'])
            self.assertTrue(self.build(ref)['ok'])
        restored = self.client.open_case_note(text)
        self.assertEqual(restored['state'], 'matched')
        for side in ['baseline', 'source']:
            self.assertNotEqual(restored['page'][side]['run'], local['page'][side]['run'])
        self.assertEqual(restored['page']['rows'], local['page']['rows'])
        self.assertEqual(len(self.runs()), 4)
        with self.assertRaisesRegex(v1.Error, 'current'):
            self.client.case_note(**self.args)

    def test_new_valid_local_file_does_not_restore_a_different_comparison(self):
        text = self.client.case_note(**self.args)
        file = Path(self.products(CONTROL)[0]['directory'], 'cases.csv')
        file.unlink()
        self.assertTrue(self.build(CONTROL, extra_env={'MORE': '2,other,other,other'})['ok'])
        result = self.client.open_case_note(text)
        self.assertEqual(result['state'], 'different')
        self.assertIsNone(result['rebuild'])
        self.assertIsNone(result['page'])
        compare = dict(self.compare, run=self.products(CONTROL)[0]['run_id'])
        with self.assertRaisesRegex(v1.Error, 'shared'):
            self.client.case_note(**dict(self.args, compare=compare, case='2'))
        self.assertEqual(len(self.runs()), 3)

    def test_cli_same_output_and_refusals(self):
        compare = dict(self.compare, run=self.run_id)
        text = self.client.case_note(**dict(self.args, compare=compare))
        result = run('case-note', self.folder, self.run_id, 'times', '--compare', self.run_id, 'times',
                     'id', 'label', 'new', 'old', '--case', '01', '--reasoning', PROSE['reasoning'],
                     '--limitation', PROSE['limitation'], '--next-experiment', PROSE['next_experiment'])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, text)
        path = self.root / 'DECISION.md'
        path.write_text(text)
        self.commit('Preserve the decision.')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
            opened = self.client.open_case_note(text)
            read.assert_called_once()
        self.assertEqual(opened['validation'], [SELECTED])
        self.assertEqual(json.loads(run('open-case-note', self.folder, path).stdout), opened)
        for bad in [text + text, text.replace('01"', '02"', 1), text.replace('tuldok-case-v1', 'unknown'),
                    text.replace('One split.', 'Two splits.'), text[:300], 'x' * 270000]:
            with self.assertRaises(v1.Error):
                self.client.open_case_note(bad)
        for patch_args in [dict(case='0001'), dict(reasoning='  ')]:
            with self.assertRaises(v1.Error):
                self.client.case_note(**dict(self.args, **patch_args))
        for name, args in [('case_note', self.args), ('open_case_note', dict(receipt=text))]:
            with self.assertRaises(store.ProjectError) as exc:
                self.client._service.call(name, args, dict(kind='agent', scopes=[]))
            self.assertEqual(exc.exception.code, 'forbidden')
        self.write_code('hold.py', 'raise AssertionError()')
        self.commit('Change inputs.')
        with self.assertRaisesRegex(v1.Error, 'inputs changed'):
            self.client.open_case_note(text)
        self.assertEqual(len(self.runs()), 2)

    def test_variant_preview_keep_and_conflict_are_bound_to_the_original(self):
        note = self.client.case_note(**self.args)
        parent = self.client.call('definition', reference=SELECTED)['text']
        original = json.loads(parent)['run']
        command = [*original['command'], ' a ', '', 'line\nbreak', '--diagnose']
        ref = 'steps/new-case'
        question = 'Does the miss persist?'
        kwargs = dict(question=question, command=command)
        before = self.client.call('status')
        with patch.object(builds, 'inspection_product', side_effect=AssertionError), \
                patch.object(builds, 'status', wraps=builds.status) as status, \
                patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as files, \
                patch.object(store.Project, 'definition_record', side_effect=AssertionError):
            draft = self.client.case_variant(note, ref, **kwargs)
            self.assertEqual((status.call_count, files.call_count), (1, 2))
        self.assertEqual(draft['parent']['run'], self.run_id)
        self.assertEqual(draft['control']['run'], self.compare['run'])
        self.assertEqual(draft['changes'][1], dict(index=len(original['command']) + 1, before=None, after=''))
        self.assertEqual(json.loads(draft['text'])['run'], dict(original, command=command))
        self.assertIn(self.client.open_case_note(note)['checksum'], draft['text'])
        path = self.root / 'NOTE.md'
        path.write_text(note)
        cli = ('case-variant', self.folder, path, ref, '--question', question, '--argv', json.dumps(command))
        preview = run(*cli)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(json.loads(preview.stdout), draft)
        self.assertEqual(self.client.call('status'), before)
        with self.assertRaises(v1.Error) as refused:
            self.client.case_variant(note, ref, **kwargs, review=draft['review'])
        self.assertEqual(refused.exception.code, 'forbidden')
        with v1.Project(self.folder, edit=True) as editor:
            for args in [dict(kwargs, question='A different question.'), dict(kwargs, command=command[:-1])]:
                with self.assertRaises(v1.Error) as refused:
                    editor.case_variant(note, ref, **args, review=draft['review'])
                self.assertEqual(refused.exception.code, 'stale')
        kept = run(*cli, '--keep', draft['review'])
        self.assertEqual(kept.returncode, 0, kept.stderr)
        self.assertEqual(json.loads(kept.stdout), dict(reference=ref, unsaved=True))
        self.assertFalse((self.folder / (ref + '.json')).exists())
        self.assertEqual(self.client.call('definition', reference=ref)['text'], draft['text'])
        self.assertEqual(self.client.call('definition', reference=SELECTED)['text'], parent)
        with v1.Project(self.folder, edit=True) as editor, self.assertRaises(v1.Error) as collision:
            editor.case_variant(note, ref, **kwargs, review=draft['review'])
        self.assertEqual(collision.exception.code, 'exists')
        self.assertEqual(len(self.runs()), 2)
        self.assertEqual(self.client.call('build_requests')['requests'], [])

    def test_invalid_and_stale_variants_cannot_be_kept(self):
        note = self.client.case_note(**self.args)
        ref = 'steps/new-case'
        original = self.client.open_case_note(note)['command']
        command = [*original, 'new']
        with v1.Project(self.folder, edit=True) as editor:
            for target, argv in [(CONTROL, command), ('recipes/other', command), (ref, original),
                                 (ref, []), (ref, ['']), (ref, [0]), (ref, ['a\0']), (ref, [*command, '{inputs.missing}'])]:
                with self.subTest(target=target, command=argv), self.assertRaises(v1.Error):
                    editor.case_variant(note, target, question='Why?', command=argv)
            proposal = editor.case_variant(note, ref, question='Why?', command=command)
            Path(self.products(CONTROL)[0]['directory'], 'cases.csv').unlink()
            with self.assertRaises(v1.Error) as refused:
                editor.case_variant(note, ref, question='Why?', command=command, review=proposal['review'])
            self.assertEqual(refused.exception.code, 'stale')
            self.assertFalse(editor.call('status')['unsaved'])
            self.assertEqual(len(self.runs()), 2)
            self.assertTrue(self.build(CONTROL)['ok'])
            reopened = editor.open_case_note(note)
            self.assertEqual(reopened['state'], 'matched')
            self.assertNotEqual(reopened['page']['baseline']['run'], proposal['control']['run'])
            with self.assertRaises(v1.Error) as replaced:
                editor.case_variant(note, ref, question='Why?', command=command, review=proposal['review'])
            self.assertEqual(replaced.exception.code, 'stale')
            self.assertFalse(editor.call('status')['unsaved'])
