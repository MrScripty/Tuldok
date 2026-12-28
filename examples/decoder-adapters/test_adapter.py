"""Run with the CPU study interpreter. No database or training downloads."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from safetensors.torch import load_file, save_file
import torch

from verify import check_gradient, reconstruct
from adapter import attach, load_base, pack, quantize, unpack
from model import Decoder

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'byte-decoder' / 'code'))
from adapt import train  # noqa: E402
from tuldok_log import checkpoints  # noqa: E402


class Adapter(unittest.TestCase):
    def test_zero_groups_and_code_order(self):
        w = torch.zeros(1, 64)
        w[0, 32:36] = torch.tensor([-7., 7., 1., -1.])
        packed, scale = quantize(w)
        self.assertEqual(packed[0, :18].tolist(), [119] * 16 + [224, 104])
        self.assertTrue(torch.equal(w, unpack(packed, scale)))
        check_gradient(w, packed, scale)

    def test_packing_oracle_and_midpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, base, low = root / 'train.bin', root / 'base', root / 'packed'
            torch.manual_seed(9)
            net = dict(width=32, layers=2, heads=2, dropout=.1, window=0, context=16)
            weights = Decoder(net).state_dict()
            save_file(weights, str(base), metadata=dict(settings=json.dumps(net)))
            pack(base, low)
            saved = load_file(low)
            dense, n = reconstruct(weights, saved)
            self.assertEqual(n, 8)
            saved['blocks.0.qkv.packed'][0, 0] ^= 1
            with self.assertRaises(AssertionError):
                reconstruct(weights, saved)
            cfg = dict(mode='int4', rank=8, lr=.002, seed=29, steps=4, batch=2, context=16)
            expected = Decoder(net).eval()
            expected.load_state_dict(dense)
            model = load_base(low, 'int4')
            params = attach(model, cfg)
            self.assertEqual(sum(p.numel() for p in params.values()), 2048)
            x = torch.randint(0, 256, (2, 16))
            torch.testing.assert_close(expected(x), model(x), rtol=1e-5, atol=1e-5)
            data.write_bytes(torch.randint(0, 256, (256, 2)).numpy().astype('<u2').tobytes())
            fit, child = root / 'fit', root / 'child'
            fit.mkdir()
            child.mkdir()
            train(data, low, cfg, fit)
            item = checkpoints.inspect_checkpoint(fit, 2)
            resume = fit, 2, item.identity
            with self.assertRaises(checkpoints.CheckpointError):
                train(data, low, dict(cfg, seed=43), child, resume)
            train(data, low, cfg, child, resume)
            self.assertEqual((fit / 'trace.jsonl').read_text().splitlines()[2:],
                             (child / 'trace.jsonl').read_text().splitlines())
            a, b = [load_file(path / 'adapter.safetensors') for path in (fit, child)]
            self.assertEqual(a.keys(), b.keys())
            self.assertTrue(all(torch.equal(a[key], b[key]) for key in a))


if __name__ == '__main__':
    unittest.main()
