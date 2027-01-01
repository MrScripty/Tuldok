"""The crossed steering schedule keeps the original draws within each stream."""
import hashlib
from importlib import metadata
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1]/'examples/model-families'


class SteeringSources(unittest.TestCase):
    def test_random_streams_keep_original_positions(self):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Choose CPU-only torch.')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install CPU torch.') from exc
        import torch
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        self.addCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with patch.dict(sys.modules), patch.object(sys, 'path', [str(EXAMPLE/'code'), *sys.path]):
            sys.modules.pop('control', None)
            study = runpy.run_path(str(EXAMPLE/'sources/sources.py'))
        control = study['control']
        digest = hashlib.sha256(Path(control.__file__).read_bytes()).hexdigest()
        cfg = dict(init=101, starts=111, seed=106, signal='clock', control_sha256=digest)
        net = study['model'](cfg, None)
        rng = torch.Generator().manual_seed(1106)
        ref_start = torch.Generator().manual_seed(1111)
        ref_noise = torch.Generator().manual_seed(1106)
        for _ in range(4):
            x, v = study['training_starts'](16, rng)
            u, w = control.starts(16, ref_start)
            self.assertTrue(torch.equal(x, u) and torch.equal(v, w))
            control.starts(16, ref_noise)
            for t in range(20):
                prob = net(study['observe'](x, v, t, 'clock')).softmax(1)
                torch.multinomial(prob, 1, generator=ref_start)
                action = torch.multinomial(prob, 1, generator=rng)
                self.assertTrue(torch.equal(action, torch.multinomial(prob, 1, generator=ref_noise)))
            self.assertTrue(torch.equal(torch.get_rng_state(), ref_start.get_state()))
        changed = study['model'](dict(cfg, starts=116, seed=116), None)
        self.assertTrue(all(torch.equal(a, b) for a, b in zip(net.parameters(), changed.parameters(), strict=True)))

    def test_pure_three_way_effect_and_flips(self):
        try:
            import numpy as np
            metadata.version('torch')
            metadata.version('safetensors')
        except ImportError as exc:
            raise unittest.SkipTest('Install the pilot environment.') from exc
        inspect = runpy.run_path(str(EXAMPLE/'sources/verify.py'))
        grid = (-1.)**np.indices((4, 4, 4)).sum(axis=0)
        result = inspect['decompose'](grid)
        self.assertEqual(result['shares']['init+starts+seed'], 1.)
        self.assertEqual(result['shares']['interactions'], 1.)
        self.assertEqual(list(result['flips'].values()), [64]*3)
