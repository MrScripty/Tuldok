"""Separating a late veto from the history and response in the steering study."""
from importlib import metadata, util
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).resolve().parents[1]/'examples/model-families/veto'/(name+'.py')
    spec = util.spec_from_file_location('veto_'+name, path)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Veto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use a CPU-only PyTorch interpreter.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the model family CPU environment.') from exc
        cls.add = load('add')
        cls.verify = load('verify')

    def test_waiting_on_a_zero_command_does_not_spend_the_veto(self):
        import torch
        planned = torch.tensor([[0, -1, 1], [1, 0, -1], [-1, 0, 1], [0, 0, 0]])
        coast = torch.tensor([[1, 1, 1], [0, 1, 0], [1, 0, 1], [1, 1, 1]], dtype=torch.bool)
        self.assertEqual(self.add.first_veto(planned, coast).tolist(), [1, 3, 0, 3])
        with self.assertRaises(ValueError):
            self.add.first_veto(planned, coast[:1])

    def test_all_orders_split_the_original_source_gap(self):
        # The history-veto interaction is split equally before averaging responders.
        s = {h+g+r: 2*(h == 'k')+3*(g == 'k')+7*(r == 'k')+10*(h == g == 'k')
             for h in 'ck' for g in 'ck' for r in 'ck'}
        self.assertEqual(self.verify.decompose(s), dict(gap=22., history=7., veto=8., response=7.))

    def test_retiming_and_coverage_keep_the_full_denominator(self):
        import numpy as np
        first = {h+'c': np.array([[10, 2, 10, 4, 4, 2]]*2) for h in 'ck'}
        first.update({h+'k': np.array([[10, 2, 5, 10, 2, 3]]*2) for h in 'ck'})
        cells = {hg+r: (when < 10).astype(float) for hg, when in first.items() for r in 'ck'}
        for h in 'ck':
            for r in 'ck':
                cells[h+'k'+r][:, 4:] = [4, 0]
        result = self.verify.summarize(cells, first)
        self.assertTrue(result['transfers'])
        groups = result['contrasts']['ck']['groups']
        self.assertEqual([v['count'] for v in groups.values()], [2]*6)
        self.assertEqual(groups['clock_earlier']['contribution'], .5)
        self.assertEqual(groups['clock_later']['contribution'], -1/6)
        cells['ckc'][:, 4] = 2
        self.assertFalse(self.verify.summarize(cells, first)['transfers'])
        cells['ckc'][0, 1] = 9
        with self.assertRaises(AssertionError):
            self.verify.summarize(cells, first)

    def test_two_identical_exports_do_not_establish_reproduction(self):
        import json
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            path = Path(folder)/'report.json'
            records = {str(i): dict(fit=i, parent=i+64, evaluation=i+128) for i in range(64)}
            path.write_text(json.dumps(dict(records=records)))
            with self.assertRaises(AssertionError):
                self.verify.repeat(path, path)
