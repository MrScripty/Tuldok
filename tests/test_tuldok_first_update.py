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
            for name in ('first_update', 'prepare_update', 'verify_update', 'verify', 'verify_readouts',
                         'prepare', 'jepa', 'simulate',
                         'readout_data', 'fit_readouts', 'prepare_readouts'):
                sys.modules.pop(name, None)
            import first_update
            import prepare_update
            import verify_update
            cls.fit, cls.prep, cls.check = first_update, prepare_update, verify_update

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

    def test_require_strict_majority_and_preserve_interaction(self):
        errors = dict(zip(('000', '001', '010', '011', '100', '101', '110', '111'),
                          (40, 36, 39, 38, 40, 35, 35, 30), strict=True))
        report = self.check.effects(errors)
        self.assertEqual(report['interaction'], 1)
        self.assertFalse(report['update_majority'])
        self.assertFalse(report['head_majority'])
        report = self.check.effects(dict(errors, **{'110': 34, '001': 32}))
        self.assertTrue(report['update_majority'] and report['head_majority'])
        self.assertEqual(report['interaction'], -4)
        with self.assertRaisesRegex(ValueError, 'positive'):
            self.check.effects(dict(errors, **{'111': 40}))

    def test_verification_detects_a_swapped_optimizer_state_even_if_the_weights_match(self):
        tensor = self.torch.ones(2)
        reference = {'value.context.weight': tensor, 'exp_avg.context.weight': tensor.clone()}
        for change in ({'exp_avg.context.weight': -tensor}, {'exp_avg.context.weight': tensor.double()}):
            with self.assertRaisesRegex(ValueError, 'exp_avg'):
                self.check.check_tensors(dict(reference, **change), reference)
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.check.check_tensors({'value.context.weight': tensor}, reference)


class ReportedDecision(unittest.TestCase):
    def test_full_study_from_the_published_per_cell_scores(self):
        import csv
        from itertools import groupby

        path = Path(__file__).resolve().parents[1]/'docs/research/jepa-first-update.csv'
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        seeds = ('227', '233')
        self.assertEqual(len(rows), 64)
        keys = ('backbone', 'stream', 'weights', 'moments', 'head', 'width')
        self.assertEqual({tuple(r[k] for k in keys) for r in rows}, set(product(*([seeds]*5), ('sharp', 'ordinary'))))
        update, head, interactions = [], [], []
        for _, block in groupby(rows, lambda row: (row['backbone'], row['stream'])):
            values = {(r['weights'], r['moments'], r['head']): float(r['via_density_percent'])
                      for r in block if r['width'] == 'sharp'}
            a, b = seeds
            control = values[a, a, a]
            gain = control - values[b, b, b]
            self.assertGreater(gain, 0)
            changed_update, changed_head = control - values[b, b, a], control - values[a, a, b]
            update.append(changed_update > gain/2)
            head.append(changed_head > gain/2)
            interactions.append(round(gain - changed_update - changed_head, 2))
        self.assertEqual(update, [False]*4)
        self.assertEqual(head, [True, True, True, False])
        self.assertEqual(interactions, [-3.33, -3.61, 6.82, 5.27])
