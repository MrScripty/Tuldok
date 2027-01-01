"""Cues affect only the gate. Timing and cost still belong to the recipient."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest('Use the model family CPU environment.') from exc


path = Path(__file__).parents[1]/'examples/model-families/cues/cues_eval.py'
spec = spec_from_file_location('cues_eval', path)
cues = module_from_spec(spec)
spec.loader.exec_module(cues)


class Gate(unittest.TestCase):
    def test_match_complete_signed_sequences_and_keep_singletons(self):
        zero = np.array([[1, -1], [-1, 1], [1, -1], [1, 0], [0, 0]])
        recipient, donor = cues.match(zero)
        self.assertCountEqual(list(zip(recipient, donor)),
                              [(0, 0), (0, 2), (1, 1), (2, 0), (2, 2), (3, 3), (4, 4)])

    def test_gate_can_retime_add_or_remove_but_cannot_skip_a_zero_command(self):
        actions = np.array([[0, 1, -1], [0, 1, -1], [0, 1, -1]])
        vetoes = np.array([[1, 1, 0], [1, 0, 1], [1, 0, 0]], dtype=bool)
        times = cues.first(actions, vetoes)
        np.testing.assert_array_equal(times, [1, 2, 3])
        recipients, donors = cues.match(actions)
        gains = np.array([[0., 2., 1.], [0., 4., 8.], [0., 9., -6.]])
        # Every start receives every donor gate. The last donor never skips.
        np.testing.assert_array_equal(cues.savings(gains, recipients, times[donors]), [1., 4., 1.])
        np.testing.assert_array_equal(cues.savings(gains, recipients, times[recipients]), [2., 8., 0.])


class Interpretation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from importlib import metadata
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the CPU model family environment.') from exc
        source = spec_from_file_location('check_cues', path.with_name('verify.py'))
        cls.check = module_from_spec(source)
        source.loader.exec_module(cls.check)

    def test_changes_are_disjoint_and_never_to_never_is_unchanged(self):
        masks = self.check.event_masks(np.array([10, 1, 1, 3, 10]), np.array([1, 10, 3, 3, 10]))
        self.assertEqual({k: np.flatnonzero(mask).tolist() for k, mask in masks.items()},
                         dict(added=[0], removed=[1], retimed=[2], unchanged=[3, 4]))

    def test_a_large_outlier_or_two_beneficial_exchanges_cannot_pick_a_winner(self):
        def outcome(contrast, x=1., v=2.):
            return self.check.decision(dict(position=dict(mean=x), velocity=dict(mean=v),
                                            excess_position_loss=self.check.describe(contrast)))

        self.assertEqual(outcome([1.]*17 + [0.]*15, x=3.), 'position')
        self.assertEqual(outcome([-1.]*17 + [0.]*15), 'velocity')
        self.assertEqual(outcome([0.]*32), 'unresolved')
        self.assertEqual(outcome([-1.]*30 + [50., -1.]), 'unresolved')
        self.assertEqual(outcome([1.]*30 + [-40., 20.]), 'unresolved')
        self.assertEqual(outcome([1.]*32, x=-1., v=-2.), 'unresolved')
