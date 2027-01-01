"""A verified reference field can seed an rsync transfer. Never manufacture predictions."""
import hashlib
from importlib import util
import json
from pathlib import Path
import tempfile
import unittest

from tuldok_project import integrity, saved_products, v1


@unittest.skipUnless(util.find_spec('numpy'), 'Requires the plume NumPy environment.')
class ReferenceBasis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/plume-world/reference_basis.py'
        spec = util.spec_from_file_location('reference_basis', path)
        cls.module = util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def setUp(self):
        import numpy as np
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'study'
        self.root.mkdir()
        self.target = self.root.parent/'basis'
        self.dataset, self.score = 'a'*32, 'b'*32
        data = self.root/self.dataset
        data.mkdir()
        self.frames = np.arange(12*2*49*24*24, dtype='f4').reshape(12, 2, 49, 24, 24)
        np.savez(data/'validation.npz', frames=self.frames)
        common = dict(commit='d'*40, scratch=False, adopted=False)
        rows = [dict(common, run_id=self.dataset, reference='datasets/plumes', subject='',
                     content_sha256=integrity.tree_digest(data)),
                dict(common, run_id=self.score, reference='benchmarks/validation', subject='pilot',
                     content_sha256='e'*64)]
        self.edge = dict(run_id=self.dataset, reference='datasets/plumes', output='validation')
        self.inventory = dict(format=saved_products.WITH_INPUTS, project_id='f'*32, products=rows,
                              inputs={self.score: dict(data=self.edge), self.dataset: {}})

    def prepare(self):
        raw = json.dumps(self.inventory).encode()
        (self.root/'products.json').write_bytes(raw)
        self.module.prepare(self.root, self.target, hashlib.sha256(raw).hexdigest())

    def test_only_references_in_spatial_order(self):
        import numpy as np
        self.prepare()
        expected = {self.target/self.score/f'reference-{i}.npy' for i in range(24)}
        self.assertEqual(set(self.target.rglob('*.npy')), expected)
        self.assertFalse((self.target/'products.json').exists())
        for i in range(24):
            field = np.load(self.target/self.score/f'reference-{i}.npy')
            np.testing.assert_array_equal(field.transpose(2, 0, 1), self.frames[i//2, i%2, 1:])
        with self.assertRaises(FileExistsError):
            self.prepare()
        with self.assertRaises(v1.Error):
            self.module.prepare(self.root, self.target.parent/'more', '0'*64)
        with self.assertRaises(ValueError):
            self.module.prepare(self.root, self.root/'inside', hashlib.sha256((self.root/'products.json').read_bytes()).hexdigest())

    def test_wrong_split_changed_or_missing_input(self):
        self.edge['output'] = 'test'
        with self.assertRaisesRegex(ValueError, 'validation'):
            self.prepare()
        self.edge['output'] = 'validation'
        data = self.root/self.dataset
        (data/'validation.npz').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'dataset'):
            self.prepare()
        data.rename(self.root.parent/'missing')
        with self.assertRaisesRegex(ValueError, 'dataset'):
            self.prepare()
        self.assertFalse(self.target.exists())
