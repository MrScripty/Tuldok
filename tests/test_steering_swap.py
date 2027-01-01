"""Check crossover timing, no-op histories and attribution on known examples."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]/'examples/model-families'


class SteeringSwap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use a CPU-only PyTorch interpreter.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the CPU model family environment.') from exc
        import torch
        with patch.dict(sys.modules), patch.object(sys, 'path', [
                *(str(ROOT/k) for k in ('swap', 'coasting', 'timing', 'code')), *sys.path]):
            import swap_eval
            from importlib.util import module_from_spec, spec_from_file_location
            spec = spec_from_file_location('verify_swap', ROOT/'swap/verify.py')
            cls.verify = module_from_spec(spec)
            spec.loader.exec_module(cls.verify)
            cls.policy = swap_eval
        cls.torch = torch

    def test_only_the_responder_controls_the_suffix_in_both_paths(self):
        torch = self.torch
        original = [1, -1, 1, 1, -1, -1, 1, -1, 1, 1]
        scenario = dict(actions=[original]*512, first=[0, 2, 9]+[10]*509)
        states = torch.zeros(1024, 2)

        def always_coast(x):
            return torch.zeros(len(x), 3)

        for omit in (True, False):
            actions, costs = self.policy.rollout(always_coast, states, scenario, omit)
            self.assertEqual(len(costs), 512)
            for i, step in enumerate(scenario['first']):
                prefix = original[:step+int(not omit)]
                wanted = prefix+[0]*(10-len(prefix))
                self.assertEqual(actions[i].tolist(), wanted)
                self.assertEqual(actions[i+512].tolist(), [-x for x in wanted])

    def test_decomposition_keeps_the_interaction_and_direction(self):
        result = self.verify.summarize(dict(CC=[1], CK=[-1], KC=[3], KK=[7]), dict(C=[256], K=[512]))
        self.assertEqual(result['cells']['CC']['per_affected'], 2)
        terms = result['terms']
        self.assertEqual(terms['gap']['mean'], 6)
        self.assertEqual(terms['source']['mean'], 5)
        self.assertEqual(terms['response']['mean'], 1)
        self.assertEqual(terms['interaction']['mean'], 6)
        self.assertEqual(terms['response_at_constant']['negative'], 1)

    def test_sensitivity_drops_one_paired_seed_at_a_time(self):
        zero = [0, 0, 0]
        counts = [1, 1, 1]
        cells = dict(CC=zero, CK=zero, KC=zero, KK=[-3, 1, 5])
        result = self.verify.summarize(cells, dict(C=counts, K=counts))
        self.assertEqual(result['terms']['gap']['omit_one_seed'], [-1, 3])

    def test_no_omissions_imply_no_saving_and_no_conditional_mean(self):
        cells = dict(CC=[0], CK=[0], KC=[0], KK=[0])
        counts = dict(C=[0], K=[1])
        result = self.verify.summarize(cells, counts)
        self.assertIsNone(result['cells']['CK']['per_affected'])
        self.assertEqual(result['cells']['KK']['per_affected'], 0)
        self.assertEqual(result['terms']['source']['ties'], 1)
        with self.assertRaises(AssertionError):
            self.verify.summarize(dict(cells, CK=[1]), counts)
