"""Counterbalanced research workflow checks without physical GPU access."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import benchmark_gpu_iteration as gpu
from scripts import benchmark_image_edits as edits


def trial(engine):
    times = []
    for event in gpu.TASKS:
        stages = ['data', 'fit', 'evaluate'] if event == 'first' else ['evaluate'] if event == 'evaluator' else []
        seconds = {'direct': 0.8, 'dvc': 1.0, 'tuldok': 0.85}[engine]
        if engine == 'direct' and not stages:
            seconds = None
        times.append(dict(task=event, stages=stages, seconds=seconds))
    report = dict(policy=gpu.POLICY, samples=100, peak_compute_bytes=780 << 20, peak_background_bytes=50 << 20,
                  min_free_bytes=21000 << 20, stop=None)
    fit = dict(parameters=18181, timed_windows=159936, seconds=50.0, save_seconds=0.5)
    return dict(engine=engine, requests=times, fit=fit, gpu=report, identity={'trace': 'reference'})


class Comparisons(unittest.TestCase):
    def setUp(self):
        self.rows = [trial(e) for e in gpu.ORDER]

    def test_decoder_requires_all_tokens_and_previous_training_identity(self):
        reference = gpu.decoder_reference()
        panel = dict(rows=32, generated=32, predictions=512, max_error=0.000001, mean=1.2)
        item = trial('tuldok')
        item.update(fit=dict(parameters=50759680, timed_tokens=4094 * 8 * 512, seconds=200, save_seconds=7),
                    identity=dict(reference, packed=reference['data'], observations=32, validation=panel))
        gpu.check(item, gpu.DECODER)
        for field in ('updates', 'schedule', 'weights', 'checkpoint', 'trace', 'packed', 'observations'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                gpu.check(dict(item, identity=item['identity'] | {field: None}), gpu.DECODER)
        for flaw in (dict(generated=31), dict(rows=31), dict(predictions=128),
                     dict(max_error=0.00002), dict(mean=float('nan'))):
            with self.subTest(flaw=flaw), self.assertRaises(ValueError):
                gpu.check(dict(item, identity=dict(item['identity'], validation=panel | flaw)), gpu.DECODER)
        item['fit']['timed_tokens'] = 4096 * 8 * 512
        with self.assertRaises(ValueError):
            gpu.check(item, gpu.DECODER)

    def test_decoder_markers_keep_checkpoint_inputs_intact(self):
        with tempfile.TemporaryDirectory() as root:
            template = Path(root) / 'template'
            code, project = template / 'code', template / 'project'
            code.mkdir(parents=True)
            for kind in ('datasets', 'recipes', 'benchmarks'):
                (project / kind).mkdir(parents=True)
            gpu.b1.write(template / 'design.json',
                         dict(recipe='recipes/decoder', metric='nll', argument='{recipe}/model.safetensors'))
            for ref, name in [('datasets/data', 'corpus'), ('recipes/decoder', 'train'),
                              (gpu.b1.TARGET, 'evaluate')]:
                source = name + '.py'
                (code / source).write_text(gpu.b1.START + '\n    pass\n')
                run = dict(command=['python', source], sources=[source], outputs={},
                           settings=dict(device='cuda', seed=17), inputs={'data': {'from': 'datasets/data'}})
                gpu.b1.write(project / (ref + '.json'), dict(run=run))
            _, jobs, _, _ = gpu.b1.instrument(template, 'cuda', preserve_training=True)
            for stage, name, ref in [('data', 'corpus', 'datasets/data'), ('fit', 'train', 'recipes/decoder')]:
                job = jobs[stage]
                self.assertEqual(job, gpu.b1.read(project / (ref + '.json'))['run'])
                self.assertIn(job['command'][1], job['sources'])
                self.assertEqual(job['command'][2], name + '.py')
                self.assertIn(gpu.b1.MARK + stage, (code / job['command'][1]).read_text())
                self.assertEqual((code / job['command'][2]).read_text(), gpu.b1.START + '\n    pass\n')

    def test_followup_alternates_order_and_refuses_unplanned_work(self):
        orders = [row for project in (3, 5, 7) for row in edits.schedule(project)]
        self.assertEqual([k for k, _ in orders], [2, 2, 4, 4, 8, 8] * 3)
        for i, (left, right) in enumerate(zip(orders[::2], orders[1::2], strict=True)):
            self.assertEqual(left[1], 'fixed' if i % 2 else 'original')
            self.assertNotEqual(left[1], right[1])
        target = gpu.b1.TARGET
        plan = dict(buildable=True, gpu_steps=0, steps=[dict(reference=target, action='build')])
        edits.plan_check(plan, [target])
        for change in [dict(gpu_steps=1), dict(buildable=False), dict(steps=[]),
                       dict(steps=plan['steps'] + [dict(reference='recipes/flow', action='build')])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                edits.plan_check(plan | change, [target])

    def test_each_position_once_and_direct_has_no_automatic_checks(self):
        for position in range(3):
            self.assertCountEqual(gpu.ORDER[position::3], ['dvc', 'direct', 'tuldok'])
        result = gpu.summary(self.rows)
        self.assertTrue(result['timings']['note']['win'])
        self.assertNotIn('direct', result['timings']['unchanged']['seconds'])
        self.assertFalse(result['timings']['evaluator']['win'])

    def test_recorded_series_recalculates_and_matches_the_original_study(self):
        published = gpu.b1.read(gpu.REFERENCE.with_name('b7-transport.json'))
        self.assertEqual(gpu.summary(published['trials']), published['summary'])
        first = published['trials'][0]['identity']
        expected = gpu.b1.read(gpu.REFERENCE)['recovery']['identity']
        self.assertEqual({key: first[key] for key in expected}, expected)
        self.assertEqual(first['observations'], 72)

    def test_recompute_full_decoder_comparison_and_check_the_published_panel(self):
        result = gpu.b1.read(gpu.REFERENCE.with_name('b9-decoder.json'))
        self.assertEqual(gpu.summary(result['trials'], gpu.DECODER), result['summary'])
        for trial in result['trials']:
            identity = trial['identity']
            for key in ('recipe', 'data', 'scores', 'artifacts', 'rankings', 'sources'):
                self.assertRegex(identity[key], r'^[0-9a-f]{64}$')
            for key in ('values_sha256', 'completion_sha256'):
                self.assertRegex(identity['validation'][key], r'^[0-9a-f]{64}$')
            self.assertGreater(trial['requests'][0]['seconds'], trial['fit']['seconds'])
            self.assertLessEqual(trial['fit']['save_seconds'], trial['fit']['seconds'])
            self.assertEqual(trial['setup_seconds'] == 0, trial['engine'] == 'direct')

    def test_published_image_results_recompute_and_retain_paired_order(self):
        result = gpu.b1.read(gpu.REFERENCE.with_name('b8-images.json'))
        self.assertEqual(gpu.summary(result['trials'], gpu.IMAGES), result['summary'])
        self.assertEqual(result['controllers'], edits.REVISIONS)
        identity = result['trials'][0]['identity']
        for key in ('checkpoint', 'recipe', 'data', 'scores', 'artifacts', 'rankings', 'sources'):
            self.assertRegex(identity[key], r'^[0-9a-f]{64}$')
        requests = [(row['project'], row['labels'], row['controller']) for row in result['edits']]
        self.assertEqual(requests, [(project, *pair) for project in (3, 5, 7) for pair in edits.schedule(project)])
        for row in result['edits']:
            self.assertTrue(0 < row['command'] < row['wall'] < 600)

    def test_medians_across_trials_and_individual_misses(self):
        self.rows[2]['fit']['seconds'] = 60
        result = gpu.summary(self.rows)
        self.assertTrue(result['passed'])
        self.assertEqual(result['below_target'], [1])
        self.rows[4]['fit']['seconds'] = 61
        self.assertFalse(gpu.summary(self.rows)['passed'])

    def test_image_study_uses_full_post_warmup_work_and_reference_panel(self):
        reference = gpu.image_reference()
        for row in self.rows:
            row['fit'] = dict(parameters=24856336, timed_images=5119488, seconds=200, save_seconds=6)
            row['identity'] = dict(reference, observations=70)
        result = gpu.summary(self.rows, gpu.IMAGES)
        self.assertEqual(result['images_per_second']['direct'], [5119488 / 200] * 3)
        self.assertNotIn('windows_per_second', result)
        for key, bad in [('parameters', 18181), ('timed_images', 5120000), ('seconds', 421)]:
            with self.subTest(key=key), patch.dict(self.rows[1]['fit'], {key: bad}), self.assertRaises(ValueError):
                gpu.summary(self.rows, gpu.IMAGES)
        for key in ('raw', 'ema', 'schedule_sha256', 'validation', 'observations', 'trace'):
            with self.subTest(key=key), patch.dict(self.rows[0]['identity'], {key: None}), self.assertRaises(ValueError):
                gpu.check(self.rows[0], gpu.IMAGES)

    def test_reject_one_changed_result_or_incomplete_series(self):
        self.rows[8]['identity']['trace'] = 'different'
        for bad in (self.rows, self.rows[:-1], self.rows[::-1]):
            with self.assertRaises(ValueError):
                gpu.summary(bad)

    def test_reject_unsafe_or_incomplete_fit(self):
        for key, value in [('samples', 0), ('peak_compute_bytes', 7000 << 20), ('stop', 'driver'),
                           ('min_free_bytes', 100), ('peak_background_bytes', 150 << 20)]:
            item = trial('tuldok')
            item['gpu'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                gpu.check(item)
        item = trial('direct')
        item['fit']['timed_windows'] += 1
        with self.assertRaises(ValueError):
            gpu.check(item)

    def test_reject_retraining_or_misleading_timings(self):
        for field, value in [('stages', ['fit']), ('seconds', float('nan')), ('seconds', None)]:
            item = trial('tuldok')
            item['requests'][1][field] = value
            with self.subTest(key=field), self.assertRaises(ValueError):
                gpu.check(item)

    def test_device_visibility_and_policy_gate_before_setup(self):
        with tempfile.TemporaryDirectory() as root, patch.object(gpu, 'prepare') as prepare:
            for device, limit in [('', '6144'), ('0', '6145')]:
                with patch.dict(os.environ, CUDA_VISIBLE_DEVICES=device, TULDOK_GPU_LIMIT_MIB=limit,
                                TULDOK_GPU_RESERVE_MIB='8192', TULDOK_GPU_BACKGROUND_MIB='128'):
                    with self.assertRaises(ValueError):
                        gpu.run(Path(root), None, None, 1)
            prepare.assert_not_called()
