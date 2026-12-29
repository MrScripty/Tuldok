"""Check the intervention on the direct comparator in the plume study."""
from importlib import metadata
from itertools import product
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


class FirstUpdate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        import torch
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules):
            for name in ('first_update', 'prepare_update', 'prepare', 'jepa', 'simulate',
                         'readout_data', 'fit_readouts', 'prepare_readouts'):
                sys.modules.pop(name, None)
            import first_update
            import prepare_update
            cls.fit, cls.prep = first_update, prepare_update

    def test_cross_all_five_factors_without_test_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)/'study'
            self.prep.generate(root, True)
            project = root/'project'
            subjects = json.loads((project/'benchmarks/test.json').read_bytes())['subjects']
            self.assertEqual(len(subjects), 32)
            seen = set()
            for subject in subjects:
                run = json.loads((project/(subject['recipe']+'.json')).read_bytes())['run']
                self.assertEqual({item['output'] for item in run['inputs'].values()}, {'train', 'validation'})
                cfg = run['settings']
                self.assertEqual(cfg['objective'], 'direct')
                self.assertEqual(cfg['steps'], 6)
                seen.add(tuple(cfg[k] for k in ('seed', 'stream', 'weights', 'moments', 'head')))
            self.assertEqual(seen, set(product([307, 311], repeat=5)))

    def test_choose_weights_and_moments_separately_and_keep_the_whole_head(self):
        torch = self.torch
        batch = torch.ones(2, 24, 24)
        actions = torch.zeros(2, 8, 24, 24, 2)
        donors = {s: self.fit.donor(227, s, (batch, actions, batch)) for s in (227, 233)}
        before = {s: self.fit.state(*pair) for s, pair in donors.items()}
        for weights, moments, head in product(donors, repeat=3):
            selected = self.fit.assemble(donors, weights, moments, head)
            state = self.fit.state(*selected)
            for name, value in state.items():
                key = head if '.head.' in name else weights if name.startswith('value.') else moments
                self.assertTrue(torch.equal(value, before[key][name]), name)
            self.fit.update(*selected, (batch, actions, batch))
            for s, pair in donors.items():
                for name, value in self.fit.state(*pair).items():
                    self.assertTrue(torch.equal(value, before[s][name]), name)
