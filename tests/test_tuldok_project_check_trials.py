"""Keep exploratory evidence local and compare every declared file with committed validation."""
import json
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, integrity, v1

CONTROL = 'steps/gpu-one'
CANDIDATE = 'steps/gpu-two'


class Trials(BuildCase):
    def setUp(self):
        super().setUp()
        self.write_code('hold.py', """import os, pathlib, sys
p = pathlib.Path(sys.argv[2])
(p / 'times.json').write_text('observed')
(p / 'score.txt').write_text(os.environ.get('SCORE', 'exact'))
""")
        for ref in (CONTROL, CANDIDATE):
            self.edit(ref, lambda doc: doc['run']['outputs'].update(score=dict(path='score.txt', role='file')))
        self.commit('Select deterministic validation commands.')
        made = self.build(CONTROL, CANDIDATE, scratch=True, extra_env={'PRIVATE_DATA': 'private/archive'})
        self.assertTrue(made['ok'], made)
        self.trials = {r['reference']: r['run_id'] for r in made['steps']}
        self.candidate = self.trials[CANDIDATE]
        self.control = self.trials[CONTROL]
        self.client = self.enterContext(v1.Project(self.folder))

    def check(self):
        return self.client.check_trials(self.candidate, control=self.control)

    def assert_same_review(self, first, second):
        # Disk space is live advice. Everything else, including review identity, must match.
        def stable(result):
            plan = result['plan']
            notes = [n for n in plan['notes'] if not n.startswith('Product disk has ')]
            return dict(result, plan=dict(plan, notes=notes))

        self.assertEqual(stable(first), stable(second))

    def test_single_inspection_decline_approval_and_exact_receipt(self):
        args = ['check-trials', self.folder, self.candidate[:8], '--control', self.control]
        with patch.object(builds, 'Inspection', wraps=builds.Inspection) as opened, \
                patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            pending = self.check()
            self.assertEqual((opened.call_count, reads.call_count), (1, 2))
        self.assertEqual(pending['state'], 'needs-build')
        self.assertEqual(pending['plan']['counts']['build'], 2)
        self.assertEqual(pending['validation'], [CANDIDATE, CONTROL])
        self.assertTrue(pending['plan']['recover'])
        self.assertIsNone(pending['receipt'])
        self.assertEqual(pending['trials'][0]['variables'], ['PRIVATE_DATA'])
        self.assertNotIn('private/archive', json.dumps(pending))
        self.assert_same_review(json.loads(run(*args, '--json').stdout), pending)
        preview = run(*args)
        self.assertLess(preview.stdout.index('Closed input declines'), preview.stdout.index('command ['))
        self.assertEqual(preview.stdout.count('--yes'), 1)
        self.assertEqual(run(*args, '--yes').returncode, 2)
        self.assertEqual(run(*args, '--build', stdin='n\n').returncode, 1)
        self.assertEqual(len(self.runs()), 2)
        self.assert_same_review(self.check(), pending)
        made = run(*args, '--build', stdin='y\n')
        self.assertEqual(made.returncode, 0, made.stderr)
        self.assertIn('File comparison matched', made.stdout)
        with patch.object(builds, 'Inspection', wraps=builds.Inspection) as opened, \
                patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            checked = self.check()
            self.assertEqual((opened.call_count, reads.call_count), (1, 4))
        self.assertEqual(checked['state'], 'matched')
        self.assertEqual(checked['plan']['counts']['build'], 0)
        self.assertEqual(len(checked['files']), 4)
        self.assertIn('Control steps/gpu-one', made.stdout)
        self.assertIn('File bytes', made.stdout)
        self.assertNotIn('private/archive', made.stdout)
        for item in checked['files']:
            origin = item['original']
            self.assertEqual(origin['run'], self.trials[item['target']])
            self.assertEqual(origin['source'], 'working-files')
            self.assertNotIn('producer', item)
            self.assertIsNone(origin['commit'])
            self.assertNotEqual(origin['path'], item['path'])
            self.assertEqual(Path(origin['path']).read_bytes(), Path(item['path']).read_bytes())
            self.assertEqual(item['commit'], checked['receipt']['runs'][item['target']]['commit'])
            for value in (item['commit'], origin['path'], item['path'], item['run'], item['sha256']):
                self.assertIn(value, made.stdout)
        self.assertEqual({r['state'] for r in checked['files']}, {'matched'})
        self.assertEqual(checked['receipt'], self.client.evidence([CANDIDATE, CONTROL]))
        self.assertEqual(self.client.resume(checked['receipt'])['state'], 'matched')
        self.assertNotIn(str(self.root), json.dumps(checked['receipt']))
        self.assertNotIn(self.candidate, json.dumps(checked['receipt']))
        self.assert_same_review(json.loads(run(*args, '--json').stdout), checked)
        self.assertEqual(run(*args, '--build', stdin='').returncode, 0)
        self.assertEqual(len(self.runs()), 4)

    def test_portable_matches_are_opt_in_and_share_the_inspection(self):
        dest = self.root / 'paired.json'
        args = ['check-trials', self.folder, CANDIDATE, '--control', CONTROL, '--cite-trials', '--receipt', dest]
        self.assertIsNone(self.client.check_trials(CANDIDATE, control=CONTROL, cite_trials=True)['receipt'])
        made = run(*args, '--build', '--yes')
        self.assertEqual(made.returncode, 0, made.stderr)
        receipt = json.loads(dest.read_text())
        for hidden in ('PRIVATE_DATA', 'private/archive', str(self.root), 'review', 'variables'):
            self.assertNotIn(hidden, dest.read_text())
        review = self.check()['review']
        for capture in (lambda: self.client.check_trials(review=review, cite_trials=True)['receipt'],
                        lambda: self.client.evidence([CANDIDATE, CONTROL], trials=[CONTROL, self.candidate])):
            with patch.object(builds, 'Inspection', wraps=builds.Inspection) as opened, \
                    patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
                self.assertEqual(capture(), receipt)
                self.assertEqual((opened.call_count, reads.call_count), (1, 4))
        ordinary = self.check()['receipt']
        self.assertNotIn('trial', ordinary['runs'][CONTROL])
        for ref, row in receipt['runs'].items():
            self.assertEqual(row['trial']['run'], self.trials[ref])
            self.assertEqual({k: v for k, v in row.items() if k != 'trial'}, ordinary['runs'][ref])
        self.commit('Publish the trial comparison.')
        preview = v1.preview(self.folder)
        self.assertIn(self.candidate, preview['inventory'])
        self.assertIn(self.control, preview['inventory'])
        self.assertEqual(preview['comparisons'][0]['runs'][CONTROL]['trial'], self.control)
        self.assertIn(self.candidate, run('resume', self.folder, dest).stdout)
        self.assertEqual(len(self.runs()), 4)
        receipt['runs'][CONTROL]['trial']['checksum'] = '0' * 64
        dest.write_text(json.dumps(receipt))
        self.commit('Corrupt one trial binding.')
        broken = v1.preview(self.folder)
        self.assertTrue(broken['incomplete'])
        self.assertEqual(broken['comparisons'], [])

    def test_cite_only_validation_and_reject_changed_binding(self):
        self.assertEqual(run('build', self.folder, CANDIDATE, CONTROL, '--recover', '--yes').returncode, 0)
        args = ['--validation', CANDIDATE, '--final', CONTROL, '--trial', self.candidate]
        saved = self.client.evidence([CANDIDATE], final=[CONTROL], trials=[self.candidate])
        self.assertEqual(saved, json.loads(run('evidence', self.folder, *args).stdout))
        self.assertNotIn('trial', saved['runs'][CONTROL])
        note = self.client.handoff([CANDIDATE], final=[CONTROL], trials=[CANDIDATE])
        self.assertEqual(note, run('handoff', self.folder, *args).stdout)
        comparison = self.client.resume(note)
        self.assertEqual(comparison['coverage'], dict(validation='matched', final='omitted'))
        self.assertEqual(comparison['trial_matches'][CANDIDATE]['trial'], self.candidate)
        self.assertEqual(self.client.resume(saved, include_final=True)['state'], 'matched')
        for selectors in ([CONTROL], [CANDIDATE, self.candidate], [saved['runs'][CANDIDATE]['run']]):
            with self.assertRaises(v1.Error):
                self.client.evidence([CANDIDATE], final=[CONTROL], trials=selectors)
        row = saved['runs'][CANDIDATE]
        for field, value in (('trial', dict(row['trial'], run=self.control)), ('commit', '0' * 40),
                             ('run', 'f' * 32), ('files', dict(row['files'], score='a' * 64))):
            bad = dict(saved, runs={**saved['runs'], CANDIDATE: dict(row, **{field: value})})
            with self.assertRaises(v1.Error):
                self.client.resume(bad)

    def test_no_citation_for_different_or_damaged_files(self):
        self.assertEqual(run('build', self.folder, CANDIDATE, '--recover', '--yes',
                             '--env', 'SCORE=changed').returncode, 0)
        result = self.client.check_trials(CANDIDATE, cite_trials=True)
        self.assertEqual(result['state'], 'different')
        self.assertIsNone(result['receipt'])
        with self.assertRaises(v1.Error):
            self.client.evidence([CANDIDATE], trials=[self.candidate])
        Path(result['files'][0]['original']['path']).write_text('corrupt')
        with self.assertRaises(v1.Error):
            self.client.handoff([CANDIDATE], trials=[CANDIDATE])

    def test_select_by_reference_then_reconnect_and_repeat(self):
        path = self.temporary / 'selected.json'
        receipt = self.temporary / 'receipt.json'
        select = ['check-trials', self.folder, CANDIDATE, '--control', CONTROL]
        saved = run(*select, '--save-review', path, '--json')
        self.assertEqual(saved.returncode, 0, saved.stderr)
        review = json.loads(path.read_text())
        self.assertEqual(review, json.loads(saved.stdout)['review'])
        self.assertEqual(review['run'], self.candidate)
        self.assertEqual(review['control'], self.control)
        self.assertNotIn('PRIVATE_DATA', path.read_text())
        self.assertNotIn(str(self.root), path.read_text())
        self.assertEqual(run(*select, '--save-review', path).returncode, 2)
        self.assertEqual(run(*select, '--review', path).returncode, 2)
        notes = self.folder / 'notes'
        notes.mkdir(exist_ok=True)
        refused = run(*select, '--save-review', notes / 'private.json')
        self.assertEqual(refused.returncode, 2)
        self.assertFalse((notes / 'private.json').exists())
        with patch.object(builds, 'Inspection', wraps=builds.Inspection) as opened:
            checked = self.client.check_trials(review=review)
            self.assertEqual(opened.call_count, 1)
        self.assert_same_review(self.check(), checked)
        self.assert_same_review(self.client.check_trials(CANDIDATE, control=CONTROL), checked)
        use = ['check-trials', self.folder, '--review', path, '--build']
        self.assertEqual(run(*use, stdin='n\n').returncode, 1)
        self.assertEqual(len(self.runs()), 2)
        approved = run(*use, '--yes', '--receipt', receipt)
        self.assertEqual(approved.returncode, 0, approved.stderr)
        again = run(*use, stdin='')
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn('File comparison matched', again.stdout)
        self.assertEqual(len(self.runs()), 4)
        with v1.Project(self.folder) as other:
            result = other.check_trials(review=review)
            self.assertEqual(result['receipt'], json.loads(receipt.read_text()))
            self.assertEqual(result['plan']['counts']['build'], 0)
            self.assertNotIn(self.candidate, receipt.read_text())
            self.assertEqual(result['receipt'], other.evidence([CANDIDATE, CONTROL]))

    def test_review_rejects_foreign_substituted_and_changed_inputs_before_build(self):
        review = self.check()['review']
        path = self.temporary / 'review.json'
        args = ['check-trials', self.folder, '--review', path, '--yes', '--build']
        for invalid in (dict(review, project='0' * 32), dict(review, control=self.candidate),
                        dict(review, run=self.control, control=self.candidate), dict(review, plan='0' * 64),
                        dict(review, extra='unsupported'), {}, []):
            with self.subTest(fields=invalid):
                path.write_text(json.dumps(invalid))
                refused = run(*args)
                self.assertIn(refused.returncode, (1, 2))
                self.assertNotIn('Traceback', refused.stderr)
                with self.assertRaises(v1.Error):
                    self.client.check_trials(review=invalid)
        path.write_text(json.dumps(review))
        self.write_code('hold.py', 'raise SystemExit("never execute stale code")')
        self.commit('Change a reviewed source.')
        with self.assertRaises(v1.Error) as stale:
            self.client.check_trials(review=review)
        self.assertEqual(stale.exception.code, 'stale')
        self.assertEqual(run(*args).returncode, 1)
        self.assertEqual(len(self.runs()), 2)

    def test_partial_rebuild_requires_a_new_review_of_remaining_work(self):
        selected = self.client.check_trials(CANDIDATE, control=CONTROL)
        path = self.temporary / 'saved.json'
        path.write_text(json.dumps(selected['review']))
        self.assertEqual(run('build', self.folder, CONTROL, '--recover', '--yes').returncode, 0)
        refused = run('check-trials', self.folder, '--review', path, '--build', '--yes')
        self.assertEqual(refused.returncode, 1, refused.stderr)
        self.assertIn('remaining plan', refused.stderr)
        self.assertEqual(len(self.runs()), 3)
        updated = self.client.check_trials(CANDIDATE, control=CONTROL)
        self.assertEqual(updated['trials'], selected['trials'])
        self.assertEqual(updated['plan']['counts']['build'], 1)
        self.assertNotEqual(updated['review'], selected['review'])

    def test_step_reference_never_picks_a_newer_trial(self):
        original = self.client.check_trials(CANDIDATE, control=CONTROL)
        self.edit(CANDIDATE, lambda doc: doc['run']['command'].append('--another-trial'))
        second = self.build(CANDIDATE, scratch=True)
        self.assertTrue(second['ok'])
        self.assertEqual(len(second['steps']), 1)
        self.git('restore', 'project/' + CANDIDATE + '.json')
        with self.assertRaises(v1.Error) as refused:
            self.client.check_trials(CANDIDATE, control=CONTROL)
        self.assertEqual(refused.exception.code, 'ambiguous')
        self.assertIn(self.candidate, refused.exception.references)
        self.assertEqual(len(refused.exception.references), 2)
        selected = self.client.check_trials(review=original['review'])
        self.assertEqual(selected['trials'], original['trials'])

    def test_write_only_matched_receipt_without_clobbering_a_destination(self):
        dest = self.root / 'receipt.json'
        args = ['check-trials', self.folder, self.candidate, '--control', self.control, '--receipt', dest]
        self.assertEqual(run(*args).returncode, 1)
        self.assertFalse(dest.exists())
        self.assertEqual(run(*args, '--build', stdin='n\n').returncode, 1)
        self.assertFalse(dest.exists())
        dest.write_text('private')
        self.assertEqual(run(*args, '--build', '--yes').returncode, 2)
        self.assertEqual(dest.read_text(), 'private')
        self.assertEqual(len(self.runs()), 2)
        dest.unlink()
        made = run(*args, '--build', '--yes')
        self.assertEqual(made.returncode, 0, made.stderr)
        self.assertEqual(json.loads(dest.read_text()), self.check()['receipt'])
        self.assertNotIn(str(self.root), dest.read_text())
        self.assertEqual(self.client.resume(dest.read_text())['state'], 'matched')
        self.assertEqual(len(self.runs()), 4)

    def test_receipt_cannot_break_the_next_import(self):
        args = ['check-trials', self.folder, self.candidate, '--control', self.control, '--build', '--yes', '--receipt']
        alias = self.root / 'alias'
        alias.symlink_to(self.folder, target_is_directory=True)
        for path in (self.folder / 'receipt.json', self.folder / 'steps' / 'extra.json', alias / 'receipt.json'):
            refused = run(*args, path)
            self.assertEqual(refused.returncode, 2, refused.stderr)
            self.assertIn('notes/', refused.stderr)
            self.assertFalse(path.exists())
            self.assertEqual(len(self.runs()), 2)
        notes = self.folder / 'notes'
        notes.mkdir(exist_ok=True)
        receipt = notes / 'receipt.json'
        made = run(*args, receipt)
        self.assertEqual(made.returncode, 0, made.stderr)
        self.assertEqual(run('check', self.folder).returncode, 0)
        self.assertEqual(self.client.resume(receipt.read_text())['state'], 'matched')

    def test_rounded_scratch_settings_cannot_be_cited_even_after_replacement(self):
        path = self.folder / (CANDIDATE + '.json')
        saved = json.loads(path.read_text())
        saved['run']['settings'] = {'weight': 'VALUE'}
        saved['run']['command'].append('{settings}')
        path.write_text(json.dumps(saved).replace('"VALUE"', '0.123456789123456789'))
        self.commit('Bind the working trial to the original decimal.')
        trial = self.build(CANDIDATE, scratch=True)['steps'][0]['run_id']
        self.assertEqual(self.client.check_trials(trial)['state'], 'needs-build')
        with self.opened() as project:
            project._execute("""UPDATE {schema}.runs SET settings = %s WHERE id = %s""",
                             ('{"weight": 0.12345678912345678}', trial))
        for displaced in (False, True):
            if displaced:
                self.assertTrue(self.build(CANDIDATE)['ok'])
                self.assertNotEqual(self.products(CANDIDATE)[0]['run_id'], trial)
            with self.subTest(displaced=displaced):
                with self.assertRaises(v1.Error) as refused:
                    self.client.check_trials(trial, cite_trials=True)
                self.assertEqual(refused.exception.code, 'stale')

    def test_existing_committed_control_is_reused_once(self):
        self.assertEqual(run('build', self.folder, CONTROL, '--recover', '--yes').returncode, 0)
        control = self.products(CONTROL)[0]['run_id']
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads, \
                patch.object(builds, '_same_execution', wraps=builds._same_execution) as definitions:
            checked = self.client.check_trials(self.candidate, control=control)
            self.assertEqual((reads.call_count, definitions.call_count), (2, 2))
        self.assertFalse(checked['trials'][1]['scratch'])
        self.assertEqual(checked['plan']['counts']['build'], 1)
        self.assertEqual(run('check-trials', self.folder, self.candidate, '--control', control,
                             '--build', '--yes').returncode, 0)
        checked = self.client.check_trials(self.candidate, control=control)
        self.assertEqual(checked['receipt']['runs'][CONTROL]['run'], control)
        cited = self.client.check_trials(self.candidate, control=control, cite_trials=True)['receipt']
        self.assertEqual(cited['runs'][CONTROL], checked['receipt']['runs'][CONTROL])
        self.assertEqual(cited['runs'][CANDIDATE]['trial']['run'], self.candidate)
        row = next(r for r in checked['files'] if r['target'] == CONTROL)
        self.assertEqual(row['original'], dict(run=control, source='git', commit=row['commit'], path=row['path']))
        self.assertEqual(len(self.runs()), 4)

    def test_review_needs_request_permission_and_the_same_inputs(self):
        plan = self.check()['plan']
        with self.assertRaises(v1.Error) as refused:
            self.client.submit(plan, key='f' * 32)
        self.assertEqual(refused.exception.code, 'forbidden')
        self.write_code('hold.py', 'raise AssertionError("source changed")')
        self.commit('Edit after the trial review.')
        with v1.Project(self.folder, request=True) as agent, self.assertRaises(v1.Error) as stale:
            agent.submit(plan, key='d' * 32)
        self.assertEqual(stale.exception.code, 'stale')
        self.assertEqual(len(self.runs()), 2)

    def test_changed_score_does_not_yield_a_receipt_or_repeat_the_build(self):
        args = ['check-trials', self.folder, self.candidate]
        self.assertIn('control', ' '.join(self.client.check_trials(self.candidate)['notes']))
        dest = self.root / 'mismatch.json'
        changed = run(*args, '--build', '--yes', '--env', 'SCORE=other', '--receipt', dest)
        self.assertFalse(dest.exists())
        self.assertEqual(changed.returncode, 1, changed.stderr)
        result = run(*args, '--json')
        self.assertEqual(result.returncode, 1)
        checked = json.loads(result.stdout)
        self.assertEqual(checked['state'], 'different')
        different, = [item for item in checked['files'] if item['state'] == 'different']
        self.assertIn('different steps/gpu-two', changed.stdout)
        self.assertIn('Expected SHA-256 ' + different['expected'], changed.stdout)
        self.assertIn('Local SHA-256 ' + different['sha256'], changed.stdout)
        self.assertIsNone(checked['receipt'])
        self.assertEqual([r['name'] for r in checked['files'] if r['expected'] != r['sha256']], ['score'])
        self.assertEqual([r['name'] for r in checked['files'] if r['state'] == 'different'], ['score'])
        self.assertEqual(run(*args, '--build', '--yes').returncode, 1)
        self.assertEqual(len(self.runs()), 3)

    def test_reject_missing_control_changed_definition_and_non_trial(self):
        with self.assertRaises(v1.Error):
            self.client.check_trials(self.candidate, control='00000000')
        with self.assertRaises(v1.Error):
            self.client.check_trials(self.candidate, control=self.candidate[:8])
        self.edit(CANDIDATE, lambda doc: doc['run']['command'].append('--different'))
        with self.assertRaisesRegex(v1.Error, 'commit'):
            self.check()
        self.commit('Change the invocation.')
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.check()
        self.assertEqual(len(self.runs()), 2)
        self.assertEqual(run('build', self.folder, CONTROL, '--recover', '--yes').returncode, 0)
        with self.assertRaisesRegex(v1.Error, 'working'):
            self.client.check_trials(self.products(CONTROL)[0]['run_id'])

    def test_reject_damaged_original_before_and_after_displacement(self):
        original = Path(self.products(CANDIDATE)[0]['directory'], 'score.txt')
        original.write_text('other')
        with self.assertRaisesRegex(v1.Error, 'original'):
            self.check()
        original.write_text('exact')
        self.assertEqual(run('build', self.folder, CANDIDATE, '--recover', '--yes').returncode, 0)
        original.unlink()
        original.symlink_to(Path(self.products(CANDIDATE)[0]['directory'], 'score.txt'))
        with self.assertRaisesRegex(v1.Error, 'original'):
            self.check()

    def test_failed_committed_build_retries_the_same_trial_after_fix(self):
        self.write_code('hold.py', 'raise SystemExit(1)\n')
        self.commit('Break the new source.')
        args = ['check-trials', self.folder, self.candidate, '--build', '--yes']
        self.assertEqual(run(*args).returncode, 1)
        self.assertEqual(self.client.check_trials(self.candidate)['state'], 'needs-build')
        self.git('restore', '--source', 'HEAD~1', 'code/hold.py')
        self.commit('Restore the working source.')
        self.assertEqual(run(*args).returncode, 0)
        self.assertEqual(self.client.check_trials(self.candidate)['state'], 'matched')
        self.assertEqual(len(self.runs()), 4)
