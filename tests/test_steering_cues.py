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
