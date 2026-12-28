"""Numerical oracles for trainer-owned diagnostics. No device probing."""
import importlib.metadata
import json
import math
import unittest


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not importlib.metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU-only torch.')
        except importlib.metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install CPU PyTorch.') from exc
        import torch
        from tuldok_log import probes
        cls.torch, cls.probes = torch, probes

    def test_masked_attention_matches_weighted_values_and_excludes_future_tokens(self):
        t = self.torch
        q = t.tensor([[1., 2.], [3., -1.], [0., 2.]])
        k = t.tensor([[0., 0.], [1., 1.], [90., 40.]])
        allowed = t.tensor([True, True, False])
        for dtype in (t.float32, t.bfloat16, t.float16):
            row = self.probes.attention_row(q[1].to(dtype), k.to(dtype), allowed)
            expected = math.exp(math.sqrt(2))
            self.assertAlmostEqual(row['weights'][0], 1 / (1 + expected))
            self.assertEqual(row['weights'][2], 0)
            self.assertEqual(row['allowed'], 2)
            self.assertAlmostEqual(sum(row['weights']), 1)
            self.assertAlmostEqual(row['entropy_nats'], -sum(p * math.log(p) for p in row['weights'] if p))
        reference = t.nn.functional.scaled_dot_product_attention(q[None], k[None], t.eye(3)[None], is_causal=True)
        t.testing.assert_close(t.tensor(row['weights']), reference[0, 1])
        for mask in (allowed.float(), allowed[:1], ~t.ones_like(allowed)):
            with self.assertRaises(ValueError):
                self.probes.attention_row(q[0], k, mask)
        with self.assertRaises(ValueError):
            self.probes.attention_row(q[1], k.expand(1, -1, -1), allowed)
        with self.assertRaises(ValueError):
            self.probes.attention_row(q[0], k[:1].expand(4097, -1), allowed[:1].expand(4097))

    def test_capture_adam_step_and_remove_hooks(self):
        t = self.torch
        layer = t.nn.Linear(2, 1, bias=False)
        with t.no_grad():
            layer.weight.copy_(t.tensor([[3., 4.]]))
        opt = t.optim.AdamW(layer.parameters(), lr=0.1, betas=(0.5, 0.75), weight_decay=0)
        with self.probes.observe_update(layer, opt, modules=[''], parameters=['weight']) as result:
            layer(t.tensor([[2., -1.]])).sum().backward()
            opt.step()
        row = result['parameters']['weight']
        self.assertEqual(result['activations']['']['mean'], 2)
        self.assertEqual(row['before']['l2'], 5)
        self.assertEqual(row['gradient']['mean'], 0.5)
        self.assertAlmostEqual(row['gradient']['l2'], math.sqrt(5))
        self.assertAlmostEqual(row['delta']['l2'], math.sqrt(0.02), places=6)
        self.assertEqual(row['optimizer']['exp_avg']['mean'], 0.25)
        self.assertEqual(row['optimizer']['exp_avg_sq']['mean'], 0.625)
        self.assertEqual(row['optimizer']['step'], 1)
        self.assertEqual(row['lr'], 0.1)
        previous = json.dumps(result, allow_nan=False)
        layer(t.ones(1, 2))
        opt.step()
        self.assertEqual(json.dumps(result), previous)

    def test_bad_selection_and_aborted_update_do_not_leave_hooks(self):
        t = self.torch
        model = t.nn.Sequential(t.nn.Linear(1, 2), t.nn.ReLU())
        opt = t.optim.SGD(model.parameters(), lr=0.1)
        def observe(**kwargs):
            return self.probes.observe_update(model, opt, parameters=['0.weight'], **kwargs)
        for names in [['0', 'missing'], ['0', '0'], ['0'], ['1']]:
            with self.assertRaises(ValueError), observe(modules=names):
                model(t.ones(1, 1))
                if names == ['1']:
                    model(t.ones(1, 1))
        with self.assertRaisesRegex(RuntimeError, 'training failed'), observe(modules=['0']):
            raise RuntimeError('training failed')
        with self.assertRaises(ValueError), observe(modules=['0']):
            model(t.ones(1, 1))
            opt.step()
        self.assertFalse(model[0]._forward_hooks or model[1]._forward_hooks)
        self.assertFalse(opt._optimizer_step_pre_hooks or opt._optimizer_step_post_hooks)
        with observe(modules=['0']) as result:
            model(t.ones(1, 1)).sum().backward()
            opt.step()
        self.assertEqual(result['parameters']['0.weight']['optimizer'], {})
        self.assertEqual(result['optimizer'], 'SGD')

    def test_bounded_finite_statistics(self):
        t = self.torch
        values = t.tensor([3., 4.], dtype=t.bfloat16)
        row = self.probes.summary(values)
        self.assertEqual(row['l2'], 5.)
        self.assertEqual(row['rms'], 5 / math.sqrt(2))
        self.assertEqual(row['maximum_absolute'], 4.)
        self.assertEqual(row['shape'], [2])
        self.assertEqual(row['dtype'], 'bfloat16')
        for bad in [t.tensor([math.nan]), t.tensor([math.inf]), t.tensor([]), t.tensor([1]),
                    t.ones(1).expand(4_194_305), (values,)]:
            with self.assertRaises(ValueError):
                self.probes.summary(bad)
