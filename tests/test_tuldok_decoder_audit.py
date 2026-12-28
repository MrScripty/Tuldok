"""Byte-level checks for the optional decoder validation audit."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


CODE = Path(__file__).resolve().parents[1] / 'examples/byte-decoder/code'


class DecoderAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np
        except ImportError as error:
            raise unittest.SkipTest('Install NumPy for the decoder.') from error
        cls.np = np
        with patch.object(sys, 'path', [str(CODE.parent / 'audit'), str(CODE), *sys.path]), patch.dict(sys.modules):
            for name in ('corpus', 'validation_audit'):
                sys.modules.pop(name, None)
            cls.audit = importlib.import_module('validation_audit')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.train = self.root / 'train.bin'
        self.panel = self.root / 'validation.npz'
        self.out = self.root / 'output'
        self.source = self.root / 'sample.py'
        self.raw = 'Café alpha beta gamma\r\n'.encode()
        self.window = b'alpha beta gamma' + b'x' * 113
        self.source.write_bytes(b'prefix' + self.window + b'tail')
        self.records = [
            dict(name=name, split=split, size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            for name, split, raw in [('one.py', 'train', self.raw), ('copy.py', 'train', self.raw),
                                     ('pkg/sample.py', 'validation', self.source.read_bytes())]]
        self.np.array(list(zip([256, *self.raw], [*self.raw, 257])), dtype='<u2').tofile(self.train)
        self.save_panel(self.window)

    def save_panel(self, raw, case='pkg/sample.py@6'):
        self.np.savez(self.panel, ids=[case], data=self.np.frombuffer(raw, dtype='u1')[None, :])

    def build(self):
        inventory = [('validation', 'pkg/sample.py', self.source), ('test', 'other.py', self.root / 'absent')]
        with patch.object(self.audit.corpus, 'CASES', 1), patch.object(self.audit.corpus, 'inventory', return_value=inventory):
            self.audit.build(self.records, self.train, self.panel, self.out)

    def test_exact_text_deduplication_and_case_identity(self):
        self.build()
        a, b = [json.loads(line) for line in (self.out / 'records.jsonl').read_bytes().splitlines()]
        self.assertEqual((a['id'], a['split'], a['meta']['source']), ('one.py', 'train', 'one.py'))
        self.assertEqual((self.out / a['path']).read_bytes(), self.raw)
        self.assertEqual(b['text'].encode(), self.window)
        self.assertEqual((b['split'], b['meta']['source'], b['meta']['case']),
                         ('validation', 'pkg/sample.py', 'pkg/sample.py@6'))
        from tuldok_project import contamination, integrity
        product = dict(directory=str(self.out), id='abc', reference='datasets/audit',
                       content_sha256=integrity.tree_digest(self.out))
        result = contamination.compare(product, product, train_split='train', benchmark_split='validation',
                                       group_by=['meta.source'], phrase_words=2)
        self.assertEqual(result['examples'], [dict(benchmark=b['id'], training_by_reason=dict(phrase='one.py'))])

    def test_every_pair_and_boundary_is_checked(self):
        original = self.train.read_bytes()
        for index in (0, 2, 4, 7, len(original) - 1):
            changed = bytearray(original)
            changed[index] ^= 1
            self.train.write_bytes(changed)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.build()
        for damaged in (original[:-1], original + b'!'):
            self.train.write_bytes(damaged)
            with self.assertRaises(ValueError):
                self.build()
        self.assertFalse((self.out / 'records.jsonl').exists())

    def test_consistent_pair_substitution_and_wide_tokens(self):
        original = bytearray(self.train.read_bytes())
        for index in (2, 3):
            changed = original.copy()
            changed[index] ^= 1
            changed[index + 2] ^= 1
            self.train.write_bytes(changed)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.build()

    def test_duplicate_inventory_and_repeated_validation_source(self):
        self.records.append(self.records[-1])
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.build()
        self.records.pop()
        self.np.savez(self.panel, ids=['pkg/sample.py@6'] * 2, data=self.np.stack(
            [self.np.frombuffer(self.window, dtype='u1')] * 2))
        inventory = [('validation', 'pkg/sample.py', self.source)]
        with patch.object(self.audit.corpus, 'CASES', 2), patch.object(self.audit.corpus, 'inventory', return_value=inventory):
            with self.assertRaisesRegex(ValueError, 'repeated'):
                self.audit.build(self.records, self.train, self.panel, self.out)

    def test_refuse_wrong_case_source_offset_bytes_and_shape(self):
        for case in ('pkg/sample.py@5', 'one.py@6', 'pkg/sample.py@-1', 'missing.py@6'):
            self.save_panel(self.window, case)
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.build()
        for value in (self.window[:-1], self.window[::-1]):
            self.save_panel(value)
            with self.assertRaises(ValueError):
                self.build()
        self.save_panel(self.window)
        self.source.write_bytes(self.source.read_bytes() + b'!')
        with self.assertRaises(ValueError):
            self.build()

    def test_full_context_source_must_match_through_the_last_byte(self):
        window = self.window + b'y' * 384
        self.source.write_bytes(b'prefix' + window)
        self.records[-1].update(size=self.source.stat().st_size,
                                sha256=hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.save_panel(window[:-1] + b'z')
        with self.assertRaisesRegex(ValueError, 'pinned source'):
            self.build()
        self.save_panel(window)
        self.build()

    def test_no_silent_replacement_for_split_utf8(self):
        raw = b'prefix' + self.window[:-1] + 'é'.encode()
        self.source.write_bytes(raw)
        self.records[-1].update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        self.save_panel(raw[6:-1])
        with self.assertRaisesRegex(ValueError, 'UTF-8'):
            self.build()
