"""Protect the comparison protocol without requiring training frameworks in the app."""
import copy
from itertools import permutations
from pathlib import Path
from statistics import median
import tempfile
import unittest

from scripts import benchmark_restarts as restarts


class RestartProtocol(unittest.TestCase):
    def test_package_startup_comparison_uses_the_verified_state_and_every_launch_order(self):
        from scripts import benchmark_decoder_startup as startup

        root = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'
        reference = restarts.base.read(root / 'b19-decoder.json')
        report = restarts.base.read(root / 'b21-startup.json')
        self.assertEqual(report['script'], restarts.base.file_digest(Path(startup.__file__)))
        self.assertEqual(report['sources'], reference['sources'])
        for key in ['dataset', 'checkpoint', 'weights', 'trace']:
            self.assertEqual(report['control'][key], reference['standard'][key])
        self.assertEqual([row['step'] for row in report['trace']], [25, 26, 27])
        self.assertEqual(report['packages'], startup.PACKAGES.splitlines())
        self.assertEqual(report['affinity'], [4, 6])
        installs = report['installs']
        self.assertLess(installs['ordinary']['size'], installs['compiled']['size'])
        self.assertLess(installs['compiled']['size'], 256 << 20)
        trials = report['trials']
        modes = ('ordinary', 'compiled', 'direct')
        self.assertEqual([trial['mode'] for trial in trials], [m for order in permutations(modes) for m in order])
        self.assertEqual(len({trial['python'] for trial in trials}), 1)
        for trial in trials:
            times = [trial[k] for k in ('startup', 'construction', 'restore', 'update')]
            self.assertGreater(min(times), 0)
            self.assertAlmostEqual(sum(times), trial['first'])
            self.assertGreater(trial['past'], trial['first'])
        times = {m: median(t['first'] for t in trials if t['mode'] == m) for m in modes}
        self.assertEqual(report['median'], times)
        self.assertLessEqual(times['compiled'], 0.85 * times['ordinary'])
        self.assertLessEqual(times['compiled'], 1.10 * times['direct'])

    def test_installed_interpreters_preserve_selective_rebuilds(self):
        from scripts import check_study_startup

        root = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'
        report = restarts.base.read(root / 'b21-workflows.json')
        self.assertEqual(report['script'], restarts.base.file_digest(Path(check_study_startup.__file__)))
        sizes = {'byte-decoder': 32, 'character-flow': 70, 'plume-world': 72}
        self.assertEqual(set(report['studies']), set(sizes))
        modes = ['ordinary', 'compiled', 'direct']
        for i, (name, size) in enumerate(sizes.items()):
            study = report['studies'][name]
            one, two = (study['panels'][key] for key in ('1', '2'))
            self.assertEqual(one['observations'], size)
            self.assertEqual(one['scores'], two['scores'])
            self.assertNotEqual(one['cases'], two['cases'])
            self.assertEqual([run['mode'] for run in study['trials']], modes[i:] + modes[:i])
            for run in study['trials']:
                self.assertEqual([(r['task'], r['count'], r['stages']) for r in run['requests']],
                                 [('first', 1, ['data', 'fit', 'evaluate']), ('note', 1, []),
                                  ('evaluator', 2, ['evaluate'])])

    def test_recompute_the_reference_comparison(self):
        root = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'
        baseline = restarts.base.read(root / 'b1-cpu.json')['studies']
        report = restarts.base.read(root / 'b12-restarts.json')
        self.assertEqual(set(report), set(restarts.base.STUDIES))
        for name, study in report.items():
            with self.subTest(name=name):
                self.assertEqual(study['settings'], baseline[name]['settings'])
                self.assertEqual(study['trace'], baseline[name]['fingerprint']['trace'])
                fields = {'model', 'optimizer', 'scheduler', 'rng', 'step', 'key'}
                if name != 'byte-decoder':
                    fields.add('draws')
                if name == 'character-flow':
                    fields.add('ema')
                self.assertEqual(set(study['control']), fields)
                rounds = study['rounds']
                self.assertEqual(len(rounds), 3)
                interrupted, resumed = set(), set()
                for index, row in enumerate(rounds):
                    order = restarts.ENGINES[index:] + restarts.ENGINES[:index]
                    self.assertEqual(row['order'], list(order))
                    for engine in order:
                        entry = row[engine]
                        self.assertEqual(entry['final'], restarts.base.digest(study['control']))
                        interrupted.add(entry['interrupted'])
                        resumed.add(entry['resumed'])
                        self.assertTrue(entry['rejected_damage'])
                        self.assertGreater(min(entry['save'], entry['bytes'], entry['restore'], *entry['peak_kib']), 0)
                        self.assertGreater(entry['first_update'], entry['restore'])
                self.assertEqual((len(interrupted), len(resumed)), (1, 1))
                self.assertNotEqual(interrupted, resumed)
                self.assertEqual(restarts.summarize(rounds), study['summary'])

    def test_time_to_new_work_preserves_the_original_training_comparison(self):
        root = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research'
        baseline = restarts.base.read(root / 'b12-restarts.json')
        report = restarts.base.read(root / 'b33-restarts.json')
        self.assertEqual(report.keys(), baseline.keys())
        for name, study in report.items():
            with self.subTest(name=name):
                original = baseline[name]
                for key in ('settings', 'control', 'trace', 'versions', 'trainer', 'data'):
                    self.assertEqual(study[key], original[key], key)
                checkpoint = study['settings']['save_every']
                rounds = study['rounds']
                self.assertEqual(len(rounds), 3)
                for before, current in zip(original['rounds'], rounds, strict=True):
                    self.assertEqual(current['order'], before['order'])
                    for engine in before['order']:
                        entry = current[engine]
                        for key in ('interrupted', 'resumed', 'final'):
                            self.assertEqual(entry[key], before[engine][key], key)
                        self.assertTrue(entry['rejected_damage'])
                        self.assertEqual(entry['interrupted_step'], checkpoint + 2)
                        self.assertEqual(entry['first_new_step'], checkpoint + 3)
                        self.assertGreater(min(entry['save'], entry['bytes'], *entry['peak_kib']), 0)
                        self.assertTrue(0 < entry['restore'] < entry['first_update']
                                        < entry['caught_up'] < entry['first_new_update'])
                expected = {}
                for field in ('save', 'restore', 'first_update', 'caught_up', 'first_new_update'):
                    values = {e: median(row[e][field] for row in rounds) for e in restarts.ENGINES}
                    expected[field] = dict(values, ratio=values['tuldok'] / min(values['accelerate'], values['pytorch']))
                self.assertEqual(study['summary'], expected)
                self.assertEqual(restarts.summarize(rounds), expected)

    def test_controls_bind_the_complete_folder_before_load(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            receipt = restarts.publish(root, 4, 'original', lambda path: (path / 'state').write_bytes(b'ab'))
            saved = root / 'saved'
            restarts.validate(saved, 4, 'original', receipt)

            def rejected(step=4, key='original'):
                with self.assertRaisesRegex(ValueError, 'identity mismatch'):
                    restarts.validate(saved, step, key, receipt)

            rejected(step=5)
            rejected(key='different')
            (saved / 'extra').touch()
            rejected()
            (saved / 'extra').unlink()
            (saved / 'state').write_bytes(b'ac')
            rejected()
            (saved / 'state').unlink()
            rejected()
            (saved / 'state').write_bytes(b'ab')
            (saved / 'manifest.json').write_text('{}')
            rejected()

    def test_failure_never_publishes_partial_controls(self):
        def fail(staging):
            (staging / 'optimizer').write_bytes(b'partial')
            raise OSError('interrupted')

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(OSError, 'interrupted'):
                restarts.publish(root, 2, 'study', fail)
            self.assertFalse((root / 'saved').exists())

    def test_must_repeat_two_steps_and_preserve_all_state(self):
        rows = [dict(step=i, batch=i, loss=i / 10) for i in range(1, 9)]
        control = dict(trace=rows, state=dict(weights='same', rng='expected'))
        saved = dict(trace=rows[:6], save=1, bytes=17, peak_kib=10)
        resumed = dict(trace=rows[4:], state=dict(control['state']), restore=2, first_update=4, peak_kib=24,
                       rejected_damage='model')
        resumed.update(interrupted_step=6, first_new_step=7, caught_up=5, first_new_update=6)
        report = restarts.compare(control, saved, resumed, 4)
        self.assertEqual(report['first_new_step'], 7)
        self.assertEqual(report['first_new_update'], 6)
        for changes in [dict(first_new_step=6), dict(interrupted_step=5), dict(first_new_step=7.0),
                        dict(first_update=1), dict(caught_up=4), dict(first_new_update=5),
                        dict(first_new_update=float('nan')), dict(caught_up=float('inf')), dict(restore=True)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                restarts.compare(control, saved, dict(resumed, **changes), 4)
        with self.assertRaises(ValueError):
            restarts.compare(dict(control, trace=rows[:4]), dict(saved, trace=rows[:4]),
                             dict(resumed, trace=rows[2:4], interrupted_step=4, first_new_step=5), 2)
        for change in [lambda p, r: p['trace'].pop(), lambda p, r: r['trace'].pop(0),
                       lambda p, r: r['trace'][0].update(batch=99), lambda p, r: p['trace'][5].update(loss=3),
                       lambda p, r: r['state'].update(rng='reset')]:
            original, child = copy.deepcopy((saved, resumed))
            change(original, child)
            with self.assertRaises(ValueError):
                restarts.compare(control, original, child, 4)

    def test_comparison_uses_fastest_control_median_per_metric(self):
        rounds = [dict(pytorch=dict(save=2, restore=3, first_update=4),
                       accelerate=dict(save=5, restore=2, first_update=3),
                       tuldok=dict(save=x, restore=2, first_update=6)) for x in (9, 1, 0.5)]
        result = restarts.summarize(rounds)
        self.assertEqual([result[k]['ratio'] for k in ('save', 'restore', 'first_update')], [0.5, 1, 2])

    def test_recovery_compares_each_boundary_and_rejects_partial_timing_reports(self):
        def reading(first, caught, past):
            return dict(save=1, restore=1, first_update=first, interrupted_step=10, first_new_step=11,
                        caught_up=caught, first_new_update=past)
        trial = dict(pytorch=reading(2, 5, 9), accelerate=reading(3, 4, 6), tuldok=reading(2, 3, 5))
        report = restarts.summarize([trial])
        self.assertEqual(report['first_update']['ratio'], 1)
        self.assertEqual(report['caught_up']['ratio'], 3/4)
        self.assertEqual(report['first_new_update']['ratio'], 5/6)
        for change in (dict(interrupted_step=12, first_new_step=13), dict(first_new_update=2)):
            with self.assertRaises(ValueError):
                restarts.summarize([trial, dict(trial, tuldok=dict(trial['tuldok'], **change))])
        del trial['pytorch']['first_new_update']
        with self.assertRaises(ValueError):
            restarts.summarize([trial])
