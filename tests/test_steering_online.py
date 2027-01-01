from importlib import metadata, util
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).resolve().parents[1]/'examples/model-families/online'/(name+'.py')
    spec = util.spec_from_file_location('online_'+name, path)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Online(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Needs NumPy') from exc
        cls.policy = load('online_eval')

    def test_only_first_eligible_veto_and_no_phantom_coasts(self):
        veto = self.policy.veto
        self.assertFalse(veto('both', False, True, False, 0))
        self.assertFalse(veto('both', False, False, True, 0))
        self.assertTrue(veto('both', False, True, True, 0))
        self.assertTrue(veto('both', True, False, False, 0))
        self.assertFalse(veto('last', False, False, True, 8))
        self.assertTrue(veto('last', False, False, True, 9))
        with self.assertRaises(ValueError):
            veto('other', True, True, True, 3)

    def test_random_rule_preserves_intact_when_no_extension_occurs(self):
        import numpy as np
        actions = np.array([[1, -1, 1], [0, -1, 0], [0, 0, 0]])
        intact = np.array([1, 3, 3])
        gains = np.array([[1., 2., 3.], [4., 5., 6.], [7., 8., 9.]])
        for count, rate, expected in [(0, 0, [2, 0, 0]), (1, .5, [1.5, 2.5, 0]), (2, 1, [1, 5, 0])]:
            result, p = self.policy.random_rule(actions, intact, gains, count)
            self.assertAlmostEqual(p, rate)
            np.testing.assert_allclose(result, expected, rtol=0, atol=1e-12)
        with self.assertRaises(ValueError):
            self.policy.random_rule(actions, intact, gains, 3)

    def test_two_chances_on_one_path_and_one_on_another(self):
        import numpy as np
        result, p = self.policy.random_rule(np.array([[1, 0, 1], [0, -1, 0]]), np.array([3, 3]),
                                            np.array([[1., 200., 3.], [200., 4., 200.]]), 1)
        # Solve (1-p)^2 + (1-p) = 1.
        self.assertAlmostEqual(p, (3-5**.5)/2)
        np.testing.assert_allclose(result, [p+3*p*(1-p), 4*p], atol=1e-12, rtol=0)

    def test_no_opportunities(self):
        import numpy as np
        result, p = self.policy.random_rule(np.array([[1, -1]]), np.array([0]), np.array([[-2., 3.]]), 0)
        self.assertEqual(p, 0)
        np.testing.assert_array_equal(result, [-2.])
