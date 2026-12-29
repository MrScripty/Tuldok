"""The recorded W49 criterion is an all-switch rule on a complete panel."""
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path
import unittest


spec = spec_from_file_location('check_effects', Path(__file__).resolve().parents[1]/'examples/plume-jepa/check_effects.py')
effects = module_from_spec(spec)
spec.loader.exec_module(effects)


class HeadDecision(unittest.TestCase):
    def test_two_futures_per_family_and_only_the_sharp_density_readout(self):
        rows = [dict(case=f'scene-{i}', metric='sharp', value=value, group=dict(method='density', future=future))
                for i in range(8000000, 8000064) for future, value in [('continue', .1), ('turn', .3)]]
        other = [dict(rows[0], metric='ordinary', value=20),
                 dict(rows[0], group=dict(method='magnitude', future='continue'), value=30)]
        self.assertAlmostEqual(effects.score(other + rows[::-1]), .2)
        for replacement in [rows[1], dict(rows[0], case='scene-1'), dict(rows[0], value=True),
                            dict(rows[0], value=float('nan')), dict(rows[0], value=-1)]:
            with self.subTest(row=replacement), self.assertRaises(ValueError):
                effects.score(rows[1:] + [replacement])
        with self.assertRaises(ValueError):
            effects.score(rows[:-1])

    def test_one_small_effect_defeats_an_otherwise_large_average(self):
        scores = {(b, h, s): .6 - .2*(b == 233) - .1*(h == 233)
                  for b, h, s in product((227, 233), repeat=3)}
        for factor in ('head', 'backbone'):
            self.assertTrue(effects.decision(scores)[factor]['passed'])
        scores[227, 233, 233] = .55
        switches = effects.decision(scores)
        self.assertFalse(switches['head']['passed'])
        self.assertTrue(switches['backbone']['passed'])
        short, = [r for r in switches['head']['changes'] if r['points'] <= 5.4]
        self.assertEqual((short['stream'], short['fixed']), (233, 227))
        self.assertAlmostEqual(short['points'], 5)
        del scores[227, 233, 233]
        with self.assertRaises(ValueError):
            effects.decision(scores)
