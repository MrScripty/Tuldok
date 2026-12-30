"""Checks for the matched CPU iteration protocol, independent of DVC or a running database."""
import copy
import hashlib
import json
import math
from pathlib import Path
import statistics
import tempfile
import unittest
from unittest.mock import patch

from scripts import benchmark_checkpoint, benchmark_profile_iteration, benchmark_research as benchmark


EVIDENCE = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/b1-cpu.json'


class Benchmark(unittest.TestCase):
    def test_build_result_timings_cover_the_same_edits_and_alternate_order(self):
        timing = json.loads(EVIDENCE.with_name('b37-timing.json').read_text())
        self.assertEqual(set(timing), set(benchmark.STUDIES))
        for offset, name in enumerate(benchmark.STUDIES):
            case = timing[name]
            rows = case['requests']
            self.assertEqual([r['count'] for r in rows], [2, 4, 8, 6, 4, 2, 6, 8])
            for index, row in enumerate(rows):
                route = ('two', 'one')[(index + offset) % 2]
                order = ['direct', route]
                self.assertEqual(row['order'], order[::-1] if (index // 2) % 2 else order)
                self.assertEqual(set(row['seconds']), set(order))
                self.assertTrue(all(math.isfinite(v) and v > 0 for v in row['seconds'].values()))
            self.assertEqual(case['medians'], {
                mode: statistics.median(r['seconds'][mode] for r in rows if mode in r['seconds'])
                for mode in ('one', 'two', 'direct')})

    def test_profile_comparison_rejects_reordered_pairs_missing_edits_and_extra_work(self):
        rows = []
        for i in range(6):
            for task in ('unchanged', 'note', 'evaluator'):
                for label in (['before', 'after'] if i % 2 == 0 else ['after', 'before']):
                    rows.append(dict(pair=i, task=task, profile=label, seconds=(i+1)*(2 if label == 'before' else 1),
                                     stages=['evaluate'] if task == 'evaluator' else []))
        summary = benchmark_profile_iteration.summarize(rows)
        self.assertEqual(summary['evaluator'], dict(before=7, after=3.5, ratio=0.5))
        for changed in (rows[:-1], rows[::-1], [dict(rows[0], stages=['fit']), *rows[1:]],
                        [*rows[:-1], dict(rows[-1], stages=[])], [dict(rows[0], seconds=0), *rows[1:]]):
            with self.assertRaises(ValueError):
                benchmark_profile_iteration.summarize(changed)

    def test_publication_comparison_verifies_contents_and_cleans_each_pair(self):
        with tempfile.TemporaryDirectory() as root:
            data = b'a' * (1 << 20) + b'final'
            digest = hashlib.sha256(data).hexdigest()
            with patch.object(benchmark_checkpoint.shutil, 'disk_usage') as space:
                space.return_value.free = 4 << 30
                result = benchmark_checkpoint.compare(root, data, digest)
                self.assertEqual(len(result['pairs']), 4)
                self.assertEqual([list(p) for p in result['pairs']], [['direct', 'tuldok'], ['tuldok', 'direct']] * 2)
                self.assertEqual(list(Path(root).iterdir()), [])
                with self.assertRaisesRegex(ValueError, 'matching'):
                    benchmark_checkpoint.compare(root, data[:-1], digest)
                space.return_value.free = 2 << 30
                with self.assertRaisesRegex(RuntimeError, '3 GiB'):
                    benchmark_checkpoint.compare(root, data, digest)

    def test_rotates_every_position_each_round(self):
        for offset in range(3):
            rounds = [benchmark.order(offset + i) for i in (1, 2, 3)]
            for column in zip(*rounds, strict=True):
                self.assertCountEqual(column, benchmark.ENGINES)

    def test_evaluator_reads_data_and_weights_without_training_dependencies(self):
        jobs = {
            'data': dict(command=['python', 'generate.py', '{output}'], env={}, sources=['generate.py'],
                         outputs={'data': {'path': 'train.npy'}, 'heldout': {'path': 'heldout.npy'}}),
            'fit': dict(command=['python', 'train.py', '{inputs.data}', '{settings}', '{output}'],
                        inputs={'data': {'output': 'data'}}, env={'OMP_NUM_THREADS': '4'}, sources=['train.py']),
            'evaluate': dict(command=['python', 'evaluate.py', '{subject}', '{inputs.data}', '{subject.name}',
                                      '{benchmark.name}', '{output}'],
                             inputs={'data': {'output': 'heldout'}}, env={}, sources=['evaluate.py'])}
        direct, pipeline = benchmark.controls(jobs, '{recipe}/model.safetensors')
        self.assertEqual(direct['fit'][0][-1], '--bare')
        self.assertEqual(direct['fit'][1], {'OMP_NUM_THREADS': '4'})
        self.assertIn('OMP_NUM_THREADS=4', pipeline['fit']['cmd'])
        self.assertEqual(direct['evaluate'][0][1:], ['evaluate.py', '../products/fit/model.safetensors',
                                                     '../products/data/heldout.npy', 'baseline', 'validation',
                                                     '../products/evaluate'])
        self.assertEqual(pipeline['fit']['deps'], ['code/train.py', 'products/data/train.npy', 'settings.json'])
        self.assertEqual(pipeline['evaluate']['deps'],
                         ['code/evaluate.py', 'products/data/heldout.npy', 'products/fit/model.safetensors'])
        jobs['evaluate']['command'].append('{unresolved}')
        with self.assertRaisesRegex(ValueError, 'Unexpanded'):
            benchmark.controls(jobs, '{recipe}/model.safetensors')

    def test_exact_panel_and_ranking_not_just_equal_means(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            doc = dict(metrics=[{'id': 'loss'}], cases={'count': 2}, run={'outputs': {'sample': {'path': 'image'}}})
            a, b = [dict(case=name, metric='loss', value=value) for name, value in [('a', 1.0), ('b', 2.0)]]
            (path / 'image').write_bytes(b'first')

            def verify(rows, worst):
                (path / 'results.json').write_text(json.dumps({'values': rows}))
                (path / 'worst.json').write_text(json.dumps(worst))
                return benchmark.verify_results(path, doc, 'loss', 1)

            original = verify([a, b], [b])
            for rows, top in [([a, b], [a]), ([a], [a]), ([a, a], [a]), ([a, b], [b, a]),
                              ([a, dict(b, value=math.inf)], [a]), ([a, dict(b, metric='other')], [a])]:
                with self.subTest(rows=rows, top=top), self.assertRaises(ValueError):
                    verify(rows, top)
            latest = verify([dict(a, value=2.0), dict(b, value=1.0)], [dict(a, value=2.0)])
            for key in ('scores', 'cases'):
                self.assertNotEqual(original[key], latest[key])
            (path / 'image').write_bytes(b'changed')
            self.assertNotEqual(original['artifacts'], verify([a, b], [b])['artifacts'])
            (path / 'image').write_bytes(b'')
            with self.assertRaisesRegex(ValueError, 'artifact'):
                verify([a, b], [b])

    def test_cold_start_and_warmup_excluded_from_median_and_gate(self):
        records = {}
        for engine in benchmark.ENGINES:
            requests = [dict(task='first', seconds=500)]
            for task in ('unchanged', 'note', 'evaluator'):
                requests.extend(dict(task=task, seconds=t) for t in (7, 40, 3))
            records[engine] = dict(training=dict(rate=100, peak_rss_kib=1024), requests=requests)
        records['dvc']['training']['rate'] = 90
        records['tuldok']['training']['rate'] = 89.9
        records['direct']['training']['peak_rss_kib'] = 4 * 1024**2 + 1
        result = benchmark.summary(records)
        self.assertEqual(result['median_seconds']['direct'], {'evaluator': 7})
        self.assertEqual(result['median_seconds']['tuldok'], {'unchanged': 7, 'note': 7, 'evaluator': 7})
        self.assertEqual(result['flags'], ['direct peak trainer RSS above 4 GiB',
                                          'tuldok training throughput under 90% of direct'])

    def test_direct_is_never_reported_as_automatic_reuse(self):
        flow = object.__new__(benchmark.Workflow)
        flow.root = Path('.')
        flow.revision, flow.engine, flow.count = 'a' * 40, 'direct', 1
        with patch.object(benchmark, 'invoke') as launch:
            _, row = flow.request('unchanged')
        launch.assert_not_called()
        self.assertIsNone(row['seconds'])
        self.assertEqual(row['stages'], [])

    def test_extra_data_or_fit_commands_in_a_warm_request_are_refused(self):
        flow = object.__new__(benchmark.Workflow)
        flow.root = Path('.')
        flow.revision, flow.engine, flow.count, flow.dvc = 'a' * 40, 'dvc', 1, 'dvc'
        with patch.object(benchmark, 'invoke', return_value=benchmark.MARK + 'fit\n'):
            with self.assertRaisesRegex(ValueError, 'executed'):
                flow.request('unchanged')


class Evidence(unittest.TestCase):
    def test_private_cli_fresh_commands_match_the_direct_control_in_both_sessions(self):
        report = json.loads(EVIDENCE.with_name('b17-profile.json').read_text())
        reference = report['controlled']['reference']
        setup = report['installation']
        for pressure in (setup['before']['initial'], setup['after']['initial'], setup['start']):
            for resource in ('cpu', 'io'):
                self.assertTrue(0 <= pressure[resource]['avg10'] < 1)
        self.assertEqual(report['controlled']['runner'], report['exploratory']['runner'])
        for session in ('exploratory', 'controlled'):
            data = report[session]
            self.assertEqual(data['protocol'], 'B17')
            self.assertEqual(data['script'], benchmark.file_digest(Path(benchmark_profile_iteration.__file__)))
            self.assertEqual(data['affinity'], [4])
            self.assertEqual(data['summary'], benchmark_profile_iteration.summarize(data['trials']))
            self.assertEqual(len(data['trials']), 36)
            self.assertEqual(data['reference'], reference)
            self.assertEqual(len(data['direct']), 4)
            self.assertTrue(all(value > 0 for value in data['direct']))
            self.assertTrue(0 < data['cache_bytes'] < 32 << 20)
            for row in data['trials']:
                self.assertEqual(row['count'], 2 ** (row['pair'] % 3 + (row['task'] == 'evaluator')))
                self.assertGreaterEqual(row['cpu_avg10'], 0)
        self.assertEqual(set(reference), {'1', '2', '4', '8'})
        self.assertEqual(len({r['panel']['cases'] for r in reference.values()}), 4)
        for result in reference.values():
            self.assertEqual(result['panel']['observations'], 72)
            self.assertEqual(result['panel']['scores'], reference['1']['panel']['scores'])
            self.assertEqual(result['fit'], reference['1']['fit'])
            self.assertEqual(result['fields'], reference['1']['fields'])

    def test_repeat_preserves_computation_and_tracks_training_pressure(self):
        first = json.loads(EVIDENCE.read_text())
        second = json.loads(EVIDENCE.with_name('b1-repeat.json').read_text())
        load = json.loads(EVIDENCE.with_name('b1-pressure.json').read_text())
        for key in ('script', 'packages', 'python', 'protocol', 'dvc', 'quick'):
            self.assertEqual(first[key], second[key])
        self.assertEqual(first['studies'].keys(), second['studies'].keys())
        for reading in load['start'].values():
            self.assertLess(float(reading['avg10']), 1)
        events = load['events']
        self.assertEqual((events[0]['label'], events[-1]['label']), ('start', 'end'))
        self.assertFalse(events[0]['compiling'])
        for key in ('seconds', 'io', 'cpu'):
            values = [e[key] for e in events]
            self.assertEqual(values, sorted(values))
        self.assertEqual(len(events), 92)
        for doc, file in [(first, 'b1-fit.json'), (second, 'b1-repeat-fit.json')]:
            fits = json.loads(EVIDENCE.with_name(file).read_text())
            for name, study in doc['studies'].items():
                previous = first['studies'][name]
                for key in ('settings', 'profile', 'sources', 'fingerprint'):
                    self.assertEqual(study[key], previous[key])
                self.assertEqual(study['workflows'].keys(), previous['workflows'].keys())
                self.assertEqual(benchmark.summary(study['workflows'])['flags'], study['flags'])
                for engine, record in study['workflows'].items():
                    fit = fits[name][engine]
                    self.assertEqual(fit['seconds'], record['training']['seconds'])
                    self.assertEqual(fit['peak_rss_kib'], record['training']['peak_rss_kib'])
                    self.assertEqual(len(fit['snapshots']), 1)
                    prior = previous['workflows'][engine]
                    for task, expected in zip(record['requests'], prior['requests'], strict=True):
                        for key in ('task', 'stages', 'ranking', 'position', 'count'):
                            self.assertEqual(task[key], expected[key])

    def test_four_thread_divergence_in_the_original_comparison_and_direct_repetitions(self):
        failure = json.loads(EVIDENCE.with_name('b1-four-thread.json').read_text())
        self.assertEqual(failure['state'], 'refused')
        original = failure['settings']
        current = json.loads(EVIDENCE.read_text())['studies']['byte-decoder']
        self.assertEqual(original['threads'], 4)
        self.assertEqual(current['settings'], dict(original, threads=1))
        runs = failure['direct_runs']
        loss = list(zip(runs['direct']['loss'], runs['dvc']['loss'], strict=True))
        self.assertEqual([i for i, (a, b) in enumerate(loss, 1) if a != b][0], 4)
        self.assertEqual(sum(a != b for a, b in loss), failure['differences']['loss']['mismatches'])
        for mode, rows in failure['prefixes'].items():
            self.assertGreaterEqual(len(rows), 15)
            for step in range(5):
                observed = rows[step::5]
                self.assertTrue(all(row['step'] == step + 1 for row in observed))
                if step == 0 or mode == 'one':
                    self.assertTrue(all(row == observed[0] for row in observed))
                elif step == 1:
                    self.assertTrue(any(row != observed[0] for row in observed))

    def test_publication_probe_used_the_same_checkpoint_and_alternating_order(self):
        probe = json.loads(EVIDENCE.with_name('b1-checkpoint.json').read_text())
        study = json.loads(EVIDENCE.read_text())['studies']['byte-decoder']
        fits = json.loads(EVIDENCE.with_name('b1-fit.json').read_text())['byte-decoder']
        for fit in fits.values():
            self.assertEqual(probe['size'], fit['snapshots'][0]['size'])
        self.assertEqual([list(p) for p in probe['pairs']], [['direct', 'tuldok'], ['tuldok', 'direct']] * 2)
        extra = []
        for pair in probe['pairs']:
            extra.append(pair['tuldok']['seconds'] - pair['direct']['seconds'])
            for engine, result in pair.items():
                self.assertEqual(result['sha256'], study['fingerprint']['checkpoint'])
                self.assertGreaterEqual(result['seconds'], sum(result['phases'].values()))
                self.assertEqual(result['phases']['digest'] > 0, engine == 'tuldok')
        self.assertEqual(statistics.median(extra), probe['median_extra_seconds'])

    def test_ranked_pages_match_all_original_evaluations_without_reruns(self):
        b1 = json.loads(EVIDENCE.read_text())['studies']
        b2 = json.loads(EVIDENCE.with_name('b2-cases.json').read_text())
        self.assertEqual(b2['benchmark'], hashlib.sha256(EVIDENCE.read_bytes()).hexdigest())
        self.assertEqual(b2['studies'].keys(), b1.keys())
        for name, study in b2['studies'].items():
            tasks = b1[name]['workflows']['tuldok']['requests']
            self.assertEqual(study['before'], study['after'])
            self.assertEqual(len(set(study['before'])), 6)
            self.assertEqual({p['reference'].split('/')[0] for p in study['lineage']},
                             {'datasets', 'recipes', 'benchmarks'})
            for source in study['lineage']:
                self.assertIn(source['run'], study['before'])
                expected = tasks[-1] if source['reference'] == 'benchmarks/validation' else tasks[0]
                self.assertEqual(source['commit'], expected['revision'])
            self.assertEqual([(r['count'], r['ranking']) for r in study['trials']],
                             [(r['count'], r['ranking']) for r in tasks if r['task'] == 'evaluator'])
            self.assertEqual(study['median_seconds'], statistics.median(t['seconds'] for t in study['trials']))

    def test_published_cpu_comparison_is_complete_and_paired(self):
        doc = json.loads(EVIDENCE.read_text())
        self.assertFalse(doc['quick'])
        expected = {
            'byte-decoder': ('reference', 50563072, 48, 11776, 32),
            'character-flow': ('pilot', 1399568, 1600, 102272, 70),
            'plume-world': ('pilot', 2981, 1200, 7188, 72)}
        self.assertEqual(doc['studies'].keys(), expected.keys())
        for name, (profile, parameters, updates, work, rows) in expected.items():
            study = doc['studies'][name]
            self.assertEqual(study['profile'], profile)
            self.assertEqual(study['fingerprint']['observations'], rows)
            self.assertTrue(study['fingerprint']['weights'])
            for key in ('dataset', 'trace', 'scores', 'checkpoint', 'artifacts'):
                self.assertRegex(study['fingerprint'][key], '^[0-9a-f]{64}$')
            rankings = {}
            self.assertEqual(set(study['workflows']), {'direct', 'dvc', 'tuldok'})
            for engine, record in study['workflows'].items():
                fit = record['training']
                self.assertEqual((fit['parameters'], fit['updates'], fit['work']), (parameters, updates, work))
                self.assertAlmostEqual(fit['rate'], work / fit['seconds'])
                requests = record['requests']
                self.assertEqual([r['task'] for r in requests], ['first'] + ['unchanged', 'note', 'evaluator'] * 3)
                self.assertEqual([r['count'] for r in requests], [1, 1, 1, 2, 2, 2, 4, 4, 4, 8])
                for row in requests:
                    stages = {'first': ['data', 'fit', 'evaluate'], 'evaluator': ['evaluate']}.get(row['task'], [])
                    self.assertEqual(row['stages'], stages)
                    self.assertEqual(row['ranking'], rankings.setdefault(row['count'], row['ranking']))
                    if engine == 'direct' and not stages:
                        self.assertIsNone(row['seconds'])
                    else:
                        self.assertGreater(row['seconds'], 0)
                for task in ('unchanged', 'note', 'evaluator'):
                    selected = [r for r in requests if r['task'] == task]
                    self.assertEqual(sorted(r['position'] for r in selected), [0, 1, 2])
                    if engine != 'direct' or task == 'evaluator':
                        measured = statistics.median(r['seconds'] for r in selected)
                        self.assertEqual(study['median_seconds'][engine][task], measured)
            self.assertEqual(len(set(rankings.values())), 4)
            self.assertEqual(benchmark.summary(copy.deepcopy(study['workflows']))['flags'], study['flags'])
