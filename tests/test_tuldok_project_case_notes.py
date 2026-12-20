"""Research decisions must survive changing run IDs without becoming a second source of evidence."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import shlex
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, case_notes, folder, integrity, replay, snapshot, store, v1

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

    study = dict(question='Better?', outcome='One loss.', evidence='Review the control.',
                 limitation='Two cases.', next_experiment='Check a new sample.')
    view = dict(target='gpu-two', output='times', outcome='regressed',
                compare=dict(target='gpu-one', output='times', key='id', truth='label',
                             prediction='new', baseline='old'))

    def test_exploratory_rows_use_the_verified_replay_file(self):
        c = self.client
        receipt = c.handoff([SELECTED], study=self.study)
        rules = [dict(column='old', different_from='new'), dict(column='id', value='01')]
        page = c.table(self.run_id, 'times', where=rules)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
            result = c.resume(receipt, table=dict(target=SELECTED, output='times', where=rules))
            read.assert_called_once()
        self.assertEqual(result['state'], 'matched')
        self.assertEqual(result['table'], page)
        self.assertEqual(page['rows'], [['01', 'private', 'private', 'changed']])
        path = self.temporary / 'rows.md'
        path.write_text(receipt)
        args = ['resume', self.folder, path, '--table', SELECTED, 'times', '--json',
                '--where', 'id', '01', '--different', 'old', 'new']
        self.assertEqual(json.loads(run(*args).stdout)['table'], page)
        self.assertNotEqual(run(*args, '--case', '01').returncode, 0)
        with self.assertRaises(v1.Error):
            c.table(self.run_id, 'times', where=rules, review=True, columns=['id'])
        with self.assertRaises(v1.Error):
            c.resume(receipt, table=dict(self.view, where=rules))

    def test_one_case_cites_two_separately_checkable_studies(self):
        notes = self.folder / 'notes'
        notes.mkdir(exist_ok=True)
        c = self.client
        first = notes / 'paired.md'
        second = notes / 'explanation.md'
        first.write_text(c.handoff([SELECTED, CONTROL], study=dict(self.study, view=self.view)))
        second.write_text(c.handoff([SELECTED], study=dict(self.study, question='Why?')))
        self.commit('Keep two distinct reports.')
        pins = [dict(note=p.name, check=c.saved_case(note=p.name)['study']['checksum']) for p in (first, second)]
        original = c.case_note(**self.args)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
            text = c.case_note(**self.args, studies=pins)
            self.assertEqual(read.call_count, 2)
        self.assertNotIn('Why?', text)
        self.assertNotIn('private,changed', text)
        self.assertEqual(c.case_note(**self.args), original)
        cli = run('case-note', self.folder, self.run_id, 'times', '--compare', self.compare['run'], 'times',
                  'id', 'label', 'new', 'old', '--case', '01', '--reasoning', PROSE['reasoning'],
                  '--limitation', PROSE['limitation'], '--next-experiment', PROSE['next_experiment'],
                  '--cite-study', first.name, pins[0]['check'], '--cite-study', second.name, pins[1]['check'])
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(cli.stdout, text)
        decision = notes / 'validation-case.md'
        decision.write_text(text)
        self.commit('Record the decision.')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
            case = c.open_case_note(text)
            self.assertEqual(read.call_count, 2)
        refs = case['selection']['studies']
        self.assertEqual(refs, [dict(pins[0], view=True), pins[1]])
        self.assertEqual(case['observation'], c.open_case_note(original)['observation'])
        self.assertEqual(case['followups'], [])
        self.assertEqual(c.saved_case(**refs[0])['study']['comparison']['table']['rows'], case['page']['rows'])
        self.assertEqual(c.saved_case(**refs[1])['study']['question'], 'Why?')
        summary = run('saved-case', self.folder, '--summary', database=False)
        self.assertEqual(summary.returncode, 0, summary.stderr)
        for ref in refs:
            self.assertIn(ref['check'], summary.stdout)
        self.assertEqual(v1.read_receipt(self.folder, decision)['studies'], refs)
        self.assertFalse(v1.preview(self.folder)['incomplete'])
        with self.assertRaises(v1.Error):
            c.open_case_note(text.replace('paired.md', 'wrong.md'))
        newer = c.case_followup(text, **{k: v for k, v in self.study.items() if k != 'question'})
        self.assertEqual(c.open_case_note(newer)['selection']['studies'], refs)
        second.write_text(first.read_text())
        with self.assertRaises(v1.Error) as error:
            c.saved_case(**refs[1])
        self.assertEqual(error.exception.code, 'stale')
        with self.assertRaisesRegex(ValueError, 'outstanding changes'):
            v1.preview(self.folder)
        self.commit('Replace the explanation.')
        with self.assertRaises(v1.Error) as error:
            c.case_note(**self.args, studies=pins)
        self.assertEqual(error.exception.code, 'stale')
        preview = v1.preview(self.folder)
        self.assertTrue(preview['incomplete'])
        self.assertIn('explanation.md', ' '.join(preview['warnings']))
        second.unlink()
        self.commit('Remove one citation.')
        self.assertTrue(v1.preview(self.folder)['incomplete'])
        self.assertEqual(c.open_case_note(text)['state'], 'matched')
        self.assertEqual(c.saved_case(**refs[0])['study']['comparison']['state'], 'matched')
        with self.assertRaises(v1.Error) as error:
            c.case_note(**self.args, studies=pins)
        self.assertEqual(error.exception.code, 'not-found')

    def test_case_study_refusals(self):
        notes = self.folder / 'notes'
        notes.mkdir(exist_ok=True)
        (notes / 'case.md').write_text(self.client.case_note(**self.args))
        (notes / 'link.md').symlink_to(notes / 'case.md')
        self.commit('Include a decision and a symlink.')
        pin = dict(note='case.md', check='a' * 64)
        for pins in ([], [pin], [pin, pin], [pin, dict(pin, check='b' * 64)], [dict(pin, note='link.md')],
                     [dict(pin, note='../case.md')], [dict(pin, check='bad')], [dict(pin, include_handoff=True)]):
            with self.subTest(pins=pins), self.assertRaises(v1.Error):
                self.client.case_note(**self.args, studies=pins)

    def test_qualified_steps_select_visible_products_and_keep_review_and_case_ids(self):
        control = dict(self.compare, run=CONTROL)
        exact = self.client.table(self.run_id, 'times', compare=self.compare, review=True)
        by_step = self.client.table(SELECTED, 'times', compare=control, review=True)
        self.assertEqual(by_step, exact)
        named = dict(self.args, run=SELECTED, compare=control)
        self.assertEqual(self.client.case_note(**named), self.client.case_note(**self.args))
        for bad in ('steps/missing', 'gpu-two', 'datasets/gpu-two'):
            with self.subTest(bad=bad), self.assertRaises(v1.Error) as error:
                self.client.table(bad, 'times')
            self.assertEqual(error.exception.code, 'not-found')
        with self.opened() as project:
            project.remove_definition(CONTROL)
        with self.assertRaisesRegex(v1.Error, 'No current product'):
            self.client.table(SELECTED, 'times', compare=control)
        self.assertEqual(self.client.table(self.compare['run'], 'times')['source']['run'], self.compare['run'])
        with self.opened() as project:
            project.revert_definition(CONTROL)
        self.assertEqual(self.client.table(SELECTED, 'times', compare=control, review=True), exact)

    def test_failed_replacement_preserves_visible_product_but_cannot_certify_it(self):
        self.write_code('hold.py', 'raise SystemExit(1)\n')
        self.commit('Try a failing replacement.')
        self.assertFalse(self.build(SELECTED)['ok'])
        self.assertEqual(self.runs(SELECTED)[0]['state'], 'failed')
        page = self.client.table(SELECTED, 'times')
        self.assertEqual(page['source']['run'], self.run_id)
        self.assertTrue(page['exploratory'])
        with self.assertRaises(v1.Error) as refused:
            self.client.table(SELECTED, 'times', columns=['id'], review=True)
        self.assertEqual(refused.exception.code, 'not-ready')

    def test_historical_view_keeps_displaced_outputs_distinct_from_current_files(self):
        plans = [self.runs(SELECTED)[0]['plan_id']]
        text = self.client.handoff([SELECTED, CONTROL], study=dict(self.study, view=self.view))
        original = self.client.resume(text, table={'saved': True})['table']
        self.write_code('hold.py', (self.code / 'hold.py').read_text().replace('changed', 'private'))
        self.commit('Change the prediction and rebuild both steps.')
        self.assertTrue(self.build(SELECTED, CONTROL)['ok'])
        now = self.client.table(SELECTED, 'times')['source']
        self.assertEqual(now['run'], self.products(SELECTED)[0]['run_id'])
        self.assertNotEqual(now['run'], self.run_id)
        earlier = self.client.table(self.run_id[:12], 'times')['source']
        self.assertEqual(earlier['run'], self.run_id)
        self.assertFalse(earlier['current'])
        self.git('checkout', '--detach', 'HEAD~1')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            result = self.client.resume(text, table={'saved': True}, from_plans=plans)
            self.assertEqual(reads.call_count, 2)
        self.assertEqual(result['table']['rows'], original['rows'])
        for field in ('source', 'baseline'):
            self.assertEqual(result['table'][field]['run'], original[field]['run'])
            self.assertFalse(result['table'][field]['current'])
        self.assertEqual(self.client.resume(text)['state'], 'needs-build')
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        key = self.client.saved_case()['study']['checksum']
        cmd = ['saved-case', self.folder, '--check', key]
        with patch.object(integrity, 'verified_files', side_effect=AssertionError), \
                patch.object(builds, 'status', side_effect=AssertionError):
            listing = self.client.saved_case(check=key, history=True)
        self.assertEqual(json.loads(run(*cmd, '--history').stdout), listing)
        self.assertNotEqual(run('saved-case', self.folder, '--history', database=False).returncode, 0)
        with self.assertRaises(store.ProjectError) as refused:
            self.client._service.call('saved_case', dict(check=key, history=True), dict(kind='agent', scopes=[]))
        self.assertEqual(refused.exception.code, 'forbidden')
        self.assertEqual(listing['validation'], [SELECTED, CONTROL])
        current, prior = listing['history']
        self.assertEqual(prior['plan_id'], plans[0])
        self.assertEqual({r['reference'] for r in prior['runs']}, {SELECTED, CONTROL})
        self.assertTrue(all(r['current'] for r in current['runs']))
        self.assertFalse(any(r['current'] for r in prior['runs']))
        self.assertEqual({r['producer'] for r in prior['runs']}, {'cited-run'})
        self.assertEqual({r['producer'] for r in current['runs']}, {'different-run'})
        self.assertEqual({f['producer'] for f in result['files']}, {'cited-run'})
        self.assertNotEqual(current['commit'], prior['commit'])
        self.assertLess(prior['finished_at'], current['finished_at'])
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            verified = self.client.saved_case(check=key, from_plans=plans, view=True)
            self.assertEqual(reads.call_count, 2)
        self.assertEqual(json.loads(run(*cmd, '--view', '--from-plan', plans[0]).stdout), verified)
        self.assertEqual(verified['study']['comparison'], {k: v for k, v in result.items() if k != 'study'})
        self.assertNotIn('review', verified['study']['comparison']['plan'])
        self.assertEqual(self.client.saved_case(check=key)['study']['comparison']['state'], 'needs-build')
        for options in [dict(history=True), dict(from_plans=plans), dict(check=key, history=True, view=True),
                        dict(check=key, history=True, from_plans=plans), dict(check=key, from_plans=[]),
                        dict(check=key, from_plans=[current['plan_id']]), dict(check=key, from_plans=plans, followup=1)]:
            with self.subTest(options=options), self.assertRaises(v1.Error):
                self.client.saved_case(**options)
        for option in [dict(history=True), dict(from_plans=plans)]:
            with self.assertRaisesRegex(v1.Error, 'changed'):
                self.client.saved_case(check='a'*64, **option)

    def test_history_never_labels_an_inconsistent_receipt_as_the_local_producer(self):
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        saved = self.client.evidence([SELECTED])
        saved['runs'][SELECTED]['commit'] = '0' * 40
        for issue in ['commit-conflict', 'no-citation']:
            if issue == 'no-citation':
                saved['runs'].clear()
            entry = case_notes._entry(saved, self.study)
            path.write_text(replay.block(case_notes.STUDY_FENCE, entry) + replay.block(replay.FENCE, saved))
            with patch.object(integrity, 'verified_files', side_effect=AssertionError):
                plan, = self.client.saved_case(check=entry['checksum'], history=True)['history']
            self.assertEqual(plan['runs'][0]['producer'], issue)
            for selected in [None, [plan['plan_id']]]:
                with self.subTest(issue=issue, selected=selected), self.assertRaises(v1.Error):
                    self.client.saved_case(check=entry['checksum'], from_plans=selected)

    def test_saved_history_lists_only_study_targets_and_requires_complete_coverage(self):
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(self.client.handoff([CONTROL], study=self.study))
        key = self.client.saved_case()['study']['checksum']
        plan, = self.client.saved_case(check=key, history=True)['history']
        self.assertEqual([row['reference'] for row in plan['runs']], [CONTROL])
        row, = plan['runs']
        cited = self.client.saved_case()['study']['cited_runs']
        self.assertEqual(cited, {CONTROL: dict(run=row['run'], commit=plan['commit'])})
        summary = run('saved-case', self.folder, '--summary', database=False).stdout
        self.assertIn(row['run'], summary)
        self.assertIn(plan['commit'], summary)
        self.assertNotIn(str(self.root), json.dumps(plan))
        with patch.object(builds, '_target_runs', return_value=[]):
            self.assertEqual(self.client.saved_case(check=key, history=True)['history'], [])
        for ref in [CONTROL, SELECTED]:
            Path(self.products(ref)[0]['directory'], 'cases.csv').write_bytes(b'damaged')
            self.assertTrue(self.build(ref)['ok'])
        path.write_text(self.client.handoff([CONTROL, SELECTED], study=self.study))
        key = self.client.saved_case()['study']['checksum']
        plans = [p['plan_id'] for p in self.client.saved_case(check=key, history=True)['history'][:2]]
        with self.assertRaises(v1.Error):
            self.client.saved_case(check=key, from_plans=plans[:1])
        match = self.client.saved_case(check=key, from_plans=plans)['study']['comparison']
        self.assertEqual(match['state'], 'matched')
        self.assertEqual(match['from_plans'], plans)
        self.assertNotIn('review', match['plan'])

    def test_transfer_paired_review_without_retyping_or_reading_products_twice(self):
        controls = dict(agreement=['old'])
        options = dict(compare=self.compare, outcome='regressed', controls=controls, review=True)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            page = self.client.table(self.run_id, 'times', **options)
            self.assertEqual(reads.call_count, 2)
        review = page.pop('review')
        self.assertEqual(review['validation'], [SELECTED, CONTROL])
        self.assertEqual(review['view']['outcome'], 'regressed')
        self.assertEqual(review['view']['controls'], controls)
        for secret in ['hidden', 'private', str(self.root), 'rows', 'directory']:
            self.assertNotIn(secret, json.dumps(review))
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            text = self.client.handoff(study=self.study, review=review)
            self.assertEqual(reads.call_count, 2)
        manual = self.client.handoff([SELECTED, CONTROL], study=dict(self.study, view=review['view']))
        self.assertEqual(text, manual)
        self.assertEqual(self.client.resume(text, table={'saved': True})['table'], page)
        path = self.temporary / 'choice.json'
        cmd = ['table', self.folder, self.run_id, 'times', '--compare', self.compare['run'], 'times',
               'id', 'label', 'new', 'old', '--outcome', 'regressed', '--controls', '-', '--save-review', path]
        result = run(*cmd, stdin=json.dumps(controls))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(page, review=review))
        self.assertEqual(json.loads(path.read_text()), review)
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertNotEqual(run(*cmd, stdin=json.dumps(controls)).returncode, 0)
        self.assertEqual(json.loads(path.read_text()), review)
        failed = self.temporary / 'absent' / 'choice.json'
        self.assertNotEqual(run(*cmd[:-1], failed, stdin=json.dumps(controls)).returncode, 0)
        self.assertFalse(failed.exists())
        draft = ['handoff', self.folder, '--review', path]
        for key, value in self.study.items():
            draft.extend(['--' + key.replace('_', '-'), value])
        self.assertEqual(run(*draft).stdout, text)
        self.assertNotEqual(run(*draft, '--view', path).returncode, 0)
        self.assertNotEqual(run(*draft, '--final', CONTROL).returncode, 0)

    def test_transfer_refuses_a_different_choice_or_replacement_producer(self):
        review = self.client.table(self.run_id, 'times', compare=self.compare, review=True)['review']
        for changed in [dict(review, project='0'*32), dict(review, checksum='0'*64),
                        dict(review, view=dict(review['view'], outcome='improved'))]:
            with self.assertRaises(v1.Error):
                self.client.handoff(study=self.study, review=changed)
        with self.assertRaises(v1.Error):
            self.client.handoff([CONTROL], study=self.study, review=review)
        with self.assertRaises(v1.Error):
            self.client.handoff(study=dict(self.study, view=self.view), review=review)
        for option in [dict(case='01'), dict(offset=1), dict(columns=['id']), dict(controls={'agreement': []})]:
            with self.assertRaises(v1.Error):
                self.client.table(self.run_id, 'times', compare=self.compare, review=True, **option)
        file = Path(self.products(SELECTED)[0]['directory'], 'cases.csv')
        original = file.read_bytes()
        file.write_bytes(b'damaged')
        with self.assertRaises(v1.Error):
            self.client.handoff(study=self.study, review=review)
        self.assertTrue(self.build(SELECTED)['ok'])
        now = self.products(SELECTED)[0]
        self.assertEqual(Path(now['directory'], 'cases.csv').read_bytes(), original)
        self.assertNotEqual(now['run_id'], self.run_id)
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.client.handoff(study=self.study, review=review)
        new = self.client.table(now['run_id'], 'times', compare=self.compare, review=True)['review']
        self.write_code('hold.py', (self.code / 'hold.py').read_text() + '\n# changed source\n')
        self.commit('Change the producing source.')
        with self.assertRaises(v1.Error):
            self.client.handoff(study=self.study, review=new)

    def test_separate_study_targets_its_own_summary_preview_and_build(self):
        path = self.folder / 'notes/correction.md'
        path.parent.mkdir(exist_ok=True)
        main = path.with_name('validation-case.md')
        main.write_text(self.client.handoff([CONTROL], study=self.study))
        before = v1.read_decision(self.folder)
        args = ['handoff', self.folder, '--validation', SELECTED, '--validation', CONTROL,
                '--note', path.name, '--view', '-']
        for key, value in self.study.items():
            args.extend(['--' + key.replace('_', '-'), value])
        text = self.client.handoff([SELECTED, CONTROL], study=dict(self.study, view=self.view), note=path.name)
        self.assertEqual(run(*args, stdin=json.dumps(self.view)).stdout, text)
        self.assertNotIn(main.name, text)
        self.assertIn(f' --note {path.name} --summary', text)
        commands = [shlex.split(line) for line in text.splitlines() if line.startswith('tu resume ')]
        self.assertEqual(len(commands), 2)
        for command in commands:
            self.assertEqual(command[3:5], [command[2] + '/notes/' + path.name, '--view'])
        self.assertIn('--build', commands[1])
        path.write_text(text)
        self.commit('Keep both questions.')
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            record = v1.read_decision(self.folder, note=path.name)
            self.assertEqual(record['path'], path.name)
            self.assertEqual(self.client.saved_case(note=path.name), record)
            self.assertEqual(v1.read_decision(self.folder), before)
        cli = ['saved-case', self.folder, '--note', path.name]
        preview = run(*cli, '--summary', database=False)
        self.assertIn('replace --view with --history', preview.stdout)
        self.assertEqual(shlex.split(preview.stdout.splitlines()[-1]),
                         ['tu', 'resume', str(self.folder), str(path), '--view'])
        checksum = record['study']['checksum']
        checked = self.client.saved_case(note=path.name, check=checksum, view=True)
        self.assertEqual(checked['path'], path.name)
        self.assertEqual(checked['study']['comparison']['state'], 'matched')
        check, = [shlex.split(line) for line in preview.stdout.splitlines() if line.startswith('tu saved-case ')]
        self.assertEqual(check, ['tu', 'saved-case', str(self.folder), '--note', path.name, '--check', checksum, '--view'])
        self.assertEqual(json.loads(run(*check[1:]).stdout), checked)
        path.write_text(main.read_text())
        stale = run(*check[1:])
        self.assertNotEqual(stale.returncode, 0)
        self.assertIn('changed', stale.stderr)
        path.write_text(text)
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.client.saved_case(note=path.name, check=before['study']['checksum'])

    def test_explicit_study_name_never_falls_back_or_enters_shell_syntax(self):
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(self.client.handoff([CONTROL], study=self.study))
        path.with_name('link.md').symlink_to(path)
        for name in ['missing.md', 'link.md']:
            with self.subTest(name=name), self.assertRaises(v1.Error):
                v1.read_decision(self.folder, note=name)
            self.assertNotEqual(run('saved-case', self.folder, '--note', name, database=False).returncode, 0)
        for name in ['../other.md', '/tmp/a.md', '$(id).md', 'a.md\n', '-a.md', 'no-suffix', 'a'*118+'.md']:
            with self.subTest(name=name), self.assertRaises(v1.Error):
                self.client.handoff([CONTROL], study=self.study, note=name)
            with self.assertRaises(v1.Error):
                v1.read_decision(self.folder, note=name)
        with self.assertRaises(v1.Error):
            self.client.handoff([CONTROL], note='ignored.md')

    def test_report_inspects_one_decision_or_receipt_once(self):
        text = self.client.case_note(**self.args)
        text = self.client.case_followup(text, outcome='One miss.', evidence='Reviewed.',
                                         limitation='One split.', next_experiment='Try more.')
        targets = [SELECTED, CONTROL]
        study = self.client.handoff(targets, study=dict(self.study, view=self.view))
        plain = self.client.evidence(targets)
        expected = self.client.open_case_note(text)
        for source in (text, study, plain, self.client.handoff(targets)):
            with self.subTest(case=source == text, study=source == study), \
                    patch.object(replay, 'read_handoff', wraps=replay.read_handoff) as parse, \
                    patch.object(replay, 'inspect_comparison', wraps=replay.inspect_comparison) as inspect, \
                    patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as files:
                report = self.client.resume(source, report=True)
                parse.assert_called_once()
                inspect.assert_called_once()
                self.assertEqual(files.call_count, 2)
                if source == text:
                    self.assertEqual(report['decision'], expected)
                    self.assertEqual(report['coverage']['final'], 'undeclared')
                else:
                    self.assertEqual(report, self.client.resume(source, table={'saved': 'if-present'}))
        self.assertEqual(self.client.resume(text, report=True, include_final=True)['decision'], expected)
        path = self.temporary / 'decision.md'
        path.write_text(text)
        self.assertEqual(json.loads(run('resume', self.folder, path, '--report', '--json').stdout)['decision'], expected)
        with self.assertRaises(v1.Error):
            self.client.resume(text, report=True, table={'saved': True})
        Path(self.products(CONTROL)[0]['directory'], 'cases.csv').unlink()
        missing = self.client.resume(text, report=True)
        self.assertEqual(missing['decision'], self.client.open_case_note(text))
        self.assertEqual(missing['decision']['rebuild'], missing['plan'])
        self.assertEqual(len(self.runs()), 2)

    def test_damaged_decisions_cannot_pass_as_reports(self):
        text = self.client.case_note(**self.args)
        study = self.client.handoff([SELECTED, CONTROL], study=dict(self.study, view=self.view))
        for invalid in (text.replace('One split.', 'Two splits.'), text.replace('tuldok-case-v1', 'tuldok-case-v2'),
                        study.replace('regressed', 'improved'), study.replace('tuldok-view-v1', 'tuldok-view-v2'),
                        text + replay.block(case_notes.STUDY_FENCE, {}), text + text):
            with self.subTest(length=len(invalid)), patch.object(replay, 'inspect_comparison') as inspect:
                for final in (True, False):
                    with self.assertRaises(v1.Error):
                        self.client.resume(invalid, report=True, include_final=final)
                inspect.assert_not_called()
        note, saved = case_notes.recorded(self.client._service.project_id, text)
        note['observation']['selected_errors'] += 1
        value = case_notes._entry(saved, {key: note[key] for key in ('selection', 'observation')})
        changed = replay.block(case_notes._FENCE, value) + replay.block(replay.FENCE, saved)
        for check in (self.client.open_case_note, lambda t: self.client.resume(t, report=True)):
            with self.assertRaisesRegex(v1.Error, 'disagrees'):
                check(changed)

    def test_optional_view_dispatches_once_after_parsing_the_original_document(self):
        optional = {'saved': 'if-present'}
        targets = [SELECTED, CONTROL]
        plain = self.client.evidence(targets)
        author = self.client.handoff(targets, study=self.study)
        selected = self.client.handoff(targets, study=dict(self.study, view=self.view))
        for text in (plain, self.client.handoff(targets), author, selected):
            with self.subTest(view=text == selected, study=text == author), \
                    patch.object(replay, 'read_handoff', wraps=replay.read_handoff) as parse, \
                    patch.object(replay, 'inspect_comparison', wraps=replay.inspect_comparison) as inspect, \
                    patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as files:
                result = self.client.resume(text, table=optional)
                parse.assert_called_once()
                inspect.assert_called_once()
                self.assertEqual(files.call_count, 2)
                self.assertEqual(result['state'], 'matched')
                self.assertEqual('study' in result, text in (author, selected))
                self.assertEqual('table' in result, text == selected)
        strict = self.client.resume(selected, table={'saved': True})
        self.assertEqual(result, strict)
        path = self.temporary / 'selected.md'
        path.write_text(selected)
        args = ['resume', self.folder, path, '--view-if-present']
        self.assertEqual(json.loads(run(*args, '--json').stdout)['table'], strict['table'])
        self.assertEqual(run(*args, '--view').returncode, 2)
        self.assertEqual(run(*args, '--table', 'gpu-one', 'times').returncode, 2)
        for text in (plain, author):
            with self.assertRaises(v1.Error):
                self.client.resume(text, table={'saved': True})
            with self.assertRaises(v1.Error):
                self.client.resume(text, table=dict(optional, offset=1))
        with patch.object(replay, 'inspect_comparison') as inspect:
            with self.assertRaises(v1.Error):
                self.client.resume(selected.replace('regressed', 'improved'), table=optional)
            inspect.assert_not_called()
        plain['runs'][CONTROL]['files']['times'] = '0' * 64
        self.assertEqual(self.client.resume(plain, table=optional)['state'], 'different')
        Path(self.products(CONTROL)[0]['directory'], 'cases.csv').unlink()
        pending = self.client.resume(selected, table=optional)
        self.assertEqual(pending['state'], 'needs-build')
        self.assertIsNone(pending['table'])

    def test_study_view_reuses_the_receipt_verification(self):
        study = dict(self.study, view=self.view)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            text = self.client.handoff([SELECTED, CONTROL], study=study, variables=['DATA'])
            self.assertEqual(reads.call_count, 2)
        self.assertNotIn('hidden', text)
        self.assertNotIn('"private"', text)
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        self.commit('Record the columns and filter without copying any examples.')
        found = v1.read_decision(self.folder)['study']
        self.assertEqual(found['view'], self.view)
        self.assertEqual(found['prerequisites'], {'DATA': 'author'})
        self.assertNotIn('table', self.client.resume(text))
        manual = self.client.resume(text, table=self.view)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            replayed = self.client.resume(text, table={'saved': True})
            self.assertEqual(reads.call_count, 2)
        self.assertEqual(replayed['table'], manual['table'])
        self.assertEqual(replayed['study'], found)
        self.assertEqual(replayed['plan']['prerequisites'], manual['plan']['prerequisites'])
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            checked = self.client.saved_case(check=found['checksum'], view=True)['study']
            self.assertEqual(reads.call_count, 2)
        self.assertEqual(checked['comparison']['table'], manual['table'])
        preview = run('saved-case', self.folder, '--summary', database=False)
        self.assertIn('regressed', preview.stdout)
        self.assertNotIn('File comparison only', preview.stdout)
        self.assertIn(f"--check {found['checksum']} --view", preview.stdout)
        command = shlex.split(preview.stdout.splitlines()[-1])
        self.assertEqual(command, ['tu', 'resume', str(self.folder), str(path), '--view'])
        self.assertEqual(json.loads(run(*command[1:], '--json').stdout)['table'], manual['table'])
        self.assertEqual(json.loads(run(*command[1:], '--offset', '1', '--json').stdout)['table']['rows'], [])
        self.assertEqual(run(*command[1:], '--compare', *['x']*6).returncode, 2)
        self.assertEqual(run(*command[1:], '--table', 'gpu-one', 'times').returncode, 2)
        self.assertIn('Showing regressed', run(*command[1:]).stdout)
        args = ['saved-case', self.folder, '--view']
        self.assertEqual(run(*args, database=False).returncode, 2)
        checked_cli = run(*args, '--check', found['checksum'])
        self.assertEqual(json.loads(checked_cli.stdout)['study']['comparison']['table'], manual['table'])
        with self.assertRaises(v1.Error):
            self.client.resume(text, include_final=True, table={'saved': True})
        Path(self.products(CONTROL)[0]['directory'], 'cases.csv').unlink()
        pending = self.client.resume(text, table={'saved': True})
        self.assertEqual(pending['state'], 'needs-build')
        self.assertIsNone(pending['table'])

    def test_agreement_before_filtering_reuses_paired_rows(self):
        self.write_code('hold.py', """import pathlib, sys
rows = '1,B,A,B,Y\\n01,A,A,B,X\\n4,A,A,A,Y\\n' if 'one' in sys.argv[1] else '01,A,A,B,X\\n1,B,A,B,B\\n'
pathlib.Path(sys.argv[2], 'cases.csv').write_text('id,label,old,new,vote\\n' + rows)
""")
        self.edit(CONTROL, lambda doc: doc['run'].update(command=['python', 'hold.py', 'one', '{output}']))
        self.commit('Disagree outside the visible losses.')
        self.assertTrue(self.build(SELECTED, CONTROL)['ok'])
        view = dict(self.view, controls=dict(agreement=['old', 'vote']))
        args = [SELECTED, CONTROL]
        text = self.client.handoff(args, study=dict(self.study, view=view), variables=['DATA'])
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        found = v1.read_decision(self.folder)['study']
        self.assertEqual(found['view'], view)
        self.assertNotIn('controls', found)
        self.assertNotIn('first_exception', text)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            result = self.client.resume(text, table={'saved': True})
            self.assertEqual(reads.call_count, 2)
        self.assertEqual(result['state'], 'matched')
        table = result['table']
        self.assertEqual(table['counts']['unpaired'], 1)
        self.assertEqual(table['rows'], [['01', 'A', 'A', 'B', 'regressed']])
        old, vote = table['controls']
        self.assertEqual((old['checked'], old['exceptions'], old['first_exception']), (2, 0, None))
        self.assertEqual((vote['checked'], vote['exceptions'], vote['first_exception']), (2, 1, '1'))
        self.assertEqual((vote['selected_correct'], vote['baseline_correct']), (1, 0))
        self.assertNotIn('observed', old)
        self.assertEqual(vote['observed'], {'selected': 'B', 'baseline': 'Y'})
        self.assertIn('selected "B", baseline "Y"', vote['description'])
        self.assertEqual(self.client.saved_case(check=found['checksum'], view=True)['study']['comparison']['table'], table)
        self.assertIn(vote['description'], run('resume', self.folder, path, '--view').stdout)
        self.assertNotIn('table', self.client.resume(text))
        malformed = text.split('```tuldok-controls-v1')[0] + '```tuldok-controls-v1\nnull\n```' + text.split(
            '```tuldok-controls-v1')[1].split('```', 1)[1]
        for bad in [text.replace('"vote"', '"old"'), malformed, text + '\n```tuldok-controls-v1\n{}\n```\n']:
            with self.assertRaises(v1.Error):
                self.client.resume(bad, table={'saved': True})
        for bad in [['label'], ['id'], ['missing'], ['vote', 'vote']]:
            with self.assertRaises(v1.Error):
                self.client.handoff(args, study=dict(self.study, view=dict(view, controls=dict(agreement=bad))))

    def test_bounds_are_exact_and_cover_every_page(self):
        self.write_code('hold.py', """import pathlib, sys
rows = ''.join(f'{i},1e-10,3,1\\n' for i in range(20))
pathlib.Path(sys.argv[2], 'cases.csv').write_text('id,rel,abs,norm\\n' + rows +
    '20,2e-10,1e-12,.0001\\n21,1.00000000000000001e-10,2e-12,.00009\\n')
""")
        self.commit('Include one fallback and two exceptions beyond page one.')
        self.assertTrue(self.build(SELECTED)['ok'])
        error = dict(column='rel', maximum='1e-10', fallback=dict(column='abs', maximum='1e-12'))
        norm = dict(column='norm', minimum='1e-4')
        view = dict(target=SELECTED, output='times', columns=['id', 'rel'], percent=['rel'],
                    controls=dict(key='id', limits=[error, norm]))
        text = self.client.handoff([SELECTED], study=dict(self.study, view=view))
        producer = self.products(SELECTED)[0]['run_id']
        path = self.temporary / 'numeric.json'
        output = run('table', self.folder, producer, 'times', '--column', 'id', '--column', 'rel',
                     '--percent', 'rel', '--controls', '-', '--save-review', path, stdin=json.dumps(view['controls']))
        self.assertEqual(output.returncode, 0, output.stderr)
        reviewed = json.loads(output.stdout)
        selection = reviewed.pop('review')
        self.assertEqual(json.loads(path.read_text()), selection)
        self.assertEqual(selection['view'], view)
        small = self.client.table(producer, 'times', review=True, limit=1, columns=view['columns'],
                                  percent=view['percent'], controls=view['controls'])
        self.assertEqual(small['review'], selection)
        self.assertEqual(small['next'], 1)
        self.assertEqual(small['display']['rows'], reviewed['display']['rows'][:1])
        self.assertEqual(small['controls'], reviewed['controls'])
        with self.assertRaises(v1.Error) as missing:
            self.client.table(producer, 'times', columns=['id'], review=True, include=[CONTROL])
        self.assertEqual(missing.exception.code, 'not-ready')
        self.assertTrue(self.build(CONTROL)['ok'])
        expanded = self.client.table(producer, 'times', columns=['id'], review=True, include=[CONTROL])['review']
        self.assertEqual(expanded['validation'], [CONTROL, SELECTED])
        markdown = self.client.handoff(study=self.study, review=expanded)
        self.assertEqual(set(self.client.resume(markdown, table={'saved': True})['runs']), {SELECTED, CONTROL})
        self.assertEqual(self.client.handoff(study=self.study, review=selection), text)
        first = self.client.resume(text, table={'saved': True})['table']
        self.assertEqual(first, reviewed)
        last = self.client.resume(text, table={'saved': True, 'offset': 20})['table']
        self.assertEqual(self.client.resume(text, table={'saved': 'if-present', 'offset': 20})['table'], last)
        note = self.folder / 'notes/validation-case.md'
        note.parent.mkdir(exist_ok=True)
        note.write_text(text)
        key = self.client.saved_case()['study']['checksum']
        plans = [self.client.saved_case(check=key, history=True)['history'][0]['plan_id']]
        page = self.client.saved_case(check=key, view=True, offset=20, from_plans=plans)
        self.assertEqual(page['study']['comparison']['table'], last)
        self.assertEqual(len(first['rows']), 20)
        self.assertEqual(first['controls'], last['controls'])
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        self.commit('Keep the paged study.')
        checksum = v1.read_decision(self.folder)['study']['checksum']
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            checked = self.client.saved_case(check=checksum, view=True, offset=20)
            self.assertEqual(reads.call_count, 1)
        self.assertEqual(checked['study']['comparison']['table'], last)
        args = ['saved-case', self.folder, '--check', checksum, '--offset', '20']
        self.assertEqual(json.loads(run(*args, '--view').stdout), checked)
        self.assertNotEqual(run(*args).returncode, 0)
        self.assertEqual(run('saved-case', self.folder, '--offset', '20', database=False).returncode, 2)
        for options in [dict(offset=0), dict(view=False, offset=20), dict(view=True, offset=-1)]:
            with self.assertRaises(v1.Error):
                self.client.saved_case(check=checksum, **options)
        path.write_text(self.client.handoff([SELECTED], study=self.study))
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.client.saved_case(check=checksum, view=True, offset=20)
        path.write_text(text)
        limit, scale = first['controls']
        self.assertEqual((limit['checked'], limit['exceptions'], limit['fallback_used']), (22, 1, 1))
        self.assertEqual((limit['first_exception'], limit['extreme']), ('21', '2e-10'))
        self.assertEqual(limit['first_fallback'], '20')
        self.assertEqual(limit['observed'], dict(value='1.00000000000000001e-10', fallback='2e-12'))
        self.assertIn('fallback "2e-12"', limit['description'])
        self.assertEqual(scale['observed'], dict(value='.00009'))
        self.assertNotIn('1.00000000000000001e-10', text)
        self.assertEqual((scale['first_exception'], scale['extreme']), ('21', '.00009'))
        for bad in [dict(error, maximum='NaN'), dict(error, maximum='1_0'), dict(error, minimum='0'),
                    dict(error, fallback=dict(column='abs', maximum='inf')), dict(norm, column='id')]:
            with self.assertRaises(v1.Error):
                invalid = dict(view, controls=dict(key='id', limits=[bad]))
                self.client.handoff([SELECTED], study=dict(self.study, view=invalid))
        Path(self.products(SELECTED)[0]['directory'], 'cases.csv').unlink()
        missing = self.client.saved_case(check=checksum, view=True, offset=20)['study']['comparison']
        self.assertEqual(missing['state'], 'needs-build')
        self.assertIsNone(missing['table'])

    def test_control_limits_refuse_unusable_rows_even_if_the_alternative_is_not_needed(self):
        self.write_code('hold.py', """import pathlib, sys
rows = ''.join(f'{i},0,0\\n' for i in range(20))
last = '0,0,0\\n' if sys.argv[1] == 'duplicate' else '20,0,NaN\\n'
pathlib.Path(sys.argv[2], 'cases.csv').write_text('id,error,alternative\\n' + rows + last)
""")
        self.edit(CONTROL, lambda doc: doc['run'].update(command=['python', 'hold.py', 'duplicate', '{output}']))
        self.commit('Keep the invalid rows beyond the first page.')
        self.assertTrue(self.build(SELECTED, CONTROL)['ok'])
        rule = dict(column='error', maximum='1', fallback=dict(column='alternative', maximum='1'))
        for ref, message in [(SELECTED, 'finite decimal'), (CONTROL, 'unique case')]:
            view = dict(target=ref, output='times', columns=['id'], controls=dict(key='id', limits=[rule]))
            with self.assertRaisesRegex(v1.Error, message):
                self.client.handoff([ref], study=dict(self.study, view=view))

    def test_numeric_view_keeps_raw_rows_and_displays_percentages(self):
        self.write_code('hold.py', """import pathlib, sys
pathlib.Path(sys.argv[2], 'cases.csv').write_text(
    'id,raw,fraction\\n01,secret,.000260469\\n02,hidden,.002624875\\n')
""")
        self.commit('Measure two relative errors.')
        self.assertTrue(self.build(SELECTED)['ok'])
        view = dict(target=SELECTED, output='times', columns=['id', 'fraction'], percent=['fraction'])
        cmd = ['handoff', self.folder, '--validation', SELECTED, '--view', '-']
        for name, value in self.study.items():
            cmd.extend(['--' + name.replace('_', '-'), value])
        draft = run(*cmd, stdin=json.dumps(view))
        self.assertEqual(draft.returncode, 0, draft.stderr)
        self.assertEqual(draft.stdout, self.client.handoff([SELECTED], study=dict(self.study, view=view)))
        path = self.temporary / 'study.md'
        path.write_text(draft.stdout)
        table = self.client.resume(draft.stdout, table={'saved': True})['table']
        self.assertEqual(table['rows'][0], ['01', 'secret', '.000260469'])
        self.assertEqual(table['display'], dict(columns=['id', 'fraction'], rows=[['01', '0.0260%'], ['02', '0.2625%']]))
        shown = run('resume', self.folder, path, '--view')
        self.assertIn('0.2625%', shown.stdout)
        self.assertNotIn('hidden', shown.stdout)
        self.assertNotIn('secret', shown.stdout)
        for bad in [dict(percent=['raw']), dict(columns=['id', 'id']), dict(columns=['missing'], percent=[]),
                    dict(columns=['raw'], percent=['raw']), dict(columns=['id'], percent=['id'], offset=1)]:
            with self.assertRaises(v1.Error):
                self.client.handoff([SELECTED], study=dict(self.study, view={**view, **bad}))

    def test_view_checks_fraction_cells_beyond_the_preview(self):
        self.write_code('hold.py', """import pathlib, sys
pathlib.Path(sys.argv[2], 'cases.csv').write_text('value\\n' + '.5\\n' * 20 + 'NaN\\n')
""")
        self.commit('Include a nonfinite value on the next page.')
        self.assertTrue(self.build(SELECTED)['ok'])
        view = dict(target=SELECTED, output='times', columns=['value'], percent=['value'])
        with self.assertRaisesRegex(v1.Error, 'finite fraction'):
            self.client.handoff([SELECTED], study=dict(self.study, view=view))

    def test_view_refusals_preserve_the_original_receipt(self):
        args = [SELECTED, CONTROL]
        original = self.client.handoff(args, study=self.study)
        text = self.client.handoff(args, study=dict(self.study, view=self.view))
        self.assertEqual(text.split('```tuldok-replay-v1')[1], original.split('```tuldok-replay-v1')[1])
        for bad in [text.replace('regressed', 'improved'), text + '\n```tuldok-view-v1\n{}\n```\n',
                    text.replace('```tuldok-study-v1', '```wrong'), original]:
            with self.assertRaises(v1.Error):
                self.client.resume(bad, table={'saved': True})
        for bad in [dict(target='other'), dict(output='missing'), dict(columns=['id']),
                    dict(compare=dict(self.view['compare'], truth='missing'))]:
            with self.assertRaises(v1.Error):
                self.client.handoff(args, study=dict(self.study, view={**self.view, **bad}))
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        checksum = self.client.saved_case()['study']['checksum']
        path.write_text(original)
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.client.saved_case(check=checksum, view=True)
        self.assertEqual(len(self.runs()), 2)

    def test_resume_pairs_the_named_outputs_in_the_same_verification(self):
        receipt = self.client.evidence([SELECTED, CONTROL])
        pair = dict(target='gpu-one', output='times', key='id', truth='label', prediction='new', baseline='old')
        table = dict(target=SELECTED, output='times', compare=pair, outcome='regressed')
        direct = self.client.table(self.run_id, 'times', compare=self.compare, outcome='regressed')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            result = self.client.resume(receipt, table=table)
        self.assertEqual(reads.call_count, 2)
        self.assertEqual(result['table'], direct)
        self.assertEqual(direct['rows'], [['01', 'private', 'private', 'changed', 'regressed']])
        path = self.temporary / 'paired.json'
        path.write_text(json.dumps(receipt))
        args = ['resume', self.folder, path, '--table', 'gpu-two', 'times', '--compare',
                CONTROL, 'times', 'id', 'label', 'new', 'old', '--outcome', 'regressed']
        cli = run(*args, '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)['table'], direct)
        shown = run(*args).stdout
        self.assertIn('both_correct', shown)
        self.assertIn('Matched CSV', shown)
        self.assertIn('exploratory', shown)
        self.assertIn('All paired rows 2', shown)
        self.assertIn('Control errors 1', shown)
        self.assertIn('Selected errors 1', shown)
        self.assertIn(json.dumps(direct['summary']['columns']), shown)
        path.write_text(json.dumps(self.client.evidence([SELECTED], final=[CONTROL])))
        refused = run(*args, '--build', '--yes')
        self.assertEqual(refused.returncode, 1)
        self.assertIn('explicitly named', refused.stderr)
        self.assertEqual(len(self.runs()), 2)
        self.assertEqual(json.loads(run(*args, '--include-final', '--json').stdout)['table'], direct)
        receipt['runs'][CONTROL]['files']['times'] = '0' * 64
        different = self.client.resume(receipt, table=table)
        self.assertEqual(different['state'], 'different')
        self.assertIsNone(different['table'])

    def test_receipt_pair_same_run_and_missing_or_invalid_control(self):
        receipt = self.client.evidence([SELECTED])
        pair = dict(target=SELECTED, output='times', key='id', truth='label', prediction='new', baseline='old')
        table = dict(target=SELECTED, output='times', compare=pair, case='1')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            result = self.client.resume(receipt, table=table)
        self.assertEqual(reads.call_count, 1)
        self.assertEqual(result['table']['rows'], [['1', 'hidden', 'other', 'hidden', 'improved']])
        for invalid in (dict(pair, output='missing'), dict(pair, target=CONTROL), dict(pair, truth='id')):
            with self.assertRaises(v1.Error):
                self.client.resume(receipt, table=dict(table, compare=invalid))
        Path(self.products(SELECTED)[0]['directory'], 'cases.csv').unlink()
        pending = self.client.resume(receipt, table=table)
        self.assertEqual(pending['state'], 'needs-build')
        self.assertIsNone(pending['table'])
        with self.assertRaises(v1.Error):
            self.client.resume(receipt, table=dict(table, compare=dict(pair, output='missing')))

    def test_resume_table_reuses_verified_bytes_and_requires_exact_scope(self):
        receipt = self.client.evidence([CONTROL], final=[SELECTED])
        request = dict(target=CONTROL, output='times')
        current = self.products(CONTROL)[0]
        table = self.client.table(current['run_id'], 'times')
        self.assertEqual(table['source']['file_sha256'], receipt['runs'][CONTROL]['files']['times'])
        path = self.temporary / 'review.json'
        path.write_text(json.dumps(receipt))
        args = ['resume', self.folder, path]
        plain = run(*args)
        self.assertIn('run ' + current['run_id'], plain.stdout)
        self.assertNotIn('private', plain.stdout)
        self.assertNotIn('table', self.client.resume(receipt))
        short = dict(request, target='gpu-one')
        self.assertEqual(self.client.resume(receipt, table=short)['table'], table)
        self.assertEqual(json.loads(run(*args, '--table', 'gpu-one', 'times', '--json').stdout)['table'], table)
        for target, name in [(SELECTED, 'times'), ('gpu-two', 'times'), ('benchmarks/gpu-one', 'times'),
                             ('steps/' + CONTROL, 'times'), (CONTROL, 'missing'), ('steps/other', 'times')]:
            with self.assertRaises(v1.Error):
                self.client.resume(receipt, table=dict(target=target, output=name))
            refused = run(*args, '--table', target, name, '--build', '--yes')
            self.assertEqual(refused.returncode, 1)
        final = self.client.resume(receipt, include_final=True, table=dict(request, target=SELECTED))
        self.assertEqual(final['table']['source']['run'], self.run_id)
        args.extend(['--table', CONTROL, 'times'])
        self.assertEqual(json.loads(run(*args, '--json').stdout)['table'], table)
        self.assertIn('private', run(*args).stdout)
        original = Path(current['directory'], 'cases.csv')
        status = builds.status

        def change_after_verification(*args, **kwargs):
            checked = status(*args, **kwargs)
            original.write_text('id,label\n03,replaced\n')
            return checked

        with patch.object(builds, 'status', side_effect=change_after_verification), \
                patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            checked = self.client.resume(receipt, table=request)
            self.assertEqual(reads.call_count, 1)
            self.assertEqual(checked['table'], table)
            self.assertTrue(checked['files'][0]['csv'])
        pending = self.client.resume(receipt, table=request)
        self.assertEqual(pending['state'], 'needs-build')
        self.assertIsNone(pending['table'])
        self.assertEqual(len(self.runs()), 2)
        self.assertEqual(run(*args, '--build', stdin='n\n').returncode, 1)
        self.assertEqual(len(self.runs()), 2)
        again = run(*args, '--build', stdin='y\n')
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn('private', again.stdout)
        self.assertEqual(len(self.runs()), 3)
        receipt['runs'][CONTROL]['files']['times'] = '0' * 64
        mismatch = self.client.resume(receipt, table=request)
        self.assertEqual(mismatch['state'], 'different')
        self.assertIsNone(mismatch['table'])

    def test_summary_lists_reports_without_checking_or_selecting_an_unlinked_report(self):
        folder = self.folder.parent / "reader's project"
        folder.symlink_to(self.folder, target_is_directory=True)
        args = ['saved-case', folder, '--summary']
        for help_args in (['--help'], ['resume', '--help']):
            self.assertIn('saved-case PROJECT --summary', ' '.join(run(*help_args).stdout.split()))
        empty = run(*args).stdout
        self.assertIn('No saved validation decision', empty)
        self.assertIn('delivery commit', empty)
        self.assertIn('REPLAY.md', empty)
        commands = [shlex.split(line) for line in empty.splitlines() if line.startswith('tu resume ')]
        self.assertEqual(commands, [
            ['tu', 'resume', str(folder), 'RECEIPT', '--summary'],
            ['tu', 'resume', str(folder), 'RECEIPT'],
        ])
        self.assertNotIn('--build', empty)
        self.assertNotIn('--check', empty)
        base = self.client.case_note(**self.args)
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(base)
        plain = run(*args)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn('Original case', plain.stdout)
        self.assertNotIn('--followup', plain.stdout)
        self.assertIn('Next experiment · "Vary the neighbourhood."', plain.stdout)
        verify, = [shlex.split(line) for line in plain.stdout.splitlines() if line.startswith('tu saved-case ')]
        self.assertEqual(verify[2], str(folder))
        self.assertNotIn('--view', verify)
        self.assertEqual(verify[-1], v1.read_decision(folder)['decision']['checksum'])
        self.assertNotIn('\n<script>', plain.stdout)
        report = dict(outcome='Earlier', evidence='See file', limitation='One split.', next_experiment='Test')
        self.write_code('first.json', json.dumps(self.client.evidence([CONTROL])))
        self.write_code('next.json', json.dumps(self.client.evidence([SELECTED])))
        self.commit('Save separate receipts.')
        first = self.client.case_followup(base, **report, comparison='first.json')
        second = self.client.case_followup(first, **dict(report, outcome='Later'), comparison='next.json')
        path.write_text(self.client.case_followup(second, **dict(report, outcome='Pending',
                                                               next_experiment='Collect writer IDs.')))
        self.commit('Include a newer report without evidence.')
        summary = run(*args)
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertIn('unchecked', summary.stdout)
        self.assertIn('One split.', summary.stdout)
        self.assertIn('Pending', summary.stdout)
        self.assertIn('Next question · "Collect writer IDs."', summary.stdout)
        self.assertEqual(summary.stdout.count('Next question ·'), 1)
        self.assertIn('Original proposal · "Vary the neighbourhood."', summary.stdout)
        self.assertNotIn('Next experiment ·', summary.stdout)
        self.assertIn('Later', summary.stdout)
        self.assertLess(summary.stdout.index('next.json'), summary.stdout.index('first.json'))
        self.assertNotIn('--followup 3', summary.stdout)
        commands = [shlex.split(line) for line in summary.stdout.splitlines() if line.startswith('tu resume ')]
        self.assertEqual(commands[0], ['tu', 'resume', str(folder), str(folder / 'notes/validation-case.md'),
                                       '--followup', '2'])
        chosen = run(*commands[0][1:], '--json')
        self.assertEqual(json.loads(chosen.stdout)['citation']['path'], 'next.json')
        self.write_code('next.json', '{}')
        self.assertEqual(run(*args).stdout, summary.stdout)
        self.assertNotEqual(run(*commands[0][1:]).returncode, 0)
        self.assertEqual(run(*args, '--check', '0' * 64).returncode, 2)
        self.assertEqual(run(*args, '--followup', '2').returncode, 2)
        self.assertEqual(len(self.runs()), 2)

    def test_local_decision_reads_only_manifest_and_note(self):
        args = ['saved-case', self.folder]
        absent = run(*args, database=False)
        self.assertEqual(absent.returncode, 0, absent.stderr)
        self.assertEqual(json.loads(absent.stdout), self.client.saved_case())
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(self.client.case_note(**self.args))
        with patch.object(store, 'open_project', side_effect=AssertionError), \
                patch.object(store.psycopg, 'connect', side_effect=AssertionError), \
                patch.object(store, '_disk_listing', side_effect=AssertionError), \
                patch.object(folder, 'read_project_file', wraps=folder.read_project_file) as manifests, \
                patch.object(folder, 'read_note', wraps=folder.read_note) as notes:
            record = v1.read_decision(self.folder)
            manifests.assert_called_once()
            notes.assert_called_once()
            self.assertEqual(record, self.client.saved_case())
            manifests.assert_called_once()
        self.assertEqual(json.loads(run(*args, database=False).stdout), record)
        check = ['--check', record['decision']['checksum']]
        self.assertIn('No database', run(*args, *check, database=False).stderr)
        self.assertIn('--check', run(*args, '--followup', '1', database=False).stderr)
        manifest = self.folder / 'tuldok.json'
        doc = json.loads(manifest.read_text())
        manifest.write_text(json.dumps({'id': doc['id']}))
        with self.assertRaisesRegex(v1.Error, 'tuldok.json'):
            v1.read_decision(self.folder)
        manifest.unlink()
        other = self.root / 'other.json'
        other.write_text(json.dumps(doc))
        manifest.symlink_to(other)
        refused = run(*args, database=False)
        self.assertEqual(refused.returncode, 1)
        self.assertIn('tuldok.json', refused.stderr)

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

    def test_followup_from_committed_study_matches_manual_draft_without_rechecking_outputs(self):
        c = self.client
        original = c.case_note(**self.args)
        saved = c.handoff([SELECTED, CONTROL], study=dict(self.study, view=self.view))
        notes = self.folder / 'notes'
        notes.mkdir(exist_ok=True)
        source = notes / 'result.md'
        source.write_text(saved)
        (notes / 'alias.md').symlink_to(source)
        (notes / 'plain.md').write_text(c.handoff([SELECTED]))
        (notes / 'damaged.md').write_text(saved.replace('One loss.', 'Two losses.'))
        (notes / 'case.md').write_text(original)
        self.commit('Record a validation study alongside its case.')
        # A sibling code folder cannot link to paths outside it.
        with self.assertRaisesRegex(v1.Error, 'code root'):
            c.case_followup(original, from_study='result.md')
        import shutil
        shutil.copytree(self.code, self.root, dirs_exist_ok=True)
        manifest = self.folder / 'tuldok.json'
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), code_root='..')))
        self.commit('Include project notes in the code root.')
        (notes / 'alias.md').unlink()
        check = c.saved_case(note=source.name)['study']['checksum']
        fields = {k: v for k, v in self.study.items() if k != 'question'}
        args = dict(from_study=source.name, check=check)
        source.write_text('Uncommitted edits')
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            manual = c.case_followup(original, comparison='project/notes/result.md', **fields)
            with patch.object(snapshot, 'head', wraps=snapshot.head) as head, \
                    patch.object(snapshot, '_file_entries', wraps=snapshot._file_entries) as read, \
                    patch.object(case_notes, 'delivery', wraps=case_notes.delivery) as decode:
                with patch.object(builds, 'opened', side_effect=AssertionError):
                    draft = c.case_followup(original, **args)
                self.assertEqual((head.call_count, read.call_count, decode.call_count), (1, 1, 1))
            self.assertEqual(draft, manual)
            self.assertEqual(c.case_followup(original, from_study='result.md'), draft)
            self.assertTrue(draft.startswith(original))
            result = c.call('case_followup', receipt=original, **args)
            self.assertEqual(result['markdown'], draft)
            self.assertEqual(result['validation'], [SELECTED, CONTROL])
            self.assertEqual(set(result['runs']), {SELECTED, CONTROL})
            with self.assertRaisesRegex(v1.Error, 'already'):
                c.case_followup(draft, **args)
            with self.assertRaisesRegex(v1.Error, 'changed'):
                c.case_followup(original, from_study=source.name, check='0' * 64)
            for name in ('../result.md', 'absent.md', 'alias.md', 'plain.md', 'case.md', 'damaged.md'):
                with self.subTest(note=name), self.assertRaises(v1.Error):
                    c.case_followup(original, from_study=name)
            for bad in (dict(args, **fields), dict(args, evidence='override'), dict(args, comparison='x.json'),
                        dict(fields, check=check), dict(outcome='partial'), {}):
                with self.subTest(bad=bad), self.assertRaises(v1.Error):
                    c.call('case_followup', receipt=original, **bad)
        path = self.temporary / 'prior.md'
        path.write_text(original)
        cli = ['case-followup', self.folder, path, '--from-study', source.name, '--check', check]
        self.assertTrue(v1.capabilities()['followup_from_study'])
        with patch('psycopg.connect', side_effect=AssertionError):
            self.assertEqual(v1.followup_from_study(self.folder, original, **args), draft)
        source.write_text(saved)
        summary = run('saved-case', self.folder, '--note', source.name, '--summary', database=False)
        suggestion, = [shlex.split(line) for line in summary.stdout.splitlines() if line.startswith('tu case-followup ')]
        self.assertEqual(suggestion, ['tu', 'case-followup', str(self.folder), str(notes / 'validation-case.md'),
                                      '--from-study', source.name, '--check', check])
        source.write_text('Uncommitted edits')
        review = run(*cli, database=False)
        self.assertEqual(review.returncode, 0, review.stderr)
        self.assertEqual(review.stdout, draft)
        refused = run(*cli, '--outcome', 'changed')
        self.assertNotEqual(refused.returncode, 0)
        self.assertFalse(refused.stdout)
        self.assertEqual(path.read_text(), original)
        self.assertEqual(source.read_text(), 'Uncommitted edits')
        self.assertEqual(len(self.runs()), 2)

    def test_linked_study_preserves_prerequisites_and_refuses_a_conflicting_declaration(self):
        client = self.client
        case = client.case_note(**self.args)
        fields = {k: v for k, v in self.study.items() if k != 'question'}
        source = client.handoff([CONTROL], study=self.study, variables=['DATA'])
        plain = client.handoff([CONTROL], study=self.study)
        parent = case_notes._entry(client.evidence([CONTROL]), self.study)['checksum']
        inconsistent = plain + replay.block(case_notes.INPUT_FENCE,
                                           case_notes._entry(parent, dict(variables={'DATA': 'file'})))
        self.write_code('source.md', source)
        self.write_code('inconsistent.md', inconsistent)
        self.commit('Record two studies with different input requirements.')
        linked = client.case_followup(case, comparison='source.md', **fields)
        broken = client.case_followup(case, comparison='inconsistent.md', **fields)
        with self.assertRaisesRegex(v1.Error, 'prerequisites'):
            client.resume(inconsistent)
        with self.subTest(route='linked refusal'), self.assertRaisesRegex(v1.Error, 'prerequisites'):
            client.resume(broken, followup=1)
        direct = client.resume(source)
        self.assertEqual(direct['plan']['prerequisites'], {'DATA': 'author'})
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            via_link = client.resume(linked, followup=1)
            self.assertEqual(reads.call_count, 1)
        self.assertEqual(via_link['plan'], direct['plan'])
        self.assertEqual(via_link['files'], direct['files'])
        self.assertEqual(len(self.runs()), 2)

    def test_check_one_link_without_verifying_the_case_or_other_reports(self):
        base = self.client.case_note(**self.args)
        report = dict(outcome='Pilot', evidence='See prose only', limitation='One split.', next_experiment='Test')
        one = self.client.case_followup(base, **report)
        receipt = self.client.evidence([CONTROL])
        other = self.client.evidence([SELECTED])
        self.write_code('check.json', json.dumps(receipt))
        self.write_code('other.json', json.dumps(other))
        (self.code / 'review').mkdir()
        self.write_code('review/one check.md', self.client.handoff([CONTROL]))
        self.commit('Record two separate checks.')
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            self.assertEqual(self.client.case_link(one, 1, 'review/one check.md')['validation'], [CONTROL])
            draft = self.client.case_link(one, 1, 'check.json')
            self.assertEqual(draft['validation'], [CONTROL])
            first = draft['markdown']
            self.assertTrue(first.startswith(one))
            two = self.client.case_followup(first, **dict(report, outcome='Second'))
            text = self.client.case_link(two, 2, 'other.json')['markdown']
            with patch.object(case_notes, '_parse', wraps=case_notes._parse) as parsed, \
                    patch.object(case_notes, '_comparison', wraps=case_notes._comparison) as compared:
                combined = self.client.case_followup(first, comparison='other.json', **dict(report, outcome='Second'))
                self.assertEqual(combined, text)
                self.assertEqual((parsed.call_count, compared.call_count), (1, 1))
            with self.assertRaisesRegex(v1.Error, 'already'):
                self.client.case_followup(first, comparison='other.json', **report)
            path = self.folder / 'notes/validation-case.md'
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
            self.commit('Include both reports.')
            with patch.object(builds, 'opened', side_effect=AssertionError):
                record = self.client.saved_case()['decision']
            self.assertEqual(record['followups'][0]['comparison']['path'], 'check.json')
            self.assertEqual(record['followups'][1]['comparison']['path'], 'other.json')
            self.assertEqual(record['state'], 'unchecked')
        self.assertEqual(self.client.resume(text), self.client.resume(base))
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
            with patch.object(replay, 'validate_citations', wraps=replay.validate_citations) as coverage:
                linked = self.client.resume(text, followup=1)
            self.assertEqual(coverage.call_count, 1)
            self.assertEqual(reads.call_count, 1)
        direct = self.client.resume(receipt)
        chosen = dict(target=CONTROL, output='times')
        preview = self.client.resume(text, followup=1, table=chosen)
        plans = [row['plan_id'] for row in self.runs(CONTROL)]
        historical = self.client.resume(text, followup=1, table=chosen, from_plans=plans)
        self.assertEqual(historical['citation'], preview['citation'])
        self.assertEqual(historical['table'], preview['table'])
        self.assertEqual(preview['table']['source']['run'], self.compare['run'])
        with self.assertRaises(v1.Error):
            self.client.resume(text, followup=2, table=chosen)
        self.assertEqual(linked['citation']['runs'], receipt['runs'])
        self.assertEqual({k: v for k, v in linked.items() if k != 'citation'}, direct)
        selected = self.client.saved_case(check=record['checksum'], followup=1)['decision']
        self.assertEqual(selected['comparison'], linked)
        self.assertEqual(selected['state'], 'unchecked')
        self.assertNotIn('page', selected)
        self.assertEqual(json.loads(run('resume', self.folder, path, '--followup', '1', '--json').stdout), linked)
        original = self.temporary / 'original.md'
        original.write_text(one)
        cli = run('case-link', self.folder, original, '1', 'check.json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(cli.stdout, first)
        original.write_text(base)
        args = [part for key, value in report.items() for part in ('--' + key.replace('_', '-'), value)]
        cli = run('case-followup', self.folder, original, *args, '--comparison', 'check.json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(cli.stdout, first)
        self.assertEqual(original.read_text(), base)
        Path(self.products(SELECTED)[0]['directory'], 'cases.csv').unlink()
        self.assertEqual(self.client.resume(text, followup=1)['state'], 'matched')
        self.assertEqual(self.client.resume(text, followup=2)['state'], 'needs-build')
        self.assertEqual(self.client.resume(text)['state'], 'needs-build')
        self.assertEqual(len(self.runs()), 2)

    def test_followup_rejects_incomplete_producers_and_damaged_case_before_linking(self):
        base = self.client.case_note(**self.args)
        report = dict(outcome='Pilot', evidence='See report', limitation='One split.', next_experiment='Test')
        one = self.client.case_followup(base, **report)
        incomplete = self.client.evidence([CONTROL, SELECTED])
        del incomplete['runs'][SELECTED]
        self.write_code('partial.json', json.dumps(incomplete))
        damaged = base.replace('Review this miss.', 'Rewritten.')
        self.assertNotEqual(damaged, base)
        self.write_code('damaged.md', damaged)
        self.commit('Keep two unusable reports for review.')
        original = self.temporary / 'original.md'
        original.write_text(one)
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            for path in ('partial.json', 'damaged.md'):
                with self.subTest(path=path, action='offline'), self.assertRaises(v1.Error):
                    v1.read_receipt(self.folder, self.code / path)
                with self.subTest(path=path, action='link'), self.assertRaises(v1.Error):
                    self.client.case_link(one, 1, path)
                with self.subTest(path=path, action='draft'), self.assertRaises(v1.Error):
                    self.client.case_followup(base, comparison=path, **report)
                with self.subTest(path=path, action='cli'):
                    cli = run('case-link', self.folder, original, '1', path)
                    self.assertNotEqual(cli.returncode, 0)
                    self.assertFalse(cli.stdout)
        self.assertEqual(original.read_text(), one)
        self.assertEqual(len(self.runs()), 2)

    def test_links_refuse_wrong_notes_paths_receipts_scope_and_revision(self):
        base = self.client.case_note(**self.args)
        fields = dict(outcome='Pilot', evidence='No path', limitation='One split.', next_experiment='Test')
        one = self.client.case_followup(base, **fields)
        receipt = self.client.evidence([CONTROL])
        self.write_code('check.json', json.dumps(receipt))
        self.write_code('other.json', json.dumps(dict(receipt, project='other')))
        self.write_code('final.json', json.dumps(self.client.evidence([CONTROL], final=[SELECTED])))
        self.write_code('bad.json', '[]')
        (self.code / 'link.json').symlink_to('check.json')
        self.commit('Commit candidates.')
        invalid = ['check.txt', 'other.json', 'final.json', 'bad.json', 'link.json', 'missing.json',
                   '/tmp/check.json', '../code/check.json', 'https://example.com/x.json', '*.json', ':x.json']
        for path in invalid:
            with self.subTest(path=path), self.assertRaises(v1.Error):
                self.client.case_link(one, 1, path)
            with self.subTest(path=path), self.assertRaises(v1.Error):
                self.client.case_followup(base, comparison=path, **fields)
        linked = self.client.case_link(one, 1, 'check.json')['markdown']
        alt = self.client.case_followup(base, **dict(fields, outcome='Other'))
        with self.assertRaises(v1.Error):
            self.client.case_link(linked, 1, 'check.json')
        with self.assertRaises(v1.Error):
            self.client.case_link(one, 2, 'check.json')
        with self.assertRaises(v1.Error):
            self.client.saved_case(followup=1)
        with self.assertRaises(v1.Error):
            self.client.resume(linked, followup=1, include_final=True)
        for bad in [one, linked.replace('check.json', 'other.json'), alt + linked[len(one):],
                    linked + linked[len(one):], linked[:-4]]:
            with self.assertRaises(v1.Error):
                self.client.resume(bad, followup=1)
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(linked)
        key = self.client.saved_case()['decision']['checksum']
        path.write_text(one)
        with self.assertRaisesRegex(v1.Error, 'saved decision changed'):
            self.client.saved_case(check=key, followup=1)
        read = snapshot.file_at

        def change_revision(*args, **kwargs):
            blob = read(*args, **kwargs)
            if args[2] == 'check.json':
                self.commit('Another change while reading the receipt.')
            return blob

        with patch.object(snapshot, 'file_at', change_revision), self.assertRaisesRegex(v1.Error, 'project changed'):
            self.client.resume(linked, followup=1)
        path.write_text(linked)
        self.commit('Share the linked comparison.')
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            self.assertFalse(any('follow-up' in w for w in v1.preview(self.folder)['warnings']))
            self.assertTrue(any('cited revisions' in w for w in v1.preview(self.folder, current_only=True)['warnings']))
        self.write_code('check.json', json.dumps(receipt) + '\n')
        self.commit('Only the receipt bytes changed.')
        with self.assertRaises(v1.Error) as stale:
            self.client.resume(linked, followup=1)
        self.assertEqual(stale.exception.code, 'stale')
        self.assertTrue(any('follow-up 1' in w and 'changed' in w for w in v1.preview(self.folder)['warnings']))
        (self.code / 'check.json').unlink()
        self.commit('Withdraw the receipt.')
        with self.assertRaises(v1.Error) as missing:
            self.client.resume(linked, followup=1)
        self.assertEqual(missing.exception.code, 'not-found')
        self.assertTrue(any('follow-up 1' in w and 'Restore' in w for w in v1.preview(self.folder)['warnings']))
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
        text = self.client.case_note(**dict(self.args, limitation='Mention ```tuldok-study-v1 in prose.'))
        path = self.folder / 'notes/validation-case.md'
        self.assertIsNone(self.client.saved_case()['decision'])
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        decision = self.client.saved_case()['decision']
        self.assertEqual(decision['state'], 'unchecked')
        with self.assertRaisesRegex(v1.Error, 'study'):
            self.client.saved_case(check=decision['checksum'], history=True)
        foreign = text.replace(self.client._service.project_id, 'f' * 32)
        with patch.object(builds, 'opened', side_effect=AssertionError):
            for raw in [foreign.encode(), (text + text).encode(), b'\xff', b'{}', b'x' * 270000]:
                path.write_bytes(raw)
                with self.assertRaises(v1.Error):
                    self.client.saved_case()
                with self.assertRaises(v1.Error):
                    v1.read_decision(self.folder)
            path.unlink()
            other = self.root / 'other.md'
            other.write_text(text)
            path.symlink_to(other)
            with self.assertRaisesRegex(v1.Error, 'symbolic link'):
                self.client.saved_case()
            with self.assertRaisesRegex(v1.Error, 'symbolic link'):
                v1.read_decision(self.folder)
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
        study = self.client.handoff([SELECTED, CONTROL], study=dict(self.study, view=self.view))
        text = self.client.case_note(**self.args)
        file = Path(self.products(CONTROL)[0]['directory'], 'cases.csv')
        file.unlink()
        self.assertTrue(self.build(CONTROL, extra_env={'MORE': '2,other,other,other'})['ok'])
        checked = self.client.resume(study, table={'saved': True})
        self.assertEqual(checked['state'], 'different')
        self.assertIsNone(checked['table'])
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
