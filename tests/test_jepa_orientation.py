"""Cell velocities feed the face flux at their source, even under reflection."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np = None


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(np is None, 'Requires NumPy')
class Orientation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).parents[1]/'examples'
        cls.grid = load(root/'plume-jepa/orientation.py')
        cls.sim = load(root/'plume-world/code/simulate.py')

    def test_all_views_commute_with_transport_and_the_gradient_target(self):
        rng = np.random.default_rng(71)
        state = rng.random((3, 24, 24))
        actions = rng.uniform(-0.1, 0.1, (3, 8, 24, 24, 2))
        truth = state
        for t in range(8):
            truth = self.sim.step(truth, actions[:, t])
        with patch.dict('sys.modules', simulate=self.sim):
            choices = set()
            for name in self.grid.VIEWS:
                moved, commands, target = self.grid.symmetry(state, actions, truth, name)
                choices.add(moved.tobytes())
                np.testing.assert_allclose(self.grid.gradient(target),
                                           self.grid.transform(self.grid.gradient(truth), name))
            self.assertEqual(len(choices), 8)
            with self.assertRaises(AssertionError):
                self.grid.symmetry(state, actions, truth+0.01, 'swap')

    def test_reflect_cell_velocity_without_face_shift(self):
        velocity = np.zeros((5, 5, 2))
        velocity[1, 4] = [0.2, -0.1]
        result = self.grid.transform(velocity, 'x', velocity=True)
        np.testing.assert_array_equal(result[1, 0], [-0.2, -0.1])
        np.testing.assert_array_equal(velocity[1, 4], [0.2, -0.1])
        np.testing.assert_array_equal(self.grid.transform(result, 'x', velocity=True), velocity)
        with self.assertRaises(ValueError):
            self.grid.transform(velocity, 'random', velocity=True)

    def test_paired_subset_requires_both_strict_directions(self):
        gaps = np.ones((12, 2, 64, 2))
        gaps[:, 0] = -1
        gaps[:, 0, 0, 1] = 1
        gaps[:, 1, 1] = 0
        gaps[0, 1, 1] = 1
        _, counts = self.grid.reductions(gaps)
        np.testing.assert_array_equal(counts[:3], [0, 462, 924])
        gaps[-1, 1, 0, 0] = np.nan
        with self.assertRaises(ValueError):
            self.grid.reductions(gaps)
