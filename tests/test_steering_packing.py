"""Check the RL steering forecast under batching, row selection and reflection."""
from importlib import metadata, util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = util.spec_from_file_location(name, ROOT / f'examples/model-families/packing/{name}.py')
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Timing(unittest.TestCase):
    def test_equal_fit_weight_and_replay_checks(self):
        compare = load('compare')
        rows = json.loads((ROOT/'docs/plans/single-computer-ai-research/f21-times.json').read_bytes())
        result = compare.compare(*rows)
        self.assertEqual(result['wins'], 24)
        self.assertEqual(len(result['clocks']['forward_thread']['contrasts']['pack4/dense4']['ratios']), 24)
        first, second = (r['records']['timing-clock-301'] for r in rows)
        second['fit'] = first['fit']
        with self.assertRaises(AssertionError):
            compare.compare(*rows)

    def test_omitting_a_fit_recomputes_the_median(self):
        result = load('compare').contrast([.5, .75, 1., 2.])
        self.assertEqual((result['median'], result['omit'], result['faster']), (.875, [.75, 1.], 2))


class Forecast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use the CPU torch environment.')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires CPU torch.') from exc
        cls.p = load('policy')

    def test_no_offers_and_tie_at_origin(self):
        torch = self.p.torch
        states = torch.zeros((7, 2))
        for method in self.p.METHODS:
            calls = []

            def tied(inputs):
                calls.append(len(inputs))
                return torch.zeros_like(inputs)

            result = self.p.drive(tied, states, method)
            self.assertEqual(calls, [7]*40)
            self.assertTrue((result['offer'] == 10).all() and (result['first'] == 10).all())
            self.assertFalse(result['cost'].any() or result['actions'].any())

    def test_packed_and_serial_forecasts_match_with_a_spent_veto(self):
        torch = self.p.torch
        x = torch.tensor([.01, -.04, 0., .5, -.2])
        v = torch.tensor([.03, .1, -.03, -.01, 0.])

        def predict(rows):
            pos, speed, tick = rows.unbind(1)
            return torch.stack((pos+speed, -tick, -pos-speed), 1)

        # Independently simulate two paths. First branch can suppress one thrust.
        for steps in range(4):
            keep, spend = (x, v), (-v, x/10)
            costs = []
            for branch, (pos, vel) in enumerate((keep, spend)):
                available = torch.full_like(pos, branch == 0, dtype=torch.bool)
                total = torch.zeros_like(pos, dtype=torch.float64)
                for _ in range(steps):
                    value = pos+5*vel
                    skip = available & (value != 0) & (value.abs() <= 10/19)
                    action = torch.where(skip, 0, -value.sign().long())
                    available &= ~skip
                    vel = .9*vel + .045*action
                    pos = pos+vel
                    total += (pos.square()+.4*vel.square()+.002*action.square()).double()
                costs.append(total)
            for packed in (False, True):
                actual = self.p.future(predict, keep, spend, steps, packed)
                self.assertTrue(torch.equal(actual, costs[0]-costs[1]))

    def test_mixed_offers_match_on_both_reflections(self):
        torch = self.p.torch
        original = torch.rand((37, 2), generator=torch.Generator().manual_seed(71))-.5
        states = torch.cat((original, -original))

        def thrust(rows):
            x, _, tick = rows.unbind(1)
            return torch.stack((-x, tick-1, x), 1)

        for horizon in ('2', '4'):
            reference = self.p.drive(thrust, states, 'dense'+horizon)
            self.assertTrue(torch.equal(reference['actions'][:37], -reference['actions'][37:]))
            self.assertGreater(len(reference['offer'].unique()), 1)
            packed = self.p.drive(thrust, states, 'pack'+horizon)
            for name in reference:
                self.assertTrue(torch.equal(packed[name], reference[name]))
