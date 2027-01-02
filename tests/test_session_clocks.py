"""Repeated elapsed and calling-thread measurements on identical workloads."""
import json
import math
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import study_runs, uncertainty, v1
from tuldok_project.errors import ProjectError


def sample(sessions=1):
    def clock(metric, values):
        def side(run, times):
            data = {}
            for session in range(sessions):
                for case, series in zip(('x', 'y'), times, strict=True):
                    for i, value in enumerate(series):
                        labels = (('order', 'ab'), ('pass', str(i)), ('session', str(session)))
                        data[case, labels] = value, None
            return study_runs.Panel(dict(run=run, training_runs=[]), data)
        definition = dict(cases=dict(count=2), metric=dict(id=metric, units='ms', better='lower'))
        return study_runs.Study(definition, [(side('a', values[0]), side('b', values[1]))])
    readings = clock('wall', [([10, 12, 90], [8, 8, 8]), ([8, 40, 60], [6, 6, 6])])
    readings.secondary = clock('cpu', [([10, 11, 80], [8, 8, 8]), ([7, 6, 7], [6, 6, 6])])
    return readings


def report(readings, expected=1, repeats=3):
    return uncertainty.analyse(readings, unit='session', group_by=['session', 'pass'],
                               thread_time=('cpu', repeats), cost_ceiling=(.95, expected), limit=1)


class ClockTests(unittest.TestCase):
    def test_one_session_two_decisions_and_largest_gap(self):
        result = report(sample())
        self.assertEqual(result['units'], 1)
        self.assertIsNone(result['interval'])
        self.assertEqual(result['pairs'][0]['paired'], 6)
        self.assertEqual(result['costs']['median_ratio'], 46/20)
        self.assertFalse(result['costs']['median_met'])
        clocks = result['clocks']
        self.assertEqual(clocks['thread_costs']['median_ratio'], 13/19)
        self.assertTrue(clocks['thread_costs']['median_met'])
        self.assertEqual(clocks['disagreements'], 1)
        self.assertTrue(clocks['truncated'])
        row, = clocks['examples']
        self.assertEqual((row['case'], row['session'], row['gap_change']), ('x', '0', 32))
        self.assertEqual(row['candidate']['largest_gap']['group']['pass'], '2')
        self.assertEqual(row['candidate']['largest_gap']['gap'], 53)

    def test_independent_session_count_and_incomplete_panel(self):
        result = report(sample(2), expected=2)
        self.assertEqual(result['units'], 2)
        self.assertEqual(result['interval']['low'], 26)
        self.assertEqual(result['clocks']['disagreements'], 2)
        result = report(sample(), expected=2)
        self.assertEqual(result['status'], 'incomplete')
        for costs in (result['costs'], result['clocks']['thread_costs']):
            self.assertIsNone(costs['median_met'])
        self.assertIsNone(result['estimate'])

    def test_invalid_readings_and_mismatched_definitions(self):
        for value in (None, 0, -2, math.inf, math.nan):
            data = sample()
            rows = data.secondary.pairs[0][1].rows
            rows[next(iter(rows))] = value, None
            with self.assertRaises(ProjectError):
                report(data)
        for field, value in [('units', 's'), ('units', ''), ('better', 'higher')]:
            data = sample()
            data.secondary.benchmark['metric'][field] = value
            with self.assertRaises(ProjectError):
                report(data)

    def test_pair_on_all_labels_and_refuse_symmetric_loss(self):
        for defect in ('clock', 'case', 'repeat', 'order', 'duplicate', 'label', 'substitution'):
            data = sample(2)
            panels = (*data.pairs[0], *data.secondary.pairs[0])
            for panel in panels[:1] if defect in ('clock', 'order') else panels:
                for key in list(panel.rows):
                    case, labels = key
                    if case != 'x' or dict(labels)['session'] != '0':
                        continue
                    if defect == 'case':
                        del panel.rows[key]
                    elif defect == 'substitution':
                        panel.rows['z', labels] = panel.rows.pop(key)
                    elif dict(labels)['pass'] == '0':
                        value = panel.rows.pop(key)
                        if defect in ('duplicate', 'order'):
                            if defect == 'duplicate':
                                panel.rows[key] = value
                            panel.rows[case, (('order', 'ba'), *labels[1:])] = value
                        elif defect == 'label':
                            panel.rows[case, (labels[0], labels[-1])] = value
            with self.subTest(defect=defect), self.assertRaises(ProjectError):
                report(data, expected=2)

    def test_reject_bad_options_before_reading(self):
        valid = dict(unit='session', group_by=['session', 'pass'], cost_ceiling=(1, 2),
                     thread_time=('cpu', 3), pairs=[('a', 'b')])
        for change in [dict(thread_time=x) for x in (True, (), ('cpu', True), ('wall', 1), ('cpu', 0))] + [
                dict(cost_ceiling=None), dict(group_by=['session']), dict(pairs=v1.pair_seeds('b', 'l', 'r')),
                dict(pairs=[('a', 'b'), ('c', 'd')]), dict(tradeoff='other'), dict(unit='case')]:
            with self.subTest(change=change), self.assertRaises(ProjectError) as exc:
                v1.uncertainty('absent', 'wall', **(valid | change))
            self.assertEqual(exc.exception.code, 'invalid')


class RecordedClocks(BuildCase):
    def test_two_verified_runs_cli_and_python_no_rebuild(self):
        def clocks(doc):
            doc['metrics'].append(dict(id='cpu', title='Thread time', better='lower', units='s'))
            doc['summary'] = dict(group_by=['session', 'pass'])
        self.edit('benchmarks/score', clocks)
        script = (self.code/'score.py').read_text()
        self.write_code('score.py', script.replace("metric = 'unknown-metric'", """
times = [(1, 1), (3, 2)] if arguments.name == 'zero' else [(3, 1), (4, 1)]
values = [dict(case=f'case-{i}', metric=metric, value=value, group=dict(session='A', **{'pass':str(j)}))
          for i in range(6) for j, pair in enumerate(times)
          for metric, value in zip(('seconds', 'cpu'), pair)]
metric = 'unknown-metric'"""))
        self.commit('Measure both clocks')
        self.build_all()
        before = self.runs()
        runs = {row['subject']: row['run_id'] for row in self.products('benchmarks/score')}
        pair = [runs['zero'], runs['fit-a']]
        result = v1.uncertainty(self.folder, 'seconds', [pair], unit='session', group_by=['session', 'pass'],
                                thread_time=('cpu', 2), cost_ceiling=(.95, 1))
        self.assertEqual(result['costs']['candidate_median'], 21)
        self.assertEqual(result['clocks']['thread_costs']['candidate_median'], 6)
        args = ['uncertainty', self.folder, 'seconds', '--pair', *pair, '--unit', 'session',
                '--group-by', 'session', '--group-by', 'pass', '--thread-time', 'cpu', '2',
                '--cost-ceiling', '.95', '1']
        cli = run(*args, '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        self.assertIn('Calling thread', run(*args).stdout)
        self.assertEqual(run(*args, '--thread-time', 'cpu', '2').returncode, 2)
        self.assertEqual(run(*args, '--require-interval').returncode, 3)
        self.assertEqual(self.runs(), before)
