"""The CPU diagnosis must measure real saves and reject invalid or unbalanced observations."""
import copy
from importlib import metadata
import json
import os
from pathlib import Path
from statistics import median
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import benchmark_decoder as study, benchmark_recovery, profile_decoder
from scripts import benchmark_decoder_recompute as recomputation
from scripts import benchmark_publication, benchmark_staging
from scripts import check_decoder_recovery as checker


class RecoveryEvidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.schedule = benchmark_recovery.Schedule(2, 3, 4)
        rows = [dict(step=i, offsets=[i], loss=1/i, lr=0.1, grad=1) for i in range(1, 5)]
        self.control, self.resumed = {}, {}
        for label, runs in [('base', self.control), ('child', self.resumed)]:
            path = root / label
            path.mkdir()
            for ref in (checker.DATA, checker.FIT, checker.EVAL):
                runs[ref] = dict(id=label + ref.split('/')[1], reference=ref, state='succeeded', scratch=False,
                                 product=dict(current=True, directory=str(path)))
            data = dict(run_id=runs[checker.DATA]['id'])
            runs[checker.FIT].update(inputs={'data': dict(data, output='train')}, settings='{"batch":1,"steps":2}',
                                     definition='same')
            runs[checker.EVAL]['inputs'] = {'data': dict(data, output='validation'),
                                            '{recipe}': dict(run_id=runs[checker.FIT]['id'])}
            for file in ('train.bin', 'validation.npz', 'test.npz', 'model.safetensors'):
                (path / file).write_bytes(b'fixture')
            study.b1.write(path / 'sample.json', dict(seed=23, hex='ab' * 15))
            study.b1.write(path / 'results.json', dict(values=[dict(case=i, metric='nll', value=i) for i in range(32)]))
            study.b1.write(path / 'fit.json', dict(start_step=2 if label == 'child' else 0))
        child = self.resumed[checker.FIT]
        self.resumed['parent'] = dict(child, id='parent', directory=str(root), state='cancelled', product=None)
        for name, sequence in [('base', rows), ('child', rows[2:]), ('output', rows[:3])]:
            path = root / name
            path.mkdir(exist_ok=True)
            (path / 'trace.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in sequence))
            if name != 'child':
                with patch.dict(os.environ, TULDOK_RUN_ID='parent' if name == 'output' else 'basedecoder'):
                    saved = checker.checkpoints.publish(path, 2, lambda stream: stream.write(b'state'), compatibility='v1')
        child.update(continuation=dict(identity=saved.identity, step=2, run='parent'),
                     restoration=dict(status='confirmed', logged_step_gap=1, last_logged_step=3, checkpoint_bytes=5))
        self.root = root

    def test_only_the_actual_continued_fit_and_linked_validation_qualify(self):
        with patch.object(study.b1, 'tensors', study.b1.file_digest):
            result = checker.compare(self.control, self.resumed, self.schedule)
            self.assertEqual(result['updates']['repeated'], 1)
            fit = self.resumed[checker.FIT]
            for mapping, edits in [(fit, dict(state='failed')), (fit['product'], dict(current=False)),
                                   (fit['inputs']['data'], dict(output='test')),
                                   (fit['continuation'], dict(run='other')), (fit['restoration'], dict(status='unknown')),
                                   (self.resumed[checker.EVAL]['inputs']['{recipe}'], dict(run_id='other'))]:
                with patch.dict(mapping, edits), self.assertRaises(ValueError):
                    checker.compare(self.control, self.resumed, self.schedule)
            for filename in ('train.bin', 'model.safetensors', 'sample.json'):
                target = self.root / 'child' / filename
                original = target.read_bytes()
                target.write_bytes(original + b' ')
                with self.assertRaises(ValueError):
                    checker.compare(self.control, self.resumed, self.schedule)
                target.write_bytes(original)


class Diagnostics(unittest.TestCase):
    def test_study_recovery_requires_the_declared_overlap_and_full_trace(self):
        schedule = benchmark_recovery.Schedule(checkpoint=64, cancel_after=68, total=128)
        rows = [dict(step=i, offsets=list(range(i, i + 8)), loss=1 / i, lr=0.001, grad=0.5)
                for i in range(1, 129)]
        check = benchmark_recovery.verify_trace
        result = check(rows, rows[:72], rows[64:], schedule=schedule)
        self.assertEqual((result['repeated'], result['continued']), (8, 64))
        self.assertEqual(result['combined'], study.b1.digest(rows))
        for prefix, suffix in [(rows[:67], rows[64:]), (rows[:72], rows[65:]), (rows[:72], rows[64:-1])]:
            with self.assertRaises(ValueError):
                check(rows, prefix, suffix, schedule=schedule)
        for field in ('offsets', 'loss', 'grad', 'lr'):
            changed = copy.deepcopy(rows)
            changed[64][field] = [] if field == 'offsets' else 0
            with self.assertRaises(ValueError):
                check(rows, rows[:72], changed[64:], schedule=schedule)
        for values in [(0, 68, 128), (64, 64, 128), (64, 128, 128), (64, 68.5, 128)]:
            with self.assertRaises(ValueError):
                benchmark_recovery.Schedule(*values)

    def test_recovery_checks_both_passes_over_the_repeated_updates(self):
        control = [dict(step=i, offsets=[i], loss=1 / i) for i in range(1, 49)]
        before, after = control[:27], control[24:]
        report = benchmark_recovery.verify_trace(control, before, after)
        self.assertEqual(report['repeated'], 3)
        self.assertEqual(report['overlap'], study.b1.digest(control[24:27]))
        self.assertEqual(report['combined'], study.b1.digest(control))
        changed = dict(control[24], offsets=[26])
        for prefix, suffix in [(before[:24] + [changed] + before[25:], after),
                               (before, [changed] + after[1:]), (before[:25], after),
                               (before, after[1:]), (before, after[:-1]), (control, after)]:
            with self.assertRaises(ValueError):
                benchmark_recovery.verify_trace(control, prefix, suffix)

    def test_counters_use_different_units_and_unavailable_is_not_zero(self):
        start = dict(wall=1, process=2, runtime=3, waiting=4, cpu=5, io=6)
        end = dict(wall=1_000_000_001, process=700_000_002, runtime=600_000_003,
                   waiting=10_000_004, cpu=100_005, io=20_006)
        result = profile_decoder.difference(start, end)
        self.assertEqual(result, dict(wall=1, process=0.7, runtime=0.6, waiting=0.01, cpu=0.1, io=0.02))
        for unavailable in [dict(runtime=3), dict(runtime=None, waiting=None)]:
            unknown = profile_decoder.difference(start, dict(end, **unavailable))
            self.assertIsNone(unknown['runtime'])
            self.assertIsNone(unknown['waiting'])
        with self.assertRaisesRegex(ValueError, 'backwards'):
            profile_decoder.difference(start, dict(end, io=0))

    def test_busy_host_timeout_never_returns_a_quiet_start(self):
        readings = dict(cpu=dict(avg10=0.1), io=dict(avg10=1.0))
        with patch.object(profile_decoder, 'pressure', return_value=readings), \
                patch.object(study.time, 'monotonic', side_effect=[1, 181]), \
                self.assertRaisesRegex(RuntimeError, 'busy'):
            study.quiet_start()

    def test_gate_distinguishes_pressure_from_missing_checkpoint_work(self):
        phases = {name: dict(seconds=0.1, count=count) for name, count in
                  [('update', 46), ('serialize', 1), ('sync', 5), ('hash', 1)]}
        fit = dict(peak_rss_kib=4 * 1024**2, updates=48, seconds=10)
        host = dict(affinity=[4], phases=phases, window=dict(wall=10, process=9, cpu=0.5, io=0, waiting=None))
        self.assertEqual(study.assess(host, fit, 'tuldok', 4), [])
        host['window'].update(cpu=0.6, io=3, waiting=1)
        fit['peak_rss_kib'] += 1
        self.assertEqual(study.assess(host, fit, 'tuldok', 4),
                         ['trainer RSS above 4 GiB', 'cpu above 5%', 'io above 5%', 'waiting above 5%'])
        with self.assertRaisesRegex(ValueError, 'affinity'):
            study.assess(host, fit, 'tuldok', 5)
        for key in phases:
            damaged = copy.deepcopy(host)
            damaged['phases'][key]['count'] = 0
            with self.subTest(key=key), self.assertRaises(ValueError):
                study.assess(damaged, fit, 'tuldok', 4)

    def test_round_and_median_failures_remain_separate(self):
        rows = []
        for index in range(3):
            rates = dict(direct=100, dvc=[30, 90, 110][index], tuldok=[89.99, 88, 100][index])
            for name in study.b1.order(index):
                rows.append(dict(round=index + 1, engine=name, training=dict(rate=rates[name]), flags=[]))
        result = study.summary(rows)
        self.assertEqual(result['flags'], ['tuldok median below 90% of direct'])
        self.assertEqual(result['below_floor_by_round'], [['dvc', 'tuldok'], ['tuldok'], []])
        for incomplete in [rows[:-1], rows[:3] * 3, list(reversed(rows))]:
            with self.assertRaises(ValueError):
                study.summary(incomplete)


class Evidence(unittest.TestCase):
    def test_cpu_runner_is_pinned_across_the_shared_gpu_refactor(self):
        original = study.b1.read(study.REFERENCE)
        self.assertIn(study.verified_runner(original), (study.SHARED_RUNNER, study.DECODER_GPU_RUNNER))
        for runner in (original['script'], study.SHARED_RUNNER, study.DECODER_GPU_RUNNER):
            with patch.object(study.b1, 'file_digest', return_value=runner):
                self.assertEqual(study.verified_runner(original), runner)
        with patch.object(study.b1, 'file_digest', return_value='0' * 64), self.assertRaises(ValueError):
            study.verified_runner(original)

    def test_bundled_decoder_helpers_match_qualified_sources_without_training_packages(self):
        # The lightweight test environment may lack torch or use another CPython corpus.
        def evidence(name):
            inventory = study.b1.read(study.REFERENCE.with_name(f'{name}-sources.json'))
            report = study.b1.read(study.REFERENCE.with_name(f'{name}-decoder.json'))
            self.assertEqual(study.b1.digest(inventory), report['sources'], name)
            return inventory, report

        # R39 changed the trainer and has a separate continuation check below.
        revisions = [
            ('b48-joint', 'g39', ['code/tuldok_log/memory.py']),
            ('r39', 'r43', ['code/tuldok_log/checkpoints.py']),
            ('r43', 'r58', ['code/tuldok_log/checkpoints.py']),
            ('r58', 'g44', ['code/tuldok_log/memory.py']),
            ('g44', 'l4', ['code/evaluate.py']),
            ('l4', 'g50', ['code/tuldok_log/__init__.py', 'code/tuldok_log/work.py']),
            ('l4', 'g52', ['code/train.py', 'code/tuldok_log/__init__.py']),
            ('g52', 'g50-g52', ['code/tuldok_log/__init__.py', 'code/tuldok_log/work.py']),
            ('g50', 'g50-g52', ['code/train.py', 'code/tuldok_log/__init__.py']),
            ('g52', 'r63', ['code/tuldok_log/checkpoints.py']),
            ('g50-g52', 'r63-joint', ['code/tuldok_log/checkpoints.py']),
            ('r63', 'r63-joint', ['code/tuldok_log/__init__.py', 'code/tuldok_log/work.py']),
        ]
        for old, new, changed in revisions:
            with self.subTest(before=old, after=new):
                prior, before = evidence(old)
                current, after = evidence(new)
                self.assertEqual(prior.keys(), current.keys())
                self.assertCountEqual([k for k in prior if prior[k] != current[k]], changed)
                for field in ('settings', 'packages', 'storage', 'profile', 'runner', 'harness'):
                    self.assertEqual(before[field], after[field], field)
                for mode in ('standard', 'recompute'):
                    expected = before[mode]
                    if 'code/train.py' in changed:
                        # The compatibility key includes the trainer source.
                        self.assertNotEqual(expected['checkpoint'], after[mode]['checkpoint'])
                        expected = dict(expected, checkpoint=after[mode]['checkpoint'])
                    self.assertEqual(expected, after[mode])

        latest, _ = evidence('r63-joint')
        bundled = {k: v for k, v in latest.items() if k.startswith('code/tuldok_log/')}
        root = study.b1.ROOT / 'tuldok_log'
        current = {f'code/tuldok_log/{p.name}': study.b1.file_digest(p)
                   for p in root.glob('*.py') if p.name != 'probes.py'}
        self.assertEqual(current, bundled)

    def test_late_stop_qualification_preserves_the_reference_training_run(self):
        inventory = study.b1.read(study.REFERENCE.with_name('r39-sources.json'))
        prior = study.b1.read(study.REFERENCE.with_name('g39-sources.json'))
        report = study.b1.read(study.REFERENCE.with_name('r39-decoder.json'))
        self.assertEqual(study.b1.digest(inventory), report['sources'])
        self.assertEqual(inventory.keys(), prior.keys())
        self.assertEqual([k for k in prior if prior[k] != inventory[k]], ['code/train.py'])
        stops = study.b1.read(study.REFERENCE.with_name('r39-continuation.json'))
        previous = study.b1.read(study.REFERENCE.with_name('g39-decoder.json'))
        for key, step, reference in [('previous', 25, previous), ('corrected', 24, report)]:
            row = stops[key]
            self.assertLess(0, row['times']['bytes_before'])
            self.assertLess(row['times']['bytes_before'], row['times']['bytes_after'])
            self.assertLess(row['times']['bytes_after'], row['times']['checkpoint_bytes'])
            self.assertEqual(row['times']['saved'], step)
            self.assertEqual(row['effective']['attempts'][1]['restored_step'], step)
            self.assertEqual(row['effective']['logged_step_gap'], 0)
            observed = dict(row['direct'], **row['validation'])
            self.assertEqual(observed.pop('cases'), reference['trials'][0]['ranking'])
            self.assertEqual(observed, reference['standard'])

    def test_live_decoder_estimates_start_at_the_restored_attempt(self):
        report = study.b1.read(study.REFERENCE.with_name('g52-continuation.json'))
        reference = study.b1.read(study.REFERENCE.with_name('g52-decoder.json'))
        times = report['times']
        self.assertTrue(0 < times['bytes_before'] <= times['bytes_after'] < times['checkpoint_bytes'])
        self.assertEqual(times['saved'], 24)
        self.assertEqual(report['effective']['logged_step_gap'], 0)
        parent, child = report['effective']['attempts']
        self.assertEqual(child['restored_step'], 24)
        observed = dict(report['direct'], **report['validation'])
        self.assertEqual(observed.pop('cases'), reference['trials'][0]['ranking'])
        self.assertEqual(observed, reference['standard'])

        clocks = report['observation']
        stop, finish = clocks['terminal']
        for row, attempt, step, state in [(stop, parent, 24, 'cancelled'), (finish, child, 48, 'succeeded')]:
            self.assertEqual(row['run']['id'], attempt['run'])
            self.assertEqual(row['run']['state'], state)
            self.assertEqual(row['last_step'], step)
            self.assertIsNone(row['pace']['remaining_seconds'])
        for start, row in zip((30, 36, 42), clocks['readings'], strict=True):
            self.assertEqual(row['run']['id'], child['run'])
            self.assertEqual(row['run']['state'], 'running')
            step, pace = row['last_step'], row['pace']
            self.assertTrue(start <= step < start + 6)
            self.assertEqual(row['lines'], step - 24)
            self.assertEqual((pace['from_step'], pace['final_step'], pace['intervals']), (25, 48, step - 25))
            rate = (row['last_time'] - clocks['first_time']) / (step - 25)
            self.assertAlmostEqual(pace['remaining_seconds'], (48 - step) * rate)
            self.assertIsNone(pace['average_remaining_seconds'])
            self.assertLess(row['last_time'], finish['last_time'])

    def test_offline_diagnostics_preserve_training_sources(self):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                self.skipTest('Use the CPU decoder environment.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError:
            self.skipTest('Use the CPU decoder environment.')
        with tempfile.TemporaryDirectory() as temp:
            root, *_ = study.b1.prepare(Path(temp), 'byte-decoder', 'reference', None)
            sources = {str(p.relative_to(root)): study.b1.file_digest(p)
                       for p in (root / 'code').rglob('*') if p.is_file()}
        self.assertNotIn('code/tuldok_log/probes.py', sources)
        # Other CPython distributions can have different standard library sources.
        if sources['code/manifest.json'] == '0d5d9a0bdbe59f255ab48e25f22063e379a1ab3aa299fb3d56d121a346844a60':
            self.assertEqual(sources, study.b1.read(study.REFERENCE.with_name('r63-joint-sources.json')))
            previous = study.b1.read(study.REFERENCE.with_name('g50-g52-sources.json'))
            sources['code/tuldok_log/checkpoints.py'] = previous['code/tuldok_log/checkpoints.py']
            self.assertEqual(sources, previous)
            previous = study.b1.read(study.REFERENCE.with_name('l4-sources.json'))
            for name in ['code/train.py', 'code/tuldok_log/__init__.py', 'code/tuldok_log/work.py']:
                sources[name] = previous[name]
            self.assertEqual(sources, previous)
            previous = study.b1.read(study.REFERENCE.with_name('g44-sources.json'))
            sources['code/evaluate.py'] = previous['code/evaluate.py']
            self.assertEqual(sources, previous)
            review = study.b1.read(study.REFERENCE.with_name('r58-sources.json'))
            sources['code/tuldok_log/memory.py'] = review['code/tuldok_log/memory.py']
            self.assertEqual(sources, review)
            audited = study.b1.read(study.REFERENCE.with_name('r43-sources.json'))
            sources['code/tuldok_log/checkpoints.py'] = audited['code/tuldok_log/checkpoints.py']
            self.assertEqual(sources, audited)
            previous = study.b1.read(study.REFERENCE.with_name('r39-sources.json'))
            sources['code/tuldok_log/checkpoints.py'] = previous['code/tuldok_log/checkpoints.py']
            self.assertEqual(sources, previous)
            sources['code/train.py'] = study.b1.read(study.REFERENCE.with_name('g39-sources.json'))['code/train.py']
            self.assertEqual(sources, study.b1.read(study.REFERENCE.with_name('g39-sources.json')))
            prior = study.b1.read(study.REFERENCE.with_name('b48-joint-sources.json'))
            sources['code/tuldok_log/memory.py'] = prior['code/tuldok_log/memory.py']
            current = study.b1.read(study.REFERENCE.with_name('b48-joint-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # Before merging R28 the overlapping trainer used the B48 reader.
            sources['code/tuldok_log/checkpoints.py'] = 'b7577fa8f6721c4b058f1cf6995daa86e4c6e1a1eb31a78fc7223bd611b4355a'
            current = study.b1.read(study.REFERENCE.with_name('b48-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # Main combined the newer memory helper with the R28 reader.
            sources['code/train.py'] = '0c40c88e49a1886ed01c0e591c7c982c05d5576c27aa3b9ab21f648c49674ce6'
            sources['code/tuldok_log/checkpoints.py'] = 'cce029c13bc1e8fc004e0307a12acaf1b7804a9149a6247c1287a0c665c4a4bc'
            current = study.b1.read(study.REFERENCE.with_name('r28-memory-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # The independent R28 qualification predates the memory change.
            sources['code/tuldok_log/memory.py'] = 'e67356103fa8edc09c8475c2db77c9ebd568a5147bdd47e5c34171b9e61ce519'
            current = study.b1.read(study.REFERENCE.with_name('r28-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            sources['code/tuldok_log/checkpoints.py'] = '89d371a0d8249948ca8c4ee2891b107aab11bc2520eee992a4b3d20c751b38c0'
            current = study.b1.read(study.REFERENCE.with_name('b39-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # Staging changed only the checkpoint module shipped with the decoder.
            sources['code/tuldok_log/checkpoints.py'] = 'ee505ad9c530aa9f78feff37e71148a5805ddd73aad3bcab04e6dde54d08d8fc'
            current = study.b1.read(study.REFERENCE.with_name('r23-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # R22 only changed the checkpoint reader included in a generated project.
            sources['code/tuldok_log/checkpoints.py'] = '31006c3b8e2ddb86d16e688440ddb6cd93f1b7d0b80a29b135a771104d6bce5b'
            current = study.b1.read(study.REFERENCE.with_name('r21-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # Recover B36 by reverting only the trainer, work meter, writer
            # and the newly included stop protocol in the generated project.
            del sources['code/tuldok_log/checkpoint_stop.py']
            sources['code/train.py'] = '16569b832f32c33ca825ec99b1c7ee1d975ddd3b3ac6bbebaba13107e36d7c3d'
            sources['code/tuldok_log/work.py'] = '762d5efbfa211a858ed873dae057b4a5dd0f976f66f05261a02b3f29c0d457af'
            sources['code/tuldok_log/checkpoints.py'] = 'c99fd85965a8c99a150309f588690d8fb21dccadddf4453256768f4d3700bb26'
            current = study.b1.read(study.REFERENCE.with_name('b36-decoder.json'))
            self.assertEqual(study.b1.digest(sources), current['sources'])
            # The R13 audit reader is in the writer module. Changing only that
            # file back to the B19 writer must recover the entire prior tree.
            timings = study.b1.read(study.REFERENCE.with_name('b19-publication.json'))
            previous = study.b1.read(study.REFERENCE.with_name('b19-decoder.json'))
            sources['code/tuldok_log/checkpoints.py'] = timings['decoder']['writers']['after']
            self.assertEqual(study.b1.digest(sources), previous['sources'])

    def test_reader_diagnostics_preserve_both_requested_stop_checkpoints(self):
        original = study.b1.read(study.REFERENCE)['studies']['byte-decoder']
        before = study.b1.read(study.REFERENCE.with_name('r21-decoder.json'))
        for revision in ('r23', 'b39', 'r28', 'r28-memory'):
            with self.subTest(revision=revision):
                after = study.b1.read(study.REFERENCE.with_name(f'{revision}-decoder.json'))
                self.assertNotEqual(before['sources'], after['sources'])
                for mode in ('standard', 'recompute'):
                    checked = study.verified_reference(after['sources'], original, recompute=mode == 'recompute')
                    self.assertEqual(checked['fingerprint'], before[mode])
                for field in ('settings', 'storage', 'packages', 'profile', 'runner', 'harness'):
                    self.assertEqual(after[field], before[field], field)

    def test_overlapped_restart_controls_match_the_qualified_decoder(self):
        before = study.b1.read(study.REFERENCE.with_name('b39-decoder.json'))
        after = study.b1.read(study.REFERENCE.with_name('b48-decoder.json'))
        joint = study.b1.read(study.REFERENCE.with_name('b48-joint-decoder.json'))
        self.assertNotEqual(joint['sources'], after['sources'])
        for field in ('standard', 'recompute', 'settings', 'packages', 'storage', 'profile', 'runner', 'harness'):
            self.assertEqual(joint[field], after[field], field)
        starts = study.b1.read(study.REFERENCE.with_name('b48-starts.json'))
        self.assertEqual(starts['sources'], after['sources'])
        self.assertEqual([row['step'] for row in starts['trace']], [25, 26, 27])
        for key in ('dataset', 'weights', 'trace', 'checkpoint'):
            self.assertEqual(starts['control'][key], after['standard'][key])
        for mode in ('standard', 'recompute'):
            self.assertNotEqual(before[mode]['checkpoint'], after[mode]['checkpoint'])
            self.assertEqual(after[mode], dict(before[mode], checkpoint=after[mode]['checkpoint']))

    def test_requested_stop_preserves_scientific_results_with_new_compatibility_keys(self):
        before = study.b1.read(study.REFERENCE.with_name('b36-decoder.json'))
        after = study.b1.read(study.REFERENCE.with_name('r21-decoder.json'))
        self.assertNotEqual(before['sources'], after['sources'])
        for mode in ('standard', 'recompute'):
            self.assertNotEqual(before[mode]['checkpoint'], after[mode]['checkpoint'])
            self.assertEqual(after[mode], dict(before[mode], checkpoint=after[mode]['checkpoint']))
        changed = dict(after, runner='unreviewed')
        read = study.b1.read
        with patch.object(study.b1, 'read', lambda p: changed if p.name == 'r21-decoder.json' else read(p)), \
                self.assertRaisesRegex(ValueError, 'runner'):
            study.verified_reference(after['sources'], read(study.REFERENCE)['studies']['byte-decoder'])

    def test_shared_runner_updates_keep_both_l3_checkpoints_and_require_the_reviewed_runner(self):
        original = study.b1.read(study.REFERENCE)['studies']['byte-decoder']
        previous = study.b1.read(study.REFERENCE.with_name('l3-decoder.json'))
        for record in ('g23a-decoder.json', 'b16-decoder.json', 'b19-decoder.json', 'b36-decoder.json'):
            current = study.b1.read(study.REFERENCE.with_name(record))
            self.assertNotEqual(current['sources'], previous['sources'])
            for mode in ('standard', 'recompute'):
                self.assertEqual(current[mode], previous[mode])
            other = study.DECODER_GPU_RUNNER if record == 'g23a-decoder.json' else study.SHARED_RUNNER
            for runner in (None, 'unreviewed', other):
                damaged = dict(current, runner=runner)
                read = study.b1.read
                with patch.object(study.b1, 'read', lambda p: damaged if p.name == record else read(p)), \
                        self.assertRaisesRegex(ValueError, 'runner'):
                    study.verified_reference(current['sources'], original, recompute=True)
            previous = current

    def test_previous_source_and_checkpoint_pairs_remain_verifiable(self):
        original = study.b1.read(study.REFERENCE)['studies']['byte-decoder']
        current = study.b1.read(study.REFERENCE.with_name('g10-decoder.json'))
        before = study.b1.read(study.REFERENCE.with_name('l2-before.json'))
        self.assertEqual(study.verified_reference(original['sources'], original), original)
        verified = study.verified_reference(current['sources'], original)
        self.assertEqual(before['sources'], current['sources'])
        self.assertEqual(before['fingerprint'], study.b1.digest(verified['fingerprint']))
        self.assertEqual(before['ranking'], current['control']['cases'])
        self.assertNotEqual(verified['sources'], original['sources'])
        self.assertNotEqual(verified['fingerprint']['checkpoint'], original['fingerprint']['checkpoint'])
        self.assertEqual(verified['fingerprint'], dict(original['fingerprint'], checkpoint=current['first']['sha256']))
        with self.assertRaises(ValueError):
            study.verified_reference('0' * 64, original)
        changed = copy.deepcopy(original)
        changed['fingerprint']['trace'] = 'changed'
        with self.assertRaises(ValueError):
            study.verified_reference(current['sources'], changed)
        for field in ('managed', 'control'):
            forged = copy.deepcopy(current)
            forged[field]['checkpoint'] = original['fingerprint']['checkpoint']
            with patch.object(study.b1, 'read', return_value=forged), self.assertRaises(ValueError):
                study.verified_reference(current['sources'], original)

    def test_byte_traces_preserve_both_checkpoint_histories(self):
        read = study.b1.read
        original = read(study.REFERENCE)['studies']['byte-decoder']
        before = read(study.REFERENCE.with_name('g44-decoder.json'))
        for name in study.VALIDATION_TRACE_RECORDS:
            with self.subTest(name=name):
                after = read(study.REFERENCE.with_name(name))
                self.assertNotEqual(after['sources'], before['sources'])
                for recompute, mode in [(False, 'standard'), (True, 'recompute')]:
                    result = study.verified_reference(after['sources'], original, recompute=recompute)
                    expected = before[mode]
                    if name in ('g52-decoder.json', 'g50-g52-decoder.json', 'r63-decoder.json',
                                'r63-joint-decoder.json'):
                        expected = dict(expected, checkpoint=after[mode]['checkpoint'])
                    self.assertEqual(result['fingerprint'], expected)
                changed = copy.deepcopy(after)
                changed['trials'][-1]['validation_trace'] = '0' * 64
                with patch.object(study.b1, 'read', lambda p: changed if p.name == name else read(p)), \
                        self.assertRaisesRegex(ValueError, 'validation trace'):
                    study.verified_reference(after['sources'], original)

    def test_recomputed_comparison_keeps_full_b1_results_in_both_engines(self):
        verification = ('b36-decoder.json', 'r21-decoder.json', 'r23-decoder.json', 'b39-decoder.json',
                        'r28-decoder.json', 'r28-memory-decoder.json', 'b48-decoder.json', 'b48-joint-decoder.json',
                        'g39-decoder.json', 'r39-decoder.json', 'r43-decoder.json', 'r58-decoder.json',
                        'g44-decoder.json', 'l4-decoder.json', 'g50-decoder.json', 'g52-decoder.json',
                        'g50-g52-decoder.json', 'r63-decoder.json', 'r63-joint-decoder.json')
        recent = ('g23a-decoder.json', 'b16-decoder.json', 'b19-decoder.json', *verification)
        for name in ('l2-decoder.json', 'g18-decoder.json', 'l3-decoder.json', *recent):
            with self.subTest(name=name):
                data = study.b1.read(study.REFERENCE.with_name(name))
                if name in recent:
                    expected = study.SHARED_RUNNER if name == 'g23a-decoder.json' else study.DECODER_GPU_RUNNER
                    self.assertEqual(data['runner'], expected)
                    if name in verification:
                        self.assertEqual(data['harness'], study.b1.file_digest(Path(recomputation.__file__)))
                        self.assertIs(data['verification_only'], True)
                        self.assertEqual(set(data['summary']), {'saved_fraction'})
                        previous = study.b1.read(study.REFERENCE.with_name('b19-decoder.json'))
                        self.assertEqual(data['storage'], previous['storage'])
                    else:
                        self.assertEqual(data['harness'], 'ca3f1b2e9bd41a9ed1eefb62dd3652bfa16be5994adae53735ff5cfe8c6a622b')
                else:
                    self.assertEqual(data['harness'], '5919cfae35cd4ce7bef347eef7aea5e6a69b0fa7ea1ec70c24ba1ca5ca45becb')
                self.check_recomputed_comparison(data)

    def check_recomputed_comparison(self, data):
        original = study.b1.read(study.REFERENCE)['studies']['byte-decoder']
        self.assertEqual(data['summary'], recomputation.summarize(data))
        self.assertEqual(data['profile'], study.b1.file_digest(Path(profile_decoder.__file__)))
        self.assertGreater(data['storage']['standard']['bytes'], data['storage']['recompute']['bytes'])
        self.assertEqual(data['storage']['standard']['loss'], data['storage']['recompute']['loss'])
        for mode in ['standard', 'recompute']:
            enabled = mode == 'recompute'
            control = study.verified_reference(data['sources'], original, recompute=enabled)
            self.assertEqual(control['settings'].get('recompute_blocks', False), enabled)
            self.assertEqual(control['fingerprint'], data[mode])
            self.assertEqual(control['fingerprint'], dict(original['fingerprint'], checkpoint=data[mode]['checkpoint']))
        for row in data['trials']:
            fit = row['training']
            self.assertEqual((fit['parameters'], fit['updates'], fit['work']), (50563072, 48, 11776))
            self.assertEqual(row['save']['step'], 24)
            self.assertEqual(row['flags'], study.assess(row['host'], fit, row['engine'], data['core']))
            self.assertLessEqual(fit['peak_rss_kib'], 4 * 1024**2)
            self.assertAlmostEqual(fit['rate'], 11776 / fit['seconds'])

    def test_refuse_incomplete_pairs_changed_ranking_and_swapped_modes(self):
        original = study.b1.read(study.REFERENCE)['studies']['byte-decoder']
        data = study.b1.read(study.REFERENCE.with_name('g23a-decoder.json'))
        with self.assertRaises(ValueError):
            study.verified_reference(original['sources'], original, recompute=True)
        with self.assertRaises(ValueError):
            recomputation.summarize(dict(data, trials=data['trials'][::-1]))
        incomplete = dict(data, trials=data['trials'][:-1])
        with patch.object(study.b1, 'read', return_value=incomplete), self.assertRaises(ValueError):
            study.verified_reference(data['sources'], original, recompute=True)
        for key in ['ranking', 'fingerprint', 'engine', 'checkpoint', 'trace']:
            damaged = copy.deepcopy(data)
            if key in ['checkpoint', 'trace']:
                damaged['recompute'][key] = 'changed'
            else:
                damaged['trials'][1][key] = 'changed'
            with patch.object(study.b1, 'read', return_value=damaged), self.assertRaises(ValueError):
                study.verified_reference(data['sources'], original, recompute=True)
        swapped = dict(data, recompute=data['standard'], standard=data['recompute'])
        with patch.object(study.b1, 'read', return_value=swapped), self.assertRaises(ValueError):
            study.verified_reference(data['sources'], original, recompute=True)

    def test_checkpoint_forecast_counts_every_save_but_only_one_live_payload(self):
        data = study.b1.read(study.REFERENCE.with_name('g10-decoder.json'))
        self.assertEqual(data['run_count'], 4)
        self.assertNotEqual(data['pilot_commit'], data['observed_commit'])
        for key, expected in [('first', [24]), ('second', [24, 48, 72])]:
            snapshot = data[key]
            self.assertEqual([s['step'] for s in snapshot['saves']], expected)
            self.assertEqual(snapshot['live_step'], expected[-1])
            self.assertEqual(snapshot['payload_bytes'], snapshot['saves'][-1]['size'])
        pilot, = data['forecast']['runs']
        self.assertIsNone(data['forecast']['actual'])
        actual = data['actual']
        self.assertNotEqual(pilot['run'], actual['run'])
        window = pilot['window']
        phase = window['phases']['checkpoint']
        self.assertEqual(window['steps'], 46)
        self.assertEqual(phase['retained_bytes'], data['first']['payload_bytes'])
        schedule = pilot['schedule']
        self.assertEqual(schedule['target_steps'], 94)
        counts = schedule['counts']['checkpoint']
        self.assertEqual((phase['count'], counts['target'], counts['target_kept']), (1, 3, 1))
        base_ns = window['elapsed_ns'] - phase['elapsed_ns']
        seconds = pilot['outside_seconds'] + (base_ns * 94 / 46 + 3 * phase['elapsed_ns']) / 1e9
        self.assertAlmostEqual(pilot['target_seconds'], seconds)
        simple = pilot['outside_seconds'] + window['elapsed_ns'] * 94 / 46 / 1e9
        self.assertAlmostEqual(data['unscheduled_seconds'], simple)
        self.assertAlmostEqual(data['unscheduled_error_fraction'], simple / actual['seconds'] - 1)
        self.assertAlmostEqual(actual['time_error_seconds'], seconds - actual['seconds'])
        self.assertEqual(data['time_pass'], abs(seconds / actual['seconds'] - 1) < .30)
        self.assertEqual(schedule['target_output_bytes'], pilot['fixed_output_bytes'])
        error = pilot['fixed_output_bytes'] - actual['output_bytes']
        self.assertEqual(actual['scheduled_output_error_bytes'], error)
        self.assertAlmostEqual(data['storage_error_fraction'], error / actual['output_bytes'])
        self.assertEqual(data['storage_pass'], abs(error / actual['output_bytes']) < .10)

    def test_cancelled_decoder_matches_uninterrupted_reference(self):
        self.check_recovery('r4-recovery.json')

    def test_publication_rejects_incomplete_or_different_nested_training_state(self):
        original = {'optimizer': {'history': (1, [2, 3])}}
        scalars = SimpleNamespace(is_tensor=lambda value: False)
        benchmark_publication.compare(original, copy.deepcopy(original), scalars)
        for changed in ({}, {'history': [1, [2, 3]]}, {'history': (1, [2])}, {'history': (1, [2, 4])}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                benchmark_publication.compare(original, {'optimizer': changed}, scalars)

    def test_checkpoint_publication_preserves_payloads_and_meets_recorded_targets(self):
        data = study.b1.read(study.REFERENCE.with_name('b19-publication.json'))
        self.assertEqual(data['script'], study.b1.file_digest(Path(benchmark_publication.__file__)))
        baseline = study.b1.read(study.REFERENCE.with_name('b16-staging.json'))
        self.assertEqual(data['decoder']['source'], baseline['decoder']['sha256'])
        self.assertEqual(data['decoder']['output'], data['decoder']['source'])
        self.assertEqual(data['decoder']['writers']['before'], baseline['decoder']['readers']['after'])
        self.assertEqual(data['decoder']['writers'], data['image']['writers'])
        self.assertEqual(len(set(data['decoder']['writers'].values())), 2)
        pairs = [(i, e) for i in range(1, 7) for e in (('before', 'after') if i % 2 else ('after', 'before'))]
        for name, step in [('decoder', 24), ('image', 800)]:
            workload = data[name]
            self.assertEqual(workload['step'], step)
            self.assertEqual(workload['size'], baseline[name]['size'])
            self.assertGreater(len(workload['affinity']), 1)
            trials = workload['trials']
            self.assertEqual([(row['pair'], row['engine']) for row in trials], pairs)
            for field in ('wall', 'cpu', 'rss_kib'):
                self.assertTrue(all(row[field] > 0 for row in trials))
                values = {e: median(row[field] for row in trials if row['engine'] == e) for e in ('before', 'after')}
                self.assertEqual(workload['medians'][field], dict(values, ratio=values['after'] / values['before']))
        self.assertLessEqual(data['decoder']['medians']['wall']['ratio'], 0.90)
        self.assertLessEqual(data['decoder']['medians']['cpu']['ratio'], 1.15)
        small = data['image']['medians']['wall']
        self.assertFalse(small['ratio'] > 1.10 and small['after'] - small['before'] > 0.005)

    def test_overlapped_save_recovers_the_reference_decoder(self):
        current = study.b1.read(study.REFERENCE.with_name('b19-decoder.json'))
        result = self.check_recovery('b19-recovery.json', sources=current['sources'])
        timings = study.b1.read(study.REFERENCE.with_name('b19-publication.json'))
        self.assertEqual(result['fingerprint']['checkpoint'], timings['decoder']['output'])

    def test_verified_staging_preserves_reference_recovery_and_meets_cpu_targets(self):
        current = study.b1.read(study.REFERENCE.with_name('b16-decoder.json'))
        recovery = self.check_recovery('b16-recovery.json', sources=current['sources'])
        evidence = study.b1.read(study.REFERENCE.with_name('b16-staging.json'))
        self.assertEqual(evidence['script'], study.b1.file_digest(Path(benchmark_staging.__file__)))
        self.assertEqual(evidence['decoder']['sha256'], recovery['fingerprint']['checkpoint'])
        self.assertEqual(evidence['decoder']['size'], recovery['restoration']['checkpoint_bytes'])
        self.assertGreater(evidence['decoder']['size'], 64 << 20)
        self.assertLess(evidence['image']['size'], 64 << 20)
        self.assertEqual(evidence['decoder']['readers'], evidence['image']['readers'])
        self.assertEqual(len(set(evidence['decoder']['readers'].values())), 2)
        pairs = [(i, e) for i in range(1, 7) for e in (('before', 'after') if i % 2 else ('after', 'before'))]
        for workload, limit in [('decoder', 0.90), ('image', 1.05)]:
            sample = evidence[workload]
            self.assertEqual(sample['affinity'], [4, 6])
            trials = sample['trials']
            self.assertEqual([(r['pair'], r['engine']) for r in trials], pairs)
            for field, threshold in [('wall', limit), ('cpu', 1.15)]:
                times = {e: median(r[field] for r in trials if r['engine'] == e) for e in ('before', 'after')}
                ratio = times['after'] / times['before']
                self.assertEqual(sample['summary'][field], dict(times, ratio=ratio))
                self.assertLessEqual(ratio, threshold)
            peak = max(r['rss_kib'] for r in trials)
            self.assertEqual(sample['summary']['peak_rss_kib'], peak)
            self.assertLessEqual(peak, 64 * 1024)

    def test_parallel_edits_preserve_checkout_and_uninterrupted_reference(self):
        self.check_edits(self.check_recovery('r7-recovery.json'))

    def test_recomputed_decoder_preserves_parallel_edits_and_exact_recovery(self):
        data = study.b1.read(study.REFERENCE.with_name('l2-decoder.json'))
        report = self.check_recovery('l2-recovery.json', sources=data['sources'], recompute=True)
        self.check_edits(report)
        self.assertTrue(report['settings']['recompute_blocks'])
        self.assertEqual(report['fingerprint']['checkpoint'], data['recompute']['checkpoint'])

    def test_rotating_checkpoint_preserves_parallel_edits_and_exact_recovery(self):
        current = study.b1.read(study.REFERENCE.with_name('g10-decoder.json'))
        report = self.check_recovery('g10-recovery.json', sources=current['sources'])
        self.check_edits(report)
        self.assertEqual(report['fingerprint'], current['managed'])
        self.assertEqual(report['restoration']['checkpoint_bytes'], current['first']['payload_bytes'])

    def test_checkpoint_reader_change_preserves_full_decoder_recovery(self):
        for revision in ('b36', 'r23', 'b39'):
            with self.subTest(revision=revision):
                source = study.b1.read(study.REFERENCE.with_name(f'{revision}-decoder.json'))['sources']
                report = self.check_recovery(f'{revision}-recovery.json', sources=source)
                self.check_edits(report, protocol='R10')
                self.assertIs(report['identical_reviews'], True)
                self.assertEqual(report['fingerprint']['observations'], 32)
                self.assertEqual(report['step'], 24)
                self.assertGreater(report['restoration']['first_after_parent']['step'], report['updates']['interrupted'])

    def test_saved_step_review_reproduces_the_l3_decoder_with_parallel_edits(self):
        source = study.b1.read(study.REFERENCE.with_name('l3-decoder.json'))['sources']
        report = self.check_recovery('r10-review.json', sources=source)
        self.check_edits(report, protocol='R10')
        self.assertIs(report['identical_reviews'], True)
        self.assertEqual(report['prefix'], report['selection']['run'][:12])
        self.assertEqual(report['step'], report['selection']['step'])
        self.assertEqual(report['fingerprint']['observations'], 32)
        self.assertGreater(report['seconds']['explicit_review'], 0)

    def test_observed_recovery_progress_matches_decoder_thresholds(self):
        source = study.b1.read(study.REFERENCE.with_name('b16-decoder.json'))['sources']
        report = self.check_recovery('r12-progress.json', sources=source)
        self.check_edits(report, protocol='R10')
        restore = report['restoration']
        first = restore['first_after_checkpoint']
        past = restore['first_after_parent']
        self.assertGreater(first['step'], report['selection']['step'])
        self.assertGreater(past['step'], report['updates']['interrupted'])
        self.assertLessEqual(first['step'], past['step'])
        self.assertLessEqual(past['step'], 48)
        self.assertLessEqual(restore['staging_seconds'], first['seconds'])
        self.assertLessEqual(first['seconds'], past['seconds'])
        self.assertLess(past['seconds'], report['seconds']['continuation'])

    def check_edits(self, report, protocol='R7a'):
        self.assertEqual(report['protocol'], protocol)
        self.assertEqual(report['selection']['parent_commit'], report['revision'])
        edits = report['edits']
        self.assertEqual(edits['before'], edits['after'])
        self.assertEqual(set(edits['before']), {'head', 'committed', 'staged', 'draft'})
        self.assertEqual(len(set(edits['before'].values())), 4)
        self.assertEqual(len({report['revision'], edits['before']['head'], edits['evaluation_commit']}), 3)
        self.assertEqual(edits['ordinary_state'], 'out-of-date')

    def check_recovery(self, filename, *, sources=None, recompute=False):
        reference = study.b1.read(study.REFERENCE)['studies']['byte-decoder']
        report = study.b1.read(study.REFERENCE.with_name(filename))
        if sources is not None:
            self.assertEqual(report['sources'], sources)
            reference = study.verified_reference(sources, reference, recompute=recompute)
        self.assertEqual(report['reference'], study.b1.file_digest(study.REFERENCE))
        self.assertEqual(report['settings'], reference['settings'])
        self.assertEqual(report['parameters'], 50563072)
        ranking = reference['workflows']['direct']['requests'][0]['ranking']
        self.assertEqual(report['fingerprint'], dict(reference['fingerprint'], cases=ranking))
        self.assertNotEqual(report['selection']['run'], report['run'])
        self.assertEqual(report['selection']['step'], 24)
        restore, updates = report['restoration'], report['updates']
        self.assertEqual(restore['status'], 'confirmed')
        self.assertEqual(restore['checkpoint_bytes'], 606915037)
        self.assertEqual(restore['last_logged_step'], updates['interrupted'])
        self.assertEqual(restore['logged_step_gap'], updates['repeated'])
        self.assertGreaterEqual(updates['repeated'], 2)
        self.assertEqual(updates['interrupted'] - updates['repeated'], 24)
        self.assertEqual(updates['continued'], 24)
        self.assertEqual(updates['combined'], reference['fingerprint']['trace'])
        for field in ['staging_seconds', 'restore_seconds', 'verification_seconds']:
            self.assertGreater(restore[field], 0)
            self.assertLess(restore[field], report['seconds']['continuation'])
        self.assertEqual(report['final_plan']['build'], 0)
        return report

    def test_full_comparison_is_balanced_and_matches_reference(self):
        reference = json.loads(study.REFERENCE.read_text())
        report = json.loads(study.REFERENCE.with_name('b3-decoder.json').read_text())
        self.assertEqual(report['reference'], study.b1.file_digest(study.REFERENCE))
        self.assertEqual(report['packages'], reference['packages'])
        decoder = reference['studies']['byte-decoder']
        expected = decoder['workflows']['direct']['requests'][0]
        rows = report['trials']
        self.assertEqual(len(rows), 9)
        by_engine = {}
        for row in rows:
            self.assertEqual(row['fingerprint'], study.b1.digest(decoder['fingerprint']))
            self.assertEqual(row['ranking'], expected['ranking'])
            self.assertEqual(row['build']['stages'], ['data', 'fit', 'evaluate'])
            self.assertEqual(row['build']['task'], 'first')
            self.assertLess(max(r['avg10'] for r in row['initial'].values()), 1)
            fit = row['training']
            self.assertEqual((fit['parameters'], fit['updates'], fit['work']), (50563072, 48, 11776))
            self.assertEqual(row['save']['step'], 24)
            self.assertEqual(row['save']['size'], 606915037)
            self.assertGreaterEqual(row['save']['seconds'], row['host']['phases']['serialize']['seconds'])
            self.assertAlmostEqual(fit['rate'], 11776 / fit['seconds'])
            self.assertEqual(row['flags'], study.assess(row['host'], fit, row['engine'], report['core']))
            by_engine.setdefault(row['engine'], []).append(fit['rate'])
        self.assertEqual(report['summary']['median_rate'], {e: median(v) for e, v in by_engine.items()})
        self.assertEqual(report['summary'], study.summary(rows))
