import copy
import json
import unittest
from unittest.mock import patch

from tuldok_project import decision_review as d, run_states

P = 'a' * 32
L = 'b' * 32
C = 'c' * 40
REF = 'steps/model'


def product():
    return dict(reference=REF, subject='', run_id=P, commit=C, scratch=False, adopted=False,
                directory='/private/secret', outputs={'cases': {'role': 'file', 'path': 'secret.csv'}})


def run(run_id=L, state='failed'):
    return dict(reference=REF, id=run_id, state=state, commit=C, exit_status=1,
                argv=['secret'], env={'TOKEN': 'secret'}, problem='secret traceback')


class DecisionReview(unittest.TestCase):
    def test_retained_and_failure_stay_distinct_without_secrets(self):
        result = d.compose(REF, [product()], [run()], output='cases', next_step='Inspect a new validation case.')
        self.assertEqual(result['relation'], 'different-attempt')
        self.assertEqual(result['retained']['producer']['run'], P)
        self.assertEqual(result['latest_attempt']['run'], L)
        self.assertFalse(result['scientific_verification'])
        self.assertNotIn('secret', json.dumps(result))
        self.assertEqual(result['retained']['output']['verification'], 'not-read')
        self.assertEqual(result['proposed_next_step']['state'], 'authored')

    def test_recipe_requires_matching_subjectless_metadata_and_a_named_file_or_weights(self):
        ref = 'recipes/model'
        retained = dict(product(), reference=ref)
        attempt = dict(run(), reference=ref)
        for role in ('file', 'weights'):
            retained['outputs']['cases']['role'] = role
            result = d.compose(ref, [retained], [attempt], output='cases')
            self.assertEqual(result['retained']['output'], dict(name='cases', verification='not-read'))
            self.assertNotIn('secret', json.dumps(result))
        for p, r in ((dict(retained, subject='a'), attempt), (retained, dict(attempt, subject='a')),
                     (product(), attempt), (retained, run())):
            with self.assertRaises(d.Refused):
                d.compose(ref, [p], [r])
        with self.assertRaisesRegex(d.Refused, 'output-not-found'):
            d.compose(REF, [dict(retained, reference=REF)], [run()], output='cases')
        retained['outputs']['cases']['role'] = 'directory'
        with self.assertRaisesRegex(d.Refused, 'output-not-found'):
            d.compose(ref, [retained], [attempt], output='cases')

    def test_absence_and_same_attempt_are_not_success_claims(self):
        self.assertEqual(d.compose(REF, [], [])['relation'], 'no-product')
        self.assertEqual(d.compose(REF, [product()], [])['relation'], 'unknown')
        self.assertEqual(d.compose(REF, [product()], [run(P, 'succeeded')])['relation'], 'retained-is-latest')

    def test_every_persisted_state_remains_distinct_and_never_certifies(self):
        for state in run_states.PERSISTED:
            with self.subTest(state=state):
                result = d.compose(REF, [product()], [run(state=state)])
                self.assertEqual(result['latest_attempt']['state'], state)
                self.assertEqual(result['retained']['producer']['run'], P)
                self.assertEqual(result['relation'], 'different-attempt')
                self.assertFalse(result['scientific_verification'])

    def test_malformed_or_unknown_attempt_states_are_refused(self):
        for state in ('verified', None, [], {}):
            with self.subTest(state=state), self.assertRaisesRegex(d.Refused, 'invalid-metadata'):
                d.compose(REF, [product()], [run(state=state)])

    def test_same_run_requires_compatible_recorded_identity(self):
        for row in (run(P, 'failed'), run(P, 'adopted'), dict(run(P, 'succeeded'), commit='e' * 40)):
            with self.subTest(state=row['state'], commit=row['commit']):
                with self.assertRaisesRegex(d.Refused, 'stale'):
                    d.compose(REF, [product()], [row])
        adopted = d.compose(REF, [dict(product(), adopted=True)], [run(P, 'adopted')])
        self.assertEqual(adopted['relation'], 'retained-is-latest')

    def test_native_scratch_and_adoption_can_have_no_recorded_revision(self):
        current = d.compose(REF, [product()], [dict(run(), scratch=True, commit='')])
        self.assertEqual(current['relation'], 'different-attempt')
        self.assertEqual(current['retained']['producer']['commit'], C)
        self.assertEqual(current['latest_attempt'], {'state': 'failed', 'run': L, 'commit': None,
                                                    'exit_status': 1, 'same_as_producer': False})
        for state, scratch, adopted in [('succeeded', True, False), ('adopted', False, True)]:
            with self.subTest(state=state):
                retained = dict(product(), scratch=scratch, adopted=adopted, commit='')
                latest = dict(run(P, state), scratch=scratch, commit='')
                review = d.compose(REF, [retained], [latest])
                self.assertEqual(review['relation'], 'retained-is-latest')
                self.assertIsNone(review['retained']['producer']['commit'])
                self.assertIsNone(review['latest_attempt']['commit'])
                self.assertFalse(review['scientific_verification'])
                with self.assertRaisesRegex(d.Refused, 'stale'):
                    d.compose(REF, [retained], [dict(latest, commit=C)])
        working_git = d.compose(REF, [product()], [dict(run(), scratch=True)])
        self.assertEqual(working_git['latest_attempt']['commit'], C)

    def test_empty_or_malformed_revision_needs_native_mode(self):
        for bad in (dict(product(), commit=''), dict(product(), commit='', scratch=True, adopted=True),
                    dict(product(), commit=' ', scratch=True), dict(product(), commit=0, adopted=True)):
            with self.subTest(retained=bad['commit'], mode=bad['scratch']):
                with self.assertRaisesRegex(d.Refused, 'invalid-metadata'):
                    d.compose(REF, [bad], [run()])
        for bad in (dict(run(), commit=''), dict(run(), commit='', scratch=False),
                    dict(run(), commit='', scratch=1), dict(run(), commit=' ', scratch=True),
                    dict(run(state='adopted'), commit=''), dict(run(state='adopted'), commit='', scratch='false'),
                    dict(run(state='adopted'), commit='', scratch=True)):
            with self.subTest(latest=bad['commit'], mode=bad.get('scratch')):
                with self.assertRaisesRegex(d.Refused, 'invalid-metadata'):
                    d.compose(REF, [product()], [bad])
        # The native sentinel alone needs a mode flag; already-null legacy metadata is unchanged.
        self.assertIsNone(d.compose(REF, [], [dict(run(state='adopted'), commit=None)])['latest_attempt']['commit'])

    def test_expected_identifiers_refuse_stale(self):
        for opts in ({'expected_producer': L}, {'expected_latest': P}):
            with self.assertRaisesRegex(d.Refused, 'stale'):
                d.compose(REF, [product()], [run()], **opts)
        d.compose(REF, [product()], [run()], expected_producer=P, expected_latest=L)

    def test_confined_selections_and_metadata(self):
        for ref in ('model', 'benchmarks/a', '../steps/a', None):
            with self.assertRaises(d.Refused):
                d.compose(ref, [], [])
        for bad in (dict(product(), reference='steps/other'), dict(product(), commit='secret'),
                    dict(product(), scratch='false')):
            with self.assertRaises(d.Refused):
                d.compose(REF, [bad], [run()])
        with self.assertRaises(d.Refused):
            d.compose(REF, [product(), product()], [run()])
        with self.assertRaises(d.Refused):
            d.compose(REF, [], [], next_step='x' * 2001)
        with self.assertRaises(d.Refused):
            d.compose(REF, [], [], next_step='bad\udcff')

    def test_output_must_be_declared_regular_file(self):
        for products, output in (([], 'cases'), ([product()], 'unknown')):
            with self.assertRaisesRegex(d.Refused, 'output-not-found'):
                d.compose(REF, products, [], output=output)

    def test_public_reads_do_not_launch_and_refuse_changed_projection(self):
        class Project:
            calls = []
            def call(self, name, **args):
                self.calls.append((name, args))
                return {'products': [product()]} if name == 'products' else {'runs': [run()]}
        project = Project()
        result = d.read(project, REF)
        self.assertEqual(result['latest_attempt']['state'], 'failed')
        self.assertEqual([n for n, _ in project.calls], ['products', 'runs', 'products', 'runs'])
        class Changing(Project):
            calls = []
            def call(self, name, **args):
                result = super().call(name, **args)
                if name == 'runs' and len(self.calls) > 2:
                    result['runs'] = [run('d' * 32, 'running')]
                return result
        with self.assertRaisesRegex(d.Refused, 'stale'):
            d.read(Changing(), REF)

    def test_input_selection_does_not_accept_precomputed_results(self):
        class Project:
            def call(self, name, **args):
                return {'products': []} if name == 'products' else {'runs': []}
        with self.assertRaisesRegex(d.Refused, 'invalid-input-selection'):
            d.read(Project(), REF, input_check={'state': 'verified'})
        with patch('tuldok_project.decision_rule.read', return_value={'scientific_verification': False}) as check:
            result = d.read(Project(), REF, input_check={'directory': '/local', 'rule': 'rule.json'})
        check.assert_called_once_with('/local', 'rule.json')
        self.assertEqual(result['input_check']['run_association'], 'not-established')
        with patch('tuldok_project.decision_rule.read', side_effect=ValueError('SECRET')):
            result = d.read(Project(), REF, input_check={'directory': '/local', 'rule': 'rule.json'})
        self.assertEqual(result['input_check'], {'state': 'refused', 'reason': 'input-check-refused'})
        self.assertNotIn('SECRET', json.dumps(result))
