"""Case diagnosis in a transferred Git project without its database or training environment."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1


class Transfer(BuildCase):
    def test_moved_copy_and_clean_clone_recover_live_ranking_without_a_database(self):
        self.assertTrue(self.build('benchmarks/score')['ok'])
        with v1.Project(self.folder) as client:
            live = client.compare('score', 'fit-a', 'zero', 'error', rank='regression')
        outputs = self.temporary / 'outputs'
        saved = run('products', self.folder, '--save-to', outputs)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        copy = outputs.rename(self.temporary / 'received')
        clone = self.temporary / 'clone'
        self.git('clone', '--no-local', '-q', '.', str(clone))
        with patch('psycopg.connect', side_effect=AssertionError):
            report = v1.compare_saved_cases(clone / 'project', copy, 'score', 'fit-a', 'zero', 'error')
        self.assertTrue(report['complete'])
        self.assertEqual(len(report['rows']), 6)
        self.assertEqual(report['candidate']['run_id'], live['lineage'][0]['run'])
        self.assertEqual(report['baseline']['run_id'], live['comparison']['lineage'][0]['run'])
        for saved, actual in zip(report['rows'], live['rows'], strict=True):
            self.assertEqual(saved, dict(case=actual['case'], group=actual['group'], candidate=actual['value'],
                                         baseline=actual['baseline'], difference=actual['value'] - actual['baseline']))


class SavedCases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / 'nested' / 'project'
        fixture = Path(__file__).parent / 'fixtures/tuldok_project/buildable/project'
        shutil.copytree(fixture, self.project)
        self.definition = self.project / 'benchmarks/score.json'
        self.doc = json.loads(self.definition.read_bytes())
        self.doc['summary'] = dict(group_by=['view'])
        self.doc['metrics'][0]['better'] = 'higher'
        self.definition.write_text(json.dumps(self.doc))
        self.git('init', '-q')
        commit = self.commit()
        self.root = Path(temp.name) / 'outputs'
        self.root.mkdir()
        project_id = json.loads((self.project / 'tuldok.json').read_bytes())['id']
        self.rows = []
        self.manifest = dict(format=saved_products.FORMAT, project_id=project_id, products=self.rows)
        for i, subject in enumerate(['fit-a', 'zero'], 1):
            key = str(i) * 32
            (self.root / key).mkdir()
            self.rows.append(dict(reference='benchmarks/score', subject=subject, run_id=key, commit=commit,
                                  scratch=False, adopted=False))
        self.save(0, [('same', 'l', 9), ('same', 'r', 1), ('tie', 'r', 4), ('unknown', 'l', None), ('new', 'r', 3)])
        self.save(1, [('same', 'r', 5), ('tie', 'r', 4), ('same', 'l', 8), ('unknown', 'l', 5), ('old', 'l', 1)])

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.project.parent), '-c', 'user.name=Example',
                                        '-c', 'user.email=test@example.invalid', *args], text=True).strip()

    def commit(self):
        self.git('add', 'project')
        self.git('commit', '-qm', 'Record study')
        return self.git('rev-parse', 'HEAD')

    def record(self):
        (self.root / 'products.json').write_text(json.dumps(self.manifest))

    def save(self, index, values, seconds=()):
        row = self.rows[index]
        folder = self.root / row['run_id']
        observations = [dict(case=k, metric='error', group=dict(view=g), value=v,
                             **(dict(reason='missing') if v is None else {})) for k, g, v in values]
        observations.extend(dict(case=k, metric='seconds', group=dict(view=g), value=v) for k, g, v in seconds)
        doc = dict(format='tuldok_results_v1', benchmark='score', subject=row['subject'],
                   commit='', produced='2026-12-28', values=observations)
        (folder / 'values.json').write_text(json.dumps(doc))
        row['content_sha256'] = integrity.tree_digest(folder)
        self.record()

    def read(self, **kwargs):
        report = v1.compare_saved_cases(self.project, self.root, 'score', 'fit-a', 'zero', 'error', **kwargs)
        spec = v1.capabilities()['offline_evidence']['compare_saved_cases']
        formats = {spec['result_format']: spec['result_keys'], **spec['result_variants']}
        self.assertEqual(set(report), set(formats[report['format']]))
        return report

    def links(self):
        inputs = {row['run_id']: dict(data=dict(run_id='a'*32, reference='datasets/numbers', output='data'))
                  for row in self.rows}
        inputs[self.rows[0]['run_id']]['{recipe}'] = dict(run_id='b'*32, reference='recipes/fit-a', output=None)
        self.manifest.update(format=saved_products.WITH_INPUTS, inputs=inputs)
        self.record()
        return [inputs[row['run_id']] for row in self.rows]

    def duration_scores(self, direction='lower', units='s'):
        self.doc['metrics'][0].update(title='Timing error', better=direction, units=units)
        self.definition.write_text(json.dumps(self.doc))
        self.rows[0]['commit'] = self.commit()
        times = [(str(i), view, i if view == 'l' else 5-i) for i in range(6) for view in ('l', 'r')]
        self.save(0, times, [(case, view, 2) for case, view, _ in reversed(times)])

    def within(self, **options):
        return v1.compare_saved_cases(self.project, self.root, 'score', 'fit-a', None, 'error',
                                      baseline_metric='seconds', **options)

    def test_rank_two_outcomes_of_one_verified_evaluation(self):
        from jsonschema import Draft202012Validator
        self.duration_scores()
        (self.root / self.rows.pop()['run_id']).rename(self.root.parent / 'unrelated')
        self.record()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as verify:
            report = self.within(limit=1)
            self.assertEqual(verify.call_count, 1)
        self.assertEqual(report['evaluation']['run_id'], self.rows[0]['run_id'])
        self.assertFalse(report['fit_lineage_verified'])
        self.assertEqual(report['units'], 's')
        ranking = report['ranking']
        self.assertTrue(ranking['complete'])
        self.assertEqual(ranking['rows'], [dict(case='0', group='view=r', candidate=5, baseline=2, difference=3)])
        self.assertEqual(ranking['omitted'], 11)
        self.assertEqual(ranking['counts']['regressed'], 6)
        self.assertEqual(ranking['counts']['tied'], 2)
        spec = v1.capabilities()['offline_evidence']['compare_saved_cases']
        self.assertEqual(set(report), set(spec['result_variants'][report['format']]))
        check = Draft202012Validator(spec['arguments'])
        call = dict(project='x', directory='y', benchmark='score', subject='fit-a', baseline=None, metric='error')
        self.assertFalse(check.is_valid(call))
        call['baseline_metric'] = 'seconds'
        check.validate(call)
        self.assertFalse(check.is_valid(dict(call, baseline='zero')))
        self.assertFalse(check.is_valid(dict(call, also=['time'])))
        args = ('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'error',
                '--baseline-metric', 'seconds', '--limit', '1')
        cli = run(*args, '--json', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), report)
        text = run(*args, database=False)
        self.assertIn('error minus seconds', text.stdout)
        self.assertIn('one saved evaluation', text.stdout)
        for extra in (['--baseline-metric', 'other'], ['--also', 'other']):
            invalid = run(*args, *extra, '--json', database=False)
            self.assertNotEqual(invalid.returncode, 0)
            self.assertEqual(invalid.stdout, '')
        (self.root / self.rows[0]['run_id'] / 'unexpected').touch()
        with self.assertRaisesRegex(v1.Error, 'identity'):
            self.within()

    def test_within_pair_keeps_the_same_groups_and_levels(self):
        self.duration_scores()
        axis = ['view', 'l', 'r']
        averaged = self.within(average_over=axis)['ranking']
        self.assertEqual(averaged['counts']['regressed'], 6)
        self.assertEqual(averaged['rows'][0]['difference'], 0.5)
        traced = self.within(trace_over=axis, limit=1)['ranking']
        self.assertEqual([p['difference'] for p in traced['rows'][0]['trace']], [-2, 3])
        self.save(0, [('0', 'l', 1), ('1', 'l', None)], [('0', 'r', 1), ('1', 'l', 1)])
        ranking = self.within()['ranking']
        self.assertFalse(ranking['complete'])
        self.assertEqual(ranking['counts'], dict(regressed=0, improved=0, tied=0, unavailable=1,
                                                 candidate_only=1, baseline_only=1))
        cli = run('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'error',
                  '--baseline-metric', 'seconds', database=False)
        self.assertEqual(cli.returncode, 3, cli.stderr)
        with self.assertRaisesRegex(v1.Error, 'matching'):
            self.within(trace_over=axis)

    def test_within_pair_refuses_ambiguous_requests_and_incompatible_scales(self):
        self.duration_scores(direction='higher')
        with self.assertRaisesRegex(v1.Error, 'direction'):
            self.within()
        self.duration_scores(units='ms')
        with self.assertRaisesRegex(v1.Error, 'units'):
            self.within()
        for baseline, other, also in [('zero', 'seconds', []), (None, None, []), (None, 'error', []),
                                      (None, 'seconds', ['extra']), (None, 4, [])]:
            with self.subTest(baseline=baseline, metric=other), self.assertRaises(v1.Error):
                v1.compare_saved_cases(self.project, self.root, 'score', 'fit-a', baseline, 'error',
                                       baseline_metric=other, also=also)

    def test_only_historical_links_apply_to_a_subset_including_a_constant(self):
        expected = self.read()
        self.links()
        self.doc['subjects'][0]['recipe'] = 'recipes/fit-b'
        self.definition.write_text(json.dumps(self.doc))
        self.commit()
        self.assertEqual(self.read(), expected)
        self.assertFalse(expected['fit_lineage_verified'])

    def test_wrong_recorded_links_stop_before_scores_and_identify_the_run(self):
        edits = [lambda a, b: a.pop('{recipe}'), lambda a, b: a['{recipe}'].update(reference='recipes/fit-b'),
                 lambda a, b: b.update({'{recipe}': a['{recipe}']}), lambda a, b: b['data'].update(output=None),
                 lambda a, b: a.update(extra=a['data']), lambda a, b: b.update(dataset=b.pop('data'))]
        for index, edit in zip([0, 0, 1, 1, 0, 1], edits, strict=True):
            with self.subTest(edit=edit):
                edit(*self.links())
                self.record()
                with patch.object(integrity, 'verified_files', side_effect=AssertionError('read score first')):
                    with self.assertRaises(v1.Error) as caught:
                        self.read()
                self.assertIn(self.rows[index]['run_id'], str(caught.exception))
                self.assertIn(self.rows[index]['subject'], str(caught.exception))
        cli = run('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error', '--json',
                  database=False)
        self.assertEqual((cli.returncode, cli.stdout), (1, ''))
        self.assertIn(self.rows[1]['run_id'], cli.stderr)

    def test_changed_input_run_id_during_read_invalidates_the_comparison(self):
        model, _ = self.links()
        capture = integrity.verified_files

        def change(*args, **kwargs):
            values = capture(*args, **kwargs)
            model['{recipe}']['run_id'] = 'c'*32
            self.record()
            return values

        with patch.object(integrity, 'verified_files', change), self.assertRaisesRegex(v1.Error, 'changed'):
            self.read()

    def test_direction_group_counts_and_citations_survive_a_new_checkout_revision(self):
        self.doc['metrics'][0]['better'] = 'lower'
        self.definition.write_text(json.dumps(self.doc))
        self.commit()
        report = self.read()
        self.assertEqual(report['better'], 'higher')
        self.assertEqual(report['counts'], dict(regressed=1, improved=1, tied=1, unavailable=1,
                                                candidate_only=1, baseline_only=1))
        self.assertEqual([(r['case'], r['group'], r['difference']) for r in report['rows']],
                         [('same', 'view=r', -4), ('tie', 'view=r', 0), ('same', 'view=l', 1)])
        self.assertFalse(report['complete'])
        self.assertFalse(report['fit_lineage_verified'])
        self.assertEqual([(item['case'], item['candidate_reason'], item['baseline_reason'])
                          for item in report['missing_examples']],
                         [('unknown', 'missing', None), ('new', None, 'No row'), ('old', 'No row', None)])
        self.assertEqual(report['candidate']['run_id'], self.rows[0]['run_id'])
        short = self.read(limit=1)
        self.assertEqual(short['counts'], report['counts'])
        self.assertEqual(short['rows'], report['rows'][:1])
        self.assertEqual(short['omitted'], 2)
        args = ('compare-saved-cases', self.project, self.root, 'benchmarks/score', 'fit-a', 'zero', 'error')
        done = run(*args, '--json', database=False)
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(json.loads(done.stdout), report)
        text = run(*args, database=False)
        self.assertEqual(text.returncode, 3)
        self.assertIn('Incomplete', text.stdout)
        self.assertIn('view=r', text.stdout)
        self.assertIn('view=l', text.stdout)

    def test_rank_complete_case_means_before_limiting_and_honor_each_direction(self):
        rows = [(str(i), side, i if side == 'l' else 6) for i in range(6) for side in 'lr']
        controls = [(k, side, 4) for k, side, _ in reversed(rows)]
        self.save(0, rows, rows)
        self.save(1, controls, controls)
        option = ('view', 'r', 'l')
        report = self.read(average_over=option, also=['seconds'], limit=1)
        self.assertEqual(report['average_over'], dict(field='view', levels=['r', 'l']))
        self.assertEqual(report['format'], 'tuldok_saved_case_means_v1')
        high, low = report['metrics']
        self.assertEqual(high['rows'], [dict(case='0', group='', candidate=3, baseline=4, difference=-1)])
        self.assertEqual(low['rows'], [dict(case='5', group='', candidate=5.5, baseline=4, difference=1.5)])
        self.assertEqual(high['counts']['tied'], 1)
        self.assertEqual(high['omitted'], 5)
        self.assertEqual(self.read(average_over=option, limit=1)['metrics'], [high])
        args = ('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error',
                '--average-over', *option, '--also', 'seconds', '--limit', '1')
        done = run(*args, '--json', database=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), report)
        self.assertIn('Equal-weight means over view', run(*args, database=False).stdout)
        repeat = run(*args, '--average-over', *option, database=False)
        self.assertEqual(repeat.returncode, 2)
        self.assertIn('once', repeat.stderr)
        single = run(*args[:7], '--average-over', *option, database=False)
        self.assertEqual(single.returncode, 0, single.stderr)
        self.assertIn('Equal-weight means over view', single.stdout)
        (self.root / self.rows[1]['run_id'] / 'unexpected').write_text('changed')
        with self.assertRaises(v1.Error):
            self.read(average_over=option)

    def test_group_means_preserve_other_dimensions_and_reject_a_missing_cell(self):
        self.doc['summary']['group_by'].append('method')
        self.definition.write_text(json.dumps(self.doc))
        commit = self.commit()
        for index, row in enumerate(self.rows):
            row['commit'] = commit
            self.save(index, [(str(i), side, index) for i in range(6) for side in 'lr'])
            folder = self.root / row['run_id']
            path = folder / 'values.json'
            doc = json.loads(path.read_bytes())
            doc['values'] = [dict(v, group=dict(v['group'], method=m), value=v['value'] * scale)
                             for v in doc['values'] for m, scale in [('a', 1), ('b', 2)]]
            path.write_text(json.dumps(doc))
            row['content_sha256'] = integrity.tree_digest(folder)
        self.record()
        report = self.read(average_over=['view', 'l', 'r'])
        self.assertEqual([(r['group'], r['difference']) for r in report['metrics'][0]['rows']],
                         [('method=b', -2)]*6 + [('method=a', -1)]*6)
        doc['values'] = doc['values'][1:2] + doc['values'][3:]
        path.write_text(json.dumps(doc))
        row['content_sha256'] = integrity.tree_digest(folder)
        self.record()
        with self.assertRaisesRegex(v1.Error, 'remaining groups'):
            self.read(average_over=['view', 'l', 'r'])

    def test_refuse_unbalanced_means_even_if_raw_rows_pair(self):
        rows = [(str(i), side, i) for i in range(6) for side in 'lr']
        for bad in (rows[:-1], rows[:-2], rows + [('0', 'extra', 1)], rows[:-1] + [('5', 'r', None)]):
            for n in (0, 1):
                self.save(n, bad)
            with self.assertRaises(v1.Error):
                self.read(average_over=['view', 'l', 'r'])
        self.save(0, rows)
        self.save(1, [('other' if k == '5' else k, s, v) for k, s, v in rows])
        with self.assertRaisesRegex(v1.Error, 'match'):
            self.read(average_over=['view', 'l', 'r'])
        for option in ([], 'view', ['view', 'l'], ['view', 'l', 'l'], ['view', 'l', 1],
                       ['view', '', 'r'], ['other', 'l', 'r']):
            with self.assertRaises(v1.Error):
                self.read(average_over=option)

    def test_multiple_metrics_share_only_the_verified_inputs(self):
        values = [(str(i), 'l', i) for i in range(6)]
        controls = [(str(i), 'l', 2) for i in range(6)]
        self.save(0, values, values[:-1])
        self.save(1, controls, controls)
        originals = [v1.compare_saved_cases(self.project, self.root, 'score', 'fit-a', 'zero', m, limit=1)
                     for m in ('error', 'seconds')]
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.read(also=['seconds'], limit=1)
        self.assertEqual(capture.call_count, 2)
        self.assertEqual(report['format'], 'tuldok_saved_case_metrics_v1')
        metrics = report['metrics']
        self.assertEqual([m['complete'] for m in metrics], [True, False])
        self.assertEqual([m['rows'][0]['case'] for m in metrics], ['0', '4'])
        shared = {k: v for k, v in report.items() if k not in ('format', 'metrics')}
        self.assertEqual([dict(format='tuldok_saved_cases_v1', **shared, **m) for m in metrics], originals)
        args = ('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error',
                '--also', 'seconds', '--limit', '1')
        cli = run(*args, '--json', database=False)
        self.assertEqual(cli.returncode, 3, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), report)
        text = run(*args, database=False)
        self.assertEqual(text.returncode, 3)
        self.assertEqual(text.stdout.count('Candidate fit-a'), 1)
        self.assertIn('seconds · lower is better', text.stdout)
        self.assertIn('Incomplete', text.stdout)
        self.save(0, values, values)
        self.assertEqual(run(*args, database=False).returncode, 0)
        (self.root / self.rows[1]['run_id'] / 'extra').touch()
        with self.assertRaisesRegex(v1.Error, 'identity'):
            self.read(also=('seconds',))

    def test_no_partial_answer_for_invalid_or_absent_extra_metrics(self):
        self.assertEqual(self.read(also=[]), self.read())
        for invalid in (None, 'seconds', ['error'], ['seconds', 'seconds'], [[]], ['missing']):
            with self.subTest(also=invalid), self.assertRaises(v1.Error):
                self.read(also=invalid)
        with self.assertRaisesRegex(v1.Error, '16'):
            self.read(also=[f'm{i}' for i in range(16)])
        cli = run('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error',
                  '--also', 'seconds', '--json', database=False)
        self.assertEqual((cli.returncode, cli.stdout), (1, ''))
        self.assertIn('No seconds measurements', cli.stderr)

    def test_same_missing_case_on_both_sides_and_stable_order_at_limit(self):
        values = [('one', 'b', 1), ('one', 'a', 1), ('two', 'a', 1)]
        self.save(0, values)
        self.save(1, values[::-1])
        report = self.read(limit=2)
        self.assertEqual(report['cases'], dict(candidate=2, baseline=2, declared=6))
        self.assertFalse(report['complete'])
        self.assertEqual(report['counts']['tied'], 3)
        self.assertEqual([x['group'] for x in report['rows']], ['view=a', 'view=b'])
        self.assertEqual(report['omitted'], 1)

    def test_two_commits_with_one_definition_and_lower_is_better(self):
        self.doc['metrics'][0]['better'] = 'lower'
        self.doc['cases']['count'] = 2
        self.definition.write_text(json.dumps(self.doc))
        self.rows[0]['commit'] = self.commit()
        self.save(0, [('a', 'l', 1), ('b', 'r', 4)])
        self.save(1, [('b', 'r', 1), ('a', 'l', 2)])
        with self.assertRaisesRegex(v1.Error, 'definitions differ'):
            self.read()
        (self.project / 'notes.txt').write_text('Later note')
        self.rows[1]['commit'] = self.commit()
        self.record()
        with patch('psycopg.connect', side_effect=AssertionError):
            report = self.read()
        self.assertTrue(report['complete'])
        self.assertEqual([r['case'] for r in report['rows']], ['b', 'a'])
        self.assertEqual(report['counts']['regressed'], 1)
        self.assertEqual(report['counts']['improved'], 1)
        cli = run('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn('lower is better', cli.stdout)

    def test_only_verified_files_and_stable_inventory_are_used(self):
        file = self.root / self.rows[1]['run_id'] / 'values.json'
        raw = file.read_bytes()
        self.read()
        file.write_bytes(raw.replace(b'"value": 5', b'"value": 6'))
        with self.assertRaisesRegex(v1.Error, 'identity'):
            self.read()
        file.write_bytes(raw)
        extra = file.with_name('unrelated.bin')
        extra.write_bytes(b'added to selected evaluation')
        with self.assertRaisesRegex(v1.Error, 'identity'):
            self.read()
        extra.unlink()
        capture = integrity.verified_files

        def change(*args, **kwargs):
            result = capture(*args, **kwargs)
            self.manifest['project_id'] = 'c' * 32
            self.record()
            return result

        with patch.object(integrity, 'verified_files', side_effect=change):
            with self.assertRaisesRegex(v1.Error, 'metadata changed'):
                self.read()

    def test_invalid_selections_or_missing_history_fail_closed(self):
        for limit in (True, 0, 201):
            with self.assertRaises(v1.Error):
                self.read(limit=limit)
        for subject, metric in [('missing', 'error'), ('zero', 'error'), ('fit-a', 'other')]:
            with self.assertRaises(v1.Error):
                v1.compare_saved_cases(self.project, self.root, 'score', subject, 'zero', metric)
        for field, replacement in [('commit', 'f' * 40), ('scratch', True), ('subject', 'zero')]:
            with self.subTest(field=field), patch.dict(self.rows[0], {field: replacement}):
                self.record()
                with self.assertRaises(v1.Error):
                    self.read()
        self.manifest['project_id'] = 'f' * 32
        self.record()
        bad = run('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error',
                  '--json', database=False)
        self.assertEqual((bad.returncode, bad.stdout), (1, ''))
        self.assertIn('another project', bad.stderr)

    def test_refuse_ambiguous_measurements_mismatched_subject_and_unrepresentable_change(self):
        self.save(0, [('x', 'l', 3), ('x', 'l', 4)])
        with self.assertRaisesRegex(v1.Error, 'earlier'):
            self.read()
        self.save(0, [('x', 'l', 1e308)])
        self.save(1, [('x', 'l', -1e308)])
        with self.assertRaisesRegex(v1.Error, 'Rescale'):
            self.read()
        self.rows[0]['subject'], self.rows[1]['subject'] = 'zero', 'fit-a'
        self.record()
        with self.assertRaisesRegex(v1.Error, 'Expected results'):
            self.read()

    def test_trace_final_losses_through_reversals_before_limiting(self):
        # Non-lexical order. An early large loss on case 2 recovers by the end.
        scores = [[0, 1, 0], [1, 0, 0], [-9, 2, 3], [0, 0, 1], [1, 0, 2], [0, 0, 0]]
        levels = ['0', '8', '16']
        rows = [(str(i), level, x) for i, series in enumerate(scores) for level, x in zip(levels, series)]
        control = [(case, label, 1) for case, label, _ in reversed(rows)]
        self.save(0, rows, rows)
        self.save(1, control, control)
        trace = ['view', *levels]
        report = self.read(trace_over=trace, also=['seconds'], limit=1)
        self.assertEqual(report['format'], 'tuldok_saved_case_traces_v1')
        self.assertFalse(report['fit_lineage_verified'])
        self.assertEqual(report['trace_over'], dict(field='view', levels=levels))
        high, low = report['metrics']
        self.assertEqual(high['omitted'], 5)
        self.assertEqual([s['regressed'] for s in high['levels']], [4, 4, 3])
        self.assertEqual([s['persistent'] for s in high['levels']], [1, 2, 3])
        self.assertEqual(high['rows'][0]['case'], '0')
        self.assertEqual([p['difference'] for p in high['rows'][0]['trace']], [-1, 0, -1])
        self.assertEqual(low['rows'][0]['case'], '2')
        self.assertEqual([p['difference'] for p in low['rows'][0]['trace']], [-10, 1, 2])
        self.assertEqual([s['persistent'] for s in low['levels']], [0, 1, 2])
        args = ('compare-saved-cases', self.project, self.root, 'score', 'fit-a', 'zero', 'error',
                '--trace-over', *trace, '--also', 'seconds', '--limit', '1')
        done = run(*args, '--json', database=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), report)
        text = run(*args, database=False)
        self.assertEqual(text.returncode, 0)
        self.assertIn('16', text.stdout)
        self.assertIn('persistent', text.stdout)
        self.assertEqual(run(*args, '--trace-over', *trace, database=False).returncode, 2)
        for bad in (trace[:-1], trace+['24'], trace+['8'], ['not-declared', *levels], ['view', 0, 8], 'view'):
            with self.assertRaises(v1.Error):
                self.read(trace_over=bad)
        with self.assertRaises(v1.Error):
            self.read(trace_over=trace, average_over=trace)
        for broken in (rows[1:], rows[3:], [('0', '0', None), *rows[1:]], [('9', '0', 1), *rows[1:]]):
            self.save(0, broken)
            with self.assertRaises(v1.Error):
                self.read(trace_over=trace)
        self.save(0, rows, rows)
        (self.root / self.rows[1]['run_id'] / 'extra').write_text('changed')
        damaged = run(*args, '--json', database=False)
        self.assertEqual((damaged.returncode, damaged.stdout), (1, ''))

    def test_trace_preserves_remaining_labels_or_averages_them_explicitly(self):
        self.doc['summary']['group_by'].append('update')
        self.definition.write_text(json.dumps(self.doc))
        commit = self.commit()
        for i, entry in enumerate(self.rows):
            entry['commit'] = commit
            self.save(i, [(str(c), side, (c+1 if side == 'l' else 10) if not i else 4)
                          for c in range(6) for side in 'lr'])
            path = self.root / entry['run_id'] / 'values.json'
            doc = json.loads(path.read_bytes())
            doc['values'] = [dict(v, group=dict(v['group'], update=k), value=v['value']*k)
                             for v in doc['values'] for k in (0, 8)]
            path.write_text(json.dumps(doc))
            entry['content_sha256'] = integrity.tree_digest(path.parent)
        self.record()
        trace = ('update', '0', '8')
        report, = self.read(trace_over=trace)['metrics']
        self.assertEqual(len(report['rows']), 12)
        self.assertEqual(report['rows'][0]['group'], 'view=l')
        self.assertEqual(report['levels'][0]['tied'], 12)
        combined = self.read(trace_over=trace, average_over=['view', 'l', 'r'])
        report, = combined['metrics']
        self.assertEqual(len(report['rows']), 6)
        self.assertEqual(report['rows'][0]['group'], '')
        self.assertEqual(report['rows'][0]['trace'][-1]['candidate'], 44)
        self.assertEqual(report['levels'][1]['improved'], 6)

    def test_paired_mean_agrees_with_exact_ratio_even_at_float_boundaries(self):
        import itertools
        import math
        import random
        import statistics
        import struct
        import sys
        from tuldok_project.saved_cases import _mean
        extremes = [0.0, -0.0, math.ulp(0.0), sys.float_info.min, 1.0, math.nextafter(1.0, 2.0),
                    sys.float_info.max]
        signed = extremes + [-x for x in extremes]
        rng = random.Random(62)
        pairs = (struct.unpack('dd', rng.randbytes(16)) for _ in range(2000))
        for pair in itertools.chain(itertools.product(signed, repeat=2), pairs):
            if all(map(math.isfinite, pair)):
                self.assertEqual(_mean(pair).hex(), statistics.mean(pair).hex())
        self.assertEqual(_mean([1e308, 1.0, -1e308]), 1/3)
