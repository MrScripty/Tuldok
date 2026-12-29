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

    def test_circular_center_wraps_and_measures_axes_independently(self):
        t = self.torch
        field = t.zeros(7, 8, 9, dtype=t.double)
        field[6, 1, 0] = 1
        pair = t.stack([field*1e300, field.roll((2, -3, -1), (0, 1, 2))*1e-300]).requires_grad_()
        for direction, value in [(1, pair), (-1, pair.flip(0))]:
            measured = self.probes.periodic_displacement(value, min_concentration=.1)
            json.dumps(measured, allow_nan=False)
            for row, wanted in zip(measured['axes'], [2, -3, -1], strict=True):
                self.assertEqual(row['state'], 'measured')
                self.assertAlmostEqual(row['cells'], wanted*direction)
        self.assertIsNone(pair.grad)

    def test_circular_center_distinguishes_weak_empty_ambiguous_and_stationary(self):
        t = self.torch
        field = t.zeros(2, 8, 5)
        field[0, 0] = field[1, 4] = 1
        def measure(value):
            return self.probes.periodic_displacement(value, min_concentration=.1)['axes']
        half, weak = measure(field)
        self.assertEqual((half['state'], weak['state']), ('half-period', 'weak'))
        self.assertIsNone(half['cells'])
        self.assertIsNone(weak['cells'])
        field[1] = 0
        first = measure(field)[0]
        self.assertEqual(first['state'], 'empty')
        self.assertIsNone(first['concentration'][1])
        field[1] = field[0]
        self.assertEqual(measure(field.bfloat16())[0]['cells'], 0.)
        field[1, 1] = 1
        self.assertAlmostEqual(measure(field)[0]['cells'], .5)

    def test_circular_center_signed_contrast_and_limits(self):
        t = self.torch
        pair = t.tensor([[1., 0., -.25, 0.], [0., 1., 0., -.25]])
        self.assertAlmostEqual(self.probes.periodic_displacement(pair, min_concentration=.1)['axes'][0]['cells'], 1.)
        for bad in [0, True, '0.1', float('nan'), 2]:
            with self.assertRaises(ValueError):
                self.probes.periodic_displacement(pair, min_concentration=bad)
        for value in [pair[0], pair[:, :2], pair*float('inf'), pair.long(), t.ones(2, 3, 3, 3, 3)]:
            with self.assertRaises(ValueError):
                self.probes.periodic_displacement(value, min_concentration=.1)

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

    def test_readout_distinguishes_hidden_error_from_output_error(self):
        t = self.torch
        # Two sites, same head. The feature residuals are (1, 2) and (-2, 1).
        # Only the first residual changes the output. It cancels a reconstruction error.
        prediction = t.tensor([[2., -2.], [2., 2.]], requires_grad=True).T
        reference = t.tensor([[1., 0.], [0., 1.]], dtype=t.bfloat16)
        weight = t.tensor([1., 2.], dtype=t.float16)
        target = t.tensor([7., 2.])
        row = self.probes.readout_error(prediction, reference, target, weight, bias=t.tensor(1.))
        self.assertEqual(row['sites'], 2)
        self.assertEqual(row['features'], 2)
        self.assertAlmostEqual(row['aligned_fraction'], 0.5)
        self.assertAlmostEqual(row['feature_rms'], math.sqrt(2.5))
        self.assertAlmostEqual(row['weight_l2'], math.sqrt(5))
        self.assertEqual(row['projected_mse'], 12.5)
        self.assertEqual(row['reference_mse'], 13)
        self.assertEqual(row['interaction'], -25)
        self.assertEqual(row['output_mse'], 0.5)
        json.dumps(row, allow_nan=False)
        self.assertTrue(prediction.requires_grad)

    def test_readout_handles_zero_norms_and_orthogonal_residuals(self):
        t = self.torch
        x, y, w = t.ones(2, 3, 2), t.ones(2, 3), t.tensor([1., -1.])
        for delta, head, fraction in [(x, w, 0.), (x, w*0, None), (x*0, w, None)]:
            row = self.probes.readout_error(x + delta, x, y, head)
            self.assertEqual(row['aligned_fraction'], fraction)
            self.assertEqual(row['output_mse'], 1.)
            self.assertEqual(row['projected_mse'], 0.)
        row = self.probes.readout_error(x + w, x, -y, w)
        self.assertAlmostEqual(row['aligned_fraction'], 1.)
        self.assertEqual(row['interaction'], 4.)
        self.assertEqual(row['output_mse'], 9.)
        tiny = t.tensor([[1e-200, 0.]], dtype=t.float64)
        row = self.probes.readout_error(tiny, tiny*0, t.zeros(1), w)
        self.assertAlmostEqual(row['aligned_fraction'], 0.5)
        self.assertGreater(row['feature_rms'], 0)

    def test_readout_refuses_broadcasts_unknown_values_and_excess_work(self):
        t = self.torch
        x, y, w = t.ones(2, 3), t.ones(2), t.ones(3)
        for args in [(x, x[:1], y, w), (x, x, y[:, None], w), (x, x, y, w[:1]),
                     (x, x, y, w[None]), (x, x, y, w.int()), (x, x, y * math.nan, w),
                     (x, x, y, w * math.inf), (x * math.nan, x, y, w), (x, x[:0], y, w),
                     (x, x, y, w.to('meta')), (x.double() * 1e200, x, y, w),
                     (x[:1].expand(2**21, 3), x, y, w)]:
            with self.assertRaises(ValueError):
                self.probes.readout_error(*args)
        for bias in [t.ones(1), t.tensor(math.nan)]:
            with self.assertRaises(ValueError):
                self.probes.readout_error(x, x, y, w, bias=bias)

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

    def test_step_effects_keep_history_and_interaction_separate(self):
        t = self.torch

        def snapshot(x, y):
            return dict(weight=t.tensor([x], dtype=t.float32, requires_grad=True),
                        bias=t.tensor(y, dtype=t.bfloat16))

        # Zero gradients still move the weights by (3, 4).
        # Losses alone add (2, 0) and (0, 1). Together they add (2, 3).
        before = snapshot(7, 8)
        states = dict(neither=snapshot(10, 12), first=snapshot(12, 12),
                      second=snapshot(10, 13), both=snapshot(12, 15))
        row = self.probes.step_effects(before, **states)
        self.assertEqual(row['values'], 2)
        self.assertEqual(row['zero_l2'], 5.)
        self.assertAlmostEqual(row['update_l2'], math.sqrt(74))
        self.assertAlmostEqual(row['first_removal_l2'], math.sqrt(8))
        self.assertEqual(row['second_removal_l2'], 3.)
        self.assertAlmostEqual(row['removal_cosine'], 1 / math.sqrt(2))
        self.assertEqual(row['interaction_l2'], 2.)
        self.assertEqual(row, json.loads(json.dumps(row, allow_nan=False)))
        self.assertEqual(before['weight'].item(), 7)
        self.assertIsNone(before['weight'].grad)

    def test_step_effects_zero_and_small_residuals(self):
        def state(number):
            return {'a': self.torch.tensor(number, dtype=self.torch.float64)}

        for x in (0., 1e-200, 1e200):
            row = self.probes.step_effects(state(0), neither=state(0), first=state(x),
                                           second=state(-x), both=state(0))
            self.assertEqual(row['interaction_l2'], 0.)
            self.assertEqual(row['second_removal_l2'], x)
            self.assertEqual(row['removal_cosine'], -1. if x else None)

    def test_step_effects_reject_ambiguous_or_unavailable_snapshots(self):
        t = self.torch
        before = dict(a=t.tensor([1.]))

        def compare(other):
            return self.probes.step_effects(before, neither=dict(a=t.zeros(1)), first=dict(a=t.ones(1)),
                                            second=dict(a=t.ones(1)), both=other)

        for bad in [None, {}, dict(b=t.ones(1)), dict(a=before['a'].detach()), dict(a=t.ones(1, 1)),
                    dict(a=t.ones(1).double()), dict(a=t.tensor([math.inf])), dict(a=t.ones(1, device='meta'))]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare(bad)
        for count, values in [(17, 1), (2, 2_097_153)]:
            def snapshot():
                return {str(i): t.ones(1).expand(values) for i in range(count)}
            with self.assertRaises(ValueError):
                self.probes.step_effects(snapshot(), neither=snapshot(), first=snapshot(),
                                         second=snapshot(), both=snapshot())

    def test_pair_separates_shared_offset_response_and_direction(self):
        t = self.torch
        target = t.tensor([[3., 1.], [1., 1.]], dtype=t.bfloat16)
        # True half-difference (1, 0). Predicted (2, 2). Common offset (0, 3).
        predicted = t.tensor([[4., 0.], [6., 2.]], dtype=t.float16, requires_grad=True).T
        row = self.probes.paired_error(predicted, target)
        self.assertEqual(row['sites'], 2)
        for key, value in dict(shared=9/6, response=5/6, total=14/6, gain=2, off_axis=4/6).items():
            self.assertAlmostEqual(row[key], value)
        json.dumps(row, allow_nan=False)
        self.assertTrue(predicted.requires_grad)
        self.assertEqual(row, self.probes.paired_error(predicted.flip(0), target.flip(0)))
        for scale in (1e-200, 1e200):
            scaled = self.probes.paired_error(predicted.double()*scale, target.double()*scale)
            for k in row:
                self.assertAlmostEqual(row[k], scaled[k])

    def test_pair_handles_no_change_and_reversed_predictions(self):
        t = self.torch
        target = t.ones(2, 2, 3)
        p = target.clone()
        p[0] += 1
        p[1] -= 1
        self.assertEqual(self.probes.paired_error(p, target),
                         dict(sites=6, shared=0., response=1., total=1., gain=None, off_axis=None))
        swapped = self.probes.paired_error(p.flip(0), p)
        self.assertAlmostEqual(swapped['gain'], -1)
        self.assertAlmostEqual(swapped['total'], 2)
        self.assertEqual(self.probes.paired_error(p, p)['total'], 0)

    def test_pair_requires_two_matching_finite_outcomes_with_positive_target_energy(self):
        t = self.torch
        x = t.ones(2, 3)
        for bad in (x[:1], x.T, x.reshape(2, 1, 3), x.long(), x.to('meta'), x*math.inf, x*math.nan):
            for args in ((x, bad), (bad, x)):
                with self.assertRaises(ValueError):
                    self.probes.paired_error(*args)
        huge = t.ones(1).expand(2, 2_097_153)
        for args in ((x, x*0), (huge, huge), (x[:, 0], x[:, 0]), (x[:1], x[:1]),
                     (x.double()*1e300, x)):
            with self.assertRaises(ValueError):
                self.probes.paired_error(*args)

    def test_normalization_preserves_a_one_ulp_command_difference(self):
        t = self.torch
        x = t.tensor([[3., 1.75], [3., math.nextafter(1.75, 2.)]], dtype=t.float64)
        self.assertEqual(self.probes.paired_error(x, x)['gain'], 1.)
        self.assertEqual(self.probes.paired_error(x.flip(0), x)['gain'], -1.)
        x = t.tensor([[1e300, 0.], [1e300, 1e-300]], dtype=t.float64)
        with self.assertRaisesRegex(ValueError, 'underflows'):
            self.probes.paired_error(x, x)
