"""W47. Family averages and simultaneous within-pair reversals answer different questions."""
from pathlib import Path
import runpy
import unittest


class CaseOverlap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import numpy
        except ImportError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        cls.np = numpy
        source = Path(__file__).resolve().parents[1] / 'examples/plume-jepa/case_overlap.py'
        cls.overlap = staticmethod(runpy.run_path(str(source))['overlap'])

    def test_means_can_reverse_when_no_fit_reverses(self):
        result = self.overlap(self.np.array([[-4], [1]]), self.np.array([[-1], [4]]))
        self.assertEqual(result['jepa_then_direct'], 1)
        self.assertEqual(result['per_fit'], [0, 0])
        self.assertEqual(result['both_checks'], 0)

    def test_majority_is_strict_and_does_not_replace_the_mean_check(self):
        a = self.np.array([[-1, -1, -1], [-1, -1, -1], [0, -1, -1], [0, 4, -1]])
        result = self.overlap(a, self.np.ones_like(a))
        self.assertEqual(result['per_family'], [2, 3, 4])
        self.assertEqual(result['per_fit'], [3, 3, 2, 1])
        self.assertEqual(result['jepa_then_direct'], 2)
        self.assertEqual(result['majority'], 2)
        self.assertEqual(result['both_checks'], 1)
        self.assertEqual(result['unanimous'], 1)

    def test_preserve_each_direction_and_ties_in_family_order(self):
        result = self.overlap(self.np.array([[-1, -1, 1, 1, 0]]), self.np.array([[1, -1, 1, -1, 1]]))
        for key in ('jepa_then_direct', 'direct_then_jepa', 'both_direct', 'both_jepa', 'any_tie'):
            self.assertEqual(result[key], 1)
        self.assertEqual(result['per_family'], [1, 0, 0, 0, 0])

    def test_refuse_incomplete_pairs_or_missing_scores(self):
        a = self.np.ones((2, 2))
        for b in (a[:1], a[:, :1], a * self.np.nan, a * self.np.inf):
            with self.assertRaises(ValueError):
                self.overlap(a, b)
