"""Exact portable bytes, not a connected run or asserted finding."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_next_test_decision_rule import valid
import test_tuldok_project_saved_comparison as comparison_tests
from tuldok_project import decision_proposal as d, range_projection, results, saved_comparison, snapshot


class DecisionProposalTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.project = self.repo / 'étude'
        self.project.mkdir()
        self.git('init', '-q')
        self.id = 'a' * 32
        self.manifest = {'format': 'tuldok_project_v1', 'id': self.id, 'name': 'Toy',
                         'code_root': '..', 'code_paths': ['source/input.csv']}
        self.write('tuldok.json', self.manifest)
        self.write('notes/rule.json', valid())
        self.write('notes/evidence.json', {'human': 'No outcome.'})
        self.write('notes/other.md', 'Unrelated')
        self.write('../source/input.csv', 'group,label\na,2\nb,3\n')
        self.base = self.commit('pin sources')
        self.selection = dict(directory=self.project, revision=self.base, question='What changed?',
                              rationale='A group correction may change the interpretation.',
                              next_test='Inspect the changed group on an independent sample.',
                              rule='notes/rule.json', evidence=[dict(scope='project', path='notes/evidence.json')],
                              inputs=[dict(scope='code', path='source/input.csv')])

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), '-c', 'user.name=Fixture',
                                        '-c', 'user.email=fixture@example.invalid', *args], text=True).strip()

    def write(self, path, value):
        path = self.project / path
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            path.write_bytes(value)
        else:
            path.write_text(value if isinstance(value, str) else json.dumps(value), encoding='utf-8')

    def commit(self, label):
        self.git('add', '--all')
        self.git('commit', '-qm', label)
        return self.git('rev-parse', 'HEAD')

    def saved(self):
        self.proposal = d.preview(**self.selection)
        self.write('notes/proposal.json', self.proposal)
        return self.commit('author and commit a proposal')

    def target_fixture(self):
        self.step = {'format': 'tuldok_definition_v1', 'kind': 'step', 'title': 'Toy next experiment',
                     'run': {'command': ['python', 'review.py'], 'environment': 'environments/python'}}
        self.write('steps/next.json', self.step)
        self.base = self.commit('Author the next experiment definition')
        self.selection.update(revision=self.base, target='steps/next')

    def test_exact_target_reopens_with_inert_readiness_only(self):
        self.target_fixture()
        rev = self.saved()
        read = d.reopen(self.project, 'proposal.json', revision=rev)
        expected_path = 'étude/steps/next.json'
        pin = read['proposal']['target']['definition']
        self.assertEqual(read['proposal']['target']['reference'], 'steps/next')
        self.assertEqual(pin['repository_path'], expected_path)
        self.assertEqual(pin['blob'], self.git('rev-parse', f'{self.base}:{expected_path}'))
        self.assertEqual(read['prepared_target'], {'state': 'ready-for-preview', 'reason': None,
                                                   'reference': 'steps/next', 'revision': rev,
                                                   'definition_blob': pin['blob'],
                                                   'definition_sha256': pin['sha256']})
        self.assertFalse(read['scientific_verification'])
        self.assertNotIn('review.py', json.dumps(read))
        self.assertEqual(read['comparison']['files'][-1]['kind'], 'target')
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_target_readiness_blocks_any_selected_change_and_missing_target(self):
        self.target_fixture()
        rev = self.saved()
        self.write('notes/other.md', 'Unselected text may change')
        unrelated = self.commit('Unrelated change')
        output = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=unrelated)
        self.assertEqual(output['prepared_target']['state'], 'ready-for-preview')
        self.write('steps/next.json', self.step | {'title': 'Corrected target'})
        changed = self.commit('Change selected lookahead target')
        output = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=changed)
        self.assertEqual(output['original']['state'], 'checked')
        self.assertEqual(output['comparison']['files'][-1]['state'], 'changed')
        self.assertEqual(output['prepared_target']['reason'], 'selected-files-changed')
        (self.project / 'steps/next.json').unlink()
        missing = self.commit('Remove previously proposed target')
        output = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=missing)
        self.assertEqual(output['comparison']['files'][-1]['state'], 'missing')
        self.assertEqual(output['prepared_target']['state'], 'blocked')
        unavailable = d.reopen(self.project, 'proposal.json', revision=rev, compare_to='f' * len(rev))
        self.assertEqual(unavailable['prepared_target']['reason'], 'comparison-not-checked')

    def test_exact_target_refuses_tampering_and_non_step_definitions(self):
        self.target_fixture()
        for target in ('next', 'benchmarks/next', 'steps/../next', 'steps/next.json', 'steps/other'):
            with self.subTest(target=target), self.assertRaises(d.Refused):
                d.preview(**(self.selection | {'target': target}))
        self.write('steps/wrong.json', self.step | {'kind': 'recipe'})
        self.write('steps/archived.json', self.step | {'earlier_work': {'rebuild': 'no', 'reason': 'Archive'}})
        bad = self.commit('Commit non-target definitions')
        for target in ('steps/wrong', 'steps/archived'):
            with self.subTest(target=target), self.assertRaisesRegex(d.Refused, 'invalid-target-definition'):
                d.preview(**(self.selection | {'target': target, 'revision': bad}))
        self.saved()
        self.proposal['target']['definition']['sha256'] = 'f' * 64
        self.write('notes/proposal.json', self.proposal)
        tampered = self.commit('Tamper with target digest')
        result = d.reopen(self.project, 'proposal.json', revision=tampered)
        self.assertEqual(result['original']['reason'], 'pin-mismatch')
        self.assertEqual(result['prepared_target']['reason'], 'original-not-checked')
        self.proposal['target']['reference'] = 'steps/archived'
        self.write('notes/proposal.json', self.proposal)
        wrong = self.commit('Tamper with proposed target reference')
        with self.assertRaisesRegex(d.Refused, 'target-pin-mismatch'):
            d.reopen(self.project, 'proposal.json', revision=wrong)

    def report_fixture(self):
        fixture = comparison_tests.SavedComparisonTests()
        fixture.project = self.project
        fixture.benchmark('short', 1, 4.0)
        fixture.benchmark('long', 4, 2.0)
        report_revision = self.commit('Pin prior comparison case summaries')
        checked = fixture.compare(revision=report_revision)
        self.write('notes/prior.json', checked)
        stale = deepcopy(checked)
        stale['candidate']['summary']['statistics']['median'] = 99.0
        self.write('notes/tampered.json', stale)
        self.target_fixture()
        return checked, stale

    def test_explicit_report_rechecked_but_generic_evidence_never_guessed(self):
        checked, _ = self.report_fixture()
        generic = self.selection | {'evidence': [{'scope': 'project', 'path': 'notes/tampered.json'}]}
        old_shape = d.preview(**generic)
        self.assertNotIn('comparison_report', old_shape)
        with self.assertRaisesRegex(d.Refused, '^stale$'):
            d.preview(**(self.selection | {'comparison_report': 'notes/tampered.json'}))
        self.selection['comparison_report'] = 'notes/prior.json'
        rev = self.saved()
        self.write('notes/prior.json', '{uncommitted damage}')
        historical = d.reopen(self.project, 'proposal.json', revision=rev)
        report = historical['original']['comparison_report']
        self.assertEqual({key: value for key, value in report.items()
                          if key not in ('coverage', 'rule_endpoint_alignment')}, {
            'state': 'checked', 'revision': checked['revision'], 'project_path': 'étude',
            'manifest_blob': checked['manifest']['blob'], 'report_blob': self.proposal['comparison_report']['blob'],
        })
        for role in ('baseline', 'candidate'):
            self.assertEqual(report['coverage'][role], {
                'state': 'unknown', 'measured_observations': 64, 'reported_unavailable_observations': 0,
                'declared_expected_observations': None, 'declaration': None,
                'measurement_availability': 'all-reported-measured', 'reported_minus_expected_observations': None,
            })
        self.assertFalse(historical['scientific_verification'])
        self.assertEqual(historical['prepared_target']['state'], 'ready-for-preview')
        change = self.commit('Commit an intentionally changed report')
        changed = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=change)
        self.assertEqual(changed['original'], historical['original'])
        self.assertEqual(changed['comparison']['files'][-1]['kind'], 'comparison-report')
        self.assertEqual(changed['comparison']['files'][-1]['state'], 'changed')
        self.assertEqual(changed['prepared_target']['reason'], 'selected-files-changed')

    def test_linked_report_shows_declared_count_gap_without_changing_v1_report_or_readiness(self):
        fixture = comparison_tests.SavedComparisonTests()
        fixture.project = self.project
        for name, value in (('short', 4.0), ('long', 2.0)):
            fixture.benchmark(name, 1, value)
            doc = fixture.definition(name)
            tolerance = {'absolute': 0.1, 'relative': 0}
            doc['summary'] = {'statistics': ['median']}
            doc['assessment'] = {'tolerances': {'cost': tolerance}}
            doc['cases']['count'] = 8
            if name == 'short':
                tolerance['observations'] = 100
            self.write(f'benchmarks/{name}.json', doc)
            self.write(f'results/{name}.csv', results.write_results([
                replace(fixture.row(value), count=7, unavailable=1),
            ]))
        evidence_revision = self.commit('Record equal counts with different declared coverage')
        checked = fixture.compare(revision=evidence_revision)
        self.assertEqual(checked['factors']['measured_case_count']['state'], 'same')
        self.assertEqual(checked['factors']['unavailable_case_count']['state'], 'same')
        self.assertNotIn('coverage', checked)
        self.write('notes/prior.json', checked)
        self.target_fixture()
        self.selection['comparison_report'] = 'notes/prior.json'
        rev = self.saved()

        # The projected declaration is taken from the historical comparison
        # definition, not today's change or an assumed producer revision.
        fixture.benchmark('short', 99, 12.0)
        current = self.commit('Replace the current benchmark without changing the old report')
        result = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=current)
        report = result['original']['comparison_report']
        self.assertEqual(report['state'], 'checked')
        self.assertEqual(report['coverage'], {
            'metric': 'cost', 'scope': 'reported-ungrouped-row-counts',
            'declaration_basis': 'comparison-revision', 'sampling_unit': 'unknown',
            'case_identity_coverage': 'not-checked', 'fit_scope': 'not-checked',
            'baseline': {
                'state': 'count-differs', 'measured_observations': 7, 'reported_unavailable_observations': 1,
                'declared_expected_observations': 100, 'declaration': 'assessment.tolerances.observations',
                'measurement_availability': 'some-reported-unavailable', 'reported_minus_expected_observations': -92,
            },
            'candidate': {
                'state': 'count-matches', 'measured_observations': 7, 'reported_unavailable_observations': 1,
                'declared_expected_observations': 8, 'declaration': 'cases.count',
                'measurement_availability': 'some-reported-unavailable', 'reported_minus_expected_observations': 0,
            },
        })
        self.assertFalse(result['scientific_verification'])
        self.assertEqual(result['prepared_target']['state'], 'ready-for-preview')
        self.assertEqual(saved_comparison.check_review(self.project, self.project / 'notes/prior.json'), checked)
        completed = subprocess.run([
            sys.executable, '-m', 'tuldok_project', 'decision-proposal', 'open',
            str(self.project), 'proposal.json', '--revision', rev, '--compare-to', current,
        ], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(completed.stdout), result)
        self.assertEqual(completed.stderr, '')
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_linked_report_endpoint_uses_exact_rule_and_declared_units_without_gating(self):
        for metric, candidate_unit, expected in (
            ('cost', 'ms/output', ('matches', 'matches', 'matches')),
            ('accuracy', 'ms/output', ('differs', 'differs', 'matches')),
            ('cost', 's/output', ('differs', 'matches', 'differs')),
            ('cost', None, ('unknown', 'matches', 'unknown')),
        ):
            with self.subTest(metric=metric, candidate_unit=candidate_unit):
                fixture = comparison_tests.SavedComparisonTests()
                fixture.project = self.project
                fixture.benchmark('short', 1, 4.0)
                fixture.benchmark('long', 4, 2.0)
                definition = fixture.definition('long')
                definition['description'] = f'Authored for fixture rule metric: {metric}'
                if candidate_unit is None:
                    del definition['metrics'][0]['units']
                else:
                    definition['metrics'][0]['units'] = candidate_unit
                self.write('benchmarks/long.json', definition)
                previous = self.commit('Record baseline and candidate unit declarations')
                saved = fixture.compare(revision=previous)
                self.write('notes/prior.json', saved)
                rule = valid()
                rule['endpoint'].update(metric=metric, units='ms/output', scope='uninterpreted author text')
                self.write('notes/rule.json', rule)
                self.target_fixture()
                self.selection['comparison_report'] = 'notes/prior.json'
                note = self.saved()
                self.assertNotIn('rule_endpoint_alignment', self.proposal)
                result = d.reopen(self.project, 'proposal.json', revision=note)
                r = result['original']['comparison_report']
                self.assertEqual(r['state'], 'checked')
                state, m, units = expected
                self.assertEqual(r['rule_endpoint_alignment'], {
                    'state': state, 'scope': 'literal-metric-id-and-units', 'metric': m,
                    'baseline_units': 'matches', 'candidate_units': units,
                })
                self.assertNotIn('uninterpreted author text', json.dumps(r))
                self.assertFalse(result['scientific_verification'])
                self.assertEqual(result['original']['rule_check']['state'], 'declared')
                self.assertEqual(result['prepared_target']['state'], 'ready-for-preview')
                self.assertEqual(saved_comparison.check_review(self.project, self.project / 'notes/prior.json'), saved)
                self.assertEqual(self.git('status', '--porcelain'), '')

    def test_linked_report_reuses_exact_historical_revision_and_manifest(self):
        from tuldok_project import v1

        checked, _ = self.report_fixture()
        historical = checked['revision']
        self.selection['comparison_report'] = 'notes/prior.json'
        note_revision = self.saved()
        self.assertEqual(len({historical, self.base, note_revision}), 3)
        # Working files are not the historical report, benchmark or proposal.
        self.write('notes/prior.json', 'not the historical report')
        self.write('notes/proposal.json', 'not the committed proposal')
        self.write('tuldok.json', self.manifest | {'id': 'b' * 32})
        self.write('results/long.csv', 'not the committed summary')
        status = self.git('status', '--porcelain')

        expected = v1.check_saved_evidence_note(self.project, 'prior.json', revision=self.base)
        self.assertEqual(expected, checked)
        for batch in (False, True):
            with self.subTest(batch=batch), patch.object(snapshot, '_git', wraps=snapshot._git) as git:
                if batch:
                    result = v1.open_decision_proposals(self.project, ['proposal.json'],
                                                        revision=note_revision)[0]['result']
                else:
                    result = v1.open_decision_proposal(self.project, 'proposal.json', revision=note_revision)
                calls = [call.args[2:] for call in git.call_args_list]
                # Exactly one regular-manifest tree lookup and one read of its bounded blob
                # at the historical revision; not needed again for citation or comparison.
                manifest_tree_reads = [args for args in calls if args[0] == 'ls-tree' and historical in args
                                       and 'étude/tuldok.json' in args]
                self.assertEqual(len(manifest_tree_reads), 1)
                self.assertEqual(sum(f'{historical}^{{commit}}' in args for args in calls), 1)
                self.assertTrue(any(args[0] == 'ls-tree' and historical in args
                                    and 'étude/results/long.csv' in args for args in calls))
                report = result['original']['comparison_report']
                self.assertEqual((report['state'], report['revision'], report['manifest_blob']),
                                 ('checked', historical, expected['manifest']['blob']))
                self.assertFalse(result['scientific_verification'])
        self.assertEqual(self.git('status', '--porcelain'), status)

    def test_single_and_batch_resolve_each_exact_revision_once_per_read(self):
        revision = self.saved()
        results = []
        for batch in (False, True):
            with patch.object(snapshot, '_git', wraps=snapshot._git) as reads:
                if batch:
                    result = d.reopen_many(self.project, ['proposal.json'], revision=revision)[0]['result']
                else:
                    result = d.reopen(self.project, 'proposal.json', revision=revision)
            results.append(result)
            for commit in (self.base, revision):
                resolutions = [call for call in reads.call_args_list if call.args[2] == 'rev-parse'
                               and f'{commit}^{{commit}}' in call.args]
                self.assertEqual(len(resolutions), 1, (batch, commit))
                manifests = [call for call in reads.call_args_list if call.args[2] == 'ls-tree'
                             and commit in call.args and 'étude/tuldok.json' in call.args]
                self.assertEqual(len(manifests), 1, (batch, commit))
        self.assertEqual(*results)

    def test_reopen_many_reuses_shared_proofs_and_keeps_each_rule_and_note_independent(self):
        self.report_fixture()
        self.selection['comparison_report'] = 'notes/prior.json'
        first = d.preview(**self.selection)
        self.write('notes/a.json', first)
        rule = valid()
        rule['endpoint'].update(metric='cost', units='ms/output')
        self.write('notes/rule-two.json', rule)
        basis = self.commit('Freeze alternate authored rule')
        second = d.preview(**(self.selection | {'revision': basis, 'rule': 'notes/rule-two.json'}))
        self.write('notes/b.json', second)
        invalid_project = deepcopy(first)
        invalid_project['project']['id'] = 'b' * 32
        self.write('notes/foreign.json', invalid_project)
        revision = self.commit('Record both alternatives and a control')
        self.write('notes/prior.json', '{dirty report is out of scope}')
        self.write('notes/a.json', '{dirty proposal is out of scope}')
        notes = ('b.json', 'missing.json', 'foreign.json', 'a.json')
        dirty = self.git('status', '--porcelain')

        singles = []
        with patch.object(snapshot, '_git', wraps=snapshot._git) as reads:
            for note in notes:
                try:
                    item = {'result': d.reopen(self.project, note, revision=revision)}
                except d.Refused as error:
                    item = {'error': {'code': error.code}}
                singles.append({'note': note, **item})
            independent_git_calls = reads.call_count
        with (patch.object(snapshot, '_git', wraps=snapshot._git) as reads,
              patch.object(saved_comparison, 'check_review_bytes',
                           wraps=saved_comparison.check_review_bytes) as verifies):
            batch = d.reopen_many(self.project, notes, revision=revision)
            self.assertLess(reads.call_count, independent_git_calls)
            verifies.assert_called_once()
            d.reopen_many(self.project, ['a.json'], revision=revision)
            self.assertEqual(verifies.call_count, 2)  # Not retained across requests.
        self.assertEqual(batch, singles)
        self.assertEqual(batch[1]['error']['code'], 'missing-proposal')
        self.assertEqual(batch[2]['error']['code'], 'project-mismatch')
        good = [item['result']['original']['comparison_report'] for item in (batch[0], batch[3])]
        self.assertEqual([report['rule_endpoint_alignment']['state'] for report in good], ['matches', 'differs'])
        good[0]['coverage']['baseline']['state'] = 'sentinel'
        self.assertNotEqual(good[1]['coverage']['baseline']['state'], 'sentinel')
        self.assertEqual(self.git('status', '--porcelain'), dirty)

    def test_reopen_many_exact_report_bytes_and_refused_proofs_are_not_reused(self):
        checked, _ = self.report_fixture()
        self.write('notes/another.json', json.dumps(checked, indent=4))
        basis = self.commit('Record equivalent comparison with a different blob')
        self.selection['revision'] = basis
        for note, report in (('a', 'prior'), ('b', 'another')):
            value = d.preview(**(self.selection | {'comparison_report': f'notes/{report}.json'}))
            self.write(f'notes/{note}.json', value)
        revision = self.commit('Record alternate committed report formatting')

        with patch.object(saved_comparison, 'check_review_bytes',
                          wraps=saved_comparison.check_review_bytes) as verifies:
            output = d.reopen_many(self.project, ['a.json', 'b.json'], revision=revision)
        self.assertEqual(verifies.call_count, 2)
        reports = [item['result']['original']['comparison_report'] for item in output]
        self.assertNotEqual(reports[0]['report_blob'], reports[1]['report_blob'])
        self.assertEqual(reports[0]['coverage'], reports[1]['coverage'])

        linked = d.preview(**(self.selection | {'comparison_report': 'notes/prior.json'}))
        self.write('notes/c.json', linked)
        same = self.commit('Record a second proposal sharing exact report bytes')
        # A recoverable failure for one item must not poison the next item.
        checker = saved_comparison.check_review_bytes
        prior = snapshot.SnapshotError('Temporarily unavailable', 'git-failed')
        with patch.object(saved_comparison, 'check_review_bytes',
                          side_effect=[prior, checker(self.project, (self.project / 'notes/prior.json').read_bytes(),
                                                      include_coverage=True)]) as verifies:
            first, second = d.reopen_many(self.project, ['a.json', 'c.json'], revision=same)
        self.assertEqual(verifies.call_count, 2)
        self.assertEqual(first['result']['original']['comparison_report'],
                         {'state': 'unavailable', 'reason': 'git-failed'})
        self.assertEqual(second['result']['original']['comparison_report']['state'], 'checked')

    def test_reopen_many_refusals_and_shared_compare_revision(self):
        revision = self.saved()
        for notes, code in (([], 'selection-count'), (['a.json'] * 5, 'selection-count'),
                            ('proposal.json', 'selection-count'), (['proposal.json'] * 2, 'duplicate-selection')):
            with self.subTest(notes=notes), self.assertRaisesRegex(d.Refused, f'^{code}$'):
                d.reopen_many(self.project, notes, revision=revision)
        with self.assertRaisesRegex(d.Refused, '^invalid-revision$'):
            d.reopen_many(self.project, ['proposal.json'], revision='HEAD')
        with self.assertRaisesRegex(d.Refused, '^invalid-revision$'):
            d.reopen_many(self.project, ['proposal.json'], revision=revision, compare_to='HEAD')
        unknown = 'f' * len(revision)
        rows = d.reopen_many(self.project, ['../off-project.json', 'raw-text', 'proposal.json'],
                             revision=revision, compare_to=unknown)
        self.assertEqual(rows, [{'note': None, 'error': {'code': 'invalid-path'}},
                                {'note': None, 'error': {'code': 'invalid-note-path'}},
                                {'note': 'proposal.json',
                                 'result': d.reopen(self.project, 'proposal.json', revision=revision,
                                                    compare_to=unknown)}])
        self.assertEqual(rows[-1]['result']['comparison']['reason'], 'unknown-commit')
        wrong = d.reopen_many(self.project, ['proposal.json', 'absent.json'], revision=revision,
                              expected_project='b' * 32)
        self.assertEqual([row['error']['code'] for row in wrong], ['project-mismatch', 'project-mismatch'])

    def test_validated_location_reads_keep_path_and_type_guards_without_rediscovery(self):
        self.write('notes/alias.md', 'placeholder')
        alias = self.project / 'notes/alias.md'
        alias.unlink()
        alias.symlink_to('other.md')
        rev = self.commit('Freeze a symlink and a regular file for the Git read')
        located = snapshot.ProjectDocuments(self.project, commit=rev)
        expected = snapshot.file_at(located.top, rev, located._local('notes/other.md'), 1024,
                                    regular_only=True)
        with (patch.object(snapshot, '_repository', side_effect=AssertionError('already located')),
              patch.object(snapshot, '_git', wraps=snapshot._git) as git):
            self.assertEqual(list(located.read_regular({
                located._local('notes/other.md'): 1024,
                located._local('notes/alias.md'): 1024,
            })), [expected, None])
            self.assertEqual(git.call_count, 2)  # One literal directory listing and one verified blob read.
            before = git.call_count
            for bad in ('../source/input.csv', '/etc/hosts', 'étude//notes/other.md', 'étude/./notes/other.md',
                        'étude/notes/other.md/', 'étude/notes/oth' + chr(0) + 'er.md'):
                with self.subTest(bad=bad), self.assertRaises(snapshot.SnapshotError) as failure:
                    list(located.read_regular({bad: 1024, located._local('notes/other.md'): 1024}))
                self.assertEqual(failure.exception.code, 'invalid')
            self.assertEqual(git.call_count, before)  # Refuse before reading any entry.
            with self.assertRaises(snapshot.SnapshotError) as bounded:
                list(located.read_regular({located._local('notes/other.md'): 1}))
            self.assertEqual(bounded.exception.code, 'too-large')

    def test_explicit_frozen_ranges_share_one_report_but_use_each_authored_rule(self):
        checked, _ = self.report_fixture()
        for name, ranges in (('a', ([2, 3], [4, 5])), ('b', ([4, 5], [1, 2]))):
            rule = valid()
            rule['endpoint'].update(metric='cost', units='ms/output', statistic='median',
                                    operation='absolute_summary', scope='unverified author scope')
            for explanation, bounds in zip(rule['explanations'], ranges):
                explanation['favor_range'] = bounds
            self.write(f'notes/{name}-rule.json', rule)
        basis = self.commit('Freeze different authored ranges')
        selections = self.selection | {'revision': basis, 'comparison_report': 'notes/prior.json'}
        for name in ('a', 'b'):
            proposal = d.preview(**(selections | {'rule': f'notes/{name}-rule.json'}))
            self.write(f'notes/{name}.json', proposal)
        revision = self.commit('Commit both next test alternatives')
        filenames = ['a.json', 'b.json']
        default = d.reopen_many(self.project, filenames, revision=revision)
        with patch.object(saved_comparison, 'check_review_bytes',
                          wraps=saved_comparison.check_review_bytes) as verifies:
            projected = d.reopen_many(self.project, filenames, revision=revision, absolute_summary_side='candidate')
        verifies.assert_called_once()
        for i, (normal, option) in enumerate(zip(default, projected)):
            with self.subTest(note=normal['note']):
                receipt = option['result']
                membership = receipt['absolute_summary_membership']
                self.assertEqual({key: value for key, value in receipt.items()
                                  if key != 'absolute_summary_membership'}, normal['result'])
                self.assertEqual(receipt['prepared_target']['state'], 'ready-for-preview')
                self.assertEqual(membership['endpoint'], {'side': 'candidate', 'benchmark': 'benchmarks/long',
                                 'subject': 'fit', 'statistic': 'median'})
                self.assertEqual(membership['value'], '2.0')
                self.assertEqual([item['contains_value'] for item in membership['membership']],
                                 [i == 0, i == 1])
                self.assertFalse(membership['scientific_verification'])
                self.assertEqual(membership['scope_validation'], 'not-performed')
                self.assertEqual(membership['preregistration'], 'unknown')
                self.assertEqual(membership['input_sha256'],
                                 {'rule': receipt['proposal']['rule']['sha256'],
                                  'comparison': receipt['proposal']['comparison_report']['sha256']})
                self.assertEqual(membership['evidence']['revision'], checked['revision'])

        # Compare with the legacy path using one deliberately authored separate binding.
        receipt = projected[0]['result']
        report = receipt['absolute_summary_membership']
        binding = self.root / 'legacy-binding.json'
        binding.write_text(json.dumps({'format': range_projection.FORMAT, 'operation': 'absolute_summary',
                                      'rule_sha256': report['input_sha256']['rule'],
                                      'comparison_sha256': report['input_sha256']['comparison'],
                                      **report['endpoint']}))
        legacy = range_projection.project(self.project, self.project / 'notes/a-rule.json',
                                          self.project / 'notes/prior.json', binding)
        del legacy['input_sha256']['binding']
        self.assertEqual(legacy, report)
        self.assertEqual(d.reopen(self.project, 'a.json', revision=revision, absolute_summary_side='candidate'),
                         receipt)
        baseline = d.reopen(self.project, 'a.json', revision=revision, absolute_summary_side='baseline')
        baseline = baseline['absolute_summary_membership']
        self.assertEqual(baseline['value'], '4.0')
        self.assertEqual([x['contains_value'] for x in baseline['membership']], [False, True])
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_frozen_ranges_are_unavailable_or_refused_without_defaulting(self):
        self.report_fixture()
        selections = self.selection | {'comparison_report': 'notes/prior.json'}
        for name, operation, metric, statistic in (
            ('delta', 'candidate_minus_baseline', 'cost', 'median'),
            ('unspecified', None, 'cost', 'median'),
            ('units', 'absolute_summary', 'accuracy', 'median'),
            ('statistic', 'absolute_summary', 'cost', 'p95'),
        ):
            rule = valid()
            rule['endpoint'].update(metric=metric, units='ms/output', statistic=statistic)
            if operation is not None:
                rule['endpoint']['operation'] = operation
            self.write(f'notes/{name}-rule.json', rule)
        basis = self.commit('Freeze nonprojectable rules')
        notes = ['delta.json', 'unspecified.json', 'units.json', 'statistic.json']
        for note in notes:
            proposal = d.preview(**(selections | {'revision': basis, 'rule': 'notes/' + note[:-5] + '-rule.json'}))
            self.write('notes/' + note, proposal)
        revision = self.commit('Freeze proposals that have no usable projection')
        batch = d.reopen_many(self.project, notes, revision=revision, absolute_summary_side='candidate')
        for result, code in zip(batch, ['unsupported-summary-operation', 'unsupported-summary-operation',
                                        'incompatible-declarations', 'unsupported-summary-statistic']):
            self.assertEqual(result['result']['absolute_summary_membership'], {
                'state': 'refused', 'reason': code, 'side': 'candidate', 'scientific_verification': False,
            })
            self.assertEqual(result['result']['prepared_target']['state'], 'ready-for-preview')

        self.selection['revision'] = revision
        missing = self.saved()
        no_report = d.reopen(self.project, 'proposal.json', revision=missing, absolute_summary_side='baseline')
        self.assertEqual(no_report['absolute_summary_membership'], {
            'state': 'unavailable', 'reason': 'no-linked-report', 'side': 'baseline',
            'scientific_verification': False,
        })
        for side in ('', 'either', ['baseline'], True):
            with self.subTest(side=side), self.assertRaisesRegex(d.Refused, '^invalid-summary-side$'):
                d.reopen_many(self.project, notes, revision=revision, absolute_summary_side=side)

    def test_committed_report_with_matching_pin_still_blocks_if_values_refuse(self):
        self.report_fixture()
        proposal = d.preview(**self.selection)
        # Bytes are authentically pinned, but the selected report's values do not reproduce.
        bad = self.project / 'notes/tampered.json'
        proposal['comparison_report'] = {
            'scope': 'project', 'path': 'notes/tampered.json', 'repository_path': 'étude/notes/tampered.json',
            'blob': self.git('rev-parse', f'{self.base}:étude/notes/tampered.json'),
            'sha256': hashlib.sha256(bad.read_bytes()).hexdigest(),
        }
        self.write('notes/proposal.json', proposal)
        rev = self.commit('Author exact pin for an invalid report')
        result = d.reopen(self.project, 'proposal.json', revision=rev)
        self.assertEqual(result['original']['state'], 'checked')
        self.assertEqual(result['original']['comparison_report'], {'state': 'refused', 'reason': 'stale'})
        self.assertEqual(result['comparison']['files'][-1]['state'], 'unchanged')
        self.assertEqual(result['prepared_target']['reason'], 'comparison-report-not-checked')
        self.assertNotIn('99.0', json.dumps(result))

    def test_report_historical_commit_missing_and_recovery_are_separate_from_proposal_basis(self):
        checked, _ = self.report_fixture()
        self.selection['comparison_report'] = 'notes/prior.json'
        rev = self.saved()
        clone = self.root / 'packet-clone'
        # Both proposal and basis are present, but its prior report is older.
        subprocess.run(['git', 'clone', '-q', '--depth=2', self.repo.as_uri(), str(clone)], check=True)
        path = clone / 'étude'
        result = d.reopen(path, 'proposal.json', revision=rev)
        self.assertEqual(result['original']['state'], 'checked')
        missing = {'state': 'unavailable', 'reason': 'unknown-commit', 'attempted_revision': checked['revision'],
                   'next_action': 'use-authorized-checkout-containing-revision'}
        self.assertEqual(result['original']['comparison_report'], missing)
        self.assertNotEqual(result['original']['revision'], missing['attempted_revision'])
        self.assertEqual(result['prepared_target']['reason'], 'comparison-report-not-checked')
        brief = d.reopen_many(path, ['proposal.json'], revision=rev, brief=True,
                              absolute_summary_side='candidate')
        self.assertEqual(brief['choices'][0]['report_check'], missing)
        self.assertEqual(brief['reports'], [])
        self.assertEqual(brief['choices'][0]['absolute_summary_membership']['reason'],
                         'historical-report-not-checked')
        self.assertEqual(self.git('status', '--porcelain'), '')
        subprocess.run(['git', '-C', str(clone), 'fetch', '-q', '--unshallow', 'origin'], check=True)
        restored = d.reopen(path, 'proposal.json', revision=rev)
        self.assertEqual(restored, d.reopen(self.project, 'proposal.json', revision=rev))
        self.assertEqual(restored['original']['comparison_report']['revision'], checked['revision'])
        self.assertNotIn('attempted_revision', restored['original']['comparison_report'])
        self.assertEqual(restored['proposal']['comparison_report'], result['proposal']['comparison_report'])

    def test_recovery_locator_requires_matching_manifest_shape_and_exact_original_pin(self):
        checked, _ = self.report_fixture()
        fake = 'f' * len(checked['revision'])
        alternatives = {
            'bad-revision': (checked | {'revision': 'HEAD'}, 'invalid-revision', True),
            'wrong-width': (checked | {'revision': fake + 'f' * 24}, 'unknown-commit', True),
            'foreign': (checked | {'project_path': 'elsewhere', 'revision': fake}, 'comparison-project-mismatch', True),
            'bad-manifest': (checked | {'manifest': {'path': '/etc/passwd', 'blob': 'a' * 40},
                                       'revision': fake}, 'unknown-commit', True),
            'wrong-pin': (checked | {'revision': fake}, 'pin-mismatch', False),
        }
        for note, (report, _, _) in alternatives.items():
            self.write(f'notes/{note}-report.json', report)
        basis = self.commit('Freeze malformed and untrusted historical report selectors')
        for note, (_, _, pin_matches) in alternatives.items():
            proposal = d.preview(**(self.selection | {'revision': basis}))
            path = f'notes/{note}-report.json'
            proposal['comparison_report'] = {
                'scope': 'project', 'path': path, 'repository_path': 'étude/' + path,
                'blob': self.git('rev-parse', f'{basis}:étude/{path}'),
                'sha256': hashlib.sha256((self.project / path).read_bytes()).hexdigest() if pin_matches else '0'*64,
            }
            self.write(f'notes/{note}.json', proposal)
        rev = self.commit('Retain examples with explicit untrusted links')
        for note, (_, code, _) in alternatives.items():
            with self.subTest(note=note):
                result = d.reopen(self.project, f'{note}.json', revision=rev)
                state = result['original']['comparison_report']
                self.assertEqual(state['reason'], code)
                self.assertNotIn('attempted_revision', state)
                self.assertNotIn('next_action', state)
                brief = d.reopen_many(self.project, [f'{note}.json'], revision=rev, brief=True)
                self.assertEqual(brief['choices'][0]['report_check'], state)

    def test_explicit_report_checks_historical_project_before_recompute(self):
        checked, _ = self.report_fixture()
        self.write('tuldok.json', self.manifest | {'id': 'b' * 32})
        foreign = self.commit('A different project occupies this historical path')
        self.write('tuldok.json', self.manifest)
        copied = checked | {'revision': foreign, 'manifest': {'path': 'tuldok.json', 'blob': self.git(
            'rev-parse', f'{foreign}:étude/tuldok.json')}}
        self.write('notes/foreign.json', copied)
        self.write('notes/wrong-prefix.json', checked | {'project_path': 'someone/else'})
        self.write('notes/wrong-manifest.json', checked | {'manifest': {'path': 'tuldok.json', 'blob': 'a' * 40}})
        basis = self.commit('Keep these foreign reports as untrusted files')
        with patch.object(saved_comparison, 'check_review_bytes', side_effect=AssertionError('should not read')):
            for name, error in [('foreign', 'comparison-project-mismatch'),
                                ('wrong-prefix', 'comparison-project-mismatch'),
                                ('wrong-manifest', 'comparison-provenance-mismatch')]:
                with self.subTest(name=name), self.assertRaisesRegex(d.Refused, error):
                    d.preview(**(self.selection | {'revision': basis, 'comparison_report': f'notes/{name}.json'}))

    def test_target_omission_preserves_legacy_record_and_result(self):
        rev = self.saved()
        result = d.reopen(self.project, 'proposal.json', revision=rev)
        self.assertNotIn('target', result['proposal'])
        self.assertNotIn('prepared_target', result)

    def test_annotated_tag_is_not_a_proposal_commit(self):
        self.git('tag', '-a', 'annotated', '-m', 'Tag the basis')
        with self.assertRaisesRegex(d.Refused, '^commit-required$'):
            d.preview(**(self.selection | {'revision': self.git('rev-parse', 'annotated')}))

    def test_full_sha256_only_on_sha256_repository(self):
        original = self.repo
        self.repo = self.root / 'sha256'
        subprocess.run(['git', 'init', '-q', '--object-format=sha256', str(self.repo)], check=True)
        self.project = self.repo / 'étude'
        for path in ('étude/tuldok.json', 'étude/notes/rule.json', 'étude/notes/evidence.json',
                     'source/input.csv'):
            dst = self.repo / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes((original / path).read_bytes())
        self.base = self.commit('pin SHA-256 sources')
        self.assertEqual(len(self.base), 64)
        self.selection.update(directory=self.project, revision=self.base)
        with self.assertRaisesRegex(d.Refused, 'invalid-revision'):
            d.preview(**(self.selection | {'revision': self.base[:40]}))
        rev = self.saved()
        with self.assertRaisesRegex(d.Refused, 'invalid-revision'):
            d.reopen(self.project, 'proposal.json', revision=rev[:40])
        checked = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=self.base)
        self.assertEqual(checked['original']['state'], 'checked')
        self.assertEqual(checked['comparison']['state'], 'checked')
        partial = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=self.base[:40])
        self.assertEqual(partial['comparison']['reason'], 'invalid-revision')

    def test_linked_report_reuses_full_sha256_history_without_accepting_a_prefix(self):
        original = self.repo
        self.repo = self.root / 'sha256-links'
        subprocess.run(['git', 'init', '-q', '--object-format=sha256', str(self.repo)], check=True)
        self.project = self.repo / 'étude'
        for path in ('étude/tuldok.json', 'étude/notes/rule.json', 'étude/notes/evidence.json',
                     'source/input.csv'):
            dst = self.repo / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes((original / path).read_bytes())
        self.selection.update(directory=self.project, revision=self.commit('Pin SHA-256 sources'))
        checked, _ = self.report_fixture()
        self.assertEqual(len(checked['revision']), 64)
        self.selection['comparison_report'] = 'notes/prior.json'
        note_revision = self.saved()
        got = d.reopen(self.project, 'proposal.json', revision=note_revision)
        report = got['original']['comparison_report']
        self.assertEqual((report['state'], report['revision'], report['manifest_blob']),
                         ('checked', checked['revision'], checked['manifest']['blob']))
        self.write('notes/short-report.json', checked | {'revision': checked['revision'][:40]})
        basis = self.commit('An abbreviated historical SHA is not an exact report pin')
        with self.assertRaisesRegex(d.Refused, '^invalid-revision$'):
            d.preview(**(self.selection | {'revision': basis, 'comparison_report': 'notes/short-report.json'}))

    def test_preview_and_reopen_are_exact_scoped_and_never_write(self):
        before = self.git('status', '--porcelain')
        expected = d.preview(**self.selection)
        self.assertFalse((self.project / 'notes/proposal.json').exists())
        self.assertEqual(self.git('status', '--porcelain'), before)
        rev = self.saved()
        calls = []
        real = snapshot._git

        def only_reads(directory, purpose, *args, **kw):
            calls.append(args[0]); self.assertIn(args[0], ('rev-parse', 'cat-file', 'ls-tree'))
            return real(directory, purpose, *args, **kw)

        with patch.object(snapshot, '_git', side_effect=only_reads):
            output = d.reopen(self.project, 'proposal.json', revision=rev, expected_project=self.id)
        self.assertTrue(calls)
        self.assertEqual(output['proposal'], expected)
        self.assertEqual(output['proposal_source']['blob'], self.git('rev-parse', f'{rev}:étude/notes/proposal.json'))
        self.assertEqual(output['proposal']['inputs'][0]['blob'], self.git('rev-parse', f'{self.base}:source/input.csv'))
        self.assertEqual(output['proposal']['inputs'][0]['sha256'], hashlib.sha256((self.repo/'source/input.csv').read_bytes()).hexdigest())
        self.assertEqual(output['original']['state'], 'checked')
        self.assertEqual(output['comparison']['state'], 'checked')
        self.assertEqual([v['state'] for v in output['comparison']['files']], ['unchanged']*3)
        self.assertFalse(output['scientific_verification'])
        self.assertNotIn(str(self.root), json.dumps(output))
        self.assertEqual(self.git('status', '--porcelain'), before)

    def test_historical_proposal_ignores_dirty_and_unrelated_then_finds_relevant_delta(self):
        rev = self.saved()
        original = d.reopen(self.project, 'proposal.json', revision=rev)
        self.write('../source/input.csv', 'draft')
        dirty = d.reopen(self.project, 'proposal.json', revision=rev)
        self.assertEqual(dirty, original)
        self.git('restore', 'source/input.csv')
        self.write('notes/other.md', 'Edited unrelated note')
        unrelated = self.commit('unrelated edit')
        after_note = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=unrelated)
        self.assertEqual(original['comparison']['files'], after_note['comparison']['files'])
        self.write('../source/input.csv', 'group,label\na,2\na,3\n')
        (self.project/'notes/evidence.json').unlink()
        fresh = self.commit('correct relevant input, remove obsolete evidence')
        changed = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=fresh)
        self.assertEqual(changed['original'], original['original'])
        self.assertEqual(changed['proposal_source'], original['proposal_source'])
        self.assertEqual([v['state'] for v in changed['comparison']['files']], ['unchanged','missing','changed'])
        self.assertEqual(changed['comparison']['files'][2]['current_blob'], self.git('rev-parse', f'{fresh}:source/input.csv'))

    def test_shallow_missing_basis_and_recovery(self):
        rev = self.saved()
        clone = self.root/'clone'
        subprocess.run(['git', 'clone', '-q', '--depth=1', self.repo.as_uri(), str(clone)], check=True)
        path = clone/'étude'
        shallow = d.reopen(path, 'proposal.json', revision=rev)
        self.assertEqual(shallow['original'], {'revision': self.base, 'state': 'unavailable', 'reason': 'unknown-commit'})
        self.assertEqual(shallow['comparison']['state'], 'not-checked')
        subprocess.run(['git','-C',str(clone),'fetch','-q','--unshallow','origin'], check=True)
        self.assertEqual(d.reopen(path, 'proposal.json', revision=rev), d.reopen(self.project, 'proposal.json', revision=rev))

    def test_tampered_pin_and_unauthorized_project_refuse(self):
        self.saved()
        self.proposal['inputs'][0]['sha256'] = 'b' * 64
        self.write('notes/proposal.json', self.proposal)
        wrong = self.commit('modify pin without source change')
        result = d.reopen(self.project, 'proposal.json', revision=wrong)
        self.assertEqual(result['original']['reason'], 'pin-mismatch')
        self.assertEqual(result['comparison']['state'], 'not-checked')
        with patch.object(d, '_decode', side_effect=AssertionError('read wrong project')):
            with self.assertRaisesRegex(d.Refused, 'project-mismatch'):
                d.reopen(self.project, 'proposal.json', revision=wrong, expected_project='b'*32)

    def test_bound_selectors_and_strict_authored_document(self):
        self.write('../sibling/private.csv', 'SIBLING')
        self.write('notes/linked.json', '{}')
        (self.project/'notes/alias').symlink_to('../notes/linked.json')
        revision = self.commit('unselected files')
        for options, reason in (
            ({'inputs': [{'scope': 'code', 'path': 'sibling/private.csv'}]}, 'external-source-not-listed'),
            ({'inputs': [{'scope': 'project', 'path': '../sibling/private.csv'}]}, 'invalid-path'),
            ({'inputs': [{'scope': 'project', 'path': 'notes/alias'}]}, 'missing-regular-file'),
            ({'inputs': self.selection['inputs'] * 2}, 'duplicate-selection'),
            ({'question': 'bad\udcff'}, 'invalid-authored-text'),
            ({'revision': 'HEAD'}, 'invalid-revision'),
        ):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(d.Refused, reason):
                    d.preview(**(self.selection | {'revision': revision} | options))
        rev = self.saved()
        for note in ('../tuldok.json','/tmp/user.json','proposal\u202e.json'):
            with self.assertRaisesRegex(d.Refused, 'invalid-path'):
                d.reopen(self.project, note, revision=rev)
        self.write('notes/proposal.json', b'{"format":"invalid","format":"duplicate"}')
        with self.assertRaisesRegex(d.Refused, 'invalid-proposal'):
            d.reopen(self.project, 'proposal.json', revision=self.commit('damaged note'))

    def test_ascii_preview_respects_same_size_cap_as_reopen(self):
        with self.assertRaisesRegex(d.Refused, 'proposal-too-large'):
            d.preview(**(self.selection | {key: '😀' * 2000 for key in ('question', 'rationale', 'next_test')}))
        sized = d.preview(**(self.selection | {'question': '😀' * 2000}))
        raw = (json.dumps(sized, ensure_ascii=True, indent=2, allow_nan=False) + '\n').encode('ascii')
        self.write('notes/proposal.json', raw)
        rev = self.commit('save near-bounded ASCII preview')
        self.assertEqual(d.reopen(self.project, 'proposal.json', revision=rev)['proposal'], sized)

    def test_resolved_repository_paths_share_the_roundtrip_cap(self):
        # Parts are valid on disk and selections themselves fit the cap. An
        # absolute project-prefix/code-root join must still fit the pin schema.
        deep = '/'.join(('a' * 180, 'b' * 180))
        local = '/'.join(('notes', 'c' * 180, 'evidence.json'))
        prefix = self.project.parent / deep / self.project.name
        for path in ('tuldok.json', 'notes/rule.json'):
            dst = prefix / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes((self.project / path).read_bytes())
        dst = prefix / local
        dst.parent.mkdir(parents=True)
        dst.write_text('evidence')
        deep_revision = self.commit('deep but supported Git paths')
        self.assertLessEqual(len(local), 512)
        self.assertGreater(len(dst.relative_to(self.repo).as_posix()), 512)
        with self.assertRaisesRegex(d.Refused, 'invalid-path'):
            d.preview(**(self.selection | {'directory': prefix, 'revision': deep_revision,
                                           'evidence': [{'scope': 'project', 'path': local}]}))

        proposal_revision = self.saved()
        shifted = self.repo / deep / ('d' * 180) / 'source/input.csv'
        shifted.parent.mkdir(parents=True)
        shifted.write_bytes((self.repo / 'source/input.csv').read_bytes())
        self.write('tuldok.json', self.manifest | {'code_root': '../' + deep + '/' + 'd' * 180})
        comparison_revision = self.commit('shift code root past portable pin limit')
        result = d.reopen(self.project, 'proposal.json', revision=proposal_revision,
                          compare_to=comparison_revision)
        self.assertEqual(result['original']['state'], 'checked')
        self.assertEqual(result['comparison']['state'], 'partial')
        self.assertEqual(result['comparison']['files'][2]['reason'], 'invalid-path')
        self.assertIsNone(result['comparison']['files'][2]['current_blob'])

    def test_prior_scope_is_not_authorization_for_new_commit(self):
        rev = self.saved()
        self.write('tuldok.json', self.manifest | {'code_paths': ['source']})
        no_allowlist = self.commit('remove exact file permission')
        result = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=no_allowlist)
        self.assertEqual(result['original']['state'], 'checked')
        self.assertEqual(result['comparison']['state'], 'partial')
        self.assertEqual(result['comparison']['files'][2]['reason'], 'external-source-not-listed')
        self.write('tuldok.json', self.manifest | {'id': 'b'*32})
        other = self.commit('change project identity')
        result = d.reopen(self.project, 'proposal.json', revision=rev, compare_to=other)
        self.assertEqual(result['comparison']['reason'], 'project-mismatch')
        self.assertEqual(result['comparison']['files'], [])
