"""Paired timing, calibration and replay checks for steering rule selection."""
from collections import Counter
from itertools import pairwise, permutations
from pathlib import Path
import runpy
import unittest

CLOCK = runpy.run_path(str(Path(__file__).resolve().parents[1]/'examples/model-families/routing/routing_clock.py'))
METHODS = CLOCK['METHODS']


class SteeringRouting(unittest.TestCase):
    def test_order_balances_position_and_preceding_method(self):
        for panel in CLOCK['PANELS']:
            for reverse in (False, True):
                rows = list(CLOCK['orders'](panel, reverse))
                for column in zip(*rows, strict=True):
                    self.assertCountEqual(column, METHODS)
                pairs = Counter(pair for row in rows for pair in pairwise(row))
                self.assertEqual(pairs, Counter(permutations(METHODS, 2)))

    def test_first_block_at_or_below_limit(self):
        required = CLOCK['required']
        self.assertEqual(required(100, 100, 100), 20)
        self.assertEqual(required(101, 100, 100), 21)
        self.assertEqual(required(1, 90, 100), 1)
        self.assertIsNone(required(1, 105, 100))
        self.assertIsNone(required(1, 110, 100))

    def record(self, reverse):
        keys = [(k, n) for k in CLOCK['SEEDS'] for n in CLOCK['PANELS']]
        panels = []
        for k, n in reversed(keys) if reverse else keys:
            costs = dict(near=2, reverse=1 if k <= 408 else 3, assigned=1 if k <= 408 else 2,
                         arrival=3, short=4, deep=0)
            times = [{m: [100, 100] for m in row} for row in CLOCK['orders'](n, reverse)]
            panels.append(dict(seed=k, panel=n, digest='digest', cost=costs, times=times,
                               sizes=dict.fromkeys(METHODS, [5, 8])))
        return dict(copy='replay' if reverse else 'study', torch='cpu', chosen=list(range(401, 409)),
                    runs={str(k): [f'{reverse}-{k}-{i}' for i in range(3)] for k in CLOCK['SEEDS']},
                    counts={str(k): 0 for k in CLOCK['SEEDS']}, panels=panels,
                    calibration=[[9600, 9600]]*6)

    def test_worse_clock_on_either_copy_controls_decision(self):
        a, b = self.record(False), self.record(True)
        b['calibration'] = [[9600, 14400]]*6
        result = CLOCK['combine'](a, b)
        self.assertEqual(result['required_blocks'], dict(near=30, reverse=30))
        # Faster, but no cost gain versus the fixed rule.
        for p in a['panels']+b['panels']:
            p['cost']['reverse'] = 1
        self.assertIsNone(CLOCK['combine'](a, b)['required_blocks']['reverse'])

    def test_missing_round_changed_trace_and_reused_fit(self):
        a = self.record(False)
        for defect in ('round', 'trace', 'fit', 'shape'):
            with self.subTest(defect=defect):
                b = self.record(True)
                first = b['panels'][0]
                if defect == 'round':
                    first['times'].pop()
                elif defect == 'trace':
                    first['digest'] = 'different'
                elif defect == 'fit':
                    b['runs']['401'][0] = a['runs']['401'][0]
                else:
                    first['sizes']['assigned'] = [13]
                with self.assertRaises(AssertionError):
                    CLOCK['combine'](a, b)
