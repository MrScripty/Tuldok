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
from tuldok_project import assessment, check, comparing, results, snapshot, store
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
                self.assertTrue(all(row['status'] == 'pending' for row in report['objectives']))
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
