"""Wiring of the local proposal interface; no managed profile or project writes."""
from contextlib import chdir, redirect_stderr, redirect_stdout
import io
import json
import shlex
import subprocess
import sys
import types
import unittest
from unittest.mock import Mock, patch

import test_decision_proposal as proposal_fixture
import tuldok_project
from tuldok_project import __main__ as cli, snapshot, v1


REV = 'a' * 40
NEW = 'b' * 40
PREVIEW = ('decision-proposal', 'preview', 'project', '--revision', REV,
           '--question', 'Which test café?', '--rationale', 'The baseline is retained.',
           '--next-test', 'Review an independent sample.', '--rule', 'notes/rule.json',
           '--evidence', 'project', 'notes/result.json', '--input', 'code', 'data/cal.csv',
           '--input', 'code', 'data/eval.csv')
OPEN = ('decision-proposal', 'open', 'project', 'decision.json',
        '--revision', REV, '--compare-to', NEW)
BATCH = ('decision-proposal', 'open-many', 'project', 'decision.json', 'missing.json',
         '--revision', REV, '--compare-to', NEW)
PLAN = ('decision-proposal', 'plan', 'project', 'decision', '--revision', REV)


class DecisionProposalSurface(unittest.TestCase):
    def help_text(self, *args):
        stdout = io.StringIO()
        with redirect_stdout(stdout), self.assertRaises(SystemExit) as finished:
            cli.main((*args, '--help'))
        self.assertEqual(finished.exception.code, 0)
        return stdout.getvalue()

    def invoke_raw(self, args, *, encoding='ascii'):
        # An ASCII-only destination is sufficient to represent every returned JSON.
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding=encoding, errors='strict')
        stderr = io.StringIO()
        with redirect_stdout(out), redirect_stderr(stderr), patch.object(
                cli, '_database_command', side_effect=AssertionError('opened managed surface')):
            status = cli.main(args)
        out.flush()
        return status, raw.getvalue(), stderr.getvalue()

    def invoke(self, args):
        status, raw, stderr = self.invoke_raw(args)
        return status, json.loads(raw), stderr

    def test_help_distinguishes_git_proposals_saved_comparisons_and_replay(self):
        listing = 'tu decision-proposal list PROJECT --revision FULL_COMMIT'
        recheck = 'tu compare-saved-evidence PROJECT --check-review FILE'
        top = self.help_text()
        self.assertLess(top.index(listing), top.index(recheck))
        self.assertLess(top.index(recheck), top.index('Saved validation case: tu saved-case PROJECT --summary'))
        self.assertIn('Named replay receipt: tu resume PROJECT RECEIPT --summary', top)
        group = self.help_text('decision-proposal')
        batch = 'tu decision-proposal open-many PROJECT NOTE [NOTE ...] --revision FULL_COMMIT --compact'
        pinned = ('tu compare-saved-evidence PROJECT --from-review-note '
                  'REPORT_NOTE FULL_BASIS_COMMIT --compact')
        self.assertLess(group.index(listing), group.index(batch))
        self.assertLess(group.index(batch), group.index(pinned))
        self.assertNotIn(recheck, group)
        self.assertIn('linked comparison stored under notes/', group)
        self.assertIn('proposal.comparison_report.path without the leading notes/', group)
        self.assertIn('proposal.basis_revision for FULL_BASIS_COMMIT', group)
        self.assertIn('not necessarily the proposal delivery or --compare-to commit', group)
        self.assertIn('names its evidence commit separately', group)
        self.assertIn('--check-review only for a separately supplied report file', group)
        self.assertIn('returned revision and the note value from each chosen row', group)
        self.assertIn('not scientific verification or approval', group)
        self.assertIn('use --brief on open-many', group)

    def test_empty_experiment_notes_suggest_exact_proposals_without_reading_them(self):
        fixture = proposal_fixture.DecisionProposalTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        name = "-study name; $x " + chr(34) + chr(39)
        selected = fixture.repo / name
        fixture.project.rename(selected)
        fixture.project = selected
        fixture.selection.update(directory=selected)
        fixture.target_fixture()
        revision = fixture.saved()
        args = ['experiment-notes', '--', name]
        with chdir(fixture.repo), patch.object(snapshot, '_git', wraps=snapshot._git) as git, patch.object(
                v1, 'list_decision_proposals', side_effect=AssertionError('opened before explicit follow-up')):
            status, data, error = self.invoke(['experiment-notes', '--json', '--', name])
            original_trace = git.call_args_list.copy()
            self.assertTrue(original_trace)
            git.reset_mock()
            outcome, summary, stderr = self.invoke_raw(args, encoding='utf-8')
            self.assertEqual(git.call_args_list, original_trace)
        self.assertEqual((status, data, error), (0, {
            'commit': revision, 'state': 'unchecked', 'notes': [], 'omitted': 0}, ''))
        self.assertEqual((outcome, stderr), (0, ''))
        self.assertIn(b'If the author shared proposals', summary)
        command = shlex.split(summary.decode().splitlines()[-1])
        self.assertEqual(command, ['tu', 'decision-proposal', 'list', '--revision', revision, '--', name])
        with chdir(fixture.repo):
            status, found, error = self.invoke(command[1:])
        self.assertEqual((status, error, found['revision']), (0, '', revision))
        self.assertEqual([row['note'] for row in found['proposals']], ['proposal.json'])
        self.assertEqual(fixture.git('status', '--porcelain'), '')

    def test_experiment_notes_hint_not_used_for_other_results(self):
        for result, path in (
                ({'notes': [], 'omitted': 1, 'commit': REV}, 'project'),
                ({'notes': [], 'omitted': 0, 'commit': 'not-a-commit'}, 'project'),
                ({'notes': [], 'omitted': 0, 'commit': REV}, 'project\nother-line'),
                ({'notes': [{'path': 'README.md', 'targets': [], 'text': 'A report.'}],
                  'omitted': 0, 'commit': REV}, 'project')):
            with self.subTest(result=result, path=path), patch.object(v1, 'read_experiment_notes', return_value=result):
                status, output, error = self.invoke_raw(['experiment-notes', path], encoding='utf-8')
                self.assertEqual((status, error), (0, ''))
                self.assertNotIn(b'tu decision-proposal list', output)
        result = {'notes': [], 'omitted': 0, 'commit': REV}
        with patch.object(v1, 'read_experiment_notes', return_value=result):
            status, output, error = self.invoke_raw(['experiment-notes', 'study-Ω'], encoding='iso8859-1')
            self.assertEqual((status, error), (0, ''))
            self.assertNotIn(b'tu decision-proposal list', output)
            status, output, error = self.invoke_raw(['experiment-notes', 'study-Ω'], encoding='utf-8')
            self.assertEqual((status, error), (0, ''))
            self.assertEqual(shlex.split(output.decode().splitlines()[-1])[-1], 'study-Ω')
        with patch.object(v1, 'read_experiment_notes', side_effect=v1.Error('No manifest.', 'invalid')):
            self.assertEqual(self.invoke_raw(['experiment-notes', 'not-a-project']), (1, b'', 'No manifest.\n'))

    def test_experiment_notes_offer_each_committed_study_separately_from_working_checks(self):
        from tuldok_project import case_notes, replay

        f = proposal_fixture.DecisionProposalTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        name = "-study folder; $x " + chr(39)
        selected = f.repo / name
        f.project.rename(selected)
        f.project = selected
        original = {}
        for key in ('a', 'b'):
            target = f'steps/exp_{key}'
            f.write(target + '.json', {})
            fields = dict(question=f'Authored question {key}?', outcome='No gains.', evidence='One row.',
                          limitation='One split.', next_experiment='Review separately.')
            saves = dict(format='tuldok_replay_v1', project=f.id, validation=[target], final=[],
                         validation_inputs=key * 64, all_inputs=key * 64,
                         runs={target: dict(run=key * 32, commit='c' * 40, files={'cases': 'd' * 64})})
            filename = f'exp_{key}.md'
            text = '\n'.join(case_notes.study_intro(saves, fields, 'project', {}, filename)
                             + [replay.block(replay.FENCE, saves)])
            original[filename] = text.encode()
            f.write('notes/' + filename, original[filename])
        delivery = f.commit('Freeze two named authored Studies')
        f.write('notes/exp_a.md', original['exp_b.md'])
        with chdir(f.repo):
            args = ['experiment-notes', '--', name]
            with patch.object(snapshot, '_git', wraps=snapshot._git) as calls:
                status, raw, error = self.invoke_raw(args[:1] + ['--json', *args[1:]], encoding='utf-8')
                catalogue = json.loads(raw)
                original_trace = calls.call_args_list.copy()
                calls.reset_mock()
                summary_status, summary, stderr = self.invoke_raw(args, encoding='utf-8')
                self.assertEqual(calls.call_args_list, original_trace)
            self.assertEqual((status, error, summary_status, stderr), (0, '', 0, ''))
            self.assertEqual(catalogue, v1.read_experiment_notes(name))
            summary = summary.decode()
            self.assertEqual(summary.count('decision check and validation preview below use the working-copy study'), 2)
            checks = [shlex.split(line) for line in summary.splitlines() if line.startswith('tu saved-case ')]
            commands = [shlex.split(line) for line in summary.splitlines() if line.startswith('tu note ')]
            self.assertEqual(commands, [['tu', 'note', '--revision', delivery, '--', name, filename]
                                        for filename in original])
            for command in commands:
                status, data, error = self.invoke_raw(command[1:])
                self.assertEqual((status, data, error), (0, original[command[-1]], ''))
            for note, command in zip(catalogue['notes'], checks, strict=True):
                self.assertEqual(command[-1], note['study']['checksum'])
            self.assertNotEqual(checks[0][-1], v1.read_decision(name, note='exp_a.md')['study']['checksum'])
            self.assertEqual(checks[1][-1], v1.read_decision(name, note='exp_b.md')['study']['checksum'])
            status, working_summary, error = self.invoke_raw(['saved-case', '--summary', '--note', 'exp_a.md',
                                                               '--', name], encoding='utf-8')
            self.assertEqual((status, error), (0, ''))
            self.assertNotIn(b'tu note ', working_summary)
        self.assertEqual(f.git('status', '--porcelain', '-z'), f'M {name}/notes/exp_a.md\0')

    def test_cold_recipient_follows_pinned_report_help_not_the_working_file(self):
        fixture = proposal_fixture.DecisionProposalTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        expected, edited = fixture.report_fixture()
        evidence = expected['revision']
        link = 'notes/reports/prior.json'
        fixture.write(link, expected)
        basis = fixture.commit('Archive the original report under a nested note path')
        fixture.selection.update(revision=basis, comparison_report=link)
        delivery = fixture.saved()
        fixture.write(link, edited)
        current = fixture.commit('Keep an edited comparison apart from the original archived report')
        self.assertEqual(len({basis, evidence, delivery, current}), 4)

        recipient = fixture.root / 'recipient'
        fixture.git('clone', '-q', '--no-hardlinks', str(fixture.repo), str(recipient))

        def recipient_git(*args):
            return subprocess.check_output(['git', '-C', str(recipient), *args], text=True).strip()

        recipient_git('remote', 'remove', 'origin')
        self.assertEqual((recipient_git('remote'), recipient_git('rev-parse', 'HEAD')), ('', current))
        project = str(recipient / fixture.project.name)
        working = recipient / fixture.project.name / link
        working.write_text(json.dumps({**edited, 'working-copy-only': True}), encoding='utf-8')
        before = working.read_bytes(), recipient_git('status', '--porcelain')
        self.assertTrue(before[1])

        status, reopened, stderr = self.invoke((
            'decision-proposal', 'open', project, 'proposal.json', '--revision', delivery, '--compare-to', current))
        self.assertEqual((status, stderr), (0, ''))
        authored = reopened['proposal']
        self.assertEqual(authored['comparison_report']['path'], link)
        self.assertEqual(authored['basis_revision'], basis)
        self.assertEqual(reopened['proposal_source']['revision'], delivery)
        self.assertEqual(reopened['comparison']['revision'], current)
        self.assertEqual(reopened['original']['comparison_report']['state'], 'checked')
        self.assertEqual(reopened['original']['comparison_report']['revision'], evidence)
        self.assertFalse(reopened['scientific_verification'])
        status, brief, stderr = self.invoke((
            'decision-proposal', 'open-many', project, 'proposal.json', '--revision', delivery,
            '--compare-to', current, '--brief'))
        self.assertEqual((status, stderr), (0, ''))
        [choice] = brief['choices']
        report = brief['reports'][choice['report']]
        self.assertEqual((report['source']['path'], report['source']['revision']), (link, basis))
        self.assertEqual(report['revision'], evidence)

        command = next(line.strip() for line in self.help_text('decision-proposal').splitlines()
                       if line.lstrip().startswith('tu compare-saved-evidence'))
        selectors = {'PROJECT': project, 'REPORT_NOTE': authored['comparison_report']['path'].removeprefix('notes/'),
                     'FULL_BASIS_COMMIT': authored['basis_revision']}
        argv = tuple(selectors.get(word, word) for word in shlex.split(command)[1:])
        def recheck(flags):
            # The existing comparison interface emits UTF-8; proposal JSON above is ASCII-safe.
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err, patch.object(
                    cli, '_database_command', side_effect=AssertionError('opened managed surface')):
                status = cli.main(flags)
            return status, json.loads(out.getvalue()), err.getvalue()

        self.assertEqual(recheck(argv), (0, expected, ''))
        status, refused, _ = recheck(tuple(current if arg == basis else arg for arg in argv))
        self.assertEqual((status, refused['error']['code']), (1, 'stale'))
        status, refused, _ = recheck(('compare-saved-evidence', project, '--check-review', str(working), '--compact'))
        self.assertEqual((status, refused['error']['code']), (1, 'stale'))
        self.assertEqual((working.read_bytes(), recipient_git('status', '--porcelain')), before)

    def test_preview_passes_only_declared_selectors_and_keeps_utf8_json(self):
        with patch.object(v1, 'preview_decision_proposal', return_value={'question': 'café'}) as preview:
            self.assertEqual(self.invoke(PREVIEW), (0, {'question': 'café'}, ''))
        preview.assert_called_once_with(
            'project', revision=REV, question='Which test café?', rationale='The baseline is retained.',
            next_test='Review an independent sample.', rule='notes/rule.json',
            evidence=[{'scope': 'project', 'path': 'notes/result.json'}],
            inputs=[{'scope': 'code', 'path': 'data/cal.csv'}, {'scope': 'code', 'path': 'data/eval.csv'}])

    def test_open_forwards_exact_note_and_revision_without_rewriting_changed_result(self):
        report = {'state': 'changed', 'scientific_verification': False}
        with patch.object(v1, 'open_decision_proposal', return_value=report) as reopen:
            self.assertEqual(self.invoke(OPEN), (0, report, ''))
        reopen.assert_called_once_with('project', 'decision.json', revision=REV, compare_to=NEW)

    def test_batch_calls_exact_core_once_preserving_order_and_row_refusals(self):
        report = [{'note': 'decision.json', 'result': {'rationale': 'Recheck café', 'scientific_verification': False}},
                  {'note': 'missing.json', 'error': {'code': 'missing-proposal'}}]
        reopen = Mock(return_value=report)
        core = types.SimpleNamespace(reopen_many=reopen)
        with patch.object(tuldok_project, 'decision_proposal', core, create=True), patch.object(
                v1, 'open_decision_proposal', side_effect=AssertionError('opened each proposal separately')):
            self.assertEqual(self.invoke(BATCH), (0, report, ''))
        reopen.assert_called_once_with('project', ['decision.json', 'missing.json'], revision=REV, compare_to=NEW)
        capability = v1.capabilities()['decision_proposal']
        self.assertIn('tu decision-proposal open-many', capability['cli'])
        self.assertIn('open_decision_proposals', capability['python'])
        self.assertFalse(capability['database'])

    def test_batch_refusal_remains_typed_and_does_not_echo_private_diagnostics(self):
        class Refused(ValueError):
            code = 'duplicate-selection'

        core = types.SimpleNamespace(Refused=Refused, reopen_many=Mock(
            side_effect=Refused('/private/author-data.json')))
        with patch.object(tuldok_project, 'decision_proposal', core, create=True):
            with self.assertRaises(v1.Error) as denied:
                v1.open_decision_proposals('project', ['same.json', 'same.json'], revision=REV)
            self.assertEqual(denied.exception.code, 'duplicate-selection')
            self.assertNotIn('private', str(denied.exception))
            self.assertEqual(self.invoke(BATCH), (1, {'error': {'code': 'duplicate-selection'}}, ''))

    def test_batch_disallows_managed_or_mutating_options(self):
        for args in (BATCH[:3] + BATCH[5:], BATCH + ('--database-url', 'not-used'),
                     BATCH + ('--approve',), BATCH + ('--build',)):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as found:
                cli.main(args)
            self.assertEqual(found.exception.code, 2)

    def test_explicit_brief_uses_exact_offline_reader_and_is_always_compact_ascii(self):
        brief = {'format': 'tuldok_decision_proposal_brief_v1', 'revision': REV, 'compare_to': NEW,
                 'scientific_verification': False,
                 'choices': [{'note': 'decision.json', 'rationale': 'Recheck café'},
                             {'note': 'missing.json', 'error': {'code': 'missing-proposal'}}],
                 'rules': [], 'reports': [], 'notice': 'No scientific verification.'}
        reopen = Mock(return_value=brief)
        core = types.SimpleNamespace(reopen_many=reopen)
        scope = BATCH + ('--brief', '--absolute-summary-side', 'candidate')
        expected = (json.dumps(brief, ensure_ascii=True, separators=(',', ':')) + '\n').encode('ascii')
        with patch.object(tuldok_project, 'decision_proposal', core, create=True), patch.object(
                v1, 'open_decision_proposals', side_effect=AssertionError('must not fetch the full batch')):
            self.assertEqual(self.invoke_raw(scope), (0, expected, ''))
            reopen.assert_called_once_with('project', ['decision.json', 'missing.json'], brief=True,
                                           revision=REV, compare_to=NEW, absolute_summary_side='candidate')
            self.assertEqual(self.invoke_raw(scope + ('--compact',)), (0, expected, ''))

    def test_brief_refusal_uses_existing_cli_error_without_diagnostic_or_partial_output(self):
        class Refused(ValueError):
            code = 'brief-too-large'

        core = types.SimpleNamespace(Refused=Refused, reopen_many=Mock(
            side_effect=Refused('/private/authored-content.json')))
        with patch.object(tuldok_project, 'decision_proposal', core, create=True):
            self.assertEqual(self.invoke_raw(BATCH + ('--brief',)), (1, b'{"error":{"code":"brief-too-large"}}\n', ''))
        for args in (PREVIEW, OPEN, PLAN):
            with self.subTest(command=args[1]), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as denied:
                cli.main(args + ('--brief',))
            self.assertEqual(denied.exception.code, 2)

    def test_optional_arithmetic_through_exact_offline_cli_and_v1(self):
        fixture = proposal_fixture.DecisionProposalTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.report_fixture()
        rule = proposal_fixture.valid()
        rule['endpoint'].update(metric='cost', units='ms/output', statistic='median', operation='absolute_summary')
        for item, bounds in zip(rule['explanations'], ([2, 3], [4, 5])):
            item['favor_range'] = bounds
        fixture.write('notes/rule.json', rule)
        basis = fixture.commit('Commit the literal arithmetic range inputs')
        # A regular evidence citation to the same exact bytes does not select an
        # aggregate comparator. Only the explicit report input enables arithmetic.
        selections = fixture.selection | {'revision': basis,
            'evidence': [{'scope': 'project', 'path': 'notes/prior.json'}]}
        linked = v1.preview_decision_proposal(**selections, comparison_report='notes/prior.json')
        unlinked = v1.preview_decision_proposal(**selections)
        self.assertEqual(linked['evidence'], unlinked['evidence'])
        for key in ('blob', 'sha256'):
            self.assertEqual(linked['evidence'][0][key], linked['comparison_report'][key])
        fixture.write('notes/linked.json', linked)
        fixture.write('notes/unlinked.json', unlinked)
        revision = fixture.commit('Commit the same report citation with and without an explicit comparator')
        project = str(fixture.project)
        single = ('decision-proposal', 'open', project, 'linked.json', '--revision', revision)
        batch = ('decision-proposal', 'open-many', project, 'linked.json', 'absent.json', 'unlinked.json',
                 '--revision', revision)
        notes = ['linked.json', 'absent.json', 'unlinked.json']
        legacy = v1.open_decision_proposal(project, notes[0], revision=revision)
        self.assertNotIn('absolute_summary_membership', legacy)
        self.assertEqual(self.invoke(single), (0, legacy, ''))
        normal = v1.open_decision_proposals(project, notes, revision=revision)
        self.assertEqual(self.invoke(batch), (0, normal, ''))
        self.assertNotIn('absolute_summary_membership', normal[2]['result'])
        for side, expected in (('baseline', '4.0'), ('candidate', '2.0')):
            with self.subTest(side=side):
                flag = ('--absolute-summary-side', side)
                opened = v1.open_decision_proposal(project, notes[0], revision=revision, absolute_summary_side=side)
                self.assertEqual(self.invoke(single + flag), (0, opened, ''))
                rows = v1.open_decision_proposals(project, notes, revision=revision, absolute_summary_side=side)
                self.assertEqual(self.invoke(batch + flag + ('--compact',)), (0, rows, ''))
                self.assertEqual(rows[0]['result'], opened)
                self.assertEqual(rows[1], {'note': notes[1], 'error': {'code': 'missing-proposal'}})
                self.assertEqual(rows[2]['result']['absolute_summary_membership'], {
                    'state': 'unavailable', 'reason': 'no-linked-report', 'side': side, 'scientific_verification': False})
                status, brief, stderr = self.invoke(batch + flag + ('--brief',))
                self.assertEqual((status, stderr), (0, ''))
                self.assertFalse(brief['scientific_verification'])
                matched, _, cited_only = brief['choices']
                self.assertEqual(matched['citations'], cited_only['citations'])
                self.assertEqual(matched['report_check']['state'], 'checked')
                self.assertEqual(matched['absolute_summary_membership'], {
                    'state': 'arithmetic-membership', 'contains_value': [side == 'candidate', side == 'baseline']})
                self.assertNotIn('report', cited_only)
                self.assertEqual(cited_only['absolute_summary_membership'], {
                    'state': 'unavailable', 'reason': 'no-linked-report'})
                membership = opened.pop('absolute_summary_membership')
                self.assertEqual(membership['endpoint']['side'], side)
                self.assertEqual(membership['value'], expected)
                self.assertEqual(membership['scope_validation'], 'not-performed')
                self.assertFalse(membership['scientific_verification'])
                self.assertEqual(opened, legacy)
        self.assertEqual(fixture.git('status', '--porcelain'), '')

    def test_rechecked_median_misses_both_ranges_and_does_not_clear_changed_group_inputs(self):
        from tuldok_project import decision_rule, group_membership

        fixture = proposal_fixture.DecisionProposalTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        project = fixture.project

        def groups(role, group):
            return {'format': group_membership.FORMAT, 'role': role, 'namespace': 'fixture',
                    'unit': 'person', 'coverage': 'declared-complete', 'groups': [group]}

        calibration, evaluation = 'calibration.json', 'evaluation.json'
        fixture.write(calibration, groups('calibration', 'cal'))
        fixture.write(evaluation, groups('evaluation', 'separate'))
        rule = proposal_fixture.valid()
        rule['endpoint'].update(metric='cost', units='ms/output', statistic='median', operation='absolute_summary')
        for explanation, bounds in zip(rule['explanations'], ([0, 1], [3, 4])):
            explanation['favor_range'] = bounds
        rule['inconclusive'] = 'Neither declared range is met, or independence has not been established.'
        fixture.write('notes/rule.json', rule)
        report, _ = fixture.report_fixture()  # Authored archived median 2.0; no model ran.
        historical = report['revision']
        note = 'threshold.json'
        fixture.write('notes/' + note, v1.preview_decision_proposal(**(fixture.selection | {
            'comparison_report': 'notes/prior.json',
            'inputs': [{'scope': 'project', 'path': path} for path in (calibration, evaluation)],
        })))
        delivery = fixture.commit('Keep the exact decision proposal with its rule and group inputs')
        fixture.write(evaluation, groups('evaluation', 'cal'))
        later = fixture.commit('Change the supplied evaluation group, not the archived metric')

        def check_groups(revision, *, with_archive):
            return decision_rule.read(project, project / 'notes/rule.json',
                                      comparison_path=project / 'notes/prior.json' if with_archive else None,
                                      membership=(revision, calibration, evaluation))

        original_groups = check_groups(historical, with_archive=True)
        self.assertEqual(original_groups['group_membership']['overlap_groups'], 0)
        with self.assertRaises(group_membership.Refused) as mismatch:
            check_groups(later, with_archive=True)
        self.assertEqual(mismatch.exception.reason, 'comparison-revision-or-project-mismatch')
        changed_groups = check_groups(later, with_archive=False)
        self.assertEqual(changed_groups['state'], 'conflicting')
        self.assertEqual(changed_groups['group_membership']['overlap_groups'], 1)

        def inspect(compare_to, *, expected_reason):
            options = dict(revision=delivery, compare_to=compare_to, absolute_summary_side='candidate')
            batches = v1.open_decision_proposals(project, [note], **options)
            [row] = batches
            exact = row['result']
            self.assertEqual(v1.open_decision_proposal(project, note, **options), exact)
            flags = ('decision-proposal', 'open-many', str(project), note,
                     '--revision', delivery, '--compare-to', compare_to, '--absolute-summary-side', 'candidate')
            self.assertEqual(self.invoke(flags + ('--compact',)), (0, batches, ''))
            status, brief, stderr = self.invoke(flags + ('--brief',))
            self.assertEqual((status, stderr), (0, ''))
            [choice] = brief['choices']
            self.assertFalse(brief['scientific_verification'])
            self.assertFalse(exact['scientific_verification'])
            self.assertEqual(exact['original']['comparison_report']['state'], 'checked')
            self.assertEqual(exact['original']['comparison_report']['revision'], historical)
            self.assertEqual(choice['report_check']['state'], 'checked')
            membership = exact['absolute_summary_membership']
            self.assertEqual((membership['value'], membership['scope_validation']), ('2.0', 'not-performed'))
            self.assertFalse(membership['scientific_verification'])
            self.assertEqual([item['contains_value'] for item in membership['membership']], [False, False])
            self.assertEqual(choice['absolute_summary_membership'],
                             {'state': 'arithmetic-membership', 'contains_value': [False, False]})
            for target in (exact['prepared_target'], choice['prepared_target']):
                self.assertEqual((target['state'], target['reason']),
                                 ('blocked' if expected_reason else 'ready-for-preview', expected_reason))
            return choice

        inspect(delivery, expected_reason=None)
        changed = inspect(later, expected_reason='selected-files-changed')
        self.assertEqual(changed['changed_files'],
                         [{'kind': 'input', 'scope': 'project', 'path': evaluation, 'state': 'changed'}])
        self.assertEqual(fixture.git('status', '--porcelain'), '')

    def test_unsupported_side_is_typed_and_not_echoed(self):
        unsupported = 'private-secret-side'
        for command in (OPEN, BATCH):
            with self.subTest(command=command[1]):
                self.assertEqual(self.invoke(command + ('--absolute-summary-side', unsupported)),
                                 (1, {'error': {'code': 'invalid-summary-side'}}, ''))
        for method, notes in ((v1.open_decision_proposal, 'note.json'), (v1.open_decision_proposals, ['note.json'])):
            for side in (unsupported, '', True, ['baseline']):
                with self.subTest(method=method.__name__, side=side), self.assertRaises(v1.Error) as denied:
                    method('project', notes, revision=REV, absolute_summary_side=side)
                self.assertEqual(denied.exception.code, 'invalid-summary-side')
                self.assertNotIn(unsupported, str(denied.exception))
        capability = v1.capabilities()['decision_proposal']['absolute_summary_membership']
        self.assertEqual(capability['sides'], ['baseline', 'candidate'])
        self.assertFalse(capability['scientific_verification'])
        for args in (PREVIEW, PLAN):
            with self.subTest(command=args[1]), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as denied:
                cli.main(args + ('--absolute-summary-side', 'baseline'))
            self.assertEqual(denied.exception.code, 2)

    def test_batch_compact_preserves_every_value_and_ascii_safety(self):
        report = [{'note': 'decision.json', 'result': {'rationale': 'Recheck café\nusing 🔬', 'state': 'changed'}},
                  {'note': 'missing.json', 'error': {'code': 'missing-proposal'}}]
        with patch.object(v1, 'open_decision_proposals', return_value=report):
            status, normal, stderr = self.invoke_raw(BATCH)
            self.assertEqual((status, stderr), (0, ''))
            self.assertEqual(normal, (json.dumps(report, indent=2, ensure_ascii=True) + '\n').encode('ascii'))
            status, compact, stderr = self.invoke_raw(BATCH + ('--compact',))
            self.assertEqual((status, stderr), (0, ''))
            self.assertEqual(compact, (json.dumps(report, ensure_ascii=True, separators=(',', ':')) + '\n').encode('ascii'))
            self.assertEqual(json.loads(compact), json.loads(normal))
            self.assertLess(len(compact), len(normal))
        with patch.object(v1, 'open_decision_proposals', side_effect=v1.Error('private', 'duplicate-selection')):
            self.assertEqual(self.invoke_raw(BATCH + ('--compact',)),
                             (1, b'{"error":{"code":"duplicate-selection"}}\n', ''))

    def test_batch_bad_internal_value_does_not_emit_partial_json(self):
        for value, error in ((float('nan'), ValueError), (object(), TypeError)):
            for args in (BATCH, BATCH + ('--compact',)):
                stdout = io.StringIO()
                report = [{'note': 'first.json', 'result': {'value': 'valid first row'}},
                          {'note': 'second.json', 'result': {'value': value}}]
                with self.subTest(error=error, args=args), patch.object(
                        v1, 'open_decision_proposals', return_value=report), redirect_stdout(stdout):
                    with self.assertRaises(error):
                        cli.main(args)
                self.assertEqual(stdout.getvalue(), '')

    def test_invalid_or_missing_selections_are_usage_errors(self):
        for args in (PREVIEW[:-6], OPEN + ('--build',), OPEN + ('--approve',),
                     OPEN + ('--database-url', 'no-db'), OPEN + ('--output', 'do-not-write')):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as found:
                cli.main(args)
            self.assertEqual(found.exception.code, 2)

    def test_cli_refusal_does_not_echo_foreign_text_paths_or_traces(self):
        with patch.object(v1, 'open_decision_proposal',
                          side_effect=v1.Error('/private/profile/secret.txt', 'unknown-commit')):
            self.assertEqual(self.invoke(OPEN), (1, {'error': {'code': 'unknown-commit'}}, ''))

    def test_target_is_explicit_in_preview(self):
        with patch.object(v1, 'preview_decision_proposal', return_value={}) as preview:
            self.assertEqual(self.invoke(PREVIEW + ('--target', 'steps/control')), (0, {}, ''))
        self.assertEqual(preview.call_args.kwargs['target'], 'steps/control')
        for flag in ('--target', '--compare-to', '--build', '--approve', '--estimate', '--request'):
            with self.subTest(flag=flag), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as found:
                cli.main(PLAN + (flag, 'other'))
            self.assertEqual(found.exception.code, 2)

    def test_comparison_report_is_explicit_and_only_accepted_on_preview(self):
        with patch.object(v1, 'preview_decision_proposal', return_value={}) as preview:
            self.assertEqual(self.invoke(PREVIEW + ('--comparison-report', 'notes/prior.json')), (0, {}, ''))
        self.assertEqual(preview.call_args.kwargs['comparison_report'], 'notes/prior.json')
        for args in (OPEN, PLAN):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as found:
                cli.main(args + ('--comparison-report', 'notes/prior.json'))
            self.assertEqual(found.exception.code, 2)

    def test_plan_requires_profile_and_forwards_to_existing_inspect_route(self):
        with patch.dict('os.environ', {cli.DATABASE_VARIABLE: ''}), patch.object(v1, 'Project') as project:
            self.assertEqual(self.invoke(PLAN), (1, {'error': {'code': 'profile-required'}}, ''))
            project.assert_not_called()
        postgres = types.SimpleNamespace(Error=type('DatabaseError', (Exception,), {}))
        storage = types.SimpleNamespace(StorageError=type('StorageError', (Exception,), {}))
        profile = 'explicit-test-profile'
        report = {'format': 'tuldok_decision_proposal_plan_v1', 'state': 'blocked',
                  'target': 'steps/control', 'counts': {'build': 0}}
        with patch.dict(sys.modules, {'psycopg': postgres, 'metadata': storage}), patch.object(v1, 'Project') as project:
            invoke = PLAN + ('--database-url', profile)
            client = project.return_value.__enter__.return_value
            client.preview_decision_proposal_plan.return_value = report
            self.assertEqual(self.invoke(invoke), (0, report, ''))
            project.assert_called_once_with('project', dsn=profile)
            client.preview_decision_proposal_plan.assert_called_once_with('decision', revision=REV)
            client.preview_decision_proposal_plan.side_effect = v1.Error('private draft', 'stale')
            self.assertEqual(self.invoke(invoke), (1, {'error': {'code': 'stale'}}, ''))
            client.preview_decision_proposal_plan.side_effect = postgres.Error('credential in connection failure')
            self.assertEqual(self.invoke(invoke), (1, {'error': {'code': 'profile-unavailable'}}, ''))

    def test_python_plan_only_calls_service_preview(self):
        client = v1.Project.__new__(v1.Project)
        with patch.object(client, 'call', return_value={'state': 'blocked'}) as call:
            self.assertEqual(client.preview_decision_proposal_plan('decision', revision=REV), {'state': 'blocked'})
        call.assert_called_once_with('decision_proposal_plan', name='decision', revision=REV)

    def test_v1_callers_share_core_and_map_typed_errors(self):
        core = types.SimpleNamespace()

        class Refused(ValueError):
            code = 'stale'

        core.Refused = Refused
        forwarded = []

        def preview(directory, **selection):
            forwarded.append((directory, selection))
            return {'scientific_verification': False}

        def reopen(directory, note, **selection):
            forwarded.append((directory, note, selection))
            raise Refused('/private/profile/secret.txt')

        core.preview, core.reopen = preview, reopen
        chosen = dict(revision=REV, question='Research question', rationale='Why now',
                      next_test='Investigate', rule='notes/rule.json',
                      evidence=[{'scope': 'project', 'path': 'evidence.json'}],
                      inputs=[{'scope': 'code', 'path': 'data.csv'}])
        with patch.object(tuldok_project, 'decision_proposal', core, create=True):
            self.assertEqual(v1.preview_decision_proposal('project', **chosen), {'scientific_verification': False})
            self.assertEqual(v1.preview_decision_proposal(
                'project', comparison_report='notes/prior.json', **chosen), {'scientific_verification': False})
            with self.assertRaises(v1.Error) as found:
                v1.open_decision_proposal('project', 'decision.json', revision=REV)
        self.assertEqual(forwarded, [('project', chosen), ('project', {**chosen, 'comparison_report': 'notes/prior.json'}),
                                      ('project', 'decision.json', {'revision': REV, 'compare_to': None})])
        self.assertEqual(found.exception.code, 'stale')
        self.assertNotIn('secret', str(found.exception))


if __name__ == '__main__':
    unittest.main()
