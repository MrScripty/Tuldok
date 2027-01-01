"""Exercise the decoder feasibility trial with a small CPU configuration."""
from contextlib import redirect_stdout
from importlib import metadata
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/byte-decoder'
SUMMARY = EXAMPLE.parents[1] / 'docs/plans/single-computer-ai-research/g38_summary.py'


def summary_text(report):
    summarize = runpy.run_path(str(SUMMARY))['summarize']
    with redirect_stdout(StringIO()) as output:
        summarize(report)
    return output.getvalue()


class PairedTiming(unittest.TestCase):
    def setUp(self):
        # Two signed differences split by order on the cadence, and one off it.
        pairs = [[50_000_000, 50_000_000] for _ in range(50)]
        pairs[4][1] += 3_000_000
        pairs[9][1] -= 1_000_000
        pairs[10][1] -= 6_000_000
        self.control = dict(bare_pair=True, every=5, paired_ns=pairs, sampled_steps=[], snapshot_times=[])

    def test_signed_totals_and_absent_groups(self):
        text = summary_text(self.control)
        self.assertIn('Largest gap at timed step 11, second minus first -6.000 ms', text)
        self.assertIn('scheduled positions (10) +2.000 ms', text)
        self.assertIn('other positions (40) -6.000 ms', text)
        self.assertIn('scheduled positions (50) -4.000 ms', summary_text(dict(self.control, every=1)))
        self.assertNotIn('other positions', summary_text(dict(self.control, every=1)))

    def test_prior_monitored_format(self):
        phases = {name: dict(wall_ns=1, thread_ns=0)
                  for name in ('mlp', 'logits', 'backward', 'update', 'summary')}
        report = self.control.copy()
        del report['bare_pair']
        report['sampled_steps'] = list(range(5, 51, 5))
        report['snapshot_times'] = [dict(step=i, phases=phases) for i in report['sampled_steps']]
        text = summary_text(report)
        self.assertIn('sampled (10) +2.000 ms', text)
        self.assertIn('unsampled (40) -6.000 ms', text)
        self.assertIn('monitored first', text)
        phases['mlp']['thread_ns'] = False
        with self.assertRaises(ValueError):
            summary_text(report)
        phases['mlp']['thread_ns'] = 0
        with self.assertRaises(ValueError):
            summary_text(dict(report, bare_pair=True))

    def test_control_requires_explicit_marker_and_complete_pairs(self):
        for field in [dict(bare_pair='false'), dict(bare_pair=False), dict(sampled_steps=[5]),
                      dict(every=True), dict(snapshot_times=[dict(step=1)]),
                      dict(paired_ns=self.control['paired_ns'][:-1]),
                      dict(paired_ns=[[1, True]] * 50), dict(paired_ns=[[1, 0]] * 50)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                summary_text(dict(self.control, **field))


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU-only PyTorch.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install the CPU decoder packages.') from exc

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.cfg = dict(width=32, heads=2, layers=2, context=16, batch=4, device='cpu', precision='bf16',
                        window=0, seed=17, dropout=0.1, threads=1, lr=0.0004, steps=99)
        (self.root / 'decoder.json').write_text(json.dumps({'run': {'settings': self.cfg}}))
        (self.root / 'train.bin').write_bytes(bytes([2, 0, 3, 0]) * 256)

    def launch(self, case, device='cpu'):
        out = self.root / case
        out.mkdir()
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='', PYTHONPATH=os.pathsep.join(
            map(str, (EXAMPLE / 'code', EXAMPLE.parents[1]))), TULDOK_MEMORY_REPORT=str(out / 'memory'),
            TULDOK_WORK_REPORT=str(out / 'work'))
        return subprocess.run([sys.executable, EXAMPLE / 'pilot.py', out, '--case', case, '--device', device],
                              cwd=self.root, env=env, capture_output=True, text=True, timeout=60)

    def test_storage_and_control(self):
        for case in ('study', 'control', 'small', 'short', 'fp32'):
            run = self.launch(case)
            self.assertEqual(run.returncode, 0, run.stderr)
            path = self.root / case
            work = json.loads((path / 'work').read_bytes())
            self.assertEqual(work['units'], 1024)
            self.assertEqual(work['training']['warmup_steps'], 2)
            batch = 4 if case in ('study', 'control') else 2
            context = 8 if case == 'short' else 16
            self.assertEqual((work['batch_size'], work['context_length']), (batch, context))
            self.assertEqual(work['precision'], 'fp32' if case == 'fp32' else 'bf16')
            if case == 'control':
                self.assertFalse((path / 'memory').exists())
                self.assertEqual((path / 'pilot.json').read_bytes(), (self.root / 'study/pilot.json').read_bytes())
                continue
            samples = json.loads((path / 'memory').read_bytes())['samples']
            self.assertEqual([s['phase'] for s in samples], ['mlp', 'logits', 'backward', 'update'])
            mlp, logits, backward, update = [s['devices']['cpu'] for s in samples]
            weights = 4 * ((258 + context + 2) * 32 + 2 * (12 * 32**2 + 4 * 32))
            self.assertEqual(mlp['weights_bytes'], weights)
            self.assertEqual(mlp['optimizer_bytes'], 2 * weights + 4 * (4 + 8 * 2))
            unit = batch * context * (4 if case == 'fp32' else 2)
            self.assertEqual(mlp['activations_bytes'], unit * 128)
            self.assertEqual(logits['activations_bytes'], unit * 258)
            self.assertEqual(logits['inputs_bytes'], batch * context * 2 * 8)
            self.assertEqual(logits['gradients_bytes'], 0)
            self.assertEqual(backward['gradients_bytes'], weights)
            self.assertEqual(update['gradients_bytes'], weights)

    def test_cuda_request_rejects_cpu_recipe(self):
        run = self.launch('study', 'cuda')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('device', run.stderr)
        self.assertFalse((self.root / 'study/pilot.json').exists())

    def probe_environment(self):
        return dict(os.environ, CUDA_VISIBLE_DEVICES='', PYTHONPATH=os.pathsep.join(
            map(str, (EXAMPLE / 'code', EXAMPLE.parents[1]))), TULDOK_MEMORY_REPORT=str(self.root / 'memory'))

    def test_paired_probe_cost(self):
        env = self.probe_environment()
        command = [sys.executable, EXAMPLE / 'probe_cost.py', self.root, '--device']
        wrong = subprocess.run([*command, 'cuda'], cwd=self.root, env=env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(wrong.returncode, 0)
        self.assertIn('Requested device differs', wrong.stderr)
        self.assertFalse((self.root / 'memory').exists())
        subprocess.run([*command, 'cpu', '--every', '5'], cwd=self.root, env=env, check=True, timeout=60)
        report = json.loads((self.root / 'cost.json').read_bytes())
        self.assertEqual(len(report['paired_ns']), 50)
        self.assertEqual(report['updates'], 56)
        self.assertEqual(report['every'], 5)
        self.assertEqual(report['sampled_steps'], list(range(5, 51, 5)))
        self.assertTrue(all(len(row) == 2 and min(row) > 0 for row in report['paired_ns']))
        self.assertEqual(report['parameters'], 32 * (258 + 16 + 2) + 2 * (12 * 32**2 + 4 * 32))
        self.assertIsNone(report['peak_allocated_bytes'])
        self.assertEqual([s['phase'] for s in json.loads((self.root / 'memory').read_bytes())['samples']],
                         ['mlp', 'logits', 'backward', 'update'])
        self.check_phases(report)
        (self.root / 'memory').unlink()
        subprocess.run([*command, 'cpu'], cwd=self.root, env=env, check=True, timeout=60)
        continuous = json.loads((self.root / 'cost.json').read_bytes())
        self.assertEqual(continuous['sampled_steps'], list(range(1, 51)))
        self.check_phases(continuous)

    def test_bare_pair_has_no_memory_report_or_samples(self):
        env = self.probe_environment()
        for every in (1, 5):
            output = self.root / f'bare{every}'
            output.mkdir()
            subprocess.run([sys.executable, EXAMPLE / 'probe_cost.py', output, '--device', 'cpu',
                            '--bare-pair', '--every', str(every)], cwd=self.root, env=env, check=True, timeout=60)
            report = json.loads((output / 'cost.json').read_bytes())
            self.assertIs(report['bare_pair'], True)
            self.assertEqual((report['every'], report['updates']), (every, 56))
            self.assertEqual(len(report['paired_ns']), 50)
            self.assertEqual((report['sampled_steps'], report['snapshot_times']), ([], []))
            self.assertFalse((self.root / 'memory').exists())
            text = summary_text(report)
            self.assertIn('Two bare fits', text)
            self.assertNotIn('monitored', text)
            self.assertNotIn('median shares', text)

    def check_phases(self, report):
        self.assertEqual([r['step'] for r in report['snapshot_times']], report['sampled_steps'])
        for record in report['snapshot_times']:
            phases = record['phases']
            self.assertEqual(list(phases), ['mlp', 'logits', 'backward', 'update', 'summary'])
            elapsed = report['paired_ns'][record['step'] - 1][1]
            self.assertLess(sum(p['wall_ns'] for p in phases.values()), elapsed)
            for timing in phases.values():
                self.assertGreater(timing['wall_ns'], 0)
                self.assertGreaterEqual(timing['thread_ns'], 0)
