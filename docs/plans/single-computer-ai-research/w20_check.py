"""Check W20 against the retained W19 study and replay, plus deliberate failures on copies."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import numpy as np

import w20_futures as w

ROOT = Path(sys.argv.pop(1))


class Followup(unittest.TestCase):
    def test_pooled_and_replay(self):
        result = w.analyse(ROOT/'study/outputs')
        self.assertEqual(result, w.analyse(ROOT/'replay/outputs'))
        for width in w.WIDTHS:
            pooled = json.loads((ROOT/'study'/f'{width}-integrated.json').read_bytes())
            pairs = {r['baseline_seed']: r['difference'] for r in pooled['examples']}
            for seed, (a, b, c, d) in zip(w.SEEDS, result[width]['paired_seed_gaps'], strict=True):
                self.assertAlmostEqual((b-a + d-c)/2, 100*pairs[seed], places=9)
            for key, method in zip(('before', 'after'), w.METHODS, strict=True):
                calculated = sum(result[width][f][method]['mean'] for f in w.FUTURES)/2
                self.assertAlmostEqual(calculated, 100*pooled['condition_estimates'][key]['difference'], places=9)

    def test_omission_formula(self):
        matrix = np.random.default_rng(213).normal(size=(12, 64))
        summary = w.describe(matrix)
        for axis, key in enumerate(['seed', 'family']):
            direct = [np.delete(matrix, i, axis=axis).mean() for i in range(matrix.shape[axis])]
            np.testing.assert_allclose(summary[key]['omit_one_range'], [min(direct), max(direct)])

    def setUp(self):
        source = ROOT/'study/outputs'
        row = next(r for r in json.loads((source/'products.json').read_bytes())['products']
                   if r['subject'] == 'direct-s203' and r['reference'] == 'benchmarks/test')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'sample'
        shutil.copytree(source/row['run_id'], self.root)

    def test_cells(self):
        file = self.root/'results.json'
        result = json.loads(file.read_bytes())
        rows = result['values']
        for altered in [rows[:-1], rows + rows[:1], [dict(rows[0], value=9999), *rows[1:]]]:
            file.write_text(json.dumps(dict(result, values=altered)))
            with self.assertRaises(ValueError):
                w.errors(self.root, 'direct-s203', {})

    def test_targets_and_forecasts(self):
        with self.assertRaises(ValueError):
            w.errors(self.root, 'direct-s203', {'sharp': np.zeros((128, 24, 24))})
        file = self.root/'fields.npz'
        with np.load(file) as data:
            fields = dict(data)
        fields['sharp_density'][0, 0, 0] = np.nan
        np.savez(file, **fields)
        with self.assertRaises(ValueError):
            w.errors(self.root, 'direct-s203', {})


if __name__ == '__main__':
    unittest.main()

