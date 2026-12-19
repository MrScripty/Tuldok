"""Standalone regressions; no Tuldok imports or external services."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import aggregate

HERE = Path(__file__).resolve().parent


class Example(unittest.TestCase):
    def setUp(self):
        self.raw = (HERE / 'published-report.md').read_bytes()
        self.source = json.loads((HERE / 'provenance.json').read_text())

    def test_exact_public_source_and_saved_result(self):
        blob = hashlib.sha1(b'blob ' + str(len(self.raw)).encode() + b'\0' + self.raw).hexdigest()
        self.assertEqual(blob, '799e47b361b0c71c14cb8632e608e52a2edefe06')
        actual = aggregate.aggregate(HERE / 'published-report.md', self.source)
        self.assertEqual(aggregate.encoded(actual), (HERE / 'evidence/aggregate.json').read_bytes())
        self.assertEqual([r['score'] for r in actual['rows']], [4, 5, 6, 5, 6, 6])
        for route, score, requests, size, seconds, refuses in [
                ('Comparison', 5, 13, 118106, 84.53, 4),
                ('Ordinary files', 6, 10, 48497, 72.90, 0)]:
            result = actual['routes'][route]
            self.assertEqual(result['attempts'], 3)
            self.assertEqual(result['passes'], 0)
            self.assertIsNone(result['passing_only_seconds_median'])
            self.assertEqual(result['medians']['score'], score)
            self.assertEqual(result['medians']['requests'], requests)
            self.assertEqual(result['medians']['response_bytes'], size)
            self.assertEqual(result['medians']['observed_seconds'], seconds)
            self.assertEqual(result['totals']['refused'], refuses)
            self.assertEqual(result['failure_charged_seconds'], {'median': 300, 'total': 900})
        self.assertEqual([d['comparison_minus_ordinary']['requests'] for d in actual['paired_differences']],
                         [2, 3, 6])
        self.assertFalse(actual['interpretation']['advantage_demonstrated'])

    def test_missing_duplicate_and_malformed_rows(self):
        text = self.raw.decode()
        row = '| 1 | Comparison | 4 | 13 | 1 | 74.31 | 118,106 |'
        for bad in [text.replace(row, ''), text.replace(row, row + '\n' + row),
                    text.replace('118,106 |', '-1 |'), text.replace('Comparison | 4', 'Comparison | 9'),
                    text.replace('Comparison | 4', 'Other | 4')]:
            with self.subTest(bad=bad[-20:]), self.assertRaises(ValueError):
                aggregate.observations(bad)

    def test_changed_source_refused(self):
        source = copy.deepcopy(self.source)
        source['report_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            aggregate.aggregate(HERE / 'published-report.md', source)
        source = copy.deepcopy(self.source); source['commit'] = 'f' * 40
        with self.assertRaises(ValueError):
            aggregate.aggregate(HERE / 'published-report.md', source)

    def test_fresh_copy_independent_of_tuldok(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'example'
            shutil.copytree(HERE, root, ignore=shutil.ignore_patterns('__pycache__'))
            command = [sys.executable, '-I', str(root / 'aggregate.py')]
            check = subprocess.run(command + ['--check', str(root / 'evidence/aggregate.json')],
                                   cwd=temporary, capture_output=True)
            self.assertEqual(check.returncode, 0, check.stderr)
            managed = root / 'managed'; managed.mkdir()
            bound = [sys.executable, '-I', str(root / 'aggregate.py'), '--output-dir', str(managed)]
            result = subprocess.run(bound, cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((managed / 'aggregate.json').read_bytes(), (root / 'evidence/aggregate.json').read_bytes())
            fresh = root / 'new.json'
            run = subprocess.run(command + ['--output', str(fresh)], cwd=temporary, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(fresh.read_bytes(), (root / 'evidence/aggregate.json').read_bytes())
            refused = subprocess.run(command + ['--output', str(fresh)], capture_output=True)
            self.assertNotEqual(refused.returncode, 0)
            fresh.write_text('{}\n')
            changed = subprocess.run(command + ['--check', str(fresh)], capture_output=True)
            self.assertNotEqual(changed.returncode, 0)
            raw = root / 'published-report.md'
            raw.write_bytes(raw.read_bytes() + b'\n')
            changed = subprocess.run(command, capture_output=True)
            self.assertNotEqual(changed.returncode, 0)
            self.assertEqual(changed.stdout, b'')

    def test_standalone_command_matches_declaration(self):
        definition = json.loads((HERE / 'project/steps/recompute.json').read_text())
        self.assertEqual(definition['run']['command'], ['python', 'aggregate.py', '--output-dir', '{output}'])
        self.assertEqual(definition['run']['sources'], ['aggregate.py', 'published-report.md', 'provenance.json'])
        self.assertEqual(definition['run']['outputs']['summary']['path'], 'aggregate.json')
        self.assertEqual(json.loads((HERE / 'project/environments/cpu.json').read_text())['packages'], {})


if __name__ == '__main__':
    unittest.main()
