"""Independent CPU oracles for the packed Python source study."""
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tuldok_log import checkpoints
from tuldok_project import store, v1

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/byte-decoder'


class ByteDecoder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Choose CPU-only torch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install torch+cpu and safetensors.') from exc
        import numpy as np
        import torch
        from safetensors.torch import load_file

        cls.torch, cls.np, cls.weights = torch, np, staticmethod(load_file)
        previous = torch.get_num_threads(), torch.are_deterministic_algorithms_enabled(), torch.get_rng_state()
        cls.addClassCleanup(torch.set_num_threads, previous[0])
        cls.addClassCleanup(torch.use_deterministic_algorithms, previous[1])
        cls.addClassCleanup(torch.set_rng_state, previous[2])
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE / 'code'), *sys.path]), patch.dict(sys.modules):
            for name in ['prepare', 'corpus', 'model', 'train', 'evaluate', 'diagnose', 'verify', 'context_probe']:
                sys.modules.pop(name, None)
            import prepare
            import corpus
            import evaluate
            import model
            import train
            import diagnose
            import verify
            import context_probe
            cls.context_probe = context_probe
            cls.verify = verify
            cls.diagnose = diagnose
            cls.prep, cls.corpus, cls.model, cls.train, cls.evaluate = prepare, corpus, model, train, evaluate

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.prep.settings('quick')

    def test_two_requested_stops_preserve_the_uninterrupted_fit(self):
        from measured_stop_check import check_stops
        data = self.root / 'train.bin'
        self.np.random.default_rng(71).integers(0, 256, (8192, 2), dtype='<u2').tofile(data)
        check_stops(self, self.cfg, data)

    def test_cuda_study_uses_the_build_and_pins_the_distribution_version(self):
        destination = self.root / 'gpu'
        version = metadata.version
        with patch.object(metadata, 'version', lambda name: '2.10.0' if name == 'torch' else version(name)), \
                patch.object(self.torch.version, 'cuda', '12.8'), \
                patch.object(self.torch.cuda, 'is_available', side_effect=AssertionError):
            self.prep.prepare(destination, 'study', effective_updates=True, fit_seconds=480)
        dataset = json.loads((destination / 'project/datasets/python.json').read_bytes())
        self.assertEqual(dataset['run']['command'][-2:], ['--length', '512'])
        recipe = json.loads((destination / 'project/recipes/decoder.json').read_bytes())
        self.assertEqual(recipe['run']['resources']['wall_hours'], 480 / 3600)
        self.assertEqual(json.loads((destination / 'design.json').read_bytes())['recovery'], 'effective-updates')
        environment = json.loads((destination / 'project/environments/python.json').read_bytes())
        self.assertEqual(environment['packages']['torch'], '2.10.0')
        self.assertEqual(environment['device'], 'cuda')
        with patch.object(metadata, 'version', return_value='2.10.0+cu128'), self.assertRaisesRegex(ValueError, 'CUDA'):
            self.prep.prepare(self.root / 'invalid-build', 'study')
        self.assertFalse((self.root / 'invalid-build').exists())

    def test_fit_limit_can_only_tighten_and_recovery_requires_opt_in(self):
        for options in [dict(fit_seconds=n) for n in (0, True, 4.5, 600)] + [dict(effective_updates=1)]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.prep.prepare(self.root / 'invalid', 'quick', **options)
        self.assertFalse((self.root / 'invalid').exists())
        self.prep.prepare(self.root / 'quick', 'quick')
        self.assertNotIn('recovery', json.loads((self.root / 'quick/design.json').read_bytes()))

    def test_long_panel_preserves_the_overlap_gate_and_short_default(self):
        c = self.corpus
        data = dict(a=hashlib.shake_256(b'a').digest(2048), b=hashlib.shake_256(b'b').digest(2048))
        records = [dict(split='test', name=name) for name in data]
        with patch.object(c, 'CASES', 2):
            self.assertEqual(c.panel(records, data, 'test', [])['data'].shape, (2, 129))
            panel = c.panel(records, data, 'test', [], length=512)
            self.assertEqual(panel['data'].shape, (2, 513))
            for key, row in zip(panel['ids'], panel['data'], strict=True):
                name, pos = key.split('@')
                self.assertEqual(row.tobytes(), data[name][int(pos):int(pos)+513])
            with self.assertRaisesRegex(ValueError, 'clean windows'):
                c.panel(records, data, 'test', [data['a']], length=512)

    def test_checkpoint_case_and_query_are_paired_with_stable_ties(self):
        t = self.torch
        baseline = t.tensor([[8., 9.], [1., 1.], [1., 1.]])
        candidate = t.tensor([[6., 8.], [4., 2.], [0., 6.]])
        ids = ['high', 'z', 'a']
        index, query, changes = self.diagnose.worst_case(ids, baseline, candidate)
        self.assertEqual((index, query), (2, 1))
        self.assertEqual(changes, [-1.5, 2, 2])
        for labels, scores in [(['a'] * 3, candidate), (ids, candidate[:2]), (ids, candidate * t.nan)]:
            with self.assertRaises(ValueError):
                self.diagnose.worst_case(labels, baseline, scores)

    def test_mask_intervention_reproduces_each_case_and_restores_the_model(self):
        torch = self.torch
        model = self.model.Decoder(self.cfg).eval()
        rows = torch.randint(256, (4, 129))
        base = self.diagnose.losses(model, rows)
        expected = base.mean(dim=1).tolist()
        result = self.context_probe.switch(model, rows, 32, expected)
        self.assertEqual(model.window, 0)
        self.assertEqual(result['prefix_max_error'], 0)
        model.window = 32
        altered = self.diagnose.losses(model, rows)
        actual = (altered - base)[:, 32:].mean(dim=1).tolist()
        self.assertEqual(actual, result['changes'])
        self.assertTrue(any(actual))
        reverse = self.context_probe.switch(model, rows, 32, altered.mean(dim=1).tolist())
        self.assertEqual(reverse['changes'], [-v for v in actual])
        expected[0] += 1
        with self.assertRaisesRegex(ValueError, 'reproduce'):
            self.context_probe.switch(model, rows, 32, expected)
        self.assertEqual(model.window, 32)
        with self.assertRaisesRegex(ValueError, 'beyond'):
            self.context_probe.switch(model, rows[:, :33], 32, expected)
        with patch.object(self.context_probe, 'losses', side_effect=[altered, altered + 1]):
            with self.assertRaisesRegex(ValueError, 'prefix'):
                self.context_probe.switch(model, rows, 32, altered.mean(dim=1).tolist())
        self.assertEqual(model.window, 32)

    def test_mask_probe_rejects_changed_validation_product(self):
        path = self.root / 'validation.npz'
        ids = [str(i) for i in range(32)]
        self.np.savez(path, ids=ids, data=self.np.zeros((32, 129), dtype='u1'))
        product = dict(current=True, scratch=False, adopted=False, commit='a' * 40, directory=self.root,
                       content_sha256=self.diagnose.integrity.tree_digest(self.root))
        cases, rows = self.context_probe.panel(product)
        self.assertEqual(cases, ids)
        self.assertEqual(tuple(rows.shape), (32, 129))
        self.np.savez(path, ids=ids, data=self.np.ones((32, 129), dtype='u1'))
        with self.assertRaises(OSError):
            self.context_probe.panel(product)

    def test_checkpoint_attention_obeys_both_document_and_local_boundaries(self):
        t = self.torch
        row = t.tensor([256, 45, 9, 256, 46, 47, 48, 49, 50])
        for window, start in [(0, 3), (2, 5)]:
            model = self.model.Decoder(dict(self.cfg, window=window))
            report = self.diagnose.case_probe(model, row, 6)
            self.assertEqual(set(report['blocks']), {'blocks.0', 'blocks.2'})
            for record in report['blocks'].values():
                weights = record['attention']['weights']
                self.assertEqual(weights[:start], [0] * start)
                self.assertEqual(weights[7:], [0])
                self.assertTrue(all(p > 0 for p in weights[start:7]))
                self.assertAlmostEqual(sum(weights), 1.)
                self.assertLess(record['max_value_error'], 1e-5)
            self.assertFalse(any(m._forward_hooks or m._forward_pre_hooks for m in model.modules()))

    def test_reject_wrong_checkpoint_and_modified_inputs_before_loading(self):
        from tuldok_project import integrity

        run = 'a' * 32
        with patch.dict(os.environ, TULDOK_RUN_ID=run):
            item = checkpoints.publish(self.root, 8, lambda f: f.write(b'original'), compatibility='fixture')
        product = dict(id=run, directory=str(self.root), current=True, scratch=False, adopted=False,
                       commit='1' * 40, content_sha256=integrity.tree_digest(self.root))
        self.diagnose.check_products([product])
        with patch.object(self.diagnose, 'Fit', side_effect=AssertionError('trainer reached')):
            for key, value in [('run', 'b' * 32), ('checkpoint', 'c' * 64)]:
                arm = dict(run=run, settings=self.cfg, checkpoint=item.identity)
                arm[key] = value
                with self.assertRaisesRegex(ValueError, 'Wrong checkpoint'):
                    self.diagnose.restore(arm, self.root, None, None)
        (self.root / item.path).write_bytes(b'modified')
        with self.assertRaisesRegex(ValueError, 'intact committed product'):
            self.diagnose.check_products([product])

    def test_pack_epoch_and_corruption(self):
        c, np = self.corpus, self.np
        documents = dict(a=b'abc', b=b'xyz', copy=b'abc')
        records = [dict(name=k, sha256=hashlib.sha256(v).hexdigest(), split='train') for k, v in documents.items()]
        with patch.object(c, 'PANELS', {}):
            result = c.pack(records, documents, self.root)
        self.assertEqual(result['train_documents'], 2)
        data = self.root / 'train.bin'
        pairs = np.fromfile(data, dtype='<u2').reshape(-1, 2).tolist()
        self.assertEqual(pairs, [[256, 97], [97, 98], [98, 99], [99, 257],
                                 [256, 120], [120, 121], [121, 122], [122, 257]])
        packed = self.train.Packed(data, dict(self.cfg, context=2))
        for epoch in range(3):
            self.assertEqual(sorted(packed.offset(4 * epoch + i) for i in range(4)), [0, 2, 4, 6])
        data.write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'Partial'):
            self.train.Packed(data, self.cfg)
        manifest = self.root / 'manifest.json'
        manifest.write_text('[]')
        with patch.object(c, 'collect', return_value=(records, documents)), self.assertRaisesRegex(ValueError, 'changed'):
            c.build(manifest, self.root / 'out')
        self.assertFalse((self.root / 'out').exists())

    def test_an_exact_64_byte_excerpt_at_every_alignment_is_rejected(self):
        data = bytes(range(129))
        for i in range(66):
            common = self.corpus.overlaps([data], [b'extra' + data[i:i + 64] + b'other'])
            self.assertTrue(common, i)
        self.assertFalse(self.corpus.overlaps([data], [b'a' * 1024]))

    def test_attention_against_direct_softmax_with_packed_boundaries(self):
        torch = self.torch
        torch.manual_seed(42)
        x = torch.tensor([[20, 21, 22, 256, 24, 25, 26], [256, 3, 256, 7, 8, 9, 10]])
        for window in [0, 2]:
            model = self.model.Decoder(dict(self.cfg, layers=1, window=window)).double().eval()
            block = model.blocks[0]
            with torch.no_grad():
                # Evaluate every query separately, slicing keys by hand without the model mask.
                got = model(x)
                for batch, row in enumerate(x):
                    start = 0
                    for index, token in enumerate(row):
                        if token == 256:
                            start = index
                        raw = model.token(row[start:index + 1]) + model.position.weight[:index + 1 - start]
                        q, k, v = block.qkv(block.norm(raw)).reshape(len(raw), 3, 3, 32).unbind(1)
                        scores = (k[-window:] * q[-1]).sum(-1) / (32 ** 0.5)
                        hidden = (scores.softmax(0).unsqueeze(-1) * v[-window:]).sum(0)
                        updated = raw[-1] + block.output(hidden.flatten())
                        expected = model.token.weight @ model.norm(updated + block.mlp(updated))
                        torch.testing.assert_close(got[batch, index], expected, atol=1e-12, rtol=1e-12)

    def test_count_and_cost(self):
        torch = self.torch
        from torch.nn.attention import sdpa_kernel, SDPBackend
        from torch.utils.flop_counter import FlopCounterMode
        with torch.device('meta'):
            ref = self.model.Decoder(self.prep.settings('reference'))
        self.assertEqual(sum(p.numel() for p in ref.parameters()), 50563072)
        for window in [0, 32]:
            for enabled in [False, True]:
                cfg = dict(self.cfg, window=window, recompute_blocks=enabled)
                model = self.model.Decoder(cfg)
                with sdpa_kernel(SDPBackend.MATH), FlopCounterMode(display=False) as counter:
                    model(torch.zeros((2, 128), dtype=torch.long)).sum().backward()
                ops = counter.get_flop_counts()['Global']
                observed = sum(ops.get(k, 0) for k in [torch.ops.aten.mm, torch.ops.aten.bmm, torch.ops.aten.addmm])
                self.assertEqual(observed, self.model.cost(cfg))
                if enabled:
                    self.assertGreater(observed, self.model.cost(self.cfg))

    def test_recompute_charges_one_more_block_forward_but_no_extra_head(self):
        root = self.root / 'efficient'
        self.prep.prepare(root, 'reference', recompute_blocks=True)
        cfg = json.loads((root / 'project/recipes/decoder.json').read_bytes())['run']['settings']
        design = json.loads((root / 'design.json').read_bytes())
        self.assertEqual(cfg, dict(self.prep.settings('reference'), recompute_blocks=True))
        block = 2 * 256 * (12 * 512 ** 2 + 2 * 512 * 128)
        expected = 80733536256 + 16 * block
        self.assertEqual(self.model.cost(cfg), expected)
        self.assertEqual(design['convention'], 'dense-decoder-recompute-v1')
        self.assertEqual(design['ceiling_flops'], str(48 * expected))
        self.assertEqual([arm['flops_per_step'] for arm in design['arms']], [str(expected)] * 2)
        for invalid in (1, 'false', None):
            with self.assertRaisesRegex(ValueError, 'recompute_blocks'):
                self.model.Decoder(dict(self.cfg, recompute_blocks=invalid))
            with self.assertRaisesRegex(ValueError, 'recompute_blocks'):
                self.prep.prepare(self.root / 'invalid', 'quick', recompute_blocks=invalid)
            self.assertFalse((self.root / 'invalid').exists())

    def test_recompute_replays_only_in_training_and_preserves_dropout_and_rng(self):
        torch = self.torch
        data = self.root / 'train.bin'
        self.np.random.default_rng(71).integers(0, 256, (8192, 2), dtype='<u2').tofile(data)
        for window in [0, 32]:
            for precision in ['bf16', 'fp32']:
                cfg = dict(self.cfg, window=window, precision=precision)
                standard = self.train.Fit(cfg, data)
                expected = [standard.update(None) for _ in range(3)]
                rng = torch.get_rng_state()
                fit = self.train.Fit(dict(cfg, recompute_blocks=True), data)
                calls = []
                block = fit.model.blocks[0]
                block.qkv.register_forward_hook(lambda *_: calls.append('qkv'))
                block.register_forward_hook(lambda *_: calls.append('output'))
                self.assertEqual([fit.update(None) for _ in range(3)], expected)
                self.assertTrue(torch.equal(rng, torch.get_rng_state()))
                self.assertEqual(calls, ['qkv', 'output', 'qkv'] * 3)
                for a, b in zip(standard.model.parameters(), fit.model.parameters(), strict=True):
                    self.assertTrue(torch.equal(a, b))
                    self.assertTrue(torch.equal(a.grad, b.grad))
                x, _, _ = fit.stream.fetch(3, 'cpu')
                calls.clear()
                fit.model.eval()(x).sum().backward()
                self.assertEqual(calls, ['qkv', 'output'])
                with torch.inference_mode():
                    self.assertTrue(torch.equal(fit.model(x), standard.model.eval()(x)))

    def test_reference_declares_one_training_thread_with_the_original_budget(self):
        root = self.root / 'reference'
        self.prep.prepare(root, 'reference')
        run = json.loads((root / 'project/recipes/decoder.json').read_bytes())['run']
        cfg = run['settings']
        self.assertEqual((cfg['threads'], cfg['steps'], cfg['save_every'], cfg['precision']), (1, 46, 24, 'fp32'))
        self.assertEqual(self.model.cost(cfg), 80733536256)
        self.assertEqual(run['resources']['cpu_threads'], 1)
        self.assertEqual(run['env'], dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'))
        evaluation = json.loads((root / 'project/benchmarks/validation.json').read_bytes())['run']
        self.assertEqual(evaluation['resources']['cpu_threads'], 4)
        self.assertEqual(self.prep.settings('study')['threads'], 4)

    def test_budget_charges_three_saves_but_retains_one_and_skips_the_terminal_update(self):
        data = self.root / 'train.bin'
        self.np.random.default_rng(71).integers(0, 256, (8192, 2), dtype='<u2').tofile(data)
        cfg = dict(self.cfg, save_every=4)
        output = self.root / 'measured'
        self.train.train(cfg, data, output)
        report = json.loads((output / 'fit.json').read_bytes())
        self.assertEqual([s['step'] for s in report['snapshots']], [4, 8, 12])
        last, = checkpoints.discover(output)
        self.assertEqual(last.step, 12)
        phase = report['window']['phases']['checkpoint']
        self.assertEqual((phase['count'], phase['offset'], phase['retained_bytes']), (3, 2, last.size))
        direct = self.root / 'direct'
        self.train.train(cfg, data, direct, bare=True)
        self.assertEqual((output / 'trace.jsonl').read_bytes(), (direct / 'trace.jsonl').read_bytes())

    def test_trace_checks_discarded_work_against_later_attempts(self):
        dirs = [self.root / name for name in ('parent', 'child', 'last')]
        for path in dirs:
            path.mkdir()
        rows = [json.dumps(dict(step=n, offsets=[n])).encode() + b'\n' for n in range(1, 5)]
        segments = [(path, 1) for path in dirs]
        for index, path in enumerate(dirs):
            (path / 'trace.jsonl').write_bytes(b''.join(rows[index:3]))
        self.assertEqual(len(self.verify.trace(segments)), 3)
        for changed in [rows[2].replace(b'[3]', b'[4]'), rows[2] + rows[3]]:
            (dirs[0] / 'trace.jsonl').write_bytes(rows[0] + rows[1] + changed)
            with self.assertRaises(ValueError):
                self.verify.trace(segments)

    def test_schedule_and_replay_require_every_fit_and_distinct_products(self):
        from safetensors.numpy import save_file
        arms = ('full', 'local')
        plan = dict(steps=1, training=dict(warmup_steps=0))
        report = dict(plans=dict.fromkeys(arms, plan), seeds=[17],
                      fits={f'span-{arm}-s17': dict(run=arm, window=dict(batch_size=1, context_length=128))
                            for arm in arms})
        paths = {arm: self.root / arm for arm in arms}
        for name, path in paths.items():
            path.mkdir()
            save_file({'w': self.np.array([0.5])}, path / 'model.safetensors')

        def write(arm, offset=0, lr=0.1):
            row = dict(step=1, offsets=[offset], lr=lr, loss=2, grad=1)
            (paths[arm] / 'trace.jsonl').write_text(json.dumps(row) + '\n')

        def check():
            return self.verify.paired_training(report, paths, {}, bytes(512), 128)

        for offset in (-1, 1, 128, 0.0, False):
            for arm in arms:
                write(arm, offset=offset)
            with self.assertRaisesRegex(ValueError, 'offset'):
                check()
        write('full')
        write('local', lr=0.2)
        with self.assertRaisesRegex(ValueError, 'learning rates'):
            check()
        write('local')
        training, _, sampling = check()
        first = dict(matrix='study', training=training, packed_sha256='packed', runs=list(range(7)),
                     validation={'a': 1}, test={'b': 2}, packed_pairs=128, sampling=sampling,
                     panel_sha256=dict(validation='v', test='t'))
        second = dict(first, runs=list(range(7, 14)))
        self.verify.check_replay(first, second)
        legacy = dict(first)
        del legacy['panel_sha256']
        with self.assertRaisesRegex(ValueError, 'Rerun'):
            self.verify.check_replay(legacy, second)
        for changed in [dict(panel_sha256=dict(validation='changed', test='t')), dict(packed_pairs=127),
                        dict(sampling={}), dict(runs=list(range(6, 13))), dict(runs=[]), dict(packed_sha256='other'),
                        dict(matrix='other'), dict(test={}), dict(validation={}), dict(training={})]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.verify.check_replay(first, dict(second, **changed))

    def test_sample_evidence_covers_new_epochs_and_excludes_unused_tail(self):
        cfg = dict(context=128, batch=2, seed=29)
        path = self.root / 'train.bin'
        raw = hashlib.shake_256(b'train').digest(4 * (128 * 3 + 7))
        path.write_bytes(raw)
        stream = self.train.Packed(path, cfg)
        expected = hashlib.sha256()
        rows = []
        for step in range(5):
            x, y, offsets = stream.fetch(step, 'cpu')
            expected.update(self.np.stack((x, y), axis=-1).astype('<u2').tobytes())
            rows.append(dict(step=step+1, offsets=offsets))
        result = self.verify.sample_evidence(rows, raw, **cfg)
        self.assertEqual(result['sampled_pairs_sha256'], expected.hexdigest())
        self.assertEqual(result['contexts'], 10)
        for bad in (raw[:-1], raw[:512]):
            with self.assertRaises(ValueError):
                self.verify.sample_evidence(rows, bad, **cfg)
        rows[-1]['offsets'] = rows[-1]['offsets'][:1]
        with self.assertRaisesRegex(ValueError, 'number of decoder offsets'):
            self.verify.sample_evidence(rows, raw, **cfg)

    def test_decoder_verification_checks_both_panel_links_and_the_dataset_product(self):
        from tuldok_project import integrity

        def inputs(split):
            return dict(data=dict(run_id='set', reference='datasets/python', output=split))

        fit = {'{recipe}': dict(run_id='fit', reference='recipes/full', output=None)}
        train, val, test = inputs('train'), inputs('validation') | fit, inputs('test') | fit
        check = self.verify.check_links
        check('set', 'full', 'fit', train, val, test)
        for wrong in [(train, test, val), (val, val, test), (train, val, inputs('test')),
                      (train, val, test | {'{recipe}': dict(fit['{recipe}'], run_id='other')})]:
            with self.assertRaises(ValueError):
                check('set', 'full', 'fit', *wrong)
        payload = {'train.bin': b'train', 'validation.npz': b'val', 'test.npz': b'test'}
        for name, raw in payload.items():
            (self.root / name).write_bytes(raw)
        data = dict(directory=str(self.root), content_sha256=integrity.tree_digest(self.root))
        self.assertEqual(self.verify.data_files(data), payload)
        (self.root / 'test.npz').write_bytes(b'edit')
        with self.assertRaises(OSError):
            self.verify.data_files(data)

    def test_next_byte_predictions_match_every_target_and_running_loss(self):
        from safetensors.torch import save_file
        from tuldok_project import case_inspection
        cfg = dict(self.cfg, context=512, window=128, layers=1, width=24)
        torch, np = self.torch, self.np
        model = self.model.Decoder(cfg).eval()
        weights = self.root / 'model.safetensors'
        save_file(model.state_dict(), str(weights), metadata=dict(settings=json.dumps(cfg)))
        ids = [f'unittest/example.py@{i}' for i in range(32)]
        rows = np.random.default_rng(17).integers(0, 256, (32, 513), dtype='u1')
        panel = self.root / 'validation.npz'
        np.savez(panel, ids=ids, data=rows)
        args = (panel, weights, 'subject', 'bench')
        self.evaluate.evaluate(*args, self.root)
        self.assertFalse((self.root / 'predictions.json').exists())
        dest = self.root / 'trace'

        def invoke(source, output):
            subprocess.run([sys.executable, EXAMPLE/'code/evaluate.py', source, weights,
                            'subject', 'bench', output], check=True)

        invoke(panel, dest)
        reserved = self.root / 'test.npz'
        reserved.write_bytes(panel.read_bytes())
        invoke(reserved, self.root / 'reserved')
        self.assertTrue((self.root / 'reserved/results.json').exists())
        self.assertFalse((self.root / 'reserved/predictions.json').exists())
        for name in ['sample.json', 'results.json']:
            self.assertEqual(json.loads((dest / name).read_bytes()), json.loads((self.root / name).read_bytes()))
        scores = json.loads((dest / 'results.json').read_bytes())['values']
        raw = (dest / 'predictions.json').read_bytes()
        self.assertLessEqual(len(raw), case_inspection.TRACE_BYTES)
        records = json.loads(raw)
        self.assertEqual(len(records), 32 * 512)
        with torch.inference_mode():
            for offset in range(0, 32, 4):
                x = torch.tensor(rows[offset:offset + 4], dtype=torch.long)
                logits = model(x[:, :-1]).double().numpy()
                for j, table in enumerate(logits):
                    i = offset+j
                    points = records[i*512:(i+1)*512]
                    targets = rows[i, 1:]
                    nll = np.logaddexp.reduce(table, axis=1) - table[np.arange(512), targets]
                    self.assertEqual([p['case'] for p in points], [ids[i]]*512)
                    self.assertEqual([p['step'] for p in points], list(range(1, 513)))
                    self.assertEqual([p['prediction'] for p in points], table.argmax(1).tolist())
                    self.assertEqual([p['target'] for p in points], targets.tolist())
                    np.testing.assert_allclose([p['byte_nll'] for p in points], nll, atol=1e-5, rtol=0)
                    np.testing.assert_allclose([p['nll'] for p in points], nll.cumsum()/np.arange(1, 513),
                                               atol=1e-5, rtol=0)
                    self.assertEqual(points[-1]['nll'], scores[i]['value'])
        trace, reason = case_inspection._trace(raw, ids[-1], 'nll', scores[-1]['value'])
        self.assertIsNone(reason)
        self.assertEqual(len(trace), 512)

    def test_verifier_scores_beyond_the_attention_window(self):
        from safetensors.torch import save_file
        cfg = dict(self.cfg, context=512, window=128, layers=1, width=24)
        model = self.model.Decoder(cfg)
        path = self.root / 'model.safetensors'
        save_file(model.state_dict(), str(path), metadata=dict(settings=json.dumps(cfg)))
        data = self.root / 'test.npz'
        rows = self.np.random.default_rng(5).integers(0, 256, (32, 513), dtype='u1')
        self.np.savez(data, ids=[str(i) for i in range(32)], data=rows)
        self.evaluate.evaluate(data, path, 'subject', 'bench', self.root)
        report = dict(fits={'subject': dict(run='train')}, runs={'subject': 'eval'})
        paths = dict(train=self.root, eval=self.root)
        with self.assertRaisesRegex(ValueError, '128 predictions'):
            self.verify.verify_panel(paths, {'test.npz': data.read_bytes()}, report, 'test', 128)
        item = self.verify.verify_panel(paths, {'test.npz': data.read_bytes()}, report, 'test', 512)['subject']
        self.assertAlmostEqual((item['first_128'] + 3 * item['remaining']) / 4, item['mean'], delta=1e-5)
        self.assertNotEqual(item['first_128'], item['remaining'])

    def test_trace_requires_all_retained_rows_and_ignores_only_torn_tail(self):
        first, last = self.root / 'first', self.root / 'last'
        first.mkdir()
        last.mkdir()
        (first / 'trace.jsonl').write_bytes(b'{"step":1}\n{"step":2}\n{"step":')
        segments = [(first, 1), (last, 1)]
        for tail in [b'', b'{"step":3}\n', b'{"step":2}', b'{"step":2}\n{"step":3}\n']:
            (last / 'trace.jsonl').write_bytes(tail)
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                self.verify.trace(segments)
        (last / 'trace.jsonl').write_bytes(b'{"step":2}\n')
        self.assertEqual(self.verify.trace(segments), [{'step': 1}, {'step': 2}])

    def test_corrupt_resume_cannot_reach_deserialization_or_confirmation(self):
        data = self.root / 'train.bin'
        self.np.random.default_rng(71).integers(0, 256, (8192, 2), dtype='<u2').tofile(data)
        key = self.train.compatibility(self.cfg, data)
        item = checkpoints.publish(self.root, 8, lambda stream: stream.write(b'original'), compatibility=key)
        (self.root/item.path).write_bytes(b'modified')
        resumed = self.root / 'resumed'
        with patch.object(checkpoints, '_can_overlap', return_value=True), patch.object(self.torch, 'load') as load:
            with self.assertRaisesRegex(checkpoints.CheckpointError, 'digest mismatch'):
                self.train.train(self.cfg, data, resumed, resume=(self.root, 8, item.identity))
            load.assert_not_called()
        self.assertFalse((resumed/'continuation.json').exists())
        self.assertFalse((resumed/'trace.jsonl').exists())

    def test_bf16_interruption_after_update_ten_resumes_from_eight(self):
        self.check_interruption(self.cfg)

    def test_recomputed_bf16_interruption_resumes_from_eight(self):
        self.check_interruption(dict(self.cfg, recompute_blocks=True, window=32))

    def check_interruption(self, cfg):
        data = self.root / 'train.bin'
        self.np.random.default_rng(71).integers(0, 256, (8192, 2), dtype='<u2').tofile(data)
        parent, resumed, control = [self.root / d for d in ('parent', 'resumed', 'control')]
        update = self.train.Fit.update

        def interrupted(fit, measurement):
            if fit.step == 10:
                raise RuntimeError('injected interruption')
            return update(fit, measurement)

        with patch.object(self.train.Fit, 'update', interrupted), self.assertRaisesRegex(RuntimeError, 'injected'):
            self.train.train(cfg, data, parent)
        item = checkpoints.inspect_checkpoint(parent, 8)
        selection = parent, 8, item.identity
        with self.assertRaisesRegex(checkpoints.CheckpointError, 'Incompatible'):
            self.train.train(dict(cfg, window=32 - cfg['window']), data, self.root / 'changed', resume=selection)
        with self.assertRaisesRegex(checkpoints.CheckpointError, 'Incompatible'):
            changed = dict(cfg, recompute_blocks=not cfg.get('recompute_blocks', False))
            self.train.train(changed, data, self.root / 'changed-mode', resume=selection)
        # Force the large-file path with this small BF16 fixture on single-core CI too.
        with patch.object(checkpoints, '_can_overlap', return_value=True):
            self.train.train(cfg, data, resumed, resume=selection)
        confirmation = json.loads((resumed / 'continuation.json').read_bytes())
        self.assertGreaterEqual(confirmation['construction_seconds'], 0)
        self.assertGreaterEqual(confirmation['restore_seconds'], 0)
        self.train.train(cfg, data, control)
        child = json.loads((resumed / 'fit.json').read_bytes())
        full = json.loads((control / 'fit.json').read_bytes())
        convention = 'dense-decoder-recompute-v1' if cfg.get('recompute_blocks') else 'dense-decoder-v1'
        for report, steps in [(full, 16), (child, 8)]:
            work = report['window']['training']
            self.assertEqual(work['convention'], convention)
            self.assertEqual(work['total_flops'], str(steps * self.model.cost(cfg)))
        self.assertEqual(child['window']['phases']['checkpoint']['offset'], 0)
        self.assertEqual(child['window']['phases']['checkpoint']['count'], 0)
        self.assertEqual(full['window']['phases']['checkpoint']['count'], 1)
        self.assertEqual(full['window']['phases']['checkpoint']['offset'], 2)
        self.assertEqual(json.loads((resumed / 'continuation.json').read_bytes())['parent_checkpoint'], item.identity)
        expected = (control / 'trace.jsonl').read_bytes().splitlines()
        self.assertEqual(len(expected), 16)
        self.assertEqual((parent / 'trace.jsonl').read_bytes().splitlines(), expected[:10])
        self.assertEqual((resumed / 'trace.jsonl').read_bytes().splitlines(), expected[8:])
        final = self.weights(control / 'model.safetensors')
        actual = self.weights(resumed / 'model.safetensors')
        self.assertEqual(actual.keys(), final.keys())
        for k, tensor in actual.items():
            self.assertTrue(self.torch.equal(final[k], tensor), k)


    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_managed_quick_matches_direct_and_reuses_all_fits(self):
        self.check_managed()

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_managed_recompute_matches_direct_and_replays_with_probes(self):
        self.check_managed('--recompute-blocks')

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable PostgreSQL cluster.')
    def test_managed_recovery_counts_scheduled_prefix_and_reuses_all_fits(self):
        self.check_managed(interrupt=True)

    def check_managed(self, *options, interrupt=False):
        from decoder_audit_check import check_managed_audit
        from paired_case_check import check_paired_cases
        from test_tuldok_project_builds import GIT, _writable

        root, project = self.root / 'study', self.root / 'study/project'
        home = self.root / 'products'
        self.addCleanup(_writable, home)
        environment = dict(TULDOK_PROJECT_HOME=str(home), TULDOK_SETTINGS=str(self.root / 'settings.json'),
                           CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(EXAMPLE.parents[1]))
        variables = patch.dict(os.environ, environment)
        variables.start()
        self.addCleanup(variables.stop)

        def command(*argv):
            result = subprocess.run(argv, capture_output=True, text=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
            return result.stdout

        def commit(subject):
            command(*GIT, '-C', root, 'add', 'project', 'design.json', 'code')
            command(*GIT, '-C', root, 'commit', '-qm', subject)

        def cli(action, *args):
            return command(sys.executable, '-m', 'tuldok_project', action, project, *args)

        flags = ['--effective-updates', '--fit-seconds', '180'] if interrupt else []
        command(sys.executable, EXAMPLE / 'prepare.py', root, *options, *flags)
        self.addCleanup(store.drop_project, json.loads((project / 'tuldok.json').read_bytes())['id'])
        if interrupt:
            trainer = root / 'code/train.py'
            point = '            if fit.step < fit.total and'
            source = trainer.read_text()
            self.assertEqual(source.count(point), 1)
            trainer.write_text(source.replace(point, """            if fit.step == 10 and not bare and not resume:
                if cfg['seed'] == 17 and not cfg['window']:
                    raise RuntimeError('Interrupt after the scheduled save.')
""" + point))
        command(*GIT, '-C', root, 'init', '-q')
        commit('Pin study.')
        cli('connect', 'python', sys.executable)
        design = json.loads((root / 'design.json').read_bytes())
        self.assertEqual(design['convention'], 'dense-decoder-recompute-v1' if options else 'dense-decoder-v1')
        preview = v1.matrix(project, design)
        self.assertEqual(preview['per_fit_flops'], design['ceiling_flops'])
        self.assertEqual(int(preview['training_flops']), 4 * int(design['ceiling_flops']))
        for arm in preview['plans'].values():
            self.assertEqual(arm['steps'], 14)
            self.assertEqual(arm['training']['convention'], design['convention'])
        v1.matrix(project, design, save=preview['review'])
        commit('Pair the seeds.')
        direct = self.root / 'direct'
        command(sys.executable, EXAMPLE / 'direct.py', root, direct)
        if interrupt:
            ref = 'recipes/span-full-s17'
            failed = subprocess.run([sys.executable, '-m', 'tuldok_project', 'build', project, ref, '--yes'],
                                    capture_output=True, timeout=180)
            self.assertNotEqual(failed.returncode, 0)
            parent = next(r for r in json.loads(cli('runs', '--json')) if r['reference'] == ref)
            detail = json.loads(cli('run', parent['id'], '--json'))
            self.assertEqual(detail['state'], 'failed')
            checkpoint, = detail['recovery']['checkpoints']
            self.assertEqual(checkpoint['step'], 8)
            review = self.root / 'review.json'
            cli('plan', ref, '--continue-from', parent['id'], '8', checkpoint['identity'], '--save-review', review)
            cli('build', '--review', review, '--yes')
        for stage, builds in [('validation', 4 if interrupt else 6), ('final', 1)]:
            if stage == 'final':
                cli('save')
                commit('Record validation.')
                choice = v1.matrix(project, design, finalist='local')
                v1.matrix(project, design, finalist='local', save=choice['review'])
                commit('Freeze the test pair.')
            target = 'benchmarks/span-' + stage
            plan = json.loads(cli('plan', target, '--json'))
            self.assertEqual((plan['counts']['build'], plan['gpu_steps']), (builds, 0))
            cli('build', target, '--yes')
            self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
            if interrupt:
                result = v1.matrix(project, design, finalist='local' if stage == 'final' else None, report=True)
                fit = result['fits']['span-full-s17']
                self.assertTrue(result['complete'])
                self.assertEqual(fit['window']['steps'], 8)
                self.assertEqual(fit['window']['phases']['checkpoint']['offset'], 0)
                self.assertEqual(fit['recovery']['steps'], 14)
                self.assertEqual(fit['recovery']['logged_step_gap'], 2)
                self.assertEqual(fit['recovery']['training']['total_flops'], design['ceiling_flops'])
                if stage == 'final':
                    self.assertEqual(result['validation']['fits'], result['fits'])
                continue
            check_paired_cases(self, cli, design, target)
            if stage == 'validation':
                check_managed_audit(self, root, cli, commit, command)
                original = cli('runs', '--json')
                if not options:
                    probe = command(sys.executable, EXAMPLE / 'context_probe.py', root)
                    self.assertEqual(probe, command(sys.executable, EXAMPLE / 'context_probe.py', root))
                    checks = json.loads(probe)
                    self.assertEqual(checks['window'], 32)
                    self.assertEqual(len(checks['cases']), 32)
                    self.assertEqual(set(checks['arms']), {'full', 'local'})
                    for arm in checks['arms'].values():
                        self.assertEqual(len(arm['fits']), 2)
                        self.assertTrue(all(len(f['changes']) == 32 for f in arm['fits']))
                    self.assertEqual(cli('runs', '--json'), original)
                report = json.loads(command(sys.executable, EXAMPLE / 'diagnose.py', root))
                self.assertEqual(cli('runs', '--json'), original)
                self.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
                self.assertEqual(len(report['products']), 5)
                self.assertEqual(len(report['cases']), 32)
                for arm, record in report['arms'].items():
                    self.assertEqual(record['step'], 8)
                    self.assertEqual(record['replay']['step'], 9)
                    suffix = record['replay']['suffix']
                    self.assertEqual(suffix, dict(additional_updates=7, final_tensors=28, final_parameters=370176))
                    for block in record['last_query']['blocks'].values():
                        self.assertEqual(block['attention']['allowed'], 128 if arm == 'full' else 32)
        raw = command(sys.executable, EXAMPLE / 'verify.py', root, '--direct', direct / 'fit', '--weights')
        report = json.loads(raw)
        self.assertTrue(report['weights']['coverage']['complete'])
        self.assertEqual(report['weights']['total']['parameters'], 370176)
        self.assertGreater(report['weights']['total']['difference_norm'], 0)
        self.assertEqual(report['control']['byte_identical'], 28)
        self.assertEqual(set(report['panel_sha256']), {'validation', 'test'})
        self.assertEqual(set(report['sampling']), set(report['training']))
        for seed in (17, 29):
            sampler = report['sampling'][f'span-full-s{seed}']
            self.assertEqual(sampler, report['sampling'][f'span-local-s{seed}'])
            self.assertEqual(sampler['contexts'], 32)
        for stage in ('validation', 'test'):
            self.assertEqual(len(report[stage]), 4)
            for scores in report[stage].values():
                self.assertEqual(scores['rows'], 32)
                self.assertLessEqual(scores['max_error'], 1e-5)
