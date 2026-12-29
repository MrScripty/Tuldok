"""Two explicit validation selections must keep separate evidence and one source of truth."""
import json
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_assessment import policy
from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import case_notes, integrity, replay, run_lineage, snapshot, store, v1

STEP, CONTROL, SCORE = 'steps/gpu-one', 'steps/gpu-two', 'benchmarks/score'
STUDY = dict(question='Did the output repeat?', outcome='Check both.', evidence='Compare reports.',
             limitation='Only validation.', next_experiment='Try another sample.')


class PairedHistory(BuildCase):
    def setUp(self):
        super().setUp()
        self.client = self.enterContext(v1.Project(self.folder))

    def save(self, *targets, count_above=()):
        note = self.folder / 'notes/validation-case.md'
        note.parent.mkdir(exist_ok=True)
        note.write_text(self.client.handoff(list(targets), study=STUDY, count_above=count_above))
        self.key = self.client.saved_case()['study']['checksum']

    def pair(self, first, second):
        return self.client.saved_case(check=self.key, from_plans=first, against_plans=second)

    def test_receipt_shows_one_selected_result_feeding_the_other(self):
        self.write_code('hold.py', '''import pathlib, sys
source = pathlib.Path(sys.argv[3]).read_bytes() if len(sys.argv) > 3 else b"original"
pathlib.Path(sys.argv[2], 'times.json').write_bytes(source)
''')

        def consume(doc):
            doc['run']['inputs'] = {'parent': {'from': STEP, 'output': 'times'}}
            doc['run']['command'].append('{inputs.parent}')

        self.edit(CONTROL, consume)
        self.commit('Add a diagnostic on the original output.')
        self.assertTrue(self.build(CONTROL)['ok'])
        self.save(STEP, CONTROL)
        before = self.runs()
        brief = self.client.saved_case(check=self.key, receipt_only=True)['receipt']
        self.assertEqual(brief['shared_inputs'], dict(state='shared', count=1, selected_sources=1))
        checked = self.client.saved_case(check=self.key, expected_report_sha256=brief['report_sha256'])
        comparison = checked['study']['comparison']
        self.assertEqual(comparison['state'], 'matched')
        source, = comparison['shared_inputs']['shared']
        ids = {item['target']: item['run'] for item in comparison['files']}
        self.assertEqual(source, dict(run=ids[STEP], reference=STEP, selected=True,
                                      consumers=[dict(run=ids[CONTROL], depth=1)]))
        text = run('resume', self.folder, self.folder / 'notes/validation-case.md')
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('Selected result used as input · ' + STEP, text.stdout)
        self.assertEqual(self.runs(), before)

    def steps(self):
        self.write_code('hold.py', """import os, pathlib, sys
pathlib.Path(sys.argv[2], 'times.json').write_text(os.environ.get('VALUE', 'original'))
""")
        self.commit('Record optional sample.')
        first = self.build(STEP)['plan_id']
        control = self.build(CONTROL)['plan_id']
        self.save(STEP, CONTROL)
        return first, control

    def repeat(self, value):
        path = Path(self.products(STEP)[0]['directory'], 'times.json')
        original = path.read_bytes()
        path.unlink()
        made = self.build(STEP, extra_env={'VALUE': value})
        self.assertTrue(made['ok'], made)
        path.write_bytes(original)
        return made['plan_id']

    def test_agreement_is_separate_from_receipt_and_unchanged_controls_are_checked_once(self):
        cited, control = self.steps()
        one = self.repeat('changed')
        two = self.repeat('changed')
        before = self.runs(), self.products()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads, \
                patch.object(snapshot, 'proposed', wraps=snapshot.proposed) as source, \
                patch.object(snapshot, 'files_at', wraps=snapshot.files_at) as manifests, \
                patch.object(run_lineage, '_read_missing') as history:
            report = self.pair([one, control], [two, control])
        history.assert_not_called()
        source.assert_called_once()
        manifests.assert_called_once()
        self.assertEqual(reads.call_count, 3)
        pair = report['study']['pair']
        self.assertTrue(pair['agree'])
        self.assertEqual([pair[k]['state'] for k in ('first', 'second')], ['different', 'different'])
        step, unchanged = pair['files']
        self.assertEqual(step['first']['producer'], 'different-run')
        self.assertEqual(step['second']['producer'], 'different-run')
        self.assertEqual(unchanged['first'], unchanged['second'])
        self.assertEqual(unchanged['first']['producer'], 'cited-run')
        self.assertNotIn(str(self.root), json.dumps(pair))
        self.assertNotIn('review', pair['first'])
        self.assertEqual(len(pair['inputs']), 1)
        self.assertEqual(pair['inputs'][0]['state'], 'no-input-runs')
        different = self.pair([cited, control], [one, control])
        self.assertFalse(different['study']['pair']['agree'])
        cmd = ['saved-case', self.folder, '--check', self.key]
        args = ['--from-plan', cited, '--from-plan', control, '--against-plan', one, '--against-plan', control]
        self.assertEqual(json.loads(run(*cmd, *args).stdout), different)
        shown = run(*cmd, *args, '--text')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Selections differ', shown.stdout)
        self.assertIn('cited-run', shown.stdout)
        self.assertIn('different-run', shown.stdout)
        self.assertIn('same run', shown.stdout)
        self.assertIn(cited, run(*cmd, '--history', '--text').stdout)
        self.assertEqual(before, (self.runs(), self.products()))

    def test_pending_producers_do_not_count_as_checked_files(self):
        self.steps()
        choice = dict(check=self.key, receipt_only=True)
        self.assertNotIn('pending_producers', self.client.saved_case(**choice)['receipt'])
        Path(self.products(CONTROL)[0]['directory'], 'times.json').unlink()
        with patch('tuldok_project.builds.build_history', side_effect=AssertionError):
            pending = self.client.saved_case(**choice)['receipt']
        self.assertEqual(pending['pending_producers'], {'cited-run': 1})
        self.assertEqual((pending['producers'], pending['file_count']), ({}, 0))
        self.assertEqual(pending['coverage']['validation'], 'unchecked')
        self.assertFalse(pending['receipt_check']['all_files_matched'])
        self.repeat('original')
        with self.assertRaisesRegex(v1.Error, 'report changed'):
            self.client.saved_case(check=self.key, expected_report_sha256=pending['report_sha256'])
        current = self.client.saved_case(**choice)['receipt']
        self.assertEqual(current['pending_producers'], {'different-run': 1})
        report = self.client.saved_case(check=self.key, expected_report_sha256=current['report_sha256'])
        comparison = report['study']['comparison']
        self.assertEqual((comparison['state'], comparison['files']), ('needs-build', []))
        product, = self.products(STEP)
        self.assertEqual(comparison['pending_producers'], {
            STEP: dict(run=product['run_id'], commit=product['commit'], producer='different-run')})
        Path(product['directory'], 'times.json').write_text('broken')
        self.assertEqual(self.client.saved_case(**choice)['receipt']['pending_producers'], {})

    def test_partial_study_refuses_conflicting_commit_for_available_product(self):
        self.steps()
        saved = self.client.evidence([STEP, CONTROL])
        saved['runs'][STEP]['commit'] = '0' * 40
        entry = case_notes._entry(saved, STUDY)
        note = self.folder / 'notes/validation-case.md'
        note.write_text(replay.block(case_notes.STUDY_FENCE, entry) + replay.block(replay.FENCE, saved))
        Path(self.products(CONTROL)[0]['directory'], 'times.json').unlink()
        with self.assertRaisesRegex(v1.Error, 'different commit'):
            self.client.saved_case(check=entry['checksum'], receipt_only=True)

    def test_pending_benchmark_keeps_only_built_subjects_and_omits_upstream_inputs(self):
        self.build_all()
        self.save(SCORE)
        first, second = self.products(SCORE)
        output = next(iter(first['outputs'].values()))
        Path(first['directory'], output['path']).unlink()
        result = self.client.saved_case(check=self.key)['study']['comparison']
        self.assertEqual(result['files'], [])
        self.assertEqual(result['pending_producers'], {
            SCORE + '#' + second['subject']: dict(run=second['run_id'], commit=second['commit'], producer='cited-run')})

    def test_matching_files_from_other_runs_still_change_the_receipt(self):
        cited, control = self.steps()
        choice = dict(check=self.key, receipt_only=True)
        before = self.client.saved_case(**choice)['receipt']
        second = self.repeat('original')
        self.assertNotEqual(cited, second)
        after = self.client.saved_case(**choice)['receipt']
        self.assertEqual(before['files_state'], 'matched')
        self.assertEqual(after['files_state'], 'matched')
        self.assertEqual(after['different_files'], 0)
        self.assertEqual(after['producers'], {'cited-run': 1, 'different-run': 1})
        self.assertNotEqual(before['report_sha256'], after['report_sha256'])
        with self.assertRaisesRegex(v1.Error, 'report changed'):
            self.client.saved_case(check=self.key, expected_report_sha256=before['report_sha256'])

    def test_selection_and_authority_refusals(self):
        first, control = self.steps()
        second = self.repeat('changed')
        args = dict(check=self.key, from_plans=[first, control], against_plans=[second, control])
        with self.assertRaises(store.ProjectError) as refused:
            self.client._service.call('saved_case', args, dict(kind='agent', scopes=[]))
        self.assertEqual(refused.exception.code, 'forbidden')
        for option in [dict(check='c'*64), dict(history=True), dict(view=True), dict(followup=1),
                       dict(from_plans=None), dict(against_plans=[]), dict(against_plans=[control, first]),
                       dict(against_plans=[second]), dict(against_plans=['e'*32]), dict(against_plans=[second, second])]:
            with self.subTest(option=option), self.assertRaises(v1.Error):
                self.client.saved_case(**{**args, **option})
        Path(self.products(STEP)[0]['directory'], 'times.json').write_bytes(b'damaged')
        with self.assertRaisesRegex(v1.Error, 'Second selection.*historical'):
            self.client.saved_case(**args)
        valid = self.client.saved_case(check=self.key, from_plans=[first, control])
        self.assertEqual(valid['study']['comparison']['state'], 'matched')
        self.write_code('hold.py', (self.code / 'hold.py').read_text() + '\n# changed\n')
        self.commit('Change the declared code.')
        with self.assertRaisesRegex(v1.Error, 'First selection.*historical'):
            self.client.saved_case(**args)

    def test_benchmark_measurements_are_isolated(self):
        self.edit(SCORE, lambda d: d.update(assessment=policy()))
        score = (self.code / 'score.py').read_text().replace('time.perf_counter() - started', '0.1')
        self.write_code('score.py', score.replace('abs(number - constant)',
                                                  "1000. if os.getenv('MISS') else abs(number - constant)"))
        self.commit('Assess both subjects.')
        first = self.build_all()['plan_id']
        self.save(SCORE, count_above=[dict(benchmark='score', subject='zero', metric='error', above=1)])
        files = []
        for product in self.products(SCORE):
            for output in product['outputs'].values():
                path = Path(product['directory'], output['path'])
                files.append((path, path.read_bytes()))
                path.unlink()
        second = self.build(SCORE, extra_env={'MISS': '1'})['plan_id']
        for path, data in files:
            path.write_bytes(data)
        pair = self.pair([first], [second])['study']['pair']
        self.assertFalse(pair['agree'])
        self.assertNotEqual(pair['first']['assessments'], pair['second']['assessments'])
        self.assertEqual(pair['first']['count_checks'][0]['state'], 'matched')
        self.assertEqual(pair['second']['count_checks'][0]['state'], 'unchecked')
        text = run('saved-case', self.folder, '--check', self.key, '--from-plan', first, '--against-plan', second,
                   '--text')
        self.assertIn('Count matched', text.stdout)
        self.assertIn('Count unchecked', text.stdout)
        for key, plan in [('first', first), ('second', second)]:
            single = self.client.saved_case(check=self.key, from_plans=[plan])['study']['comparison']
            self.assertEqual(pair[key]['assessments'], single['assessments'])
            self.assertEqual(pair[key]['count_checks'], single['count_checks'])
            args = dict(check=self.key, from_plans=[plan])
            receipt = self.client.saved_case(**args, receipt_only=True)['receipt']
            self.assertEqual(receipt['from_plans'], [plan])
            self.assertEqual(receipt['files_state'], single['state'])
            self.assertEqual(receipt['count_checks'], {single['count_checks'][0]['state']: 1})
            self.assertEqual(receipt['shared_inputs']['state'], single['shared_inputs']['state'])
            if key == 'second':
                self.assertGreater(receipt['different_files'], 0)
                self.assertGreater(receipt['objectives']['missed'], 0)
                self.assertGreater(receipt['producers']['different-run'], 0)
                self.assertTrue(receipt['input_history'])
                text = run('saved-case', self.folder, '--check', self.key, '--from-plan', plan, '--text')
                self.assertEqual(text.returncode, 0, text.stderr)
                self.assertIn('observations', text.stdout)
                self.assertIn('Objectives ·', text.stdout)
                self.assertIn('missed', text.stdout)
                self.assertIn('Recorded counts · unchecked', text.stdout)
                self.assertNotIn('All validation files match', text.stdout)
            expanded = self.client.saved_case(**args, expected_report_sha256=receipt['report_sha256'])
            self.assertEqual(expanded['study']['comparison'], single)
        self.assertEqual(len(pair['first']['assessments']), 1)
        self.assertIn('observations', [f['comparison'] for f in pair['files']])
        self.assertTrue(any(row['state'] == 'shared' for row in pair['inputs']))

    def test_readable_check_separates_coverage_from_local_producers(self):
        first, control = self.steps()
        args = ['saved-case', self.folder, '--check', self.key]
        original = run(*args, '--text')
        self.assertEqual(original.returncode, 0, original.stderr)
        self.assertIn('original runs cited', original.stdout)
        self.assertIn('bytes 2', original.stdout)
        self.assertIn(self.client.saved_case(check=self.key, receipt_only=True)['receipt']['report_sha256'],
                      original.stdout)
        self.repeat('original')
        before = self.runs(), self.products()
        mixed = run(*args, '--text')
        self.assertIn('1 cited and 1 different', mixed.stdout)
        self.assertIn('All validation files match', mixed.stdout)
        plans = run(*args, '--from-plan', first, '--from-plan', control, '--text')
        self.assertIn('original runs cited', plans.stdout)
        self.assertIn(first, plans.stdout)
        self.assertEqual(self.runs(), before[0])
        self.assertEqual(self.products(), before[1])
        for wrong in (['--view'], ['--offset', '0'], ['--followup', '1']):
            result = run(*args, '--text', *wrong)
            self.assertEqual((result.returncode, result.stdout), (2, ''))
        named = self.folder / 'notes' / 'repeat.md'
        (named.parent / 'validation-case.md').rename(named)
        Path(self.products(CONTROL)[0]['directory'], 'times.json').unlink()
        pending = run(*args, '--note', named.name, '--text')
        self.assertEqual(pending.returncode, 0, pending.stderr)
        self.assertIn('all files unchecked', pending.stdout)
        self.assertNotIn('All validation files match', pending.stdout)
        self.assertNotIn(str(self.root), pending.stdout)
        stale = run(*args[:-1], '0'*64, '--note', named.name, '--text')
        self.assertNotEqual(stale.returncode, 0)
        self.assertEqual(stale.stdout, '')
