"""The brief changes transport, not selected Git evidence or rechecking."""
from copy import deepcopy
from decimal import Decimal
import json
import unittest
from unittest.mock import patch

import test_decision_proposal as proposal_fixture
from test_next_test_decision_rule import valid
from tuldok_project import decision_proposal as d, decision_brief as brief, saved_comparison, snapshot


class DecisionBriefTests(unittest.TestCase):
    def setUp(self):
        self.fixture = proposal_fixture.DecisionProposalTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def make(self, different_rule=False, large=False):
        f = self.fixture
        f.report_fixture()
        rule = valid()
        rule['endpoint'].update(metric='cost', units='ms/output', statistic='median', operation='absolute_summary')
        rule['explanations'][0]['favor_range'] = [2, 3]
        rule['explanations'][1]['favor_range'] = [4, 5]
        if large:
            rule['held_fixed'] = [('😀' * 200) + str(i) for i in range(12)]
        f.write('notes/first-rule.json', json.dumps(rule, ensure_ascii=False))
        alternate = deepcopy(rule)
        alternate['explanations'][0]['favor_range'] = [4, 5]
        alternate['explanations'][1]['favor_range'] = [1, 2]
        if different_rule:
            f.write('notes/other-rule.json', json.dumps(alternate, ensure_ascii=False))
        basis = f.commit('Freeze explicitly proposed rules with prior report')
        f.selection.update(revision=basis, comparison_report='notes/prior.json')
        for name in ('first', 'second'):
            spec = f.selection | {'rule': 'notes/other-rule.json' if name == 'second' and different_rule else
                                          'notes/first-rule.json',
                                  'next_test': 'Authored ' + name}
            f.write(f'notes/{name}.json', d.preview(**spec))
        return f.commit('Save both authored alternatives')

    def test_exact_pins_are_deduplicated_with_no_additional_git(self):
        f = self.fixture
        rev = self.make()
        names = ('first.json', 'second.json')
        with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            old = d.reopen_many(f.project, names, revision=rev, absolute_summary_side='candidate')
            old_calls = git.call_count
        with (patch.object(snapshot, '_git', wraps=snapshot._git) as git,
              patch.object(saved_comparison, 'check_review_bytes', wraps=saved_comparison.check_review_bytes) as check):
            output = d.reopen_many(f.project, names, revision=rev, absolute_summary_side='candidate', brief=True)
            self.assertEqual(git.call_count, old_calls)
            check.assert_called_once()
        self.assertEqual(output['format'], brief.FORMAT)
        self.assertFalse(output['scientific_verification'])
        self.assertEqual(output['project'], old[0]['result']['proposal']['project'])
        self.assertEqual(len(output['reports']), 1)
        self.assertEqual(len(output['rules']), 1)
        report = output['reports'][0]
        self.assertEqual(report['statistics']['median'], {'baseline': 4.0, 'candidate': 2.0})
        self.assertEqual(report['membership_values']['median'], '2.0')
        self.assertEqual(report['pairing'], 'unavailable')
        self.assertEqual(report['sampling_unit'], 'unknown')
        for i, (choice, full) in enumerate(zip(output['choices'], old)):
            with self.subTest(i=i):
                view = full['result']
                self.assertEqual(choice['source']['blob'], view['proposal_source']['blob'])
                self.assertEqual(choice['report'], 0)
                self.assertEqual(choice['rule'], 0)
                self.assertEqual(choice['next_test'], view['proposal']['next_test'])
                self.assertEqual(choice['absolute_summary_membership']['contains_value'], [True, False])
                self.assertEqual(output['rules'][0]['source']['blob'], view['proposal']['rule']['blob'])
                self.assertEqual(report['source']['blob'], view['proposal']['comparison_report']['blob'])
        self.assertEqual(f.git('status', '--porcelain'), '')
        encode = lambda v: len(json.dumps(v, ensure_ascii=True, separators=(',', ':')).encode())+1
        self.assertLess(encode(output), encode(old))

    def test_independent_rule_and_per_row_error_and_stale_report(self):
        f = self.fixture
        rev = self.make(different_rule=True)
        output = d.reopen_many(f.project, ['second.json', 'missing.json', 'first.json', '../invalid.json'],
                               revision=rev, absolute_summary_side='candidate', brief=True)
        self.assertEqual(len(output['rules']), 2)
        self.assertEqual(len(output['reports']), 1)
        self.assertEqual(output['choices'][1]['error']['code'], 'missing-proposal')
        self.assertIsNone(output['choices'][-1]['note'])
        self.assertEqual(output['choices'][-1]['error']['code'], 'invalid-path')
        self.assertEqual(output['choices'][0]['absolute_summary_membership']['contains_value'], [False, True])
        self.assertEqual(output['choices'][2]['absolute_summary_membership']['contains_value'], [True, False])
        with patch.object(saved_comparison, 'check_review_bytes',
                          side_effect=snapshot.SnapshotError('Internal detail', 'stale')):
            bad = d.reopen_many(f.project, ['first.json'], revision=rev, absolute_summary_side='candidate', brief=True)
        self.assertEqual(bad['reports'], [])
        self.assertEqual(bad['choices'][0]['report_check'], {'state':'refused', 'reason':'stale'})
        self.assertEqual(bad['choices'][0]['absolute_summary_membership']['reason'], 'historical-report-not-checked')
        self.assertNotIn('Internal detail', json.dumps(bad))

    def test_bounded_ascii_fails_closed_without_changing_full_response(self):
        f = self.fixture
        rev = self.make(large=True)
        self.assertEqual(len(d.reopen_many(f.project, ['first.json', 'second.json'], revision=rev)), 2)
        with self.assertRaisesRegex(d.Refused, '^brief-too-large$'):
            d.reopen_many(f.project, ['first.json', 'second.json'], revision=rev, brief=True)
        self.assertEqual(f.git('status', '--porcelain'), '')

    def test_checked_numeric_bound_and_identifiers_are_never_trimmed_as_prose(self):
        f = self.fixture
        self.make()
        rule = valid()
        units = 'ms/output-' + 'u' * 320
        rule['sampling']['unit'] = 'instrument-' + 'i' * 350
        rule['endpoint'].update(metric='cost', units=units, statistic='median', operation='absolute_summary',
                                scope='authored scope ' * 50)
        rule['explanations'][0]['favor_range'] = ['BOUND', 3]
        rule['explanations'][1]['favor_range'] = [4, 5]
        # Produce exact finite Decimal token after 350 digits, where a shortened
        # prefix would be at the tested median 2 while the original is above it.
        bound = '2.' + '0' * 349 + '1'
        self.assertGreater(Decimal(bound), Decimal(2))
        raw = json.dumps(rule).replace('"BOUND"', bound)
        f.write('notes/exact-rule.json', raw)
        for name in ('short', 'long'):
            location = f.project / f'benchmarks/{name}.json'
            value = json.loads(location.read_text())
            value['metrics'][0]['units'] = units
            f.write(f'benchmarks/{name}.json', value)
        evidence = f.commit('Use exact comparator units and a precision-sensitive rule')
        verified = saved_comparison.compare(f.project, revision=evidence, baseline_benchmark='short',
                                            baseline_subject='fit', candidate_benchmark='long',
                                            candidate_subject='fit', metric='cost')
        f.write('notes/exact-report.json', verified)
        basis = f.commit('Save exact checked comparator')
        f.write('notes/exact.json', d.preview(**(f.selection | {'revision': basis, 'rule': 'notes/exact-rule.json',
                                                                'comparison_report': 'notes/exact-report.json'})))
        revision = f.commit('Freeze precision-sensitive test alternative')
        result = d.reopen_many(f.project, ['exact.json'], revision=revision, brief=True,
                               absolute_summary_side='candidate')
        presented = result['rules'][0]
        self.assertTrue(presented['truncated'])  # Only the long scope narrative.
        self.assertEqual(presented['explanations'][0]['favor_range'], [bound, '3'])
        self.assertEqual(presented['endpoint']['units'], units)
        self.assertEqual(presented['sampling']['unit'], rule['sampling']['unit'])
        projection = result['choices'][0]['absolute_summary_membership']
        self.assertEqual(projection['contains_value'], [False, False])

    def test_checked_side_units_do_not_inherit_the_authored_rule(self):
        f = self.fixture
        self.make()
        for name, units in (('short', 'seconds/output'), ('long', None)):
            location = f.project / f'benchmarks/{name}.json'
            definition = json.loads(location.read_text())
            if units is None:
                del definition['metrics'][0]['units']
            else:
                definition['metrics'][0]['units'] = units
            f.write(f'benchmarks/{name}.json', definition)
        evidence = f.commit('Use different units, including one undeclared unit')
        verified = saved_comparison.compare(f.project, revision=evidence, baseline_benchmark='short',
                                            baseline_subject='fit', candidate_benchmark='long',
                                            candidate_subject='fit', metric='cost')
        f.write('notes/literal-units.json', verified)
        basis = f.commit('Save a checked report with its original units')
        note = d.preview(**(f.selection | {'revision': basis, 'rule': 'notes/first-rule.json',
                                           'comparison_report': 'notes/literal-units.json'}))
        f.write('notes/literal-units-proposal.json', note)
        revision = f.commit('Freeze literal-unit proposal')
        result = d.reopen_many(f.project, ['literal-units-proposal.json'], revision=revision, brief=True,
                               absolute_summary_side='candidate')
        checked = result['reports'][0]
        choice = result['choices'][0]
        self.assertEqual(result['rules'][0]['endpoint']['units'], 'ms/output')
        self.assertEqual(checked['baseline']['units'], 'seconds/output')
        self.assertIsNone(checked['candidate']['units'])
        self.assertEqual(choice['endpoint_alignment']['baseline_units'], 'differs')
        self.assertEqual(choice['endpoint_alignment']['candidate_units'], 'unknown')
        self.assertEqual(choice['absolute_summary_membership'], {'state':'refused',
                                                                 'reason':'incompatible-declarations'})

    def test_same_relative_path_in_two_scopes_remains_distinct(self):
        f = self.fixture
        self.make()
        f.write('source/input.csv', 'unchanged project file')
        basis = f.commit('Add project file with the same relative path as the code selection')
        # The fixture's exact code root is the parent repository, not the project directory.
        choices = f.selection | {'revision': basis, 'rule': 'notes/first-rule.json', 'inputs': [
            {'scope':'project', 'path':'source/input.csv'}, {'scope':'code', 'path':'source/input.csv'},
        ]}
        f.write('notes/scope-check.json', d.preview(**choices))
        revision = f.commit('Freeze two distinct source scopes using the same relative path')
        f.write('../source/input.csv', 'change only the code selection')
        comparison = f.commit('Change only the code source')
        result = d.reopen_many(f.project, ['scope-check.json'], revision=revision, compare_to=comparison, brief=True)
        choice = result['choices'][0]
        self.assertEqual(choice['changed_files'], [
            {'kind':'input', 'scope':'code', 'path':'source/input.csv', 'state':'changed'},
        ])

    def test_ordinary_brief_does_not_read_cited_method_body_or_infer_projection(self):
        f = self.fixture
        rev = self.make()
        original_bytes = d._file
        def checked(project, path, limit):
            self.assertNotIn('unrelated', path)
            return original_bytes(project, path, limit)
        with patch.object(d, '_file', side_effect=checked):
            packet = d.reopen_many(f.project, ['first.json'], revision=rev, brief=True)
        self.assertIsNone(packet['absolute_summary_side'])
        self.assertNotIn('absolute_summary_membership', packet['choices'][0])
        self.assertNotIn('membership_values', packet['reports'][0])
