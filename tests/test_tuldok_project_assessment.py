"""Published CSV, local product provenance and scientific decisions are independent."""
from contextlib import redirect_stdout
import csv
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_tuldok_project_builds as fixture
from tuldok_project import assessment, check, comparing, replay, results, snapshot, store, v1
from tuldok_project.__main__ import main


def policy():
    return {'tolerances': {'error': {'absolute': 0, 'relative': 0}}, 'objectives': [
        {'title': 'Beat zero', 'subject': 'fit-a', 'metric': 'error', 'baseline': 'zero', 'at_most': 1},
        {'title': 'Bound absolute error', 'subject': 'fit-a', 'metric': 'error', 'at_most': 2}]}


class Criteria(unittest.TestCase):
    def test_metric_subject_and_control_belong_to_the_benchmark(self):
        doc = json.loads((fixture.FIXTURE / 'project/benchmarks/score.json').read_text())
        for field, value in [('metric', 'not-measured'), ('subject', 'absent'), ('baseline', 'fit-a')]:
            doc['assessment'] = policy()
            doc['assessment']['objectives'][0][field] = value
            problems = []
            check._check_benchmark(doc, 'score.json', lambda *p: problems.append(p[:3]))
            self.assertEqual(problems, [('error', 'score.json', '/assessment/objectives/0/' + field)])

    def test_limits_are_inclusive_and_relative_to_the_publication(self):
        def row(value):
            return results.SummaryRow('zero', 'error', '', 1, 0, value, value, value, value, value, value, '', '')
        for old, new, expected in [(8, 9, 0), (8, 9.125, 1), (0, -0.25, 0), (0, -0.251, 1)]:
            report = assessment._compare('error', {'absolute': .25, 'relative': .125}, ['zero'], 1,
                                         ['mean'], [row(old)], [row(new)])
            self.assertEqual(report['mismatches'], expected)
        for old, new in [([], []), ([row(1)], []), ([], [row(1)])]:
            report = assessment._compare('error', {'absolute': 0, 'relative': 0}, ['zero'], 1, ['mean'], old, new)
            self.assertEqual(report['mismatches'], 1)

    def test_single_statistic_exposes_both_values_without_changing_difference_examples(self):
        def compare(before, after, fields=('mean',)):
            def rows(values):
                return [results.SummaryRow('pair', 'votes', '', 1, 0, v, v, v, v, v, v, '', '') for v in values]
            return assessment._compare('votes', {'absolute': .25, 'relative': 0}, ['pair'], 1,
                                       fields, rows(before), rows(after))

        metric = compare([0], [.25])
        self.assertEqual(metric['statistic'], dict(subject='pair', group='', field='mean', published=0, local=.25))
        self.assertEqual(metric['examples'], [])
        with redirect_stdout(io.StringIO()) as output:
            from tuldok_project.__main__ import _print_assessment
            _print_assessment(dict(benchmark='score', reproduction='matched', commit='abc', reason=None,
                                   metrics=[metric], statistics=['mean'], objectives=[]))
        self.assertIn('published 0  local 0.25', output.getvalue())
        self.assertNotIn('statistic', compare([0], []))
        self.assertNotIn('statistic', compare([0], [0], ('mean', 'max')))
        different = compare([0], [1])
        self.assertNotIn('statistic', different)
        self.assertEqual(different['examples'][0]['local'], 1)

    def test_single_case_shows_the_actual_measurement_even_when_the_objective_is_met(self):
        rule = policy()['objectives'][0]
        observations = {('fit-a', 'error'): {'x': ('', 0)}, ('zero', 'error'): {'x': ('', 5)}}
        row = assessment._objective(rule, 1, observations)
        self.assertEqual((row['status'], row['examples']), ('met', [dict(case='x', value=0, target=5)]))
        with redirect_stdout(io.StringIO()) as output:
            from tuldok_project.__main__ import _print_assessment
            _print_assessment(dict(benchmark='score', reproduction='matched', commit='abc', reason=None,
                                   metrics=[], objectives=[row]))
        self.assertIn('x  measured 0  limit 5', output.getvalue())
        self.assertEqual(assessment._objective(rule, 2, observations)['examples'], [])
        for data in observations.values():
            data['y'] = ('', 2)
        self.assertEqual(assessment._objective(rule, 2, observations)['examples'], [])

    def test_limiting_case_uses_fixed_bound_direction_and_breaks_ties_by_case(self):
        for bound, limit, kind, expected in [('at_most', -1, 'maximum', 'a'), ('at_least', -9, 'minimum', 'b')]:
            rule = dict(title='Control', subject='s', metric='m', **{bound: limit})
            cases = [('z', ('', -1)), ('d', ('', -9)), ('a', ('', -1)), ('b', ('', -9))]
            for order in (cases, reversed(cases)):
                row = assessment._objective(rule, 4, {('s', 'm'): dict(order)})
                self.assertEqual(row['examples'], [])
                self.assertEqual(row['limiting_case'], dict(kind=kind, case=expected, value=limit, target=limit))
                with redirect_stdout(io.StringIO()) as output:
                    from tuldok_project.__main__ import _print_assessment
                    _print_assessment(dict(benchmark='b', reproduction='matched', commit='abc', reason=None,
                                           metrics=[], statistics=[], objectives=[row]))
                self.assertIn(f'  {kind}  {expected}  measured {limit}  limit {limit}', output.getvalue())

    def test_no_limiting_case_for_ambiguous_missing_failed_single_or_paired_measurements(self):
        rule = policy()['objectives'][1]
        rows = mock.Mock()
        rows.observations.return_value = [('fit-a', 'error', 'x', 'one', 1),
                                           ('fit-a', 'error', 'x', 'two', 2),
                                           ('fit-a', 'error', 'y', 'one', 1)]
        self.assertNotIn('limiting_case', assessment._Objectives(rows, 'b', [rule], 2).report(rule, {}))
        for data, count in [([0], 1), ([0], 2), ([1, None], 2), ([0, 3], 2), ([float('inf'), 0], 2)]:
            values = {('fit-a', 'error'): {str(i): ('', v) for i, v in enumerate(data)}}
            self.assertNotIn('limiting_case', assessment._objective(rule, count, values))
        values = {(s, 'error'): {'x': ('', 0), 'y': ('', 4)} for s in ('fit-a', 'zero')}
        self.assertNotIn('limiting_case', assessment._objective(policy()['objectives'][0], 2, values))

    def test_misses_cover_every_case_even_when_examples_are_truncated(self):
        rule = policy()['objectives'][1]
        data = {('fit-a', 'error'): {str(i): ('', i) for i in range(16)}}
        row = assessment._objective(rule, 16, data)
        self.assertEqual((row['passed'], row['misses'], len(row['examples'])), (3, 13, 10))
        self.assertIsNone(assessment._objective(rule, 17, data)['misses'])
        self.assertEqual(assessment._objective(dict(rule, at_most=15), 16, data)['misses'], 0)

    def test_case_decisions_are_local_to_one_benchmark_and_one_bound(self):
        rows = mock.Mock()
        rows.observations.return_value = [('fit-a', 'error', 'x', 'g', 4), ('zero', 'error', 'x', 'g', 3)]
        subjects = {'fit-a': {'run_id': 'r1'}, 'zero': {'run_id': 'r2'}}
        upper = dict(subject='fit-a', metric='error', at_most=2)
        rules = [upper, dict(upper, baseline='zero'), dict(upper, at_most=5),
                 dict(subject='fit-a', metric='error', at_least=2)]
        with mock.patch.object(assessment, '_objective', wraps=assessment._objective) as evaluate:
            for name in ('one', 'two'):
                scores = assessment._Objectives(rows, name, rules, 1)
                self.assertEqual([scores.misses(rule) for rule in rules], [1, 0, 0, 0])
                first = scores.report(dict(upper, title='First'), subjects)
                second = scores.report(dict(upper, title='Second'), subjects)
                self.assertIsNot(first['examples'][0], second['examples'][0])
                self.assertEqual(second['examples'][0]['selection']['benchmark'], name)
                self.assertEqual(second['rule']['title'], 'Second')
            self.assertEqual(evaluate.call_count, 8)

    def test_paired_cases_match_by_identity_and_unavailable_is_never_a_pass(self):
        rule = policy()['objectives'][0]
        measured = {('fit-a', 'error'): {'x': ('', 1), 'y': ('', 4)},
                    ('zero', 'error'): {'y': ('', 3), 'x': ('', 2)}}
        row = assessment._objective(rule, 2, measured)
        self.assertEqual((row['status'], row['passed'], row['examples']),
                         ('missed', 1, [{'case': 'y', 'value': 4, 'target': 3}]))
        for other in [{'x': ('', 2)}, {'y': ('', None), 'x': ('', 2)}, {'x': ('', 2), 'y': ('other', 5)}]:
            measured['zero', 'error'] = other
            self.assertEqual(assessment._objective(rule, 2, measured)['status'], 'incomplete')


class Research(fixture.BuildCase):
    def setUp(self):
        super().setUp()
        self.edit('benchmarks/score', lambda doc: doc.update(assessment=policy()))
        self.commit('Declare the error target.')
        self.summary = self.folder / 'results/score.csv'

    def report(self):
        with self.opened() as project:
            return assessment.assess(project, 'score')

    def publish(self):
        self.build_all()
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish control measurements.')
        self.assertEqual(self.report()['reproduction'], 'matched')

    def test_open_checked_case_outside_ranked_page_by_both_run_ids(self):
        self.edit('benchmarks/score', lambda doc: doc['cases'].update(count=60))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
values = [dict(case=f'row-{i:02}', metric='error', value=0 if arguments.name == 'zero' else i + 1)
          for i in range(60)]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case=row['case'], target=0, prediction=row['value'], error=row['value'])
               for row in values], handle)
""" + source[source.index('document = '):])
        self.commit('Record sixty paired predictions in reverse rank order.')
        self.build_all()
        with v1.Project(self.folder) as client:
            receipt = client.evidence(['benchmarks/score'])
            result = client.resume(receipt)
            sample = result['assessments'][0]['objectives'][0]['examples'][0]
            query = sample['selection']
            self.assertEqual(query, dict(benchmark='score', subject='fit-a', metric='error', baseline='zero',
                                         case='row-00', case_group='', run=receipt['runs']['benchmarks/score#fit-a']['run'],
                                         baseline_run=receipt['runs']['benchmarks/score#zero']['run']))
            brief = client.compare('score', 'fit-a', 'zero', 'error')
            self.assertNotIn(sample['case'], [r['case'] for r in brief['rows']])
            with mock.patch.object(assessment.builds, 'status', wraps=assessment.builds.status) as status, \
                    mock.patch.object(store.Project, '_benchmark_document', side_effect=AssertionError('second lookup')), \
                    mock.patch('tuldok_project.benchmark_evidence._content', side_effect=AssertionError('second read')):
                detail = client.inspect_case(query)
                status.assert_called_once()
            self.assertEqual(detail['selected'], sample['case'])
            self.assertEqual(len(detail['rows']), 1)
            self.assertEqual(detail['trace'][0]['prediction'], sample['value'])
            self.assertEqual(detail['comparison']['trace'][0]['prediction'], 0)
            self.assertEqual(detail['comparison']['counts'], dict(lower=0, higher=1, equal=0, missing=0))
            for invalid in ({}, dict(query, operation='plan')):
                with self.assertRaises(v1.Error) as caught:
                    client.inspect_case(invalid)
                self.assertEqual(caught.exception.code, 'invalid')
            self.assertEqual(detail['lineage'][0]['run'], query['run'])
            self.assertEqual(detail['comparison']['lineage'][0]['run'], query['baseline_run'])
            for invalid in (dict(offset=1), dict(group=''), dict(baseline_run='short')):
                with self.assertRaises(v1.Error):
                    client.call('inspect_cases', **dict(query, **invalid))
            for key in ('case', 'case_group', 'baseline_run', 'run'):
                with self.assertRaises(v1.Error):
                    client.call('inspect_cases', **{k: v for k, v in query.items() if k != key})
            for invalid in (dict(run='0' * 32), dict(baseline_run='0' * 32),
                            dict(case_group='other'), dict(case='missing')):
                with self.assertRaises(v1.Error) as caught:
                    client.inspect_case(dict(query, **invalid))
                self.assertEqual(caught.exception.code, 'stale')
        path = self.temporary / 'case.json'
        path.write_text(json.dumps(query))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['inspect-case', str(self.folder), str(path), '--json']), 0)
        self.assertEqual(json.loads(out.getvalue()), detail)
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['inspect-case', str(self.folder), str(path)]), 0)
        for field in ('run', 'baseline_run'):
            self.assertIn(query[field], out.getvalue())
        old = self.products('benchmarks/score')
        prediction = Path(old[0]['directory']) / 'predictions.json'
        prediction.write_bytes(b'!' + prediction.read_bytes()[1:])
        with v1.Project(self.folder) as client, self.assertRaises(v1.Error):
            client.inspect_case(query)
        self.build_all()
        with v1.Project(self.folder) as client, self.assertRaises(v1.Error) as caught:
            client.inspect_case(query)
        self.assertEqual(caught.exception.code, 'stale')

    def test_passing_case_from_replay_opens_only_the_selected_producer(self):
        self.build_all()
        with v1.Project(self.folder) as client:
            note = client.handoff(['benchmarks/score'])
            result = client.resume(note)
            objective = result['assessments'][0]['objectives'][1]
            self.assertEqual(objective, client.call('assess', benchmark='score')['objectives'][1])
            sample = objective['limiting_case']
            query = sample['selection']
            self.assertEqual(query['case'], sample['case'])
            self.assertEqual(query['run'], next(f['run'] for f in result['files'] if f['subject'] == 'fit-a'))
            self.assertEqual(client.inspect_case(query)['rows'][0]['value'], sample['value'])
            with self.assertRaises(v1.Error) as stale:
                client.inspect_case(dict(query, run='0' * 32))
            self.assertEqual(stale.exception.code, 'stale')

    def test_handoff_carries_only_distinct_absolute_upper_limits(self):
        def limits(doc):
            rules = doc['assessment']['objectives']
            rules.extend([dict(rules[1], title='Another title'),
                          dict(title='Floor', subject='zero', metric='error', at_least=0)])
        self.edit('benchmarks/score', limits)
        self.commit('Include repeated and lower limits.')
        self.build_all()
        selection = ['benchmarks/score']
        explicit = dict(benchmark='score', subject='zero', metric='error', above=0)
        with v1.Project(self.folder) as client:
            self.assertNotIn('counts', client.evidence(selection))
            with mock.patch.object(assessment, '_observations', wraps=assessment._observations) as reads:
                note = client.handoff(selection)
                reads.assert_called_once()
            self.assertIn('| Validation | `score` | `fit-a` | `error` | 2 | 0/6 |', note)
            with mock.patch.object(assessment, '_objective', wraps=assessment._objective) as evaluate:
                response = client.resume(note)
                self.assertEqual(evaluate.call_count, 3)  # One relative, one ceiling, one floor.
                self.assertEqual(client.resume(note), response)
                self.assertEqual(evaluate.call_count, 6)
            objectives = response['assessments'][0]['objectives']
            self.assertEqual([o['rule']['title'] for o in objectives],
                             ['Beat zero', 'Bound absolute error', 'Another title', 'Floor'])
            checks = response['count_checks']
            self.assertEqual([row['state'] for row in checks], ['matched'])
            study = dict(question='Fit?', outcome='Below limit', evidence='Cases', limitation='Small',
                         next_experiment='Repeat')
            annotated = client.handoff(selection, study=study)
            self.assertEqual(client.resume(annotated)['count_checks'], checks)
            custom = client.handoff(selection, count_above=[explicit])
            self.assertEqual([row['recorded'] for row in client.resume(custom)['count_checks']],
                             [dict(explicit, count=6, cases=6)])
            with mock.patch.object(assessment, '_observations', return_value={('fit-a', 'error'): {}}):
                incomplete = client.handoff(selection)
                self.assertIn('incomplete', incomplete)
                self.assertNotIn('0/6', incomplete)
                with self.assertRaisesRegex(v1.Error, 'one measured'):
                    client.handoff(selection, count_above=[dict(explicit, subject='fit-a')])
            with mock.patch.object(replay.operations, 'TARGET_LIMIT', 1), mock.patch.object(
                    assessment, 'objective_counts', return_value=[explicit, dict(explicit, above=1)]):
                oversized = client.handoff(selection)
                self.assertIn('too many', oversized)
                self.assertNotIn('6/6', oversized)

    def test_resume_reports_the_same_decision_from_one_inspection(self):
        self.edit('benchmarks/score', lambda doc: doc['assessment']['objectives'][1].update(at_most=0))
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'statistics': ['mean']}))
        self.commit('Compare the mean and require an exact fit.')
        self.publish()
        expected = self.report()
        self.assertEqual(expected['objectives'][1]['status'], 'missed')
        self.assertEqual(expected['statistics'], ['mean'])
        with v1.Project(self.folder) as client:
            requests = [dict(benchmark='score', subject=s, metric='error', above=0) for s in ('fit-a', 'zero')]
            saved = client.evidence(['benchmarks/score'], count_above=requests)
            self.assertEqual(saved['counts'][0]['count'], expected['objectives'][1]['misses'])
            with mock.patch.object(assessment, '_observations', wraps=assessment._observations) as observations, \
                    mock.patch.object(assessment.builds, 'status', wraps=assessment.builds.status) as status, \
                    mock.patch.object(store.Project, '_require_benchmark', side_effect=AssertionError('Read twice')):
                with mock.patch.object(assessment, '_objective', wraps=assessment._objective) as evaluate:
                    result = client.resume(saved)
                    self.assertEqual(evaluate.call_count, 3)  # Two declared rules and a custom count.
                status.assert_called_once()
                observations.assert_called_once()
            self.assertEqual([c['state'] for c in result['count_checks']], ['matched'] * 2)
            self.assertEqual(result['state'], 'matched')
            self.assertEqual(result['assessments'], [expected])
            handoff = client.handoff(['benchmarks/score'])
            self.assertIn('reported assessments', handoff)
            self.assertEqual(client.resume(handoff)['assessments'], [expected])
            path = self.temporary / 'receipt.json'
            path.write_text(json.dumps(saved))
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(['resume', str(self.folder), str(path), '--json']), 0)
            self.assertEqual(json.loads(output.getvalue())['assessments'], [expected])
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(['resume', str(self.folder), str(path)]), 0)
            self.assertIn('Git summary comparison matched', output.getvalue())
            self.assertIn('missed', output.getvalue())
            self.assertIn('outside the limit', output.getvalue())
            saved['runs']['benchmarks/score#zero']['files']['results'] = '0' * 64
            different = client.resume(saved)
            self.assertEqual(different['state'], 'different')
            self.assertEqual(different['assessments'], [expected])
            Path(result['files'][0]['path']).unlink()
            damaged = client.resume(saved)
            self.assertEqual(damaged['state'], 'needs-build')
            self.assertEqual([c['state'] for c in damaged['count_checks']], ['unchecked'] * 2)
            self.assertEqual(damaged['assessments'], [client.call('assess', benchmark='score')])
            self.assertEqual(damaged['assessments'][0]['statistics'], [])
            for row in damaged['assessments'][0]['objectives']:
                self.assertEqual(row['status'], 'pending')
                self.assertIsNone(row['misses'])

    def test_receipt_matches_without_a_published_summary(self):
        score = self.code / 'score.py'
        unavailable = "values[0].update(value=None, reason='absent')"
        score.write_text(score.read_text().replace('if metric:', unavailable + '\nif metric:'))
        self.commit('Keep unavailable rows in the result files.')
        self.build_all()
        with v1.Project(self.folder) as client:
            receipt = client.evidence(['benchmarks/score'])
            report = client.resume(receipt)
        self.assertTrue(report['receipt_check']['all_files_matched'])
        self.assertEqual(report['receipt_check']['matched_observation_rows'], 24)
        with v1.Project(self.folder) as client:
            report = client.resume(receipt, observations=True)
        self.assertTrue(all(row['values'][0]['reason'] == 'absent' for row in report['files']))
        self.assertEqual(report['assessments'][0]['reproduction'], 'unavailable')
        path = self.temporary / 'receipt.json'
        path.write_text(json.dumps(receipt))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['resume', str(self.folder), str(path)]), 0)
        self.assertIn('All declared files matched', out.getvalue())
        self.assertIn('24 observation rows matched', out.getvalue())
        self.assertIn('unavailable entries', out.getvalue())
        self.assertIn('Git summary comparison unavailable', out.getvalue())
        self.assertIn('No summary is committed', out.getvalue())

    def test_a_count_needs_one_finite_measurement_per_case(self):
        self.build_all()
        rule = dict(benchmark='score', subject='fit-a', metric='error', above=0)
        values = [('fit-a', 'error', str(i), 'a', 0.) for i in range(6)]
        with v1.Project(self.folder) as client:
            for rows in (values[:-1], [*values, ('fit-a', 'error', '0', 'b', 1.)],
                         [*values[:-1], ('fit-a', 'error', '5', 'a', None)],
                         [*values[:-1], ('fit-a', 'error', '5', 'a', float('nan'))]):
                with mock.patch('tuldok_project.result_rows.Measurements.observations', return_value=rows):
                    incomplete = client.call('assess', benchmark='score')['objectives'][1]
                    self.assertEqual(incomplete['status'], 'incomplete')
                    self.assertTrue(all('selection' not in e for e in incomplete['examples']))
                    with self.assertRaisesRegex(v1.Error, 'one measured'):
                        client.evidence(['benchmarks/score'], count_above=[rule])

    def test_resume_compares_the_publication_at_the_reviewed_revision(self):
        self.publish()
        published = self.report()
        checked_files = replay._files

        def withdraw_after_review(*args):
            files = checked_files(*args)
            self.summary.unlink()
            self.commit('Withdraw the published summary.')
            return files

        with v1.Project(self.folder) as client:
            saved = client.evidence(['benchmarks/score'])
            with mock.patch.object(replay, '_files', side_effect=withdraw_after_review):
                self.assertEqual(client.resume(saved)['assessments'], [published])
            current = client.resume(saved)
            self.assertEqual(current['state'], 'matched')
            report, = current['assessments']
            self.assertEqual(report['reproduction'], 'unavailable')
            self.assertNotEqual(report['commit'], published['commit'])
            self.assertEqual(report['objectives'], published['objectives'])

    def test_register_after_replay_preserves_protected_results(self):
        self.publish()
        original = self.summary.read_bytes()
        self.write_code('score.py', (self.code / 'score.py').read_text() + '# rerun\n')
        self.commit('Rebuild the evaluator.')
        self.build_all()
        command = ['python', 'score.py', '{output}']
        with self.opened() as project:
            self.assertEqual(project.status()['results_unsaved'], ['score'])
        added = v1.script(self.folder, 'next', command, outputs={'trace': 'cases.csv'}, environment='test-python')
        self.assertEqual(added['saved']['written'], ['steps/next'])
        self.assertEqual(added['saved']['results_written'], [])
        self.assertEqual(self.summary.read_bytes(), original)
        with v1.Project(self.folder, edit=True) as client:
            draft = client.call('draft_script', name='another', command=command, outputs={'trace': 'cases.csv'},
                                environment='test-python')
            self.assertEqual(client.call('status')['results_unsaved'], ['score'])
            client.call('revert_definition', reference=draft['target'])

    def test_register_refuses_unpublished_ordinary_results(self):
        command = ['python', 'score.py', '{output}']
        self.edit('benchmarks/score', lambda doc: doc.pop('assessment'))
        original = self.summary.read_bytes() if self.summary.exists() else None
        self.commit('Ordinary summaries would be written on save.')
        self.build_all()
        with self.opened() as project:
            self.assertEqual(project.status()['results_unsaved'], ['score'])
        with self.assertRaises(v1.Error) as pending:
            v1.script(self.folder, 'later', command, outputs={'trace': 'cases.csv'}, environment='test-python')
        self.assertEqual(pending.exception.code, 'conflict')
        self.assertFalse((self.folder / 'steps/later.json').exists())
        self.assertEqual(self.summary.read_bytes() if self.summary.exists() else None, original)

    def legacy_publication(self):
        self.publish()
        lines = [line.rsplit(',', 1)[0] for line in self.summary.read_text().splitlines()]
        revision = snapshot.head(self.folder)
        cited = [lines[0]]
        for line in lines[1:]:
            fields = line.split(',')
            fields[-2] = revision
            cited.append(','.join(fields))
        self.summary.write_text('\n'.join(cited) + '\n')
        self.commit('Legacy publication with a cited revision')
        self.assertEqual(self.report()['reproduction'], 'matched')
        return lines

    def test_decimal_settings_bind_published_inputs_even_when_outputs_round_to_the_same_value(self):
        path = self.folder / 'recipes/fit-a.json'
        first, second = '2.00000000000000001', '2.00000000000000002'
        text = path.read_text().replace('"settings_file": "settings/fit-a.json"',
                                        '"settings": {"steps": 4, "scale": ' + first + '}')
        path.write_text(text)
        self.commit('Use a decimal control.')
        self.publish()
        original = self.summary.read_bytes()
        path.write_text(text.replace(first, second))
        self.commit('Change only the last decimal place.')
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.assertEqual(len(self.build_all()['steps']), 2)
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('fit-a', report['reason'])
        self.assertEqual([(m['comparisons'], m['mismatches']) for m in report['metrics']], [(12, 0)])
        self.assertEqual(self.summary.read_bytes(), original)

    def test_cited_chain_distinguishes_equal_fits_and_keeps_numeric_comparisons(self):
        self.legacy_publication()
        original = self.summary.read_bytes()
        self.edit('recipes/fit-a', lambda d: d.update(title='Renamed fit'))
        self.write_code('estimate.py', 'print(42)\n')
        self.commit('Unrelated edits')
        self.assertEqual(self.report()['reproduction'], 'matched')
        self.write_code('settings/fit-a.json', '{"steps": 2, "scale": 3.0}\n')
        self.commit('Same fit from different training parameters')
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.assertEqual(len(self.build_all()['steps']), 2)
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('fit-a', report['reason'])
        self.assertIn('input', report['reason'])
        self.assertEqual([(m['comparisons'], m['mismatches']) for m in report['metrics']], [(12, 0)])
        self.assertEqual(self.summary.read_bytes(), original)
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)

    def test_cited_chain_uses_delivered_bytes_and_rejects_missing_sources(self):
        self.legacy_publication()
        previous = self.summary.read_text()
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# method change\n')
        self.commit('Change training source only')
        self.build_all()
        self.assertEqual(self.report()['reproduction'], 'unavailable')
        self.git('rm', '-q', 'code/train.py')
        self.commit('Cited source is absent')
        incomplete = snapshot.head(self.folder)
        self.git('restore', '--source', 'HEAD~1', 'code/train.py')
        rows = previous.splitlines()
        self.summary.write_text(previous.replace(rows[1].split(',')[-2], incomplete))
        self.commit('Cite revision lacking the training source')
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('fit-a', report['reason'])
        self.assertEqual(report['metrics'][0]['comparisons'], 12)

    def test_cited_steps_require_complete_execution_settings(self):
        self.legacy_publication()
        previous = self.summary.read_text()
        revision = previous.splitlines()[1].split(',')[-2]
        dataset = self.folder / 'datasets/numbers.json'
        original = dataset.read_bytes()
        for step in ('import', 'freeze', 'annotate'):
            with self.subTest(step=step):
                dataset.write_text(json.dumps(dict(json.loads(original), run={'step': step})))
                self.commit('Historical step missing required settings')
                incomplete = snapshot.head(self.folder)
                dataset.write_bytes(original)
                self.summary.write_text(previous.replace(revision, incomplete))
                self.commit('Restore the valid dataset and cite the incomplete step')
                self.assertTrue(check.check_folder(self.folder).ok)
                report = self.report()
                self.assertEqual(report['reproduction'], 'unavailable')
                self.assertIn('datasets/numbers.json', report['reason'])
                self.assertIn('/run/settings', report['reason'])
                self.assertEqual([(m['comparisons'], m['mismatches']) for m in report['metrics']], [(12, 0)])
                self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
        self.summary.write_text(previous)
        self.commit('Restore the original citation')
        self.assertEqual(self.report()['reproduction'], 'matched')

    def test_unbound_legacy_publication_requires_its_original_benchmark(self):
        lines = self.legacy_publication()
        self.summary.write_text('\n'.join(lines) + '\n')
        self.commit('Unattributed publication')
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('producer evidence', report['reason'])

    def test_identical_numbers_after_a_training_edit_need_a_new_publication(self):
        self.publish()
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# revised method\n')
        self.commit('Change only the training source')
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.build_all()
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('fit-a', report['reason'])
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish the revised method')
        self.assertEqual(self.report()['reproduction'], 'matched')
        lines = self.summary.read_text().splitlines()
        self.summary.write_text('\n'.join(line.rsplit(':', 1)[0] for line in lines) + '\n')
        self.commit('Remove input receipts while retaining the subject markers')
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('input', report['reason'])
        self.assertEqual([(m['comparisons'], m['mismatches']) for m in report['metrics']], [(12, 0)])

    def test_equal_statistics_cannot_substitute_for_control_identity(self):
        self.publish()
        old = self.summary.read_text().splitlines()
        self.edit('benchmarks/score', lambda d: d['subjects'][1].update(argument='constant:1'))
        self.commit('Change the baseline algorithm')
        self.assertEqual(len(self.build_all()['steps']), 1)
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('zero', report['reason'])
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish the new baseline')
        self.assertEqual(self.report()['reproduction'], 'matched')
        lines = self.summary.read_text().splitlines()
        changed = [new.rsplit(',', 1)[0] + ',' + previous.rsplit(',', 1)[1]
                   for previous, new in zip(old, lines, strict=True)]
        self.summary.write_text('\n'.join(changed) + '\n')
        self.commit('Keep the new numbers and cite the earlier producer')
        self.assertEqual(self.report()['reproduction'], 'unavailable')

    def test_matching_numbers_for_a_different_producer_cannot_verify_reproduction(self):
        self.publish()
        raw = self.summary.read_text()
        self.assertIn('recipes/fit-a', raw)
        self.summary.write_text(raw.replace('recipes/fit-a', 'recipes/fit-b'))
        self.commit('Change the cited producer only')
        report = self.report()
        self.assertEqual(report['reproduction'], 'unavailable')
        self.assertIn('different recipe', report['reason'])

    def test_equal_length_changes_invalidate_only_dependent_results(self):
        self.publish()
        for ref, subject, name, steps, subjects in [
                ('recipes/fit-a', '', 'weights.json', 2, ['fit-a']),
                ('datasets/numbers', '', 'numbers.json', 3, ['fit-a', 'zero']),
                ('benchmarks/score', 'zero', 'values.json', 1, ['zero'])]:
            with self.subTest(product=ref):
                row = next(p for p in self.products(ref) if p['subject'] == subject)
                path = Path(row['directory'], name)
                data, before = path.read_bytes(), path.stat()
                try:
                    path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
                    self.assertEqual(self.report()['reproduction'], 'pending')
                    plan = self.plan('benchmarks/score')
                    self.assertEqual(plan['counts']['build'], steps)
                    self.assertEqual(plan['steps'][-1]['subjects']['run'], subjects)
                    self.assertIn('content', self.status()[ref]['causes'][0])
                    with self.opened() as project, self.assertRaises(store.ProjectError) as error:
                        project.save(publish_results='score')
                    self.assertEqual(error.exception.code, 'stale')
                finally:
                    path.write_bytes(data)
                self.assertEqual(self.report()['reproduction'], 'matched')

    def test_incomplete_run_evidence_and_changed_rows_cannot_certify_research(self):
        self.publish()
        for sql, jobs in [
            ("UPDATE {schema}.runs SET dependencies = NULL WHERE reference = 'recipes/fit-a'", 2),
            ("UPDATE {schema}.result_summaries SET run_id = NULL WHERE subject = 'fit-a' AND metric = 'error'", 1),
            ("UPDATE {schema}.result_values SET value = 99 WHERE subject = 'fit-a' AND case_id = 'case-0'", 1),
        ]:
            with self.opened() as project:
                project._execute(sql)
            report = self.report()
            self.assertEqual(report['reproduction'], 'pending')
            self.assertIn('fit-a', report['reason'])
            self.assertEqual(report['metrics'], [])
            with self.opened() as project, self.assertRaises(store.ProjectError):
                comparing.gather_compare(project, ['recipes/fit-a'])
            with self.opened() as project, self.assertRaises(store.ProjectError):
                project.save(publish_results='score')
            self.assertEqual(len(self.build_all()['steps']), jobs)
            self.assertEqual(self.report()['reproduction'], 'matched')

    def test_upgrade_reconstructs_the_original_chain_without_rebuilding(self):
        self.build_all()
        with self.opened() as project:
            original = project._execute("SELECT id, measurement_identity FROM {schema}.runs ORDER BY id").fetchall()
            project._execute("ALTER TABLE {schema}.runs DROP COLUMN measurement_identity")
        with self.opened() as project:
            restored = project._execute("SELECT id, measurement_identity FROM {schema}.runs ORDER BY id").fetchall()
            self.assertEqual(restored, original)
            self.assertEqual(project.save(publish_results='score')['results_written'], ['score'])
        self.commit('Publish upgraded measurements')
        self.assertEqual(self.report()['reproduction'], 'matched')
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)

    def test_incomplete_or_inconsistent_receipt_offers_selective_recovery(self):
        self.publish()
        for change in ("measurement_identity = NULL, dependencies = NULL",
                       "measurement_identity = split_part(measurement_identity, ':', 1)",
                       "measurement_identity = split_part(measurement_identity, ':', 1) || ':' || repeat('0', 64)",
                       "measurement_identity = NULL, inputs = jsonb_set(inputs, ARRAY['{{recipe}}','reference'],"
                       " to_jsonb('recipes/fit-b'::text))"):
            with self.subTest(change=change):
                previous = self.summary.read_bytes()
                with self.opened() as project:
                    project._execute("UPDATE {schema}.runs SET " + change + " WHERE id IN (SELECT run_id FROM "
                                     "{schema}.products WHERE current AND subject = 'fit-a')")
                self.assertEqual(self.report()['reproduction'], 'pending')
                with self.opened() as project, self.assertRaises(store.ProjectError):
                    project.save(publish_results='score')
                self.assertEqual(self.summary.read_bytes(), previous)
                self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 1)
                self.assertEqual(self.ran(self.build_all()), [('benchmarks/score', 'fit-a', 'succeeded')])
                self.assertEqual(self.report()['reproduction'], 'matched')

    def test_older_products_require_a_new_observation_before_verification(self):
        self.publish()
        with self.opened() as project:
            project._execute("UPDATE {schema}.products SET content_sha256 = NULL WHERE reference = 'recipes/fit-a'")
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.assertIn('no content digest', self.status()['recipes/fit-a']['causes'][0])
        self.assertEqual(self.ran(self.build_all()), [('recipes/fit-a', '', 'succeeded'),
                                                       ('benchmarks/score', 'fit-a', 'succeeded')])
        self.assertEqual(self.report()['reproduction'], 'matched')

    def test_unavailable_git_comparison_cannot_verify_a_match(self):
        self.publish()
        for code in ('git-failed', 'not-in-git', 'unknown-commit'):
            with self.subTest(code=code), mock.patch.object(
                    snapshot, 'changed_since', side_effect=snapshot.SnapshotError('comparison failed', code)):
                report = self.report()
                self.assertEqual(report['reproduction'], 'pending')
                self.assertIn('freshness is unknown', report['reason'])
                self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 3)
                self.assertTrue(all(row['status'] == 'pending' and 'limiting_case' not in row
                                    for row in report['objectives']))
        self.assertEqual(self.report()['reproduction'], 'matched')

    def test_display_titles_schedule_no_jobs_but_settings_still_do(self):
        self.publish()
        for ref in fixture.TARGETS:
            self.edit(ref, lambda doc: doc.update(title='New display title'))
        self.edit('benchmarks/score', lambda doc: doc['subjects'][0].update(title='Candidate'))
        self.edit('benchmarks/score', lambda doc: doc['metrics'][0].update(title='Distance'))
        self.commit('Rename labels.')
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
        self.assertEqual(self.report()['reproduction'], 'matched')
        self.edit('datasets/numbers', lambda doc: doc['run']['settings'].update(title='Execution setting'))
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 3)

    def test_publication_is_explicit_and_local_save_cannot_move_the_baseline(self):
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.build_all()
        self.assertEqual(self.report()['reproduction'], 'unavailable')
        with self.opened() as project:
            self.assertEqual(project.save()['results_written'], [])
            self.assertFalse(self.summary.exists())
            self.assertEqual(project.save(publish_results='score')['results_written'], ['score'])
        self.assertEqual(self.report()['reproduction'], 'unavailable')
        self.commit('Publish the first measurements.')
        self.assertEqual(self.report()['reproduction'], 'matched')
        self.edit('benchmarks/score', lambda doc: doc.update(description='Record the interpretation of the comparison.'))
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
        self.assertEqual(self.report()['reproduction'], 'matched')
        with self.summary.open() as f:
            rows = list(csv.DictReader(f))
        row = next(r for r in rows if r['metric'] == 'error' and r['subject'] == 'zero')
        row['mean'] = '99'
        with self.summary.open('w') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        self.assertEqual(self.report()['reproduction'], 'matched')
        self.commit('Independently alter the published mean.')
        report = self.report()
        self.assertEqual(report['reproduction'], 'different')
        self.assertEqual(report['metrics'][0]['mismatches'], 1)
        self.assertEqual(report['metrics'][0]['examples'][0]['published'], 99)
        self.assertEqual(report['objectives'][1]['status'], 'met')
        self.edit('benchmarks/score', lambda doc: doc['assessment']['objectives'][1].update(at_most=0))
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
        self.assertEqual(self.report()['objectives'][1]['status'], 'missed')
        self.assertIn('99', self.summary.read_text())
        with redirect_stdout(io.StringIO()) as captured:
            self.assertEqual(main(['assess', str(self.folder), 'benchmarks/score', '--json']), 1)
        self.assertEqual(json.loads(captured.getvalue())['reproduction'], 'different')

    def test_tolerances_alone_still_require_coverage_before_first_publication(self):
        self.edit('benchmarks/score', lambda doc: doc['assessment'].pop('objectives'))
        self.edit('benchmarks/score', lambda doc: doc['cases'].update(count=99))
        self.commit('Declare a larger dataset than the scorer reads.')
        self.build_all()
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.assertIn('99 distinct cases', self.report()['reason'])
        with self.opened() as project, self.assertRaises(store.ProjectError):
            project.save(publish_results='score')
        self.assertFalse(self.summary.exists())

    def test_observation_count_is_per_metric_and_does_not_replace_objective_cases(self):
        def trials(doc):
            doc.pop('cases')
            doc['assessment'].pop('objectives')
            doc['assessment']['tolerances']['error']['observations'] = 6

        self.edit('benchmarks/score', trials)
        self.commit('Six identified trials.')
        self.build_all()
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish all trials.')
        self.assertEqual(self.report()['reproduction'], 'matched')
        self.edit('benchmarks/score', lambda doc: doc['assessment']['tolerances']['error'].update(observations=7))
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
        self.assertIn('7 distinct cases', self.report()['reason'])
        doc = json.loads((self.folder / 'benchmarks/score.json').read_text())
        doc['assessment']['objectives'] = policy()['objectives']
        problems = []
        check._check_benchmark(doc, 'score.json', lambda *p: problems.append(p[2]))
        self.assertIn('/cases/count', problems)

    def test_file_only_and_manually_replaced_values_do_not_count_as_a_reproduction(self):
        self.build_all()
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish the score.')
        product = next(p for p in self.products('benchmarks/score') if p['subject'] == 'zero')
        with self.opened() as project:
            project.import_values((Path(product['directory']) / 'values.json').read_bytes())
            with self.assertRaises(store.ProjectError) as raised:
                project.save(publish_results='score')
            self.assertEqual(raised.exception.code, 'stale')
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.assertEqual(self.ran(self.build_all()), [('benchmarks/score', 'zero', 'succeeded')])
        self.assertEqual(self.report()['reproduction'], 'matched')
        store.drop_project(self.project_id)
        self.assertEqual(self.report()['reproduction'], 'pending')

    def test_a_scratch_ancestor_does_not_attest_a_clean_benchmark(self):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        self.assertEqual(self.report()['reproduction'], 'pending')
        self.assertEqual(self.report()['objectives'][0]['status'], 'pending')
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 3)
        self.assertEqual(len(self.ran(self.build_all())), 4)
        self.assertEqual(self.report()['reproduction'], 'unavailable')
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
