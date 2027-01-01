from importlib import metadata, util
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).resolve().parents[1]/'examples/model-families/scale'/(name+'.py')
    spec = util.spec_from_file_location('scale_'+name, path)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Scale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Needs NumPy') from exc
        cls.policy = load('scale_eval')

    def test_matching_uses_entire_signed_path_and_singletons_stay_put(self):
        import numpy as np
        action = np.array([[1, 0], [1, 0], [-1, 0], [1, 1]])
        groups = self.policy.groups(action)
        x = np.array([3., 5., -5., 2.])
        v = np.array([-0.8, 0.8, -0.3, 0.6])
        distances = self.policy.distances(groups, x, v)
        # Network coordinates are x and 5v. Output deviations use physical units.
        np.testing.assert_allclose(distances[:, :2], [[2., 2.], [.4, .4], [1., 1.], [.8, .8]])
        np.testing.assert_array_equal(distances[:, 2:], 0)

    def test_zero_spread_disables_both_equal_probes_only(self):
        import numpy as np
        d = self.policy.distances([np.arange(2)], np.array([1., 1.]), np.array([-.5, .5]))
        np.testing.assert_array_equal(d[:, 0], [0., 0., 0., .5])

    def test_first_veto_skips_coasts_and_latches_separately_per_sign(self):
        import numpy as np
        times = np.full((2, 3), 4)
        self.policy.observe(times, 0, np.array([1, 0, -1]), np.array([[1, 1, 0], [0, 1, 1]], bool))
        self.policy.observe(times, 1, np.array([1, 1, 0]), np.ones_like(times, bool))
        np.testing.assert_array_equal(times, [[0, 1, 4], [1, 1, 0]])
        gains = np.array([[4, -2, 0, 1], [2, 3, 0, 3], [-4, -1, -4, -1]])
        np.testing.assert_array_equal(self.policy.savings(times, gains), [1, 3, -2])


class Interpretation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Needs model family CPU environment.') from exc
        cls.analysis = load('verify')

    def test_event_contributions_include_unchanged_cases_and_signed_losses(self):
        import numpy as np
        events = self.analysis.explain(np.array([10, 2, 2, 0]), np.array([[2, 10, 3, 0], [10, 2, 2, 0]]),
                                       np.array([[4., -2., 8., 0.], [0., 0., 0., 0.]]))
        self.assertEqual(events, dict(added=dict(count=1, loss=.5), removed=dict(count=1, loss=-.25),
                                      retimed=dict(count=1, loss=1.)))

    def test_gap_needs_majority_stability_and_real_harm(self):
        effects = dict(equal_x=dict(mean=.1), equal_v=dict(mean=.3))
        for values, expected in [([1, 2, 3], 'position'), ([-1, -2, -3], 'velocity'),
                                 ([1, 1, -1], 'unresolved'), ([10, 10, -1, -1], 'unresolved')]:
            effects['equal_gap'] = self.analysis.lottery.describe(values)
            self.assertEqual(self.analysis.decide(effects, 'equal'), expected)
        effects['equal_gap'] = self.analysis.lottery.describe([1, 1, 1])
        effects['equal_x']['mean'] = -.01
        self.assertEqual(self.analysis.decide(effects, 'equal'), 'unresolved')
