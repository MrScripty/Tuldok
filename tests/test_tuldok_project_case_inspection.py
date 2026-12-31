"""Ranked values, run lineage and optional prediction traces must refer to the same case."""
import csv
import json
from itertools import permutations
import math
from pathlib import Path
from statistics import median
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_tuldok_project_builds as fixture
from test_tuldok_project_cli import run
from scripts import benchmark_case_scope
from tuldok_project import case_inspection as cases
from tuldok_project import snapshot, v1


class InspectionMeasurements(unittest.TestCase):
    def test_new_study_diagnosis_covers_all_orders_and_reports_measured_medians(self):
        root = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'
        report = (root / 'b49-new-study.md').read_text()
        with (root / 'b49-timing.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        studies = {'byte-decoder': 'Byte decoder', 'character-flow': 'Character flow', 'plume-world': 'Plume world'}
        self.assertEqual(len(rows), 84)
        methods = ('setup', 'fresh', 'prepared', 'cli')
        for study, label in studies.items():
            samples = {key: [] for key in methods}
            orders = []
            for i in range(7):
                batch = [r for r in rows if r['study'] == study and r['round'] == str(i)]
                order = [r['method'] for r in batch]
                self.assertCountEqual(order, methods)
                self.assertEqual(order.pop(0 if i % 2 else -1), 'setup')
                if i:
                    orders.append(tuple(order))
                    for row in batch:
                        value = float(row['ms'])
                        self.assertTrue(math.isfinite(value) and value > 0)
                        samples[row['method']].append(value)
            self.assertCountEqual(orders, permutations(methods[1:]))
            values = ' | '.join(f'{median(samples[key]):.2f}' for key in methods)
            self.assertIn(f'| {label} | {values} |', report)

    def test_single_subject_timings_include_all_orders_and_outcomes(self):
        path = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/b38-timing.json'
        reports = json.loads(path.read_bytes())
        self.assertEqual({k: len(p['metrics']) for k, p in reports.items()},
                         {'byte-decoder': 1, 'character-flow': 7, 'plume-world': 6})
        routes = ('original', 'combined', 'direct')
        for report in reports.values():
            rounds = report['rounds']
            self.assertEqual([tuple(r) for r in rounds], list(permutations(routes)))
            self.assertTrue(all(math.isfinite(t) and t > 0 for r in rounds for t in r.values()))
            self.assertEqual(report['median_ms'], {k: median(r[k] for r in rounds) for k in routes})

    def test_recompute_paired_read_timings(self):
        path = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/b11-inspection.json'
        reports = json.loads(path.read_text())
        first, final = reports['b1c1bad3'], reports['d31d1e9d']
        for report in (first, final):
            self.check_series(report)
        for name in benchmark_case_scope.STUDIES:
            for key in ['pages', 'runs']:
                self.assertEqual(first['studies'][name][key], final['studies'][name][key])

    def test_recompute_checkout_read_timings(self):
        path = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/b18-checkout.json'
        self.check_series(json.loads(path.read_text()), check_git=True)

    def check_series(self, evidence, *, check_git=False):
        self.assertEqual(evidence['unit'], 'seconds')
        self.assertEqual(set(evidence['studies']), set(benchmark_case_scope.STUDIES))
        for study in evidence['studies'].values():
            self.assertEqual(len(set(study['runs'])), 9)
            self.assertEqual(set(study['pages']), {'17', '29'})
            rounds = study['rounds']
            self.assertEqual(len(rounds), 6)
            for i, row in enumerate(rounds):
                self.assertEqual(row['order'], ['after', 'before'] if i % 2 else ['before', 'after'])
                for version, count in [('before', 5 if check_git else 9), ('after', 5)]:
                    self.assertEqual(row[version]['checks'], [count, count])
                    if check_git:
                        reads = 2 if version == 'before' else 1
                        self.assertEqual(row[version]['checkout_reads'], [[reads, reads]] * 2)
                    self.assertEqual(len(row[version]['warm']), 12)
                    for seconds in [row[version]['first'], *row[version]['warm']]:
                        self.assertTrue(math.isfinite(seconds) and seconds > 0)
            self.assertEqual(benchmark_case_scope.summarize(rounds), study['summary'])


class Trace(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.file = self.root / 'predictions.json'
        self.row = dict(case='a', step=2, target=1, prediction=4, error=3)

    def read(self, rows):
        self.file.write_text(json.dumps(rows))
        return cases._trace(self.file.read_bytes(), 'a', 'error', 3)

    def test_trace_changes_pair_only_measured_steps_with_the_same_target(self):
        def point(step, value, target='A'):
            return dict(step=step, value=value, target=target)
        left = [point(0, 4), point(2, 9), point(3, 1), point(4, None), point(5, 4), point(6, 5),
                point(7, 1e308), point(9, 5), point(11, 5)]
        right = [point(0, 4), point(1, 1), point(2, 1, 'B'), point(3, 3), point(4, 0), point(5, 3),
                 point(6, 2), point(7, -1e308), point(9, 2), point(11, 1, 1)]
        report = cases._trace_changes(left, right, 'lower')
        self.assertEqual(report['excluded'], dict(subject_only=0, baseline_only=1, target_mismatch=2,
                                                  missing_value=1, overflow=1))
        self.assertEqual((report['matched'], report['total']), (5, 10))
        self.assertEqual(report['first_worse']['step'], 5)
        self.assertEqual(report['largest_worse'], dict(step=6, value=5, baseline=2, difference=3))
        self.assertEqual(report['largest_better']['step'], 3)
        reverse = cases._trace_changes(right, left, 'higher')
        self.assertEqual(reverse['largest_worse']['difference'], -3)
        self.assertEqual(reverse['excluded']['subject_only'], 1)
        neutral = cases._trace_changes(left, right, 'none')
        self.assertEqual(neutral['largest_change']['step'], 6)
        self.assertNotIn('first_worse', neutral)
        self.assertNotIn('largest_better', neutral)
        self.assertNotIn('largest_worse', neutral)

    def test_trace_changes_distinguish_equal_unmatched_and_unstepped(self):
        pt = dict(step=0, value=3, target='1')
        equal = cases._trace_changes([pt], [pt], 'lower')
        self.assertEqual(equal['matched'], 1)
        self.assertIsNone(equal['largest_worse'])
        self.assertIsNone(equal['first_worse'])
        self.assertIsNone(equal['largest_better'])
        self.assertIsNone(cases._trace_changes([pt], [], 'lower'))
        self.assertIsNone(cases._trace_changes([dict(pt, step=None)], [pt], 'higher'))
        no_match = cases._trace_changes([pt], [dict(pt, target=1)], 'lower')
        self.assertEqual(no_match['matched'], 0)
        self.assertEqual(no_match['excluded']['target_mismatch'], 1)
        wide = cases._trace_changes([dict(pt, value=2**53-1)], [dict(pt, value=-2)], 'lower')
        self.assertEqual(wide['excluded']['overflow'], 1)
        self.assertIsNone(wide['first_worse'])

    def test_out_of_order_and_different_cases(self):
        rows, problem = self.read([self.row, dict(self.row, case='b'), dict(self.row, step=1, error=1)])
        self.assertIsNone(problem)
        self.assertEqual([r['step'] for r in rows], [1, 2])
        self.assertIn('disagrees', self.read([dict(self.row, error=2)])[1])
        self.assertIn('no saved prediction', self.read([])[1])

    def test_invalid_trace_is_decoded_once_and_never_confused_with_an_absent_file(self):
        for raw in [b'{', b'null', b'[{}, 1]', b'[{}', b'\xff']:
            trace = cases._TraceFile(raw)
            with patch.object(json, 'loads', wraps=json.loads) as decode:
                for metric in ('error', 'seconds'):
                    rows, problem = cases._read_trace(trace, 'case', metric, 3, '', 1)
                    self.assertFalse(rows)
                    self.assertIn('Invalid', problem)
                self.assertEqual(decode.call_count, 1)

    def test_trace_is_optional_bounded_and_never_follows_links(self):
        outside = self.root / 'different.json'
        outside.write_text(json.dumps([self.row]))
        self.file.symlink_to(outside)
        with self.assertRaisesRegex(OSError, 'regular file'):
            cases.integrity.verified_files(self.root, '0' * 64, ['predictions.json'], limit=512, optional=True)
        self.assertEqual(cases._trace(None, 'a', 'error', 3)[0], [])
        self.file.unlink()
        for extra in ({}, {'step': None}, {'step': 0, 'prediction': float('nan')},
                      {'step': False}, {'step': 1, 'target': 'x' * 513}):
            with self.assertRaises(ValueError):
                self.read([self.row, dict(self.row, **extra)])
        with self.assertRaises(ValueError):
            self.read([dict(self.row, step=i) for i in range(cases.MAX_STEPS + 1)])


def build_regression_panel(fixture):
    fixture.edit('benchmarks/score', lambda doc: doc['cases'].update(count=65))
    source = (fixture.code / 'score.py').read_text()
    fixture.write_code('score.py', source[:source.index('values = []')] + """
values = []
for i in range(65):
    value = 100 - i
    if arguments.name == 'zero':
        value += 10 if i == 0 else -i
    row = dict(case=f'item-{i:02d}', metric='error', value=value)
    if i == 1 and arguments.name == 'zero':
        row.update(value=None, reason='Missing control')
    values.append(row)
control = arguments.name == 'zero'
points = [(0, 1), (2 if control else 1, 1), (3, None), (4, 0 if control else 99),
          (5, 1 if control else 0), (8, 1 if control else 5), (42, value)]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='item-64', step=k, target='other' if control and k == 4 else 'same',
                    prediction=arguments.name, error=v) for k, v in reversed(points)], handle)

""" + source[source.index('document = '):])
    fixture.commit('A low loss with the largest regression')
    fixture.build_all()


class ProducingRuns(fixture.BuildCase):
    def test_group_intersection_applies_to_summary_positions_and_comparison(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['future', 'update', 'zone']}))
        script = (self.code / 'score.py').read_text()
        self.write_code('score.py', script[:script.index('values = []')] + """
values = []
for future in ['continue', 'turn']:
    for step in [0, 8, 80]:
        for zone, score in [('a', 6), ('b', 2), ('c', None)]:
            group = dict(future=future, update=step, zone=zone)
            row = dict(case='repeat', metric='error', value=score, group=group)
            if score is None:
                row['reason'] = 'unavailable'
            elif arguments.name == 'zero':
                row['value'] = 4
            values.append(row)
            values.append(dict(case='repeat', metric='seconds', value=score or 0, group=group))
""" + script[script.index('document = '):])
        self.commit('Measure repeated regions before and after a turn')
        self.build_all()
        filters = ('--group', 'update=8', '--group', 'future=turn')
        stored = run('results', self.folder, 'score', *filters, '--json')
        self.assertEqual(stored.returncode, 2)
        self.assertIn('Stored summaries', stored.stderr)
        page = self.ranked(*filters, '--show-metric', 'seconds', '--follow', '--json')
        self.assertEqual(page['group'], 'future=turn;update=8')
        self.assertEqual(page['total'], 3)
        self.assertEqual(page['summary'], cases.results.summarise([6, 2], 1))
        self.assertEqual([r['group'] for r in page['rows']], [page['group']+';zone='+z for z in 'abc'])
        self.assertEqual([r['readings']['seconds']['total'] for r in page['rows']], [3]*3)
        self.assertEqual(page, v1.case_readings(self.folder, 'score', 'fit-a', 'error', group=page['group'],
                                               show_metrics=['seconds'], follow=True))
        change = self.ranked(*filters, '--baseline', 'zero', '--rank', 'regression', '--limit', '1', '--json')
        self.assertEqual(change['total'], 3)
        self.assertEqual(change['comparison']['counts'], dict(lower=1, higher=1, equal=0, missing=1))
        self.assertEqual(change['rows'][0]['group'], page['group']+';zone=a')
        extra = self.ranked(*filters, '--also-metric', 'seconds', '--json')
        self.assertEqual(extra['additional']['seconds']['summary'], cases.results.summarise([0, 2, 6]))
        absent = self.ranked(*filters, '--group', 'zone=absent', '--json', status=1)
        self.assertIn('No rows match', absent['reason'])
        missing = self.ranked(*filters, '--group', 'zone=c', '--json')
        self.assertEqual(missing['summary'], cases.results.summarise([], 1))
        self.assertEqual(missing['total'], 1)
        for bad in ('update=8', 'update=0', 'unknown=1', ''):
            self.ranked(*filters, '--group', bad, status=1)

    def test_show_metrics_on_the_ranked_cases_with_full_groups(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        script = (self.code / 'score.py').read_text()
        self.write_code('score.py', script[:script.index('values = []')] + """
values = [dict(case='repeat', metric='error', value=value, group=dict(region=key))
          for key, value in [('a', 8), ('b', 7), ('c', 6), ('d', 5)]]
values.extend([
    dict(case='repeat', metric='seconds', value=80, group=dict(region='d')),
    dict(case='repeat', metric='seconds', value=None, reason='No timer', group=dict(region='b')),
    dict(case='repeat', metric='seconds', value=0, group=dict(region='a'))])
""" + script[script.index('document = '):])
        self.commit('Time only selected measurements in a different order.')
        self.build_all()
        before = self.runs()
        args = ('--show-metric', 'seconds')
        page = self.ranked(*args, '--json')
        self.assertEqual([r['group'] for r in page['rows']], ['region=' + key for key in 'abcd'])
        self.assertEqual([r['readings']['seconds'] for r in page['rows']], [
            dict(value=0, reason=None), dict(value=None, reason='No timer'),
            dict(value=None, reason='No matching row'), dict(value=80, reason=None)])
        text = self.ranked(*args)
        self.assertIn('No timer', text)
        self.assertIn('seconds', text)
        self.assertEqual(self.ranked(*args, '--group', 'region=d', '--json')['rows'], page['rows'][3:])

        def read(**options):
            return v1.case_readings(self.folder, 'benchmarks/score', 'fit-a', 'error',
                                    show_metrics=['seconds'], **options)

        with patch.object(snapshot, 'located', wraps=snapshot.located) as revision:
            self.assertEqual(read(), page)
            self.assertEqual(revision.call_count, 1)
        self.assertEqual(read(offset=1, limit=2)['rows'], page['rows'][1:3])
        with patch.object(snapshot, 'located', wraps=snapshot.located) as revision:
            followed = read(follow=True, offset=1, limit=3)
            self.assertEqual(revision.call_count, 1)
        self.assertEqual(followed, self.ranked(*args, '--follow', '--offset', '1', '--limit', '3', '--json'))
        self.assertIn('#3/3', self.ranked(*args, '--follow'))
        self.assertEqual([r['position'] for r in followed['rows']], [2, 3, 4])
        times = [r['readings']['seconds'] for r in followed['rows']]
        self.assertEqual([t['position'] for t in times], [3, None, 1])
        self.assertEqual([t['reason'] for t in times], ['No timer', 'No matching row', None])
        self.assertEqual(times[0]['total'], 3)
        self.assertEqual(read(offset=2, limit=1, follow=True)['rows'][0]['readings']['seconds']['reason'],
                         'No matching row')
        self.assertEqual(read(group='region=d', follow=True)['rows'][0]['total'], 1)
        self.assertEqual(read(case='repeat', case_group='region=d', follow=True)['rows'], followed['rows'][2:])
        for options in [dict(limit=11), dict(follow=1)]:
            with self.assertRaises(v1.Error):
                read(**{'follow': True, **options})
        for flags in [('--limit', '11'), ('--also-metric', 'seconds'), ('--baseline', 'zero')]:
            self.ranked('--follow', *flags, status=2)
        original = self.ranked('--json')
        page.pop('shown_metrics')
        for row in page['rows']:
            row.pop('readings')
        self.assertEqual(page, original)
        self.assertEqual(before, self.runs())
        with self.opened() as project:
            project._execute("UPDATE {schema}.result_summaries SET run_id = NULL WHERE metric = 'seconds'")
        for row in read(follow=True)['rows']:
            self.assertIsNone(row['readings']['seconds']['position'])
            self.assertIn('run', row['readings']['seconds']['reason'])
        for row in read()['rows']:
            self.assertIsNone(row['readings']['seconds']['value'])
            self.assertIn('run', row['readings']['seconds']['reason'])

    def test_show_metrics_rechecks_evidence_and_rejects_ambiguous_options(self):
        self.build_all()

        def read(**options):
            return v1.case_readings(self.folder, 'score', 'fit-a', 'error', **options)

        for metrics in [[], ['error'], ['seconds', 'seconds'], ['unknown'], ['seconds'] * 8, 'seconds']:
            with self.subTest(metrics=metrics), self.assertRaises(v1.Error):
                read(show_metrics=metrics)
        for key, value in [('limit', True), ('limit', 51), ('limit', 0), ('offset', -1), ('group', 1)]:
            with self.assertRaises(v1.Error):
                read(show_metrics=['seconds'], **{key: value})
        for args in [('--baseline', 'zero'), ('--also-metric', 'seconds'), ('--rank', 'regression')]:
            self.ranked('--show-metric', 'seconds', *args, status=2)
        self.assertTrue(read(show_metrics=['seconds'])['rows'])
        chosen = read()['selected']
        self.assertTrue(read(case=chosen)['rows'])
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        original = weights.read_bytes()
        weights.write_bytes(b'?' + original[1:])
        self.assertFalse(read(show_metrics=['seconds'])['rows'])
        self.assertFalse(read(follow=True)['rows'])
        self.assertFalse(read(case=chosen)['rows'])
        weights.write_bytes(original)
        self.assertTrue(read(show_metrics=['seconds'])['rows'])
        self.write_code('score.py', '# pending evaluator edit')
        self.assertFalse(read(show_metrics=['seconds'])['rows'])
        self.assertFalse(read(follow=True)['rows'])
        self.assertFalse(read(case=chosen)['rows'])

    def test_single_run_rankings_share_verification_and_match_full_group_on_visible_pages(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        self.edit('benchmarks/score', lambda doc: doc['metrics'][1].update(better='higher'))
        script = (self.code / 'score.py').read_text()
        self.write_code('score.py', script[:script.index('values = []')] + """
values = [dict(case='repeat', metric='error', value=value, group=dict(region=key))
          for key, value in [('a', 8), ('c', 6), ('b', 6), ('d', 5)]]
values.extend([
    dict(case='repeat', metric='seconds', value=80, group=dict(region='d')),
    dict(case='repeat', metric='seconds', value=None, reason='No timer', group=dict(region='b')),
    dict(case='repeat', metric='seconds', value=0, group=dict(region='a'))])
""" + script[script.index('document = '):])
        self.commit('Track time across repeated IDs and tied errors.')
        self.build_all()

        def read(**options):
            return v1.case_readings(self.folder, 'benchmarks/score', 'fit-a', 'error', **options)

        args = ('--also-metric', 'seconds')
        with patch.object(snapshot, 'located', wraps=snapshot.located) as revision:
            both = read(also_metrics=['seconds'])
            self.assertEqual(revision.call_count, 1)
        self.assertEqual(both, self.ranked(*args, '--json'))
        self.assertIn('Cases on multiple pages', self.ranked(*args))
        panel = read(show_metrics=['seconds'], follow=True)
        self.assertEqual([(r['group'], r['readings']['seconds']['position']) for r in panel['rows']],
                         [('region=a', 1), ('region=b', 3), ('region=c', None), ('region=d', 2)])
        selection = ('--case', 'repeat', '--case-group', 'region=d')
        located = self.ranked(*args, *selection, '--json')
        self.assertEqual(located, read(case='repeat', case_group='region=d', also_metrics=['seconds']))
        self.assertEqual(located['shared_cases'], [dict(case='repeat', group='region=d',
                                                       positions=dict(error=4, seconds=2))])
        self.assertEqual(located['rows'], both['rows'][3:])
        self.assertEqual(located['additional']['seconds']['offset'], 1)
        self.assertEqual(self.ranked('--show-metric', 'seconds', *selection, '--json')
                         ['rows'][0]['readings']['seconds']['value'], 80)
        missing = self.ranked(*args, '--case', 'repeat', '--case-group', 'region=c', '--json', status=1)
        self.assertEqual(missing['offset'], 2)
        self.assertIsNone(missing['shared_cases'])
        self.assertIsNone(missing['additional']['seconds']['selected'])
        self.assertFalse(self.ranked('--case', 'repeat', '--json', status=1)['rows'])
        for bad in [('--case-group', 'region=d'), ('--case', 'repeat', '--offset', '1'),
                    ('--case', 'repeat', '--group', 'region=a')]:
            self.ranked(*bad, status=2)
        self.assertEqual(both.pop('shared_cases'), [
            dict(case='repeat', group='region=a', positions=dict(error=1, seconds=1)),
            dict(case='repeat', group='region=d', positions=dict(error=4, seconds=2))])
        self.assertEqual(both.pop('additional')['seconds'], v1.case_readings(self.folder, 'score', 'fit-a', 'seconds'))
        self.assertEqual(both, read())
        self.assertEqual(read(also_metrics=['seconds'], limit=2)['shared_cases'],
                         [dict(case='repeat', group='region=a', positions=dict(error=1, seconds=1))])
        self.assertEqual(read(also_metrics=['seconds'], offset=1, limit=2)['shared_cases'], [])
        self.assertEqual(read(also_metrics=['seconds'], offset=1)['shared_cases'],
                         [dict(case='repeat', group='region=d', positions=dict(error=4, seconds=2))])
        self.assertIsNone(read(also_metrics=['seconds'], offset=3)['shared_cases'])
        self.assertIsNone(self.ranked(*args, '--group', 'region=c', '--json', status=1)['shared_cases'])
        for extra in [[], ['error'], ['unknown'], ['seconds', 'seconds'], 'seconds']:
            with self.assertRaises(v1.Error):
                read(also_metrics=extra)
        with self.assertRaises(v1.Error):
            read(also_metrics=['seconds'], show_metrics=['seconds'])
        self.ranked(*args, '--baseline', 'zero', status=2)
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        stale = self.ranked(*args, '--json', status=1)
        self.assertIsNone(stale['shared_cases'])
        self.assertFalse(stale['rows'] or stale['additional']['seconds']['rows'])

    def test_metrics_share_database_reads_without_sharing_mutable_answers(self):
        self.build_all()
        with self.opened() as project:
            def inspect():
                return cases.inspect(project, 'score', 'fit-a', 'error', also_metrics=['seconds'])

            with patch.object(project, '_execute', wraps=project._execute) as execute:
                answer = inspect()
                sql = [call.args[0] for call in execute.call_args_list]
                self.assertEqual(sum('JOIN {schema}.result_summaries' in statement for statement in sql), 1)
                self.assertEqual(sum('c.continuation IS NOT NULL' in statement for statement in sql), 1)
            additional = answer['additional']['seconds']
            self.assertTrue(additional['lineage'][0]['inputs'])
            answer['lineage'][0]['inputs'].clear()
            self.assertTrue(additional['lineage'][0]['inputs'])
            # Removing a linked summary invalidates the entire result on a subsequent inspection.
            project._execute("""DELETE FROM {schema}.result_summaries
                                WHERE benchmark = 'score' AND subject = 'fit-a' AND metric = 'seconds'""")
            changed = inspect()
            for page in [changed, changed['additional']['seconds']]:
                self.assertFalse(page['rows'])
                self.assertIn('measurements', page['reason'])

    def test_rank_multiple_metrics_with_one_checked_pair(self):
        self.edit('benchmarks/score', lambda doc: doc['metrics'][1].update(better='higher'))
        self.git('add', 'project/benchmarks/score.json')
        self.git('commit', '-m', 'Exercise both ranking directions')
        self.build_all()
        with v1.Project(self.folder) as project:
            def read(metric, **options):
                return project.compare('score', 'fit-a', 'zero', metric, rank='regression', **options)

            error = read('error')
            seconds = read('seconds')
            with patch.object(snapshot, 'located', wraps=snapshot.located) as revision, \
                    patch.object(cases, '_control', wraps=cases._control) as checked:
                both = read('error', also_metrics=['seconds'])
                self.assertEqual(revision.call_count, 1)
                self.assertEqual(checked.call_count, 1)
            other = both['additional']['seconds']
            self.assertIsNot(both['comparison']['lineage'][0], other['comparison']['lineage'][0])
            self.assertEqual(both.pop('additional'), {'seconds': seconds})
            self.assertEqual(both, error)
            for metrics in [[], ['error'], ['seconds', 'seconds'], ['unknown'], ['seconds'] * 8]:
                with self.subTest(metrics=metrics), self.assertRaises(v1.Error):
                    read('error', also_metrics=metrics)
            args = ('--baseline', 'zero', '--rank', 'regression', '--also-metric', 'seconds', '--limit', '2')
            answer = self.ranked(*args, '--json')
            self.assertEqual(answer['rows'], error['rows'][:2])
            self.assertEqual(answer['additional']['seconds']['rows'], seconds['rows'][:2])
            text = self.ranked(*args)
            self.assertIn('seconds', text)
            self.assertEqual(text.count('No paired cases got worse'),
                             sum(p['rows'][0]['outcome'] in ('equal', 'better') for p in (error, seconds)))
            weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
            weights.write_bytes(b'?' + weights.read_bytes()[1:])
            damaged = read('error', also_metrics=['seconds'])
            self.assertEqual(damaged['rows'], [])
            self.assertEqual(damaged['additional']['seconds']['rows'], [])

    def test_multimetric_traces_decode_once_per_producer_and_request(self):
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source + """
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as stream:
    json.dump([dict(case=row['case'], target='expected', prediction=arguments.name,
                    error=row['value'], seconds=-1) for row in values if row['metric'] == 'error'], stream)
""")
        self.edit('benchmarks/score', lambda doc: doc['metrics'][1].update(better='higher'))
        self.commit('Save traces with a deliberate mismatch for the second metric.')
        self.build_all()
        original = json.loads
        decoded = []

        def decode(raw, *args, **kwargs):
            if isinstance(raw, (bytes, bytearray)) and b'"target": "expected"' in raw:
                decoded.append(raw)
            return original(raw, *args, **kwargs)

        with v1.Project(self.folder) as project, patch.object(json, 'loads', side_effect=decode):
            for n in (1, 2):
                page = project.compare('score', 'fit-a', 'zero', 'error', rank='regression', also_metrics=['seconds'])
                self.assertEqual(page['trace'][0]['prediction'], 'fit-a')
                self.assertEqual(page['comparison']['trace'][0]['prediction'], 'zero')
                extra = page['additional']['seconds']
                self.assertIn('disagrees', extra['reason'])
                self.assertIn('disagrees', extra['comparison']['trace_reason'])
                self.assertEqual(len(decoded), 2*n)
        decoded.clear()
        with patch.object(json, 'loads', side_effect=decode):
            followed = v1.case_readings(self.folder, 'score', 'fit-a', 'error', follow=True, show_metrics=['seconds'])
        self.assertEqual(len(decoded), 1)
        self.assertGreater(len(followed['rows']), 1)
        for row in followed['rows']:
            self.assertEqual(row['trace'][0]['value'], row['value'])
            self.assertIn('disagrees', row['readings']['seconds']['trace_reason'])

    def test_each_comparison_reads_its_own_checkout_once(self):
        self.build_all()
        script = self.code / 'score.py'
        original = script.read_bytes()
        with v1.Project(self.folder) as project:
            def compare():
                with patch.object(snapshot, 'located', wraps=snapshot.located) as revision, \
                        patch.object(snapshot, '_changed_tracked', wraps=snapshot._changed_tracked) as edits:
                    page = project.compare('score', 'fit-a', 'zero', 'error', rank='regression')
                self.assertEqual((revision.call_count, edits.call_count), (1, 1))
                return page

            first = compare()
            self.assertEqual(first['total'], 6)
            script.write_bytes(original + b'\n# evaluator draft\n')
            dirty = compare()
            self.assertFalse(dirty['rows'])
            self.assertIn('score.py', dirty['reason'])
            self.git('add', 'code/score.py')
            self.assertFalse(compare()['rows'])
            self.git('restore', '--staged', 'code/score.py')
            script.write_bytes(original)
            self.assertEqual(compare(), first)
            self.write_code('next.py', '# new experiment\n')
            self.commit('An unrelated commit after the first comparison')
            self.assertEqual(compare(), first)
            script.write_bytes(original + b'\n# revised evaluator\n')
            self.commit('Change a selected evaluator')
            self.assertFalse(compare()['rows'])

    def test_hidden_evaluator_edit_invalidates_the_current_case_rankings(self):
        self.build_all()
        script = self.code / 'score.py'
        original = script.read_bytes()
        with self.opened() as project:
            def read():
                return cases.inspect(project, 'score', 'fit-a', 'error', also_metrics=['seconds'])

            first = read()
            self.assertTrue(first['rows'])
            self.git('update-index', '--skip-worktree', 'code/score.py')
            script.write_bytes(original + b'\n# hidden evaluator change\n')
            dirty = read()
            for page in [dirty, dirty['additional']['seconds']]:
                self.assertFalse(page['rows'])
                self.assertIn('score.py', page['reason'])
            script.write_bytes(original)
            self.assertEqual(read(), first)

    def test_edit_during_product_verification_is_seen_by_the_case_reader(self):
        self.build_all()
        original = cases.builds.Inspection.product_problem

        def verify(inspection, product):
            result = original(inspection, product)
            self.write_code('train.py', '# changed during inspection\n')
            return result

        with patch.object(cases.builds.Inspection, 'product_problem', verify), self.opened() as project:
            report = cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero')
            self.assertFalse(report['rows'])

    def test_comparison_requires_the_producer_revision_and_a_readable_checkout(self):
        self.build_all()
        original = self.runs('recipes/fit-a')[0]['commit']
        self.write_code('next.py', '# unrelated\n')
        self.commit('Move beyond the producing revision')
        with self.opened() as project:
            def compare():
                return cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero')

            # Both the batch and the per-producer fallback must reject a real
            # missing revision. Only move the fixture's own loose commit.
            obj = self.root/'.git/objects'/original[:2]/original[2:]
            saved = self.temporary/'saved-producer'
            obj.rename(saved)
            try:
                refused = compare()
                self.assertFalse(refused['rows'])
                self.assertIn('unknown-commit', refused['reason'])
            finally:
                saved.rename(obj)
            with patch.object(snapshot, 'proposed', side_effect=OSError('unavailable')) as read:
                self.assertFalse(compare()['rows'])
                read.assert_called_once()
            self.assertEqual(compare()['total'], 6)

    def test_selected_subjects_verify_only_their_product_chains(self):
        self.edit('benchmarks/score', lambda doc: doc['subjects'].append(
            dict(name='fit-b', title='Fit B', recipe='recipes/fit-b', argument='{recipe}/weights.json')))
        self.commit('Include a third subject.')
        self.build_all()
        original = cases.builds._shape_problem
        with patch.object(cases.builds, '_shape_problem', wraps=original) as check:
            with self.opened() as project:
                report = cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero', rank='regression')
            checked = {(c.args[0]['reference'], c.args[0]['subject']) for c in check.call_args_list}
        self.assertEqual(checked, {('datasets/numbers', ''), ('recipes/fit-a', ''),
                                   ('benchmarks/score', 'fit-a'), ('benchmarks/score', 'zero')})
        self.assertEqual(len(report['rows']), 6)
        weights = Path(self.products('recipes/fit-b')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        with self.opened() as project:
            self.assertEqual(cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero',
                                           rank='regression'), report)
            self.assertFalse(cases.inspect(project, 'score', 'fit-b', 'error')['rows'])
            self.assertFalse(cases.inspect(project, 'score', 'fit-a', 'error', baseline='fit-b',
                                           rank='regression')['rows'])
            state = cases.builds.status(project)['benchmarks/score']
            self.assertNotEqual(state['state'], 'built')
            self.assertNotEqual(state['subjects']['fit-b']['state'], 'built')

    def test_reading_one_subject_still_checks_shared_inputs(self):
        self.build_all()
        with patch.object(cases.builds, '_shape_problem', wraps=cases.builds._shape_problem) as check:
            with self.opened() as project:
                self.assertTrue(cases.inspect(project, 'score', 'zero', 'error')['rows'])
            checked = {(c.args[0]['reference'], c.args[0]['subject']) for c in check.call_args_list}
        self.assertEqual(checked, {('benchmarks/score', 'zero'), ('datasets/numbers', '')})
        shared = Path(self.products('datasets/numbers')[0]['directory']) / 'numbers.json'
        shared.write_bytes(b'?' + shared.read_bytes()[1:])
        with self.opened() as project:
            self.assertFalse(cases.inspect(project, 'score', 'zero', 'error')['rows'])
            self.assertFalse(cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero',
                                           rank='regression')['rows'])

    def ranked(self, *options, status=0, subject='fit-a'):
        result = run('cases', self.folder, 'benchmarks/score', '--subject', subject, '--metric', 'error', *options)
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        return json.loads(result.stdout) if '--json' in options else result.stdout

    def test_cli_ranks_pages_with_exact_producers_and_rejects_stale_comparison(self):
        self.assertFalse(self.ranked('--json', status=1)['rows'])
        self.build_all()
        before = [r['id'] for r in self.runs()]
        full = self.inspect()
        first = self.ranked('--limit', '2', '--json')
        self.assertEqual((first['benchmark'], first['better'], first['total']), ('score', 'lower', 6))
        self.assertEqual(first['lineage'], full['lineage'])
        self.assertEqual(first['rows'], full['rows'][:2])
        self.assertIn('predictions.json', first['reason'])
        page = self.ranked('--offset', '2', '--limit', '3', '--json')
        self.assertEqual(page['selected'], full['rows'][2]['case'])
        self.assertEqual(page['rows'], full['rows'][2:5])
        self.assertIn('first page', self.ranked('--offset', '6', status=1))
        for option, value in [('--offset', '-1'), ('--offset', str(2**63)), ('--limit', '0'), ('--limit', '51')]:
            self.ranked(option, value, status=2)
        control = self.ranked('--baseline', 'zero', '--limit', '1', '--json')
        self.assertEqual(sum(control['comparison']['counts'].values()), 6)
        text = self.ranked('--baseline', 'zero', '--limit', '1')
        for item in first['lineage'] + control['comparison']['lineage']:
            self.assertIn(item['run'], text)
            self.assertIn(item['commit'], text)
        self.assertEqual([r['id'] for r in self.runs()], before)
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        self.assertEqual(self.ranked('--json', status=1)['rows'], [])
        failed = self.ranked('--baseline', 'fit-a', '--json', subject='zero', status=1)
        self.assertTrue(failed['comparison']['reason'])
        self.assertNotIn('baseline', failed['rows'][0])

    def test_cli_smallest_first_missing_last(self):
        self.edit('benchmarks/score', lambda doc: doc['metrics'][0].update(better='higher'))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source.replace('document = ', """
values[0].update(value=None, reason='No reading')
document = """))
        self.commit('Higher scores with one missing measurement')
        self.build_all()
        page = self.ranked('--json')
        values = [r['value'] for r in page['rows'][:-1]]
        self.assertEqual(values, sorted(values))
        self.assertEqual(page['rows'][-1]['reason'], 'No reading')
        text = self.ranked()
        self.assertIn('smallest first', text)
        self.assertIn('No reading', text)

    def test_regression_ordering_uses_the_full_panel_before_pagination(self):
        build_regression_panel(self)
        self.ranked('--rank', 'regression', status=2)
        options = ('--rank', 'regression', '--baseline', 'zero')
        self.assertEqual(self.ranked('--baseline', 'zero', '--json')['selected'], 'item-00')
        first = self.ranked(*options, '--limit', '50', '--json')
        last = self.ranked(*options, '--offset', '50', '--limit', '50', '--json')
        combined = first['rows'] + last['rows']
        found = self.ranked(*options, '--case', 'item-01', '--json')
        self.assertEqual((found['total'], found['offset'], found['rows']), (65, 64, combined[-1:]))
        self.assertEqual(found['comparison']['counts'], first['comparison']['counts'])
        self.assertEqual(self.ranked('--case', 'item-64', '--json')['offset'], 64)
        tail = self.ranked('--follow', '--offset', '63', '--json')
        self.assertEqual([r['position'] for r in tail['rows']], [64, 65])
        self.assertEqual(self.ranked('--case', 'item-64', '--follow', '--json')['rows'], tail['rows'][-1:])
        self.assertEqual([r['difference'] for r in combined], list(range(64, 1, -1)) + [-10, None])
        self.assertEqual([r['outcome'] for r in combined], ['worse'] * 63 + ['better', 'missing'])
        self.assertEqual(first['selected'], 'item-64')
        changes = first['comparison']['trace_changes']
        self.assertEqual((changes['matched'], changes['total']), (4, 8))
        self.assertEqual(changes['first_worse']['step'], 8)
        self.assertEqual(changes['largest_worse']['step'], 42)
        self.assertEqual(changes['largest_better']['step'], 5)
        self.assertNotIn('trace_changes', last['comparison'])
        with v1.Project(self.folder) as project:
            pinned = project.inspect_case(dict(benchmark='score', subject='fit-a', baseline='zero', metric='error',
                                               case='item-64', case_group=first['selected_group'],
                                               run=first['lineage'][0]['run'],
                                               baseline_run=first['comparison']['lineage'][0]['run']))
            self.assertEqual(pinned['comparison']['trace_changes'], changes)
        self.assertEqual(first['total'], 65)
        self.assertEqual(last['rows'][-1]['baseline_reason'], 'Missing control')
        self.assertEqual(first['comparison']['counts'], dict(lower=1, higher=63, equal=0, missing=1))
        before = self.runs()
        with v1.Project(self.folder) as project:
            for page in (first, last):
                actual = project.compare('score', 'fit-a', 'zero', 'error', rank='regression', offset=page['offset'])
                for key in ('selected', 'rows', 'total', 'comparison', 'lineage'):
                    self.assertEqual(actual[key], page[key])
            self.assertEqual(project.compare('score', 'fit-a', 'zero', 'error')['selected'], 'item-00')
        self.assertEqual(self.runs(), before)
        text = self.ranked(*options, '--limit', '1')
        self.assertIn('Matched 4 of 8 recorded steps', text)
        self.assertIn('First regression at step 8', text)
        self.assertIn('Largest regression at step 42', text)
        self.assertIn('Largest improvement at step 5', text)
        self.assertIn('1 different reference', text)
        for expected in ('worst change first', 'item-64', 'difference', 'worse'):
            self.assertIn(expected, text)

    def test_regression_higher_is_better_ties_and_direction_required(self):
        self.edit('benchmarks/score', lambda doc: doc['metrics'][0].update(better='higher'))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
scores = [9, 2, 3, 5] if arguments.name == 'zero' else [7, 4, 3, 3]
values = [dict(case=name, metric='error', value=value) for name, value in zip('dbca', scores)]
""" + source[source.index('document = '):])
        self.commit('Higher scores and tied drops')
        self.build_all()
        options = ('--baseline', 'zero', '--rank', 'regression')
        rows = self.ranked(*options, '--json')['rows']
        self.assertEqual([(r['case'], r['difference'], r['outcome']) for r in rows],
                         [('a', -2, 'worse'), ('d', -2, 'worse'), ('c', 0, 'equal'), ('b', 2, 'better')])
        self.edit('benchmarks/score', lambda doc: doc['metrics'][0].update(better='none'))
        self.commit('Remove the direction')
        problem = run('cases', self.folder, 'score', '--subject', 'fit-a', '--metric', 'error', *options)
        self.assertEqual(problem.returncode, 1)
        self.assertIn('declaring lower or higher', problem.stderr)

    def test_regression_overflow_is_an_error(self):
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
values = [dict(case='large', metric='error', value=1e308 if arguments.name == 'zero' else -1e308)]
""" + source[source.index('document = '):])
        self.commit('Finite measurements whose difference overflows')
        self.build_all()
        with self.opened() as project:
            with self.assertRaisesRegex(cases.ProjectError, 'Rescale'):
                cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero', rank='regression')
            self.assertEqual(cases.inspect(project, 'score', 'fit-a', 'error')['total'], 1)

    def inspect(self):
        with self.opened() as project:
            return cases.inspect(project, 'score', 'fit-a', 'error')

    def test_unassessed_scratch_runs_do_not_offer_committed_provenance(self):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        self.assertFalse(self.inspect()['rows'])
        self.assertFalse(self.ranked('--json', status=1)['lineage'])

    def test_selection_and_trace_require_the_complete_group(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
values = [dict(case='case-2', metric='error', value=5, group=dict(region='upper')),
          dict(case='case-2', metric='error', value=4, group=dict(region='lower'))]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='case-2', group='region=lower', target=1, prediction=5, error=4),
               dict(case='case-2', group='region=upper', target=1, prediction=6, error=5)], handle)
""" + source[source.index('document = '):])
        self.commit('Record predictions for repeated cases')
        self.build_all()
        target = self.ranked('--case', 'case-2', '--case-group', 'region=lower', '--json')
        self.assertEqual(target['offset'], 1)
        self.assertEqual(target['trace'][0]['prediction'], 5)
        panel = self.ranked('--follow', '--json')
        self.assertEqual([(r['group'], r['trace'][0]['prediction']) for r in panel['rows']],
                         [('region=upper', 6), ('region=lower', 5)])
        with self.opened() as project:
            def inspect(**selection):
                return cases.inspect(project, 'score', 'fit-a', 'error', case='case-2', **selection)
            self.assertIsNone(inspect()['selected'])
            self.assertIsNone(inspect(case_group='region=missing')['selected'])
            for group, expected in [('region=upper', 6), ('region=lower', 5)]:
                for scope in ('', group):
                    row = inspect(case_group=group, group=scope)
                    self.assertEqual((row['selected'], row['selected_group']), ('case-2', group))
                    self.assertEqual(row['trace'][0]['prediction'], expected)
                    self.assertEqual(row['total'], 1 if scope else 2)
                direct = inspect(case_group=group, run=row['lineage'][0]['run'])
                self.assertEqual(direct['trace'], row['trace'])
                self.assertEqual(direct['total'], 1)

    def test_trace_uses_linked_runs_and_rejects_stale_input(self):
        self.assertFalse(self.inspect()['rows'])
        self.build_all()
        with patch.object(cases.run_lineage, 'MAX_RUNS', 2):
            bounded = self.inspect()
        self.assertTrue(bounded['truncated'])
        self.assertEqual(len(bounded['lineage']), 2)
        report = self.inspect()
        self.assertTrue(report['rows'], report)
        values = [r['value'] for r in report['rows'] if r['value'] is not None]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertIn('predictions.json', report['reason'])
        self.assertIn('datasets/numbers', [r['reference'] for r in report['lineage']])
        self.assertEqual(report['lineage'][0]['reference'], 'benchmarks/score')
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        self.assertEqual(self.inspect()['lineage'], [])

    def test_rejected_cases_name_the_exact_checked_product(self):
        self.build_all()
        products = {(item['reference'], item['subject']): item for item in self.products()}
        for key in [('recipes/fit-a', ''), ('datasets/numbers', ''), ('benchmarks/score', 'fit-a')]:
            with self.subTest(key=key):
                product = products[key]
                root = Path(product['directory'])
                path = next(file for file in root.rglob('*') if file.is_file() and file.stat().st_size)
                data = path.read_bytes()
                path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
                rejected = self.inspect()
                self.assertEqual((rejected['rows'], rejected['lineage']), ([], []))
                reason = rejected['reason']
                self.assertIn('tu run PROJECT ' + product['run_id'], reason)
                self.assertIn(key[0], reason)
                self.assertIn('content changed', reason)
                self.assertNotIn(str(root), reason)
                if key[0] != 'datasets/numbers':
                    self.assertTrue(self.ranked('--json', subject='zero')['rows'])
                path.unlink()
                reason = self.inspect()['reason']
                self.assertIn('tu run PROJECT ' + product['run_id'], reason)
                self.assertNotIn(str(root), reason)
                path.write_bytes(data)
                self.assertTrue(self.inspect()['rows'])
        with patch.object(cases.integrity, 'verified_files', side_effect=PermissionError('/private/score')):
            failure = self.inspect()
        self.assertIn('could not be verified', failure['reason'])
        self.assertNotIn('/private', failure['reason'])
        self.assertNotIn('content changed', failure['reason'])

    def test_baseline_pairs_full_groups_and_counts_the_union(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
regions = [('east', 2), ('west', 5), ('south', 7)] if arguments.name == 'zero' else [
    ('north', 2), ('east', 3), ('west', 1)]
values = [dict(case='same', metric='error', value=value, group=dict(region=region))
          for region, value in regions]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='same', group='region=' + region, target=0, prediction=value, error=value)
               for region, value in reversed(regions)], handle)
""" + source[source.index('document = '):])
        self.commit('Use one repeated case in different groups')
        self.build_all()
        options = ('--baseline', 'zero', '--group', 'region=west')
        page = self.ranked(*options, '--json')
        self.assertEqual(page['total'], 1)
        self.assertEqual(page['rows'][0]['baseline'], 5)
        self.assertEqual(page['trace'][0]['prediction'], 1)
        self.assertEqual(page['comparison']['trace'][0]['prediction'], 5)
        self.assertEqual(self.ranked(*options).count('Prediction trace'), 2)
        changes = self.ranked('--baseline', 'zero', '--rank', 'regression', '--json')
        self.assertEqual([(r['group'], r['difference']) for r in changes['rows']],
                         [('region=east', 1), ('region=west', -4), ('region=north', None)])
        self.assertEqual(changes['comparison']['counts'], dict(lower=1, higher=1, equal=0, missing=2))
        self.assertEqual(changes['trace'][0]['prediction'], 3)
        self.assertEqual(changes['comparison']['trace'][0]['prediction'], 2)
        west = self.ranked('--baseline', 'zero', '--rank', 'regression', '--case', 'same',
                           '--case-group', 'region=west', '--json')
        self.assertEqual((west['offset'], west['rows']), (1, changes['rows'][1:2]))
        self.assertEqual(west['trace'][0]['prediction'], 1)
        self.assertEqual(west['comparison']['trace'][0]['prediction'], 5)
        filtered = self.ranked(*options, '--rank', 'regression', '--json')
        self.assertEqual(filtered['rows'][0]['difference'], -4)
        self.assertEqual(filtered['total'], 1)
        with self.opened() as project:
            def compare(**options):
                return cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero', **options)
            with patch.object(project, '_execute', wraps=project._execute) as queries:
                both = compare()
            self.assertFalse(any('FROM {schema}.runs WHERE id =' in call.args[0] for call in queries.call_args_list))
            self.assertEqual(both['comparison']['counts'], dict(lower=1, higher=1, equal=0, missing=2))
            self.assertEqual([r['baseline'] for r in both['rows']], [2, None, 5])
            self.assertEqual(compare(group='region=west')['comparison']['counts'],
                             dict(lower=1, higher=0, equal=0, missing=0))
            self.assertEqual(both['comparison']['lineage'][0]['reference'], 'benchmarks/score')
            self.assertEqual(both['trace'][0]['prediction'], 3)
            self.assertEqual(both['comparison']['trace'][0]['prediction'], 2)
            west = compare(group='region=west')
            self.assertEqual(west['comparison']['trace'][0]['prediction'], 5)
            missing = compare(group='region=north')
            self.assertFalse(missing['comparison']['trace'])
            self.assertIn('No matching row', missing['comparison']['trace_reason'])
            self.assertEqual(missing['trace'][0]['prediction'], 2)
            with self.assertRaises(cases.ProjectError):
                cases.inspect(project, 'score', 'fit-a', 'error', baseline='fit-a')

    def test_baseline_ambiguity_outside_the_filter_does_not_hide_the_subject(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
regions = ['east', 'west'] if arguments.name == 'zero' else ['east']
values = [dict(case='same', metric='error', value=1, group=dict(region=region)) for region in regions]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='same', target=0, prediction=1, error=1)], handle)
""" + source[source.index('document = '):])
        self.commit('Leave the group out of an ambiguous baseline trace')
        self.build_all()
        with self.opened() as project:
            data = cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero', group='region=east')
            self.assertEqual(data['trace'][0]['prediction'], 1)
            self.assertEqual(data['comparison']['counts']['equal'], 1)
            self.assertFalse(data['comparison']['trace'])
            self.assertIn('Ambiguous', data['comparison']['trace_reason'])

    def test_comparison_refuses_damaged_baseline_but_keeps_current_rows(self):
        self.build_all()
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        rejected = self.ranked('--rank', 'regression', '--baseline', 'fit-a', '--json', subject='zero', status=1)
        self.assertFalse(rejected['rows'])
        self.assertFalse(rejected['lineage'])
        self.assertIn('Rebuild', rejected['reason'])
        self.assertIn(self.products('recipes/fit-a')[0]['run_id'], rejected['reason'])
        with self.opened() as project:
            data = cases.inspect(project, 'score', 'zero', 'error', baseline='fit-a')
            self.assertTrue(data['rows'])
            self.assertIn('Rebuild', data['comparison']['reason'])
            self.assertNotIn('baseline', data['rows'][0])
