"""Run the tiny project's actual CPU scripts and check the units delivered to comparisons."""
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import comparing, result_rows

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/tiny-project'
CODE = EXAMPLE / 'code'


@unittest.skipUnless(importlib.util.find_spec('numpy') and importlib.util.find_spec('torch'),
                     'The wave example requires numpy and torch.')
class WaveTiming(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.data = self.root / 'waves.npz'
        self.script('make_waves.py', '--seed', '7')

    def script(self, name, *args):
        subprocess.run([sys.executable, CODE / name, '--output', self.root, *args],
                       env={**os.environ, 'CUDA_VISIBLE_DEVICES': '', 'OMP_NUM_THREADS': '1'},
                       timeout=60, check=True)

    def check_subject(self, name, subject):
        self.script('bench.py', '--device', 'cpu', '--data', self.data, '--subject', subject, '--name', name)
        benchmark = json.loads((EXAMPLE / 'project/benchmarks/held-out.json').read_text())
        parsed, problems = result_rows.check_values((self.root / 'results.json').read_bytes(),
                                                   lambda key: benchmark if key == 'held-out' else None)
        self.assertEqual(problems, [])
        summaries = {row.metric: row for row in result_rows.summaries_from_values(parsed)}
        self.assertEqual(summaries['error'].count, 400)
        self.assertEqual(summaries['time_ms'].count, 1)
        report = json.loads((self.root / benchmark['run']['outputs']['timing']['path']).read_text())
        self.assertEqual(report['batch_size'], 400)
        self.assertEqual(report['warmup_passes'], 5)
        self.assertEqual(len(report['batch_seconds']), 50)
        self.assertEqual(summaries['time_ms'].median, statistics.median(report['batch_seconds']) * 1000 / 400)
        held = {(name, metric): {(v.case, v.group): v.value for v in parsed.values if v.metric == metric}
                for metric in summaries}
        self.assertTrue(held[name, 'error'].keys().isdisjoint(held[name, 'time_ms']))
        result = comparing.intervals({'benchmark': 'held-out', 'held': held, 'charts': []})
        intervals = {row['metric']: row for row in result['intervals']}
        self.assertIsNotNone(intervals['error']['median'])
        self.assertIsNone(intervals['time_ms']['median'])

    def test_zero_baseline(self):
        self.check_subject('predict-zero', 'zero')

    def test_trained_network(self):
        settings = json.loads((CODE / 'settings/small-net-a.json').read_text())
        config = self.root / 'settings.json'
        config.write_text(json.dumps(dict(settings, updates=100)))
        self.script('train.py', '--device', 'cpu', '--data', self.data, '--settings', config)
        self.check_subject('small-net-a', f'model:{self.root / "model.pt"}')
