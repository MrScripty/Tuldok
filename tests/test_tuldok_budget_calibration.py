"""Prospective CPU calibration protocol. No trainer or database required."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location('calibrate', ROOT / 'examples/work-budget/calibrate.py')
calibrate = module_from_spec(spec)
spec.loader.exec_module(calibrate)


class Calibration(unittest.TestCase):
    def test_saved_observations_reproduce_the_forecasts_and_signed_errors(self):
        report = json.loads((ROOT / 'docs/plans/single-computer-ai-research/g9-calibration.json').read_bytes())
        ids = set()
        for number, record in enumerate(report['rounds'], 1):
            pair = [160, 640] if number % 2 else [640, 160]
            self.assertEqual([r['steps'] for r in record['order']], pair * 3 + [1600])
            ids.update(r['run'] for r in record['order'])
            held = record['observed']
            self.assertEqual(held['run'], record['order'][-1]['run'])
            self.assertEqual(held['window']['units'], 1228800)
            for name, steps in [('first_short', 160), ('short_median', 160), ('long_median', 640)]:
                forecast = record['forecasts'][name]
                self.assertIsNone(forecast['actual'])
                selected = [r['run'] for r in record['order'] if r['steps'] == steps]
                self.assertEqual([r['run'] for r in forecast['runs']],
                                 selected[:1] if name == 'first_short' else selected)
                totals = []
                for pilot in forecast['runs']:
                    window = pilot['window']
                    self.assertEqual(window['units'], steps * 768)
                    elapsed = window['elapsed_ns'] / 1e9
                    predicted = pilot['seconds'] + (1600 / steps - 1) * elapsed
                    self.assertAlmostEqual(predicted, pilot['target_seconds'])
                    totals.append((predicted, elapsed * (1600 / steps)))
                total, measured = sorted(totals)[len(totals) // 2]
                result = record['results'][name]
                self.assertEqual(result['run'], held['run'])
                self.assertAlmostEqual(result['time_error_fraction'], total / held['seconds'] - 1)
                inside = measured - held['window']['elapsed_ns'] / 1e9
                self.assertAlmostEqual(result['window_error_seconds'], inside)
                self.assertAlmostEqual(result['outside_error_seconds'], total - held['seconds'] - inside)
        self.assertEqual(len(ids), 28)
        self.assertEqual(report['summary'], calibrate.summarize(report['rounds']))

    def simulate(self, number, *, change=False):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        order = []

        def trial(project, name, steps):
            path = root / f'forecast-{number}.json'
            if steps == 1600:
                saved = json.loads(path.read_text())
                self.assertEqual(set(saved), {'first_short', 'short_median', 'long_median'})
                self.assertTrue(all(plan['actual'] is None for plan in saved.values()))
                self.assertEqual(len(order), 6)
            else:
                self.assertFalse(path.exists())
            order.append(steps)
            return dict(run=name, steps=steps)

        def forecast(project, ids, **kwargs):
            if 'units' not in kwargs:
                return dict(runs=[dict(run=ids[0])])
            self.assertEqual(kwargs['units'], 1228800)
            self.assertEqual(kwargs['repeats'], len(ids) > 1)
            actual = kwargs['actual']
            self.assertEqual(len(order), 7 if actual else 6)
            return dict(runs=[dict(run=run, seconds=2 if change and actual else 1) for run in ids],
                        actual=dict(run=actual) if actual else None)

        with patch.object(calibrate, 'trial', trial), patch.object(calibrate.v1, 'budget', forecast):
            record = calibrate.run_round(root, number)
        self.assertEqual(json.loads((root / f'checked-{number}.json').read_text()), record)
        return order, record

    def test_alternates_order_and_saves_all_three_forecasts_before_a_common_observation(self):
        for n, pair in [(1, [160, 640]), (2, [640, 160])]:
            order, record = self.simulate(n)
            self.assertEqual(order, pair * 3 + [1600])
            self.assertEqual(record['results']['first_short']['pilot_seconds'], 1)
            self.assertEqual(record['results']['long_median']['pilot_seconds'], 3)
            for key, length in [('first_short', 160), ('short_median', 160), ('long_median', 640)]:
                expected = [r['run'] for r in record['order'] if r['steps'] == length]
                runs = record['forecasts'][key]['runs']
                self.assertEqual([item['run'] for item in runs], expected[:1] if key == 'first_short' else expected)
                self.assertEqual(record['results'][key]['run'], f'r{n}-observed')

    def test_rejects_changed_prediction(self):
        with self.assertRaisesRegex(ValueError, 'saved forecast'):
            self.simulate(1, change=True)

    def test_worst_round_and_pilot_cost_survive_aggregation(self):
        rows = [dict(results={name: dict(time_error_fraction=error, fixed_output_error_bytes=0,
                                        output_bytes=100, pilot_seconds=seconds)
                              for name, error, seconds in [('first_short', -0.4, 1), ('short_median', 0.2, 3),
                                                           ('long_median', -0.1, 6)]}) for _ in range(4)]
        with self.assertRaises(ValueError):
            calibrate.summarize(rows[:3])
        result = calibrate.summarize(rows)
        self.assertTrue(result['longer_met_criteria'])
        self.assertEqual(result['strategies']['long_median']['pilot_seconds'], 24)
        last = rows[-1]['results']['long_median']
        last['time_error_fraction'] = -0.30
        self.assertFalse(calibrate.summarize(rows)['longer_met_criteria'])
        last.update(time_error_fraction=0, fixed_output_error_bytes=-10)
        self.assertFalse(calibrate.summarize(rows)['longer_met_criteria'])
        last['fixed_output_error_bytes'] = 0
        for row in rows:
            row['results']['short_median']['time_error_fraction'] = -0.1
        self.assertFalse(calibrate.summarize(rows)['longer_met_criteria'])
