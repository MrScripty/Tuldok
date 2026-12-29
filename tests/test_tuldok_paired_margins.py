"""Practical criteria use both intervals on exactly the same training seeds."""
import unittest

from test_tuldok_project_uncertainty import _pair, _study
from tuldok_project import uncertainty, v1
from tuldok_project.errors import ProjectError


def study(primary='lower', other='higher', within=False, constant=False):
    def panel(label, direction, values):
        result = _study([_pair(i, [d, d]) for i, d in enumerate(values)], count=2)
        result.benchmark['metric'] = dict(id=label, better=direction)
        if within:
            for a, b in result.pairs:
                b.evidence['fit']['run'] = a.evidence['fit']['run']
                b.evidence['training_runs'] = a.evidence['training_runs'][:]
        return result
    total = panel('cost', primary, (-4., -3., -4., -5.))
    total.secondary = panel('quality', other, [0.]*4 if constant else (0., -.1, 0., .1))
    return total


class Margins(unittest.TestCase):
    def compare(self, data, margins, unit='fit'):
        return uncertainty.tradeoff(data, fields=[], limit=1, interval_method='paired-t', unit=unit,
                                    margins=margins)['tradeoff']['margins']

    def test_boundaries_are_strict_and_use_even_hidden_pairs(self):
        result = self.compare(study(), (2., .2))
        self.assertEqual(result['status'], 'met')
        gain, loss = result['gain_lower'], result['loss_upper']
        self.assertAlmostEqual(gain, 4-3.1824463052837095/6**.5)
        self.assertAlmostEqual(loss, .1*3.1824463052837095/6**.5)
        for limits in ((gain, .2), (2., loss), (3., .2), (2., .1)):
            self.assertEqual(self.compare(study(), limits)['status'], 'not_met')
        self.assertEqual(self.compare(study(primary='higher'), (0., 1.))['status'], 'not_met')

    def test_opposite_directions_and_unavailable_interval(self):
        data = study(primary='higher', other='lower')
        for pair in data.pairs:
            for key, (x, _) in pair[0].rows.items():
                pair[0].rows[key] = (x-10, None)
        for pair in data.secondary.pairs:
            for key, (x, _) in pair[1].rows.items():
                pair[1].rows[key] = (x+.2, None)
        result = self.compare(data, (4., .3))
        self.assertAlmostEqual(result['gain_lower'], 6-3.1824463052837095/6**.5)
        self.assertAlmostEqual(result['loss_upper'], .2+.1*3.1824463052837095/6**.5)
        self.assertEqual(result['status'], 'not_met')
        missing = self.compare(study(constant=True), (0., .1))
        self.assertEqual(missing['status'], 'unavailable')
        self.assertIsNone(missing['loss_upper'])

    def test_shared_within_each_pair_only(self):
        with self.assertRaisesRegex(ProjectError, 'same recorded'):
            self.compare(study(), (1., .2), 'within-fit')
        data = study(within=True)
        self.assertEqual(self.compare(data, (1., .2), 'within-fit')['status'], 'met')
        for panel in (data, data.secondary):
            for side in panel.pairs[-1]:
                side.evidence['training_runs'].append('a0')
        with self.assertRaisesRegex(ProjectError, 'across pairs'):
            self.compare(data, (1., .2), 'within-fit')

    def test_options(self):
        def check(**opts):
            with self.assertRaisesRegex(ProjectError, 'margins'):
                v1.uncertainty('unused', 'cost', [], unit='fit', **opts)
        for bad in [(1., -1.), (-1., 0), (True, 0), [1, float('nan')], [1, float('inf')], [1], 'xy', (10**500, 0)]:
            check(tradeoff='quality', margins=bad, interval_method='paired-t')
        check(margins=(1, 0), interval_method='paired-t')
        check(tradeoff='quality', margins=(0., 1.))
