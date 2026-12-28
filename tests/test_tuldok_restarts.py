"""Protect the comparison protocol without requiring training frameworks in the app."""
import copy
from pathlib import Path
import tempfile
import unittest

from scripts import benchmark_restarts as restarts


class RestartProtocol(unittest.TestCase):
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
        restarts.compare(control, saved, resumed, 4)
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
