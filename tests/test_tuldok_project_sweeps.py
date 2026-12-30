"""Sweeps (docs/plans/training-and-curation/spec-t7.md): the definition, the schedule, halving, trials and the runs.

The schedule, halving's decisions and a trial's text are checked against the
test's own arithmetic without a database. The rest needs a database and runs
only when TULDOK_DATABASE_URL names a disposable cluster: a project written
by the test, committed to a Git repository of its own, whose recipe runs the
stand-in tests/project_sweep_stand_in.py (plain Python, logging through
tuldok_log, about a second a trial, its loss falling to a floor its settings
decide) with this interpreter. No GPU is used.
"""
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import random
import shutil
from statistics import median
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_api  # noqa: E402
from project_test_home import simulated_project_home  # noqa: E402
from tuldok_project import (builds, check, environments, gpu_guard, launcher, operations, plan,  # noqa: E402
                            service as service_module, store, sweeps, training, v1)
from tuldok_project.service import Service  # noqa: E402
from tuldok_project.store import ProjectError  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[1]
STAND_IN = Path(__file__).resolve().parent / 'project_sweep_stand_in.py'
DATABASE = os.environ.get('TULDOK_DATABASE_URL')
GIT = ['git', '-c', 'user.name=Tuldok Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false']
ALL_SCOPES = ['admin', 'approve-execution', 'approve-review', 'cancel', 'edit', 'execute', 'expose-holdout',
              'freeze', 'inspect']
OWNER = {'actor_id': 'owner-1', 'kind': 'owner', 'label': 'The owner', 'scopes': ALL_SCOPES}
AGENT = {'actor_id': 'agent-1', 'kind': 'agent', 'label': 'An agent', 'scopes': ['inspect', 'execute', 'cancel']}
ENDED = ('succeeded', 'failed', 'cancelled', 'declined', 'expired')


def r6(value):
    return float(f'{value:.6g}')


def floor(learning_rate, width):
    """The stand-in's floor (tests/project_sweep_stand_in.py)."""
    return 0.1 * (math.log10(learning_rate) + 2) ** 2 + 1 / width


def recipe(settings, group=None):
    document = {'format': 'tuldok_definition_v1', 'kind': 'recipe', 'title': 'The stand-in',
                'run': {'command': ['python', 'stand_in.py', '--settings', '{settings}', '--out', '{output}'],
                        'environment': 'environments/here', 'settings': settings,
                        'env': {'PYTHONPATH': str(REPOSITORY)},
                        'outputs': {'weights': {'path': 'weights.json', 'role': 'weights'}},
                        'sources': ['stand_in.py']}}
    if group:
        document['group'] = group
    return document


def sweep(**fields):
    document = {'format': 'tuldok_definition_v1', 'kind': 'sweep', 'title': 'Learning rate and width',
                'recipe': 'recipes/base',
                'parameters': [{'path': 'learning_rate', 'low': 0.001, 'high': 0.1, 'scale': 'log'},
                               {'path': 'width', 'values': [4, 8, 16, 32]}],
                'strategy': {'kind': 'random', 'seed': 7},
                'objectives': [{'metric': 'loss', 'better': 'lower'}],
                'budget': {'trials': 4}}
    document.update(fields)
    return document


# ======================================================================= the schedule

class Schedule(unittest.TestCase):

    def test_a_grid_is_the_product_in_order_with_its_points_rounded(self):
        document = sweep(parameters=[{'path': 'a', 'values': ['x', 'y']},
                                     {'path': 'b', 'low': 0.001, 'high': 0.1, 'scale': 'log', 'count': 3},
                                     {'path': 'c', 'low': 1, 'high': 2, 'integer': True, 'count': 5}],
                         strategy={'kind': 'grid'})
        b = [r6(math.exp(math.log(0.001) + i * (math.log(0.1) - math.log(0.001)) / 2)) for i in range(3)]
        c = []
        for i in range(5):   # 1, 1.25, 1.5, 1.75, 2 -> floor(x + 0.5): 1, 1, 2, 2, 2
            whole = math.floor(1 + i * 0.25 + 0.5)
            if whole not in c:
                c.append(whole)
        self.assertEqual(c, [1, 2])
        expected = [{'a': a, 'b': bv, 'c': cv} for a, bv, cv in itertools.product(['x', 'y'], b, c)]
        self.assertEqual(list(sweeps.schedule(document)), expected)
        self.assertEqual(b, [0.001, 0.01, 0.1])

    def test_random_draws_follow_the_seed_and_drop_repeats(self):
        document = sweep()
        rng = random.Random(7)
        expected, seen = [], set()
        while len(expected) < 30:
            u = rng.random()
            lr = r6(math.exp(math.log(0.001) + u * (math.log(0.1) - math.log(0.001))))
            width = [4, 8, 16, 32][rng.randrange(4)]
            if (lr, width) in seen:
                continue
            seen.add((lr, width))
            expected.append({'learning_rate': lr, 'width': width})
        self.assertEqual(list(itertools.islice(sweeps.schedule(document), 30)), expected)

    def test_a_small_space_is_exhausted(self):
        document = sweep(parameters=[{'path': 'width', 'values': [4, 8]}, {'path': 'deep', 'values': [True, False]}])
        drawn = list(sweeps.schedule(document))
        self.assertEqual(len(drawn), 4)
        self.assertEqual({(item['width'], item['deep']) for item in drawn},
                         {(4, True), (4, False), (8, True), (8, False)})

    def test_one_and_one_point_zero_are_the_same_draw(self):
        document = sweep(parameters=[{'path': 'x', 'values': [1, 1.0]}])
        self.assertEqual(len(list(sweeps.schedule(document))), 1)


# ======================================================================= halving

class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, query, parameters=None):
        self.calls.append(parameters)


def write_log(directory, lines):
    path = Path(directory) / 'output' / 'training'
    path.mkdir(parents=True, exist_ok=True)
    with open(path / 'metrics.jsonl', 'a', encoding='utf-8') as handle:
        for line in lines:
            handle.write(json.dumps(line) + '\n')


class Halving(unittest.TestCase):
    STRATEGY = {'kind': 'halving', 'seed': 1, 'metric': 'loss', 'better': 'lower', 'min': 2, 'factor': 2}

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.addCleanup(training.forget)

    def watch(self, name, recorded, lines, strategy=None):
        """A watcher of a trial whose log holds lines, read once as the runner reads it."""
        document = sweep(strategy=strategy or self.STRATEGY)
        directory = self.base / name
        write_log(directory, lines)
        watch = sweeps._Watch(document, FakeConnection(), 's', 'run', 1, recorded, None, time.monotonic)
        watch.directory, watch.output, watch.run_id = str(directory), str(directory / 'output'), name
        watch.look()
        return watch

    def test_rungs_and_their_crossing(self):
        self.assertEqual(sweeps.rung_points(self.STRATEGY)[:4], [2, 4, 8, 16])
        self.assertEqual(sweeps.rung_points({**self.STRATEGY, 'unit': 'time', 'min': 0.5, 'factor': 3})[:3],
                         [0.5, 1.5, 4.5])
        rungs = sweeps.Rungs([2, 4, 8])
        self.assertEqual(rungs.feed(1, 0.9), [])
        self.assertEqual(rungs.feed(5, 0.7), [(0, 2, 0.7), (1, 4, 0.7)])   # one line crossing two rungs
        self.assertEqual(rungs.feed(5, 0.6), [])
        self.assertEqual(rungs.feed(9, None), [(2, 8, None)])

    def test_goes_on(self):
        self.assertEqual(sweeps.goes_on(5.0, [], 'lower', 3), (True, 1, 1))
        self.assertEqual(sweeps.goes_on(5.0, [1.0], 'lower', 3), (True, 2, 1))       # n < factor
        self.assertEqual(sweeps.goes_on(5.0, [1.0, 2.0], 'lower', 3), (False, 3, 1))
        self.assertEqual(sweeps.goes_on(0.5, [1.0, 2.0], 'lower', 3), (True, 3, 1))
        self.assertEqual(sweeps.goes_on(1.0, [1.0, 2.0], 'lower', 3), (True, 3, 1))  # a tie is not better

    def test_faster_reads_only_when_this_trial_can_be_stopped(self):
        def interval(strategy, recorded, deadline=None):
            watch = sweeps._Watch(sweep(strategy=strategy), FakeConnection(), 's', 'r', 1, recorded,
                                  deadline, time.monotonic)
            wait = mock.Mock(return_value=True)
            with mock.patch.object(watch.done, 'wait', wait):
                watch._loop()
            return wait.call_args.args[0], watch.fast_cancel

        rule = dict(self.STRATEGY, factor=3)
        self.assertEqual(interval(rule, {0: [1], 1: [2]}), (0.25, False))
        self.assertEqual(interval(rule, {0: [1], 1: [2, 3]}), (0.05, True))
        self.assertEqual(interval({'kind': 'grid'}, {}), (0.25, False))
        self.assertEqual(interval({'kind': 'grid'}, {}, deadline=0), (0.05, True))
        self.assertEqual(sweeps.goes_on(1.5, [1.0, 2.0, 3.0], 'lower', 3), (True, 4, 2))
        self.assertEqual(sweeps.goes_on(1.5, [1.0, 2.0, 3.0], 'higher', 3), (False, 4, 2))

    def test_score_append_wakes_a_prunable_trial_before_its_poll(self):
        watch = self.watch('notify', {0: [0.1]}, [dict(step=1, time=0, loss=2)])
        ready = threading.Event()
        stopped = threading.Event()
        original = watch.look

        def observed():
            original()
            ready.set()
            if watch.reason:
                stopped.set()
                watch.done.set()

        with mock.patch.object(sweeps.launcher, 'FAST_CANCEL_INTERVAL', 3.0), mock.patch.object(watch, 'look', observed):
            thread = threading.Thread(target=watch._loop)
            thread.start()
            try:
                self.assertTrue(ready.wait(1))
                write_log(watch.directory, [dict(step=2, time=0.1, loss=1)])
                self.assertTrue(stopped.wait(1))
                self.assertEqual(watch.reason, 'pruned')
            finally:
                watch.done.set()
                write_log(watch.directory, [])
                thread.join(4)
            self.assertFalse(thread.is_alive())

    def test_unavailable_watch_still_prunes_from_the_log(self):
        watch = self.watch('poll', {0: [0.1]}, [dict(step=1, time=0, loss=2)])
        write_log(watch.directory, [dict(step=2, time=0.1, loss=1)])
        with mock.patch.object(sweeps._file_events, '_open', side_effect=OSError('unavailable')), \
                mock.patch.object(watch.done, 'wait', side_effect=[False, True]) as wait:
            watch._loop()
        self.assertEqual(wait.call_args_list, [mock.call(0.05)] * 2)
        self.assertEqual(watch.reason, 'pruned')

    def test_decisions_on_logs(self):
        recorded = {}
        # The value at a rung is the latest finite value on the line reaching it or before: here the line of
        # step 3 (no loss) reaches rung 2 with 0.8, the loss of step 1.
        first = self.watch('a', recorded, [{'step': 1, 'time': 0.1, 'loss': 0.8}, {'step': 3, 'time': 0.2},
                                            {'step': 4, 'time': 0.3, 'loss': 0.6}])
        self.assertEqual([(r['rung'], r['value'], r['goes_on']) for r in first.progress.reached], [(0, 0.8, True), (1, 0.6, True)])
        self.assertIsNone(first.reason)
        # A second trial worse at rung 2: n = 2 = factor, kept 1, one better: pruned, its cancel file written.
        second = self.watch('b', recorded, [{'step': 2, 'time': 0.1, 'loss': 0.9}, {'step': 4, 'time': 0.2, 'loss': 0.1}])
        self.assertEqual([(r['rung'], r['value'], r['n'], r['kept'], r['goes_on']) for r in second.progress.reached],
                         [(0, 0.9, 2, 1, False)])
        self.assertEqual(second.reason, 'pruned')
        self.assertTrue((self.base / 'b' / launcher.CANCEL_FILE).exists())
        self.assertIn('rung 1 (step 2)', second.problem)
        # A third, better at both rungs: n = 3, kept 2.
        third = self.watch('c', recorded, [{'step': 2, 'time': 0.1, 'loss': 0.5}, {'step': 4, 'time': 0.2, 'loss': 0.4}])
        self.assertEqual([(r['n'], r['kept'], r['goes_on']) for r in third.progress.reached], [(3, 2, True), (2, 1, True)])
        self.assertEqual(recorded, {0: [0.8, 0.9, 0.5], 1: [0.6, 0.4]})
        # A trial with no value of the metric records nothing and goes on.
        fourth = self.watch('d', recorded, [{'step': 2, 'time': 0.1, 'other': 1.0}])
        self.assertEqual(fourth.progress.reached, [])
        self.assertIsNone(fourth.reason)

    def test_appended_lines_are_read_on(self):
        recorded = {0: [0.1]}
        watch = self.watch('a', recorded, [{'step': 1, 'time': 0.1, 'loss': 0.9}])
        self.assertEqual(watch.progress.reached, [])
        write_log(self.base / 'a', [{'step': 2, 'time': 0.2, 'loss': 0.95}])
        watch.look()
        self.assertEqual(watch.reason, 'pruned')
        self.assertEqual(watch.progress.latest, {'loss': 0.95})

    def test_final_read_is_evidence_only_even_when_the_rule_would_prune(self):
        recorded = {0: [0.1]}
        watch = self.watch('ended', recorded, [{'step': 1, 'time': 0.1, 'loss': 0.3}])
        write_log(self.base / 'ended', [{'step': 2, 'time': 0.2, 'loss': 0.8},
                                        {'step': 4, 'time': 0.4, 'loss': 0.05}])
        watch.end()
        self.assertIsNone(watch.reason)
        self.assertFalse((self.base / 'ended' / launcher.CANCEL_FILE).exists())
        self.assertEqual(recorded, {0: [0.1, 0.8]})
        self.assertFalse(watch.progress.reached[0]['goes_on'])

    def test_exact_waits_for_same_step_and_never_uses_stale_or_later_validation(self):
        strategy = dict(self.STRATEGY, observation='exact', metric='valid', better='higher')
        recorded = {0: [0.7], 1: [0.6], 2: [0.5]}
        watch = self.watch('sparse', recorded, [
            dict(step=1, time=1, valid=0.1), dict(step=2, time=2, loss=1), dict(step=2, time=2.1, valid=None)
        ], strategy)
        self.assertIsNone(watch.reason)
        self.assertEqual(watch.progress.reached, [])
        write_log(self.base / 'sparse', [dict(step=2, time=2.2, valid=0.7), dict(step=2, time=2.3, valid=0.2),
                                        dict(step=5, time=5, valid=0.15), dict(step=8, time=8, loss=1)])
        watch.look()
        watch.look()
        self.assertIsNone(watch.reason)
        self.assertEqual(recorded, {0: [0.7, 0.7], 1: [0.6], 2: [0.5]})
        self.assertEqual(watch.progress.skipped, [dict(rung=1, at=4)])
        write_log(self.base / 'sparse', [dict(step=8, time=8.1, valid=0.4)])
        watch.look()
        self.assertEqual(watch.reason, 'pruned')
        self.assertEqual(recorded[2], [0.5, 0.4])
        self.assertEqual([(r['observed_step'], r['observed_time']) for r in watch.progress.reached],
                         [(2, 2.2), (8, 8.1)])

    def test_exact_replay_skips_crossed_and_terminal_missing_steps(self):
        strategy = dict(self.STRATEGY, observation='exact')
        changed = sweep(strategy=strategy)
        directory = self.base / 'cached'
        write_log(directory, [dict(step=1, time=1, loss=0.1), dict(step=8, time=2, loss=0.2),
                              dict(step=16, time=3, loss=None)])
        recorded = {}
        replay = sweeps._TrialMetrics(changed, recorded)
        scores, latest = sweeps.read_objectives(directory / 'output', changed['objectives'], 'cached', replay=replay)
        self.assertEqual(recorded, {2: [0.2]})
        self.assertEqual(scores, dict(loss=0.2))
        self.assertEqual(latest['skipped_rungs'], [dict(rung=0, at=2), dict(rung=1, at=4), dict(rung=3, at=16)])
        self.assertEqual(sweeps._rung_list(strategy, [dict(latest=latest, rungs=replay.reached)]), [2, 4, 8, 16, 32])

    def test_exact_missing_on_last_step_is_only_skipped_at_close(self):
        strategy = dict(self.STRATEGY, observation='exact')
        watch = self.watch('late', {}, [dict(step=2, time=0.1, loss=None)], strategy)
        self.assertEqual(watch.progress.skipped, [])
        watch.end()
        self.assertEqual(watch.progress.skipped, [dict(rung=0, at=2)])
        self.assertEqual(watch.progress.reached, [])
        self.assertIsNone(watch.reason)

    def test_legacy_time_crossings_report_the_actual_observation(self):
        lines = [dict(step=2, time=0.5, loss=0.3), dict(step=5, time=5, loss=None)]
        watch = self.watch('seconds', {}, lines, dict(self.STRATEGY, unit='time'))
        self.assertEqual([(r['at'], r['observed_step'], r['observed_time'], r['crossed_step'], r['crossed_time'])
                          for r in watch.progress.reached], [(2, 2, 0.5, 5, 5), (4, 2, 0.5, 5, 5)])

    def test_halving_does_not_claim_an_existing_cancellation(self):
        watch = self.watch('manual', {0: [0.1]}, [{'step': 1, 'time': 0.1, 'loss': 0.3}])
        directory = self.base / 'manual'
        (directory / launcher.CANCEL_FILE).write_bytes(b'owner')
        write_log(directory, [{'step': 2, 'time': 0.2, 'loss': 0.8}])
        watch.look()
        self.assertIsNone(watch.reason)
        self.assertEqual((directory / launcher.CANCEL_FILE).read_bytes(), b'owner')

    def test_minutes_stop_a_trial(self):
        document = sweep()
        directory = self.base / 'late'
        write_log(directory, [{'step': 1, 'time': 0.1, 'loss': 0.9}])
        watch = sweeps._Watch(document, FakeConnection(), 's', 'run', 1, {}, 10.0, lambda: 11.0)
        watch.directory, watch.output, watch.run_id = str(directory), str(directory / 'output'), 'late'
        watch.look()
        self.assertEqual(watch.reason, 'minutes')
        self.assertTrue((directory / launcher.CANCEL_FILE).exists())


# ======================================================================= a trial's definition

class SweepMeasurements(unittest.TestCase):
    def test_paired_wakeup_measurements_match_both_rate_orders(self):
        folder = REPOSITORY / 'docs/plans/single-computer-ai-research'
        report = json.loads((folder / 'g24-wake.json').read_bytes())
        controls = json.loads((folder / 'g12-halving.json').read_bytes())['results'][0]['control']['trials']
        rates = [record['rate'] for record in controls]
        winner = [rates[0], controls[0]['validation'][-1][1]]
        self.assertEqual(list(report['rows']), ['A1', 'B1', 'B2', 'A2'])
        fits = set()
        for name, pair in report['rows'].items():
            for key, order in [('keep', rates[::-1]), ('prune', rates)]:
                row = pair[key]
                self.assertEqual(row['winner'], winner)
                self.assertEqual([fit['rate'] for fit in row['trials']], order)
                for i, fit in enumerate(row['trials']):
                    fits.add(fit['fit'])
                    if i == 1 and key == 'prune':
                        self.assertEqual(fit['state'], 'pruned')
                        self.assertEqual(fit['decisions'], [[20, False]])
                        self.assertEqual(fit['steps'] - 20, row['gap'])
                        if name.startswith('B'):
                            self.assertTrue(0 <= row['gap'] <= 2)
                    else:
                        self.assertEqual((fit['state'], fit['steps']), ('completed', 240))
                        self.assertEqual(fit['trace'], report['control'][str(fit['rate'])])
        self.assertEqual(len(fits), 16)
        for metric, key, field in [('extra_steps', 'prune', 'gap'), ('keep_seconds', 'keep', 'extension'),
                                   ('prune_seconds', 'prune', 'extension')]:
            summary = report['summary'][metric]
            for version in ('A', 'B'):
                samples = [report['rows'][version + n][key][field] for n in ('1', '2')]
                self.assertEqual(median(samples), summary[version])
            self.assertAlmostEqual(summary['ratio'], summary['B'] / summary['A'])


class Trial(unittest.TestCase):

    def test_the_text_of_a_trial(self):
        base = recipe({'training': {'learning_rate': 0.01, 'schedule': [{'lr': 1}, {'lr': 2}]}, 'width': 8},
                      group='small')
        base['card'] = 'notes/x.md'
        base['labels'] = {'short': 'B'}
        base['compared_with'] = [{'recipe': 'recipes/other', 'explanation': 'x'}]
        base['model'] = 'models/m'
        document = sweep(title='A search')
        values = {'training.learning_rate': 0.003, 'training.schedule.1.lr': 5, 'width': 16}
        text = sweeps.trial_text('sweeps/s', document, 'recipes/base', base, 3, values)
        made = json.loads(text)
        self.assertTrue(text.endswith('}\n'))
        self.assertEqual(made['title'], 'A search · trial 3')
        self.assertEqual((made['derived_from'], made['change'], made['group'], made['model'], made['labels']),
                         ('recipes/base', 'sweep-trial', 'small', 'models/m', {'short': 'T3'}))
        self.assertEqual(made['sweep'], {'definition': 'sweeps/s', 'trial': 3, 'values': values})
        self.assertEqual(made['run']['settings'], {'training': {'learning_rate': 0.003,
                                                                'schedule': [{'lr': 1}, {'lr': 5}]}, 'width': 16})
        self.assertNotIn('card', made)
        self.assertNotIn('compared_with', made)
        self.assertEqual(base['run']['settings']['width'], 8)   # the recipe is not changed
        self.assertEqual(made['description'],
                         'Trial 3 of sweeps/s: training.learning_rate = 0.003, training.schedule.1.lr = 5, width = 16.')

    def test_names_never_overwrite(self):
        self.assertEqual(sweeps.place_trial({}, 'sweeps/s', 7, 'A'), ('recipes/s-007', False))
        self.assertEqual(sweeps.place_trial({'recipes/s-007': 'A'}, 'sweeps/s', 7, 'A'), ('recipes/s-007', True))
        self.assertEqual(sweeps.place_trial({'recipes/s-007': 'B'}, 'sweeps/s', 7, 'A'), ('recipes/s-007-2', False))
        self.assertEqual(sweeps.place_trial({'recipes/s-007': 'B', 'recipes/s-007-2': 'C'}, 'sweeps/s', 7, 'A'),
                         ('recipes/s-007-3', False))
        self.assertEqual(sweeps.place_trial({}, 'sweeps/' + 'x' * 120, 1000, 'A')[0], 'recipes/' + 'x' * 100 + '-1000')

    def test_paths(self):
        settings = {'a': {'b': [1, {'c': 2}]}, 'n': 3}
        self.assertIsNone(sweeps.path_problem(settings, 'a.b.1.c'))
        self.assertIsNone(sweeps.path_problem(settings, 'a.new'))
        self.assertIn('not in the recipe', sweeps.path_problem(settings, 'x.y'))
        self.assertIn('not an object or a list', sweeps.path_problem(settings, 'n.y'))
        self.assertIn('past its end', sweeps.path_problem(settings, 'a.b.2'))


# ======================================================================= the checker

class Checking(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name) / 'project'
        for part in ('recipes', 'sweeps', 'environments'):
            (self.folder / part).mkdir(parents=True)
        (self.folder / 'tuldok.json').write_text(json.dumps({'format': 'tuldok_project_v1', 'id': 'a' * 32,
                                                             'name': 'Sweeps', 'code_root': '.'}))
        self.write('environments/here', {'format': 'tuldok_definition_v1', 'kind': 'environment', 'title': 'Here',
                                         'python': '3.12', 'device': 'cpu', 'packages': {'jsonschema': '4.26.0'}})
        self.write('recipes/base', recipe({'learning_rate': 0.01, 'width': 8, 'nested': {'depth': 2}}))

    def write(self, reference, document):
        (self.folder / f'{reference}.json').write_text(json.dumps(document, indent=2) + '\n')

    def problems(self, document, name='s'):
        self.write(f'sweeps/{name}', document)
        report = check.check_folder(self.folder, code=False)
        return [(p.severity, p.path, p.pointer, p.message) for p in report.problems]

    def test_a_good_sweep_checks(self):
        self.assertEqual(self.problems(sweep()), [])

    def test_exact_validation_is_explicit_and_step_only(self):
        rule = dict(Halving.STRATEGY, observation='exact')
        self.assertEqual(self.problems(sweep(strategy=rule)), [])
        self.assertIn('exact', sweeps._strategy_words(sweep(strategy=rule)))
        self.assertEqual(self.problems(sweep(strategy=dict(rule, observation='latest', unit='time'))), [])
        for entry in [dict(rule, unit='time'), dict(rule, observation='nearest'), dict(kind='grid', observation='exact')]:
            self.assertTrue(any(p[2] == '/strategy/observation' for p in self.problems(sweep(strategy=entry))))

    def test_the_schema(self):
        found = self.problems(sweep(parameters=[{'path': 'learning_rate', 'values': [1], 'low': 0, 'high': 1}],
                                    strategy={'kind': 'halving', 'seed': 1}, objectives=[], budget={'trials': 0,
                                                                                                    'concurrency': 2}))
        pointers = {pointer for _, _, pointer, _ in found}
        self.assertTrue({'/parameters/0', '/strategy/metric', '/objectives', '/budget/trials', '/budget/concurrency'}
                        <= pointers, found)

    def test_rules_beyond_the_schema(self):
        found = self.problems(sweep(parameters=[{'path': 'learning_rate', 'low': 1, 'high': 0.5},
                                                {'path': 'learning_rate', 'low': -1, 'high': 1, 'scale': 'log'},
                                                {'path': 'width.x', 'values': [1, 1]},
                                                {'path': 'missing.y', 'values': [1]},
                                                {'path': 'steps', 'low': 1.5, 'high': 3, 'integer': True}],
                                    objectives=[{'metric': 'loss', 'better': 'lower'},
                                                {'metric': 'loss', 'better': 'higher'}]))
        messages = [(pointer, message) for _, _, pointer, message in found]
        self.assertIn(('/parameters/0', 'low (1) must be less than high (0.5).'), messages)
        self.assertIn(('/parameters/1/path', 'learning_rate is varied twice; keep one parameter for it.'), messages)
        self.assertIn(('/parameters/1/low', 'A log scale needs low above 0.'), messages)
        self.assertIn(('/parameters/2/values', 'The values repeat; list each once.'), messages)
        self.assertIn(('/parameters/2/path', "width is not an object or a list in the recipe's settings."), messages)
        self.assertIn(('/parameters/3/path', "missing is not in the recipe's settings."), messages)
        self.assertIn(('/parameters/4', 'An integer range needs whole numbers for low and high.'), messages)
        self.assertIn(('/objectives', 'The two objectives name the same metric; name two.'), messages)

    def test_a_grid(self):
        found = self.problems(sweep(strategy={'kind': 'grid'}))
        self.assertIn(('error', 'sweeps/s.json', '/parameters/0',
                       'A grid takes count points of a range; add count (2 to 64).'), found)
        found = self.problems(sweep(strategy={'kind': 'grid'},
                                    parameters=[{'path': 'learning_rate', 'low': 0.001, 'high': 0.1, 'count': 3},
                                                {'path': 'width', 'values': [4, 8]}]))
        self.assertEqual(found, [('warning', 'sweeps/s.json', '/budget/trials',
                                  'The grid has 6 points and the budget 4; the first 4 in order are run.')])
        found = self.problems(sweep(strategy={'kind': 'grid'},
                                    parameters=[{'path': f'p{i}', 'low': 0, 'high': 1, 'count': 64} for i in range(3)]))
        self.assertIn('at most 100,000', found[0][3])

    def test_the_recipe(self):
        found = self.problems(sweep(recipe='recipes/none'))
        self.assertTrue(any(pointer == '/recipe' for _, _, pointer, _ in found), found)
        filed = recipe({})
        del filed['run']['settings']
        filed['run']['settings_file'] = 'settings.json'
        self.write('recipes/filed', filed)
        found = self.problems(sweep(recipe='recipes/filed'))
        self.assertEqual(len(found), 1)
        self.assertIn('its settings are in a file', found[0][3])

    def test_a_trial_names_a_sweep(self):
        self.write('sweeps/s', sweep())
        trial = json.loads(sweeps.trial_text('sweeps/s', sweep(), 'recipes/base', recipe({'learning_rate': 0.01}), 1,
                                             {'learning_rate': 0.02}))
        self.write('recipes/s-001', trial)
        report = check.check_folder(self.folder, code=False)
        self.assertEqual(report.problems, [])
        roles = {(edge.from_ref, edge.to_ref, edge.role) for edge in report.edges}
        self.assertTrue({('recipes/s-001', 'sweeps/s', 'sweep'), ('sweeps/s', 'recipes/base', 'varies'),
                         ('recipes/s-001', 'recipes/base', 'derived')} <= roles)
        trial['sweep']['definition'] = 'sweeps/gone'
        self.write('recipes/s-001', trial)
        report = check.check_folder(self.folder, code=False)
        self.assertEqual([(p.path, p.pointer) for p in report.problems], [('recipes/s-001.json', '/sweep/definition')])


# ======================================================================= with a database

def _writable(root):
    for current, directories, _files in os.walk(root):
        for name in directories:
            os.chmod(os.path.join(current, name), 0o755)
    if os.path.isdir(root):
        os.chmod(root, 0o755)


@unittest.skipUnless(DATABASE, 'TULDOK_DATABASE_URL is not set; database tests need a disposable cluster.')
class SweepCase(unittest.TestCase):
    """A project written by the test: the stand-in as recipes/base, committed, its environment connected."""

    SETTINGS = {'learning_rate': 0.01, 'width': 8, 'steps': 40, 'sleep': 0.03}

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temporary = Path(directory.name)
        self.home = self.temporary / 'home'
        self.addCleanup(_writable, self.home)
        self.enterContext(simulated_project_home(self.home))
        patcher = mock.patch.object(service_module, 'POLL_SECONDS', 0.1)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(training.forget)
        self.root = self.temporary / 'repo'
        self.folder = self.root / 'project'
        code = self.root / 'code'
        code.mkdir(parents=True)
        shutil.copy(STAND_IN, code / 'stand_in.py')
        for part in ('recipes', 'sweeps', 'environments'):
            (self.folder / part).mkdir(parents=True)
        self.project_id = __import__('uuid').uuid4().hex
        (self.folder / 'tuldok.json').write_text(json.dumps({
            'format': 'tuldok_project_v1', 'id': self.project_id, 'name': 'Sweeps', 'code_root': '../code',
            'groups': [{'id': 'small', 'title': 'Small models'}]}, indent=2) + '\n')
        self.write('environments/here', {'format': 'tuldok_definition_v1', 'kind': 'environment', 'title': 'Here',
                                         'python': f'{sys.version_info[0]}.{sys.version_info[1]}', 'device': 'cpu',
                                         'packages': {'jsonschema': '4.26.0'}})
        self.write('recipes/base', recipe(dict(self.SETTINGS), group='small'))
        self.git('init', '-q')
        self.commit('The project.')
        self.addCleanup(store.drop_project, self.project_id)
        with builds.opened(self.folder) as project:
            self.assertTrue(environments.connect(project, 'environments/here', sys.executable)['ok'])
        self.addCleanup(self.stop_everything)

    def stop_everything(self):
        try:
            with builds.opened(self.folder) as project:
                run_ids = [row[0] for row in project._execute('SELECT id FROM {schema}.runs').fetchall()]
        except Exception:
            run_ids = []
        for run_id in run_ids:
            launcher.stop_strays(run_id)

    def write(self, reference, document):
        (self.folder / f'{reference}.json').write_text(json.dumps(document, indent=2) + '\n')

    def git(self, *arguments):
        subprocess.run([*GIT, '-C', str(self.root), *arguments], check=True, capture_output=True, timeout=60)

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)

    def keep(self, reference, document):
        """Keep a definition through the store and save it, as the page does, then commit the folder."""
        with builds.opened(self.folder) as project:
            project.set_definition(reference, json.dumps(document, indent=2) + '\n')
            project.save()
        self.commit(f'{reference}.')

    def service(self):
        made = Service(self.folder)
        self.addCleanup(made.close)
        made.start()
        return made

    def wait_for(self, served, request_id, seconds=120):
        deadline = time.monotonic() + seconds
        while True:
            shown = served.call('build_request', {'request': request_id}, OWNER)
            if shown['state'] in ENDED:
                return shown
            self.assertLess(time.monotonic(), deadline, f'request still {shown["state"]}')
            time.sleep(0.1)


class Planning(SweepCase):

    def test_storage_warning_allows_for_the_trial_cap(self):
        base = recipe(dict(self.SETTINGS))
        base['run']['resources'] = dict(disk_gb=2)
        self.keep('recipes/base', base)
        self.keep('sweeps/s', sweep(budget={'trials': 3, 'minutes': 12}))
        with builds.opened(self.folder) as project, mock.patch.object(plan.machine, 'free_bytes', return_value=5_000_000_000):
            made = plan.review(project, ['sweeps/s'])
        self.assertIn('6 GB', made['notes'][0])
        self.assertIn('trial cap', made['notes'][0])
        self.assertIn('exceeds free space', made['notes'][0])
        self.assertEqual((made['disk_gb'], made['disk_unknown']), (0, 1))

    def test_per_trial_limits_are_independent_of_sweep_budget(self):
        base = recipe(dict(self.SETTINGS))
        base['run']['resources'] = dict(wall_hours=0.125, cpu_threads=2)
        self.keep('recipes/base', base)
        self.keep('sweeps/s', sweep(budget={'trials': 3, 'minutes': 12}))
        with builds.opened(self.folder) as project:
            step = plan.build_plan(project, ['sweeps/s'])['steps'][-1]
        self.assertEqual(step['resources']['wall_hours'], 0.2)
        self.assertEqual(step['trial_resources']['cpu_threads'], 2)
        self.assertEqual(step['limits'], dict(wall_seconds=450, disk_bytes=50_000_000_000))

    def test_a_sweep_is_planned_alone_and_covers_its_recipe(self):
        self.keep('sweeps/s', sweep())
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/s'])
            self.assertEqual(made['targets'], ['sweeps/s'])
            self.assertEqual([(step['reference'], step['kind'], step['action']) for step in made['steps']],
                             [('environments/here', 'environment', 'ready'), ('sweeps/s', 'sweep', 'build')])
            step = made['steps'][-1]
            self.assertEqual((step['recipe'], step['trials'], step['state']), ('recipes/base', 4, 'not-built'))
            self.assertTrue(made['buildable'])
            self.assertEqual(made['counts']['build'], 1)
            from tuldok_project import build_requests
            covered = build_requests.covers(project, made, ['sweeps/s'], every=False, scratch=False)
            self.assertEqual(set(covered['definitions']), {'environments/here', 'sweeps/s', 'recipes/base'})
            self.assertEqual(covered['steps'], [{'reference': 'sweeps/s', 'subjects': []}])
            for targets, every in ((['sweeps/s', 'recipes/base'], False), (['sweeps/s'], True)):
                with self.assertRaises(ProjectError) as refused:
                    plan.build_plan(project, targets, every=every)
                self.assertEqual(refused.exception.code, 'invalid')


class DecisionText(unittest.TestCase):
    def test_cutoff_review_counts_tied_winners_and_never_ranks_partial_scores(self):
        rule = dict(Halving.STRATEGY, factor=2)
        run = dict(strategy=rule, objectives=[dict(metric='quality', better='higher')])

        def trial(number, value, state='completed', n=2, keep=False):
            return dict(number=number, state=state, reference=f'recipes/f{number}', objectives={'quality': value},
                        rungs=[dict(rung=0, n=n, at=2, goes_on=keep)] if n else [])

        rows = [trial(1, 5, n=1, keep=True), trial(2, 5), trial(3, 3), trial(4, 1, n=0),
                trial(5, 99, state='pruned'), trial(6, 98, state='running'), trial(7, 97, state='failed'),
                trial(8, None), trial(9, 2, keep=True)]
        result = sweeps._cutoff_review(run, rows, sweeps._best(rows, run['objectives'][0]))
        self.assertEqual(result, dict(scored=5, compared=3, outside=2, best_count=2, best_compared=1,
                                      best_outside=1, example=dict(number=2, rung=0, at=2)))
        run['objectives'][0]['better'] = 'lower'
        low = sweeps._cutoff_review(run, rows, sweeps._best(rows, run['objectives'][0]))
        self.assertEqual((low['best_count'], low['best_compared'], low['best_outside']), (1, 0, 0))
        self.assertIsNone(low['example'])
        empty = sweeps._cutoff_review(run, rows[4:8], None)
        self.assertEqual((empty['scored'], empty['best_count'], empty['compared']), (0, 0, 0))


    def test_summary_cites_a_rejected_best_and_distinguishes_unchecked_scores(self):
        from tuldok_project import sweep_report

        review = dict(scored=2, compared=1, outside=1, best_count=1, best_compared=1, best_outside=1,
                      example=dict(number=2, rung=0, at=8))
        run = dict(id='test', state='finished', trials=3, seconds=1, counts={'completed': 2, 'pruned': 1},
                   strategy=dict(Halving.STRATEGY, min=8), budget=dict(trials=3), ended=None, problem=None,
                   best=dict(number=2, value=1), objectives=[dict(metric='loss', better='lower')],
                   cutoff_review=review)
        report = dict(reference='sweeps/test', state='built', run=run, trials=[], runs=[], changed=False, frontier=[])

        def text():
            return '\n'.join(sweep_report.lines(report))

        self.assertIn('Best completed trial #2 fell outside the cutoff for step 8', text())
        self.assertIn('unknown', text())
        review.update(best_count=2)
        self.assertIn('1 of 2 tied winners', text())
        review.update(best_count=1, best_compared=0, best_outside=0, example=None)
        self.assertIn('No best completed trial faced a cutoff', text())
        self.assertNotIn('Warning', text())
        del run['cutoff_review']
        self.assertNotIn('Cutoff review', text())

    def test_report_measures_the_gap_from_crossing_only_for_confirmed_pruning(self):
        from tuldok_project import sweep_report

        check = dict(at=10, rung=0, value=1.25, n=2, kept=1, goes_on=False, observed_step=8, crossed_step=12)
        trial = dict(rungs=[check], latest=dict(step=19), state='pruned')
        shown = list(sweep_report._decisions(trial, Halving.STRATEGY))
        self.assertIn('observed step 8', shown[0])
        self.assertIn('crossing at step 12 (gap 7)', shown[1])
        trial['state'] = 'completed'
        self.assertEqual(list(sweep_report._decisions(trial, Halving.STRATEGY)), shown[:1])
        trial['state'] = 'pruned'
        del check['crossed_step'], check['observed_step']
        legacy = list(sweep_report._decisions(trial, Halving.STRATEGY))
        self.assertEqual(len(legacy), 1)
        self.assertIn('observation unknown', legacy[0])


class Inspection(SweepCase):
    def cli(self, *arguments, status=0):
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', arguments[0], str(self.folder),
                                 *arguments[1:]], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        return result.stdout if not status else result.stderr

    def test_exact_history_selection_is_scoped_to_the_sweep_beyond_recent_runs(self):
        self.keep('sweeps/a', sweep(budget={'trials': 1}))
        self.keep('sweeps/b', sweep())
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/a'])
        sweeps.execute(self.folder, made)
        with builds.opened(self.folder) as project:
            original = sweeps.show(project, 'a')
            run = original['run']['id']
            project._execute('''INSERT INTO {schema}.sweep_runs
                (id, sweep, state, sweep_sha256, recipe, recipe_sha256, strategy, objectives, budget, started_at)
                SELECT 'newer-' || n, sweep, 'failed', sweep_sha256, recipe, recipe_sha256,
                       strategy, objectives, budget, now()
                FROM {schema}.sweep_runs CROSS JOIN generate_series(1, 20) AS n WHERE id = %s''', (run,))
            history = sweeps.show(project, 'a', run)
            self.assertEqual(len(history['runs']), 20)
            self.assertNotIn(run, [row['id'] for row in history['runs']])
            self.assertEqual(history['trials'], original['trials'])
        self.assertEqual(v1.sweep(self.folder, 'a', run=run)['run']['id'], run)
        for name, selector in [('b', run), ('a', run[:8])]:
            with self.assertRaises(ProjectError) as err:
                v1.sweep(self.folder, name, run=selector)
            self.assertEqual(err.exception.code, 'not-found')
            self.assertIn('no run', self.cli('sweep', name, '--run', selector, status=1))

    def test_listing_and_unbuilt_search_never_launch_work(self):
        self.assertEqual(v1.capabilities()['sweep']['operation'], 'sweep')
        self.assertEqual(json.loads(self.cli('sweep', '--json')), {'sweeps': []})
        self.assertIn('No sweeps', self.cli('sweep'))
        self.keep('sweeps/s', sweep())
        self.assertEqual(json.loads(self.cli('sweep', '--json')), v1.sweeps(self.folder))
        self.assertIn('sweeps/s', self.cli('sweep'))
        self.assertIn('No recorded run', self.cli('sweep', 's'))
        self.assertIsNone(v1.sweep(self.folder, 's')['run'])
        self.assertIn('name', self.cli('sweep', '--run', 'absent', status=2))
        with self.assertRaises(ProjectError):
            v1.sweep(self.folder, 's', run='')

    def test_json_build_returns_the_schedule_id_for_trial_inspection(self):
        self.keep('sweeps/s', sweep(budget={'trials': 1}))
        result = json.loads(self.cli('build', 'sweeps/s', '--yes', '--json'))
        self.assertTrue(result['ok'])
        self.assertEqual(result['sweep_run'], v1.sweep(self.folder, 's')['run']['id'])
        self.assertEqual(result['products'], [])

    def test_missing_scores_and_failed_process_are_not_a_winner(self):
        self.keep('sweeps/s', sweep(parameters=[dict(path='width', values=[0])], budget={'trials': 1}))
        output = self.cli('build', 'sweeps/s', '--yes')
        self.assertNotIn('1 run succeeded', output)
        self.assertIn('--run', output)
        shown = self.cli('sweep', 's')
        self.assertIn('1 failed', shown)
        self.assertIn('No completed trial', shown)

    def test_build_points_to_its_exact_mixed_outcome_and_edits_leave_the_report_intact(self):
        strategy = dict(Halving.STRATEGY, metric='val/loss', min=1, factor=5, observation='exact')
        self.keep('sweeps/s', sweep(strategy=strategy, parameters=[dict(path='width', values=[32, 4, 8, 16, 2])],
                                     objectives=[dict(metric='val/loss', better='lower')], budget={'trials': 5}))
        output = self.cli('build', 'sweeps/s', '--yes')
        before = v1.sweep(self.folder, 's')
        run = before['run']['id']
        self.assertGreater(before['run']['counts']['pruned'], 0)
        self.assertIn('tu sweep', output)
        self.assertIn('--run ' + run, output)
        self.assertNotIn('5 runs succeeded', output)
        self.keep('sweeps/s', sweep())
        with v1.Project(self.folder) as project:
            expected = project.call('sweep', sweep='s', run=run)
        self.assertTrue(expected['changed'])
        self.assertEqual(expected['trials'], before['trials'])
        self.assertEqual(json.loads(self.cli('sweep', 'sweeps/s', '--run', run, '--json')), expected)
        shown = self.cli('sweep', 's', '--run', run)
        for phrase in (run, 'definition changed', 'val/loss', 'exact', 'skipped step 1', 'observed step 5',
                       'pruned', 'Best completed', 'outside cutoff', 'width', before['trials'][0]['run_id']):
            self.assertIn(phrase, shown)


class Running(SweepCase):

    def test_gpu_sweep_pins_review_and_stops_after_one_failed_device_check(self):
        base = recipe(dict(self.SETTINGS), group='small')
        base['run']['resources'] = {'gpu': True}
        self.keep('recipes/base', base)
        self.keep('sweeps/s', sweep())
        helper = self.temporary / 'probe.py'
        shutil.copyfile(STAND_IN.with_name('project_gpu_probe_stand_in.py'), helper)
        (self.temporary / 'readings.json').write_text('[{"error":"driver"}]')
        with mock.patch.object(gpu_guard, 'PROBE', helper), \
                mock.patch.dict(os.environ, {gpu_guard.RESERVE: '3000', 'CUDA_VISIBLE_DEVICES': ''}):
            served = self.service()
            targets = {'targets': ['sweeps/s']}
            asked = served.call('request_build', targets, AGENT)
            os.environ[gpu_guard.RESERVE] = '2500'
            with self.assertRaisesRegex(ProjectError, 'GPU memory policy'):
                served.call('approve_build', {'request': asked['id']}, OWNER)
            self.assertFalse((self.temporary / 'count').exists())
            asked = served.call('request_build', targets, OWNER)
            done = self.wait_for(served, asked['id'])
            self.assertEqual(done['state'], 'failed', done)
            shown = served.call('sweep', {'sweep': 'sweeps/s'}, OWNER)
            self.assertEqual(len(shown['trials']), 1)
            self.assertEqual((self.temporary / 'count').read_text(), '1\n')

    def test_halving_through_a_service_approved_once(self):
        strategy = {'kind': 'halving', 'seed': 3, 'metric': 'loss', 'better': 'lower', 'min': 2, 'factor': 2}
        self.keep('sweeps/s', sweep(strategy=strategy, budget={'trials': 6},
                                    objectives=[{'metric': 'loss', 'better': 'lower'},
                                                {'metric': 'time', 'better': 'lower', 'title': 'Seconds'}]))
        served = self.service()
        asked = served.call('request_build', {'targets': ['sweeps/s']}, AGENT)
        self.assertEqual(asked['state'], 'awaiting-approval')
        self.assertEqual(served.call('sweep', {'sweep': 's'}, OWNER)['request']['state'], 'awaiting-approval')
        served.call('approve_build', {'request': asked['id']}, OWNER)
        done = self.wait_for(served, asked['id'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        shown = served.call('sweep', {'sweep': 'sweeps/s'}, OWNER)
        json.dumps(shown, allow_nan=False)
        trials = shown['trials']
        # The test's arithmetic: the schedule, each trial's floor, and halving's rule over the rungs 2, 4, 8, 16, 32.
        values = list(itertools.islice(sweeps.schedule(sweep(strategy=strategy)), 6))
        self.assertEqual([trial['values'] for trial in trials], values)
        recorded, expected = {}, []
        for item in values:
            bottom = floor(item['learning_rate'], item['width'])
            state = 'completed'
            for rung, point in enumerate([2, 4, 8, 16, 32]):
                value = bottom + math.exp(-point / 8)
                held = recorded.setdefault(rung, [])
                n = len(held) + 1
                better = sum(1 for other in held if other < value)
                held.append(value)
                if n >= 2 and better >= math.ceil(n / 2):
                    state = 'pruned'
                    break
            expected.append(state)
        self.assertIn('pruned', expected)
        self.assertEqual([trial['state'] for trial in trials], expected)
        self.assertEqual(shown['run']['counts']['pruned'], expected.count('pruned'))
        self.assertEqual((shown['run']['state'], shown['run']['ended'], shown['state']), ('finished', 'trials', 'built'))
        for trial, item in zip(trials, values):
            if trial['state'] == 'completed':
                self.assertAlmostEqual(trial['objectives']['loss'], floor(item['learning_rate'], item['width'])
                                       + math.exp(-40 / 8))
            else:
                self.assertTrue(trial['problem'].startswith('Pruned by successive halving'))
                self.assertLess(trial['latest']['step'], 40)
        completed = [trial for trial in trials if trial['state'] == 'completed']
        best = min(completed, key=lambda trial: trial['objectives']['loss'])
        self.assertEqual(shown['best'], {'number': best['number'], 'reference': best['reference'],
                                         'value': best['objectives']['loss']})
        self.assertTrue(set(shown['frontier']) <= {trial['number'] for trial in completed})
        self.assertIn(best['number'], shown['frontier'])
        # The trials as axes: the objectives and the two parameters, one subject a trial.
        axes = shown['axes']
        self.assertEqual([metric['id'] for metric in axes['metrics']], ['loss', 'time'])
        self.assertEqual([(axis['path'], axis['kind']) for axis in axes['settings']],
                         [('learning_rate', 'number'), ('width', 'number')])
        self.assertEqual(len(axes['subjects']), 6)
        # One approval: one request, one plan id over every run, every run of a trial.
        runs = served.call('runs', {}, OWNER)['runs']
        self.assertEqual({run['plan_id'] for run in runs}, {done['plan_id']})
        self.assertEqual(sorted(run['reference'] for run in runs), sorted(trial['reference'] for trial in trials))
        self.assertEqual(len(done['runs']), 6)
        pruned = [trial for trial in trials if trial['state'] == 'pruned']
        for trial in pruned:
            run = served.call('run', {'run': trial['run_id']}, OWNER)
            self.assertEqual(run['state'], 'cancelled')
            self.assertEqual(run['problem'], trial['problem'])
        # Trials are recipes, unsaved, derived from the recipe, grouped under the sweep on the map.
        status = served.call('status', {}, OWNER)
        self.assertEqual(status['unsaved'], sorted(trial['reference'] for trial in trials))
        trial = served.call('definition', {'reference': trials[0]['reference']}, OWNER)
        self.assertEqual((trial['document']['derived_from'], trial['document']['change'],
                          trial['document']['sweep']['values']), ('recipes/base', 'sweep-trial', values[0]))
        made = served.call('map', {}, OWNER)
        group = [g for g in made['groups'] if g['id'] == 'sweeps/s']
        self.assertEqual(group, [{'id': 'sweeps/s', 'title': 'Learning rate and width', 'parent': 'small',
                                  'description': 'The trials of sweeps/s, a search over the settings of recipes/base.',
                                  'models': 6, 'sweep': True}])
        models = {model['reference']: model for model in made['models']}
        self.assertEqual({models[trial['reference']]['group'] for trial in trials}, {'sweeps/s'})
        self.assertNotIn('sweep', models['recipes/base'])   # only a trial and a sweep's group carry it
        self.assertEqual((models[trials[0]['reference']]['sweep'], models[trials[0]['reference']]['derived_from']),
                         ('sweeps/s', 'recipes/base'))
        listed = served.call('sweeps', {}, OWNER)['sweeps']
        self.assertEqual([(item['reference'], item['state'], item['run']['counts']['completed']) for item in listed],
                         [('sweeps/s', 'built', expected.count('completed'))])
        # Saved, the trials are files of the folder.
        served.call('save', {}, OWNER)
        self.assertTrue((self.folder / (trials[0]['reference'] + '.json')).exists())
        # Built already: asking again is refused.
        self.assertEqual(self.refused(served, 'request_build', {'targets': ['sweeps/s']}), 'nothing-to-build')

    def refused(self, served, name, arguments):
        with self.assertRaises(ProjectError) as refused:
            served.call(name, arguments, OWNER)
        return refused.exception.code

    def test_minutes_stop_a_sweep(self):
        # Each trial would take 60 s, far past the 3.6 s budget, so the budget always ends inside a trial (on a slow
        # runner, trials of about the budget's length could finish just before it ran out, leaving none stopped).
        self.write('recipes/base', recipe({**self.SETTINGS, 'steps': 600, 'sleep': 0.1}, group='small'))
        self.commit('Slower.')
        self.keep('sweeps/m', sweep(budget={'trials': 10, 'minutes': 0.06}))
        served = self.service()
        asked = served.call('request_build', {'targets': ['sweeps/m']}, OWNER)
        self.assertEqual(asked['state'], 'queued')
        started = time.monotonic()
        done = self.wait_for(served, asked['id'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        shown = served.call('sweep', {'sweep': 'm'}, OWNER)
        self.assertEqual((shown['run']['state'], shown['run']['ended']), ('finished', 'minutes'))
        states = [trial['state'] for trial in shown['trials']]
        self.assertEqual(states[-1], 'stopped', states)
        self.assertLess(len(states), 10)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual(shown['trials'][-1]['problem'], "The sweep's minutes were spent while it ran.")

    def test_scratch_grid_checks_the_approved_source_and_each_derived_setting(self):
        self.write('recipes/base', recipe({**self.SETTINGS, 'steps': 4, 'sleep': 0.01}))
        self.commit('Short exploratory trial.')
        self.keep('sweeps/g', sweep(strategy={'kind': 'grid'}, parameters=[{'path': 'width', 'values': [4, 8]}],
                                    budget={'trials': 1}))
        from tuldok_project import build_requests
        with builds.opened(self.folder) as project:
            with mock.patch.object(build_requests, 'covers', wraps=build_requests.covers) as reviews:
                made = plan.review(project, ['sweeps/g'], working_files=True)
                reviews.assert_called_once()
        self.assertIn('recipes/base', made.review['working'])
        result = builds.execute(self.folder, made, confirm=lambda _: True, scratch=True)
        self.assertEqual(result['steps'][0]['state'], 'succeeded', result)
        with builds.opened(self.folder) as project:
            current = plan.review(project, ['recipes/g-001'], working_files=True)
            self.assertEqual(current['counts']['build'], 0)
            changed = plan.review(project, ['sweeps/g'], working_files=True)
        with (self.root / 'code/stand_in.py').open('a') as edit:
            edit.write('\n# different source\n')
        stopped = builds.execute(self.folder, changed, confirm=lambda _: True, scratch=True)
        self.assertEqual(stopped['steps'][0]['state'], 'failed', stopped)

    def test_grid_preserves_unvaried_numbers(self):
        self.write('recipes/base', recipe({**self.SETTINGS, 'steps': 4, 'sleep': 0.01, 'schedule': 'tokens'}))
        base = self.folder / 'recipes/base.json'
        base.write_text(base.read_text().replace('"tokens"', '[-0, 1.00, 0.123456789123456789]'))
        self.commit('A schedule independent of width.')
        self.keep('sweeps/g', sweep(strategy={'kind': 'grid'}, parameters=[{'path': 'width', 'values': [4, 8]}],
                                    budget={'trials': 1}))
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
        self.assertTrue(sweeps.execute(self.folder, made)['ok'])
        with builds.opened(self.folder) as project:
            text = project.definition('recipes/g-001')['text']
        settings = json.loads(text, parse_int=str, parse_float=str)['run']['settings']
        self.assertEqual(settings['width'], '4')
        self.assertEqual(settings['schedule'], ['-0', '1.00', '0.123456789123456789'])

    def test_edited_sweep_keeps_the_recorded_winner_and_axes(self):
        original = sweep(strategy={'kind': 'grid'}, parameters=[{'path': 'width', 'values': [4, 16]}],
                         objectives=[{'metric': 'loss', 'better': 'lower'}, {'metric': 'step', 'better': 'higher'}],
                         budget={'trials': 2})
        self.write('recipes/base', recipe({**self.SETTINGS, 'steps': 4, 'sleep': 0.01}))
        self.commit('Short stand-in trials.')
        self.keep('sweeps/g', original)
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
        self.assertTrue(sweeps.execute(self.folder, made)['ok'])
        with builds.opened(self.folder) as project:
            before = sweeps.show(project, 'g')
        self.assertEqual(before['best']['number'], 2)
        self.keep('sweeps/g', sweep(objectives=[{'metric': 'loss', 'better': 'higher'}],
                                    parameters=[{'path': 'learning_rate', 'values': [0.1, 0.2]}]))
        with builds.opened(self.folder) as project:
            after = sweeps.show(project, 'g', run=before['run']['id'])
            listed = sweeps.listing(project)['sweeps'][0]
        self.assertTrue(after['changed'])
        self.assertEqual(after['best'], before['best'])
        self.assertEqual(listed['run']['best'], before['best'])
        for key in ('objectives', 'strategy', 'budget', 'recipe'):
            self.assertEqual(after['run'][key], original[key])
        self.assertEqual(listed['run']['objectives'], original['objectives'])
        self.assertEqual(after['objectives'][0]['better'], 'higher')
        for key in ('axes', 'frontier', 'rungs'):
            self.assertEqual(after[key], before[key])

    def test_one_unsaved_trial_preserves_the_entire_approved_search_space(self):
        original = sweep(budget={'trials': 1})
        raw = json.dumps(original, indent=3) + '\n'
        recipe_text = (self.folder / 'recipes/base.json').read_text()
        with builds.opened(self.folder) as project:
            project.set_definition('sweeps/g', raw)
            made = plan.build_plan(project, ['sweeps/g'])
        done = sweeps.execute(self.folder, made)
        self.assertTrue(done['ok'])
        with builds.opened(self.folder) as project:
            project.set_definition('sweeps/g', json.dumps(sweep(parameters=[{'path': 'steps', 'values': [7]}])))
        with builds.opened(self.folder) as project:
            answer = sweeps.show(project, 'g')
            self.assertEqual(len(answer['trials']), 1)
            self.assertEqual(answer['run']['parameters'], original['parameters'])
            self.assertEqual([p['path'] for p in answer['axes']['settings']], ['learning_rate', 'width'])
            self.assertEqual(answer['parameters'], [{'path': 'steps', 'values': [7]}])
            self.assertEqual(project.plan_definition(done['plan_id'], 'sweeps/g'), raw)
            self.assertEqual(project.plan_definition(done['plan_id'], 'recipes/base'), recipe_text)
            self.assertEqual(answer['run']['sweep_sha256'], made.review['definitions']['sweeps/g'])
            self.assertEqual(answer['run']['recipe_sha256'], made.review['definitions']['recipes/base'])

            # Older readers need the original columns, but they cannot override a retained version.
            project._execute("UPDATE {schema}.sweep_runs SET budget = jsonb_build_object('trials', 99)")
            self.assertEqual(sweeps.show(project, 'g')['run']['budget'], original['budget'])
            self.assertEqual(sweeps.listing(project)['sweeps'][0]['run']['budget'], original['budget'])
            project._execute('UPDATE {schema}.sweep_runs SET sweep_sha256 = recipe_sha256')
            with self.assertRaises(ProjectError) as conflict:
                sweeps.show(project, 'g')
            self.assertEqual(conflict.exception.code, 'stale')

    def test_old_plan_without_versions_does_not_invent_the_search_space(self):
        self.keep('sweeps/g', sweep(budget={'trials': 1}))
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
        self.assertTrue(sweeps.execute(self.folder, made)['ok'])
        with builds.opened(self.folder) as project:
            before = sweeps.show(project, 'g')
            # Recreate a pre-upgrade project and reopen it through the normal migration.
            project._execute('DROP TABLE {schema}.plan_definitions, {schema}.definition_versions')
        self.keep('sweeps/g', sweep(parameters=[{'path': 'steps', 'values': [7]}]))
        with builds.opened(self.folder) as project:
            old = sweeps.show(project, 'g')
            self.assertIsNone(old['run']['parameters'])
            self.assertEqual(old['best'], before['best'])
            self.assertEqual({s['path'] for s in old['axes']['settings']}, {'learning_rate', 'width'})

    def test_sweep_pid_reuse_stops_outstanding_trials(self):
        from test_tuldok_project_builds import reused_pid

        self.keep('sweeps/g', sweep(budget={'trials': 1}))
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
        sweeps.execute(self.folder, made)
        with builds.opened(self.folder) as project, mock.patch.object(sweeps, '_active', return_value=True):
            project._execute("UPDATE {schema}.sweep_runs SET state = 'running', finished_at = NULL")
            project._execute("UPDATE {schema}.sweep_trials SET state = 'running', finished_at = NULL")
            sweeps.reap(project)
            self.assertEqual(project._execute('SELECT state FROM {schema}.sweep_runs').fetchone(), ('running',))
            with reused_pid():
                sweeps.reap(project)
            self.assertEqual(project._execute('SELECT state FROM {schema}.sweep_runs').fetchone(), ('failed',))
            self.assertEqual(project._execute('SELECT state FROM {schema}.sweep_trials').fetchone(), ('stopped',))

    def test_sweep_publication_failure_rolls_back_the_plan_and_versions(self):
        self.keep('sweeps/g', sweep(budget={'trials': 1}))
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
        execute = store.Project._execute

        def interrupt(project, statement, parameters=None):
            if 'INSERT INTO {schema}.sweep_runs' in statement:
                raise InterruptedError('before sweep publication')
            return execute(project, statement, parameters)

        with mock.patch.object(store.Project, '_execute', interrupt), self.assertRaises(InterruptedError):
            sweeps.execute(self.folder, made)
        with builds.opened(self.folder) as project:
            self.assertIsNone(sweeps.show(project, 'g')['run'])
            self.assertEqual(project._execute('SELECT count(*) FROM {schema}.plans').fetchone(), (0,))
            self.assertEqual(project._execute('SELECT count(*) FROM {schema}.definition_versions').fetchone(), (0,))

    def test_extending_halving_replays_completed_measurements_before_launching_one_more_trial(self):
        strategy = dict(Halving.STRATEGY, metric='val/loss', min=5)
        params = [dict(path='width', values=[32, 4])]

        def build(name, trials):
            reference = 'sweeps/' + name
            self.keep(reference, sweep(strategy=strategy, parameters=params, budget={'trials': trials}))
            with builds.opened(self.folder) as project:
                made = plan.build_plan(project, [reference])
            result = sweeps.execute(self.folder, made)
            self.assertTrue(result['ok'], result)
            with builds.opened(self.folder) as project:
                return sweeps.show(project, name), result['steps']

        # Read just the timings handed to the real supervisor. A new sweep starts
        # at normal cadence even if the preceding one just cancelled a trial.
        intervals = []
        write = launcher._write_description

        def capture(path, *args, **kwargs):
            write(path, *args, **kwargs)
            timing = json.loads(Path(path).read_bytes())['timing']
            intervals.append((timing['CANCEL_INTERVAL'], timing['WATCH_INTERVAL']))

        with mock.patch.object(launcher, '_write_description', capture):
            fresh, _ = build('fresh', 2)
            earlier, _ = build('extend', 1)
            extended, steps = build('extend', 2)
        self.assertEqual(intervals, [(0.5, 0.5), (0.05, 0.5), (0.5, 0.5), (0.05, 0.5)])
        self.assertEqual([r['state'] for r in fresh['trials']], ['completed', 'pruned'])
        self.assertEqual([s['reference'] for s in steps], ['recipes/extend-002'])
        first, second = extended['trials']
        self.assertTrue(first['reused'])
        self.assertEqual(first['run_id'], earlier['trials'][0]['run_id'])
        self.assertEqual(second['state'], 'pruned', second)
        self.assertLess(second['latest']['step'], self.SETTINGS['steps'])
        for before, after in zip(fresh['trials'], extended['trials'], strict=True):
            def decisions(trial):
                return [(r['at'], r['value'], r['n'], r['kept'], r['goes_on']) for r in trial['rungs']]
            self.assertEqual(decisions(before), decisions(after))
        self.assertEqual(second['rungs'][0]['n'], 2)
        self.assertEqual(first['latest']['values']['loss'], first['objectives']['loss'])
        with builds.opened(self.folder) as project:
            self.assertEqual(sweeps.show(project, 'extend', earlier['run']['id'])['trials'], earlier['trials'])

    def test_new_halving_policy_replays_but_cannot_cancel_previous_success(self):
        params = [dict(path='width', values=[32, 4])]

        def build(rule):
            self.keep('sweeps/review', sweep(strategy=rule, parameters=params, budget={'trials': 2}))
            with builds.opened(self.folder) as project:
                made = plan.build_plan(project, ['sweeps/review'])
            result = sweeps.execute(self.folder, made)
            self.assertTrue(result['ok'], result)
            with builds.opened(self.folder) as project:
                return sweeps.show(project, 'review'), result['steps']

        old, launched = build(dict(Halving.STRATEGY, better='higher'))
        self.assertEqual(old['run']['counts']['completed'], 2)
        rule = dict(Halving.STRATEGY, observation='exact', metric='val/loss', min=5)
        new, repeated = build(rule)
        self.assertEqual(repeated, [])
        self.assertEqual(new['run']['strategy'], rule)
        review = new['run']['cutoff_review']
        self.assertEqual((review['scored'], review['compared'], review['outside']), (2, 1, 1))
        self.assertEqual(old['run']['cutoff_review']['outside'], 0)
        before, after = old['trials'], new['trials']
        self.assertTrue(all(t['reused'] and t['state'] == 'completed' for t in after))
        from tuldok_project import sweep_report
        shown = '\n'.join(sweep_report.lines(v1.sweep(self.folder, 'review')))
        self.assertIn('outside cutoff', shown)
        self.assertIn('#2  completed  reused', shown)
        self.assertNotIn('pruned', shown)
        self.assertIn(old['run']['id'], shown)
        self.assertEqual([t['run_id'] for t in before], [t['run_id'] for t in after])
        self.assertEqual([t['objectives'] for t in before], [t['objectives'] for t in after])
        self.assertEqual([r['at'] for r in after[0]['rungs']], [5, 10, 20, 40])
        self.assertEqual([r['goes_on'] for r in after[1]['rungs']], [False])
        self.assertAlmostEqual(after[1]['rungs'][0]['value'], 1.1 * (0.25 + math.exp(-5 / 8)))
        for item in launched:
            self.assertFalse((Path(item['directory']) / launcher.CANCEL_FILE).exists())
        with builds.opened(self.folder) as project:
            self.assertEqual(sweeps.show(project, 'review', old['run']['id'])['trials'], before)

    def test_a_grid_reuses_its_built_trials(self):
        document = sweep(strategy={'kind': 'grid'}, parameters=[{'path': 'width', 'values': [4, 8, 16]}],
                         budget={'trials': 2})
        self.write('recipes/base', recipe({**self.SETTINGS, 'steps': 4, 'sleep': 0.01}, group='small'))
        self.commit('Quicker.')
        self.keep('sweeps/g', document)
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
        first = sweeps.execute(self.folder, made)
        self.assertTrue(first['ok'])
        self.assertEqual([item['reference'] for item in first['steps']], ['recipes/g-001', 'recipes/g-002'])
        with builds.opened(self.folder) as project:
            self.assertEqual(plan.build_plan(project, ['sweeps/g'])['steps'][-1]['action'], 'built')
            # Another trial taking the name of the third with other settings is never overwritten.
            other = json.loads(project.definition('recipes/g-001')['text'])
            other['title'] = 'Someone else'
            project.set_definition('recipes/g-003', json.dumps(other, indent=2) + '\n')
        document['budget'] = {'trials': 3}
        self.keep('sweeps/g', document)
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/g'])
            self.assertEqual(made['steps'][-1]['state'], 'not-built')
        second = sweeps.execute(self.folder, made)
        self.assertEqual([item['reference'] for item in second['steps']], ['recipes/g-003-2'])
        with builds.opened(self.folder) as project:
            shown = sweeps.show(project, 'g')
            self.assertEqual([(t['reference'], t['state'], t['reused']) for t in shown['trials']],
                             [('recipes/g-001', 'completed', True), ('recipes/g-002', 'completed', True),
                              ('recipes/g-003-2', 'completed', False)])
            self.assertEqual(len(shown['runs']), 2)
            self.assertEqual(json.loads(project.definition('recipes/g-003')['text'])['title'], 'Someone else')
            self.assertEqual(json.loads(project.definition('recipes/g-003-2')['text'])['sweep']['values'],
                             {'width': 16})

    def test_a_stale_definition_is_refused(self):
        self.keep('sweeps/s', sweep())
        with builds.opened(self.folder) as project:
            made = plan.build_plan(project, ['sweeps/s'])
            from tuldok_project import build_requests
            covered = build_requests.covers(project, made, ['sweeps/s'], every=False, scratch=False)
        covered['definitions']['recipes/base'] = '0' * 64
        with self.assertRaises(ProjectError) as refused:
            sweeps.execute(self.folder, made, expect=covered)
        self.assertEqual(refused.exception.code, 'stale')


class Published(unittest.TestCase):

    def test_the_two_reads_are_in_the_project_folder_profile_and_not_in_the_catalog(self):
        for name in ('sweeps', 'sweep'):
            operation = operations.by_name(name)
            self.assertEqual((operation.who, operation.mutation), ('inspect', False))
        folder = {item['id'] for item in agent_api.capabilities('b' * 32, profile='project_folder')['operations']}
        catalog = agent_api.capabilities('b' * 32)
        self.assertTrue({'project.sweeps', 'project.sweep'} <= folder)
        self.assertFalse({'project.sweeps', 'project.sweep'} & {item['id'] for item in catalog['operations']})
        self.assertEqual((len(catalog['operations']), hashlib.sha256(agent_api.encoded(catalog)).hexdigest()),
                         (110, 'ad5cc7ac91646b39b7a20b9dfca5ec79ed96ded4b5e36732fcf1145f1cc24460'))


if __name__ == '__main__':
    unittest.main()
