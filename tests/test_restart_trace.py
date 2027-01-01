"""Evidence must cover every update of each attempt, including discarded updates."""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project import folder, restart_trace as traces
from tuldok_project.errors import ProjectError


class Trace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.control = self.root/'ref'
        self.first, self.last = (self.root/key/'trace.jsonl' for key in ('a', 'b'))
        for path in (self.first, self.last):
            path.parent.mkdir()
        self.rows = [dict(step=i, batch=[i-1, 1], loss=float(i), lr=0.001) for i in range(1, 6)]
        choice = dict(run='a'*32, step=2, identity='c'*64)
        self.chain = [(self.first.parent, dict(run=choice['run'], selected=choice)),
                      (self.last.parent, dict(run='b'*32, selected=None))]
        self.write(self.control, self.rows)
        self.write(self.first, self.rows[:4])
        self.write(self.last, self.rows[2:])
        (self.last.parent/'continuation.json').write_text(json.dumps(dict(
            parent_run=choice['run'], restored_step=2, parent_checkpoint=choice['identity'], restore_seconds=0.1)))

    def write(self, path, rows):
        path.write_text(''.join(json.dumps(r)+'\n' for r in rows))

    def compare(self, through=5, limits=None):
        return traces.compare(self.control, self.chain, through, limits)

    def test_confirmation_must_survive_the_whole_comparison(self):
        path = self.last.parent/'continuation.json'
        raw = path.read_bytes()
        copy = self.root/'copy'
        line = traces._Trace.line

        def change(reader):
            if reader.label == 'Control' and reader.count == 3:
                if action == 'edit':
                    stat = path.stat()
                    path.write_bytes(raw.replace(b'0.1', b'0.2'))
                    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                elif action == 'replace':
                    copy.write_bytes(raw)
                    copy.replace(path)
                else:
                    path.unlink()
                    if action == 'link':
                        copy.write_bytes(raw)
                        path.symlink_to(copy)
            return line(reader)

        for action in ('replace', 'edit', 'link', 'remove'):
            with self.subTest(action=action), patch.object(traces._Trace, 'line', change):
                with self.assertRaisesRegex(ProjectError, 'continuation.json') as failure:
                    self.compare()
                self.assertEqual(failure.exception.code, 'stale')
            path.unlink(missing_ok=True)
            path.write_bytes(raw)
            self.assertEqual(self.compare()['status'], 'exact')

    def test_confirmation_growth_after_open_cannot_bypass_the_limit(self):
        path = self.last.parent/'continuation.json'
        raw = path.read_bytes()
        path.write_bytes(raw.ljust(4096))
        self.assertEqual(self.compare()['status'], 'exact')
        opened = os.fdopen

        def grow(fd, *args, **kwargs):
            if os.path.samestat(os.fstat(fd), path.stat()):
                path.write_bytes(raw.ljust(4097))
            return opened(fd, *args, **kwargs)

        with patch.object(os, 'fdopen', grow), self.assertRaisesRegex(ProjectError, 'continuation.json'):
            self.compare()
        self.assertEqual(path.stat().st_size, 4097)

    def test_counts_digests_and_numeric_tolerances(self):
        result = self.compare()
        self.assertEqual(result['status'], 'exact')
        self.assertEqual(result['control_sha256'], hashlib.sha256(self.control.read_bytes()).hexdigest())
        self.assertEqual(result['repeated'], 2)
        for item, path in zip(result['attempts'], [self.first, self.last]):
            self.assertEqual(item['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        self.rows[2]['loss'] = 3.125
        self.rows[3]['lr'] = 0.001001
        self.write(self.last, self.rows[2:])
        result = self.compare(limits={'loss': (0.125, 0)})
        self.assertEqual(result['first_difference']['step'], 3)
        self.assertEqual(result['first_mismatch']['step'], 4)
        self.assertFalse(result['retained_match'])
        within = self.compare(limits={'loss': (0.125, 0), 'lr': (0, 0.002)})
        self.assertEqual(within['status'], 'within-tolerance')
        self.assertIsNone(within['first_mismatch'])
        self.assertTrue(within['retained_match'])
        self.assertEqual(within['attempts'][1]['differing_rows'], 2)

    def test_large_relative_tolerance_cannot_hide_opposite_extremes(self):
        self.write(self.control, [*self.rows[:4], dict(self.rows[4], loss=1e308)])
        self.write(self.last, [*self.rows[2:4], dict(self.rows[4], loss=-1e308)])
        self.assertEqual(self.compare(limits={'loss': [0, 1.8]})['status'], 'different')

    def test_offsets_and_scalar_types_are_exact(self):
        for value in ([2, True], [2, 1.0], [4], 'other'):
            self.write(self.last, [dict(self.rows[2], batch=value), *self.rows[3:]])
            self.assertEqual(self.compare()['first_mismatch']['fields'], ['batch'])
        self.write(self.last, [dict(self.rows[2], loss=3), *self.rows[3:]])
        self.assertEqual(self.compare()['status'], 'different')
        with self.assertRaises(ValueError):
            self.compare(limits={'loss': [0, 1]})

    def test_bad_limits_and_truncated_evidence_cannot_pass(self):
        for value in ({'step': [1, 1]}, {'batch': [1, 1]}, {'missing': [0, 1]}, {'lr': [True, 1]},
                      {'lr': [-1, 0]}, {'lr': [math.inf, 0]}, {'lr': [math.nan, 0]}, {'lr': [1]}, []):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.compare(limits=value)
        for end in (1, 2, 4, 6, True, '5'):
            with self.subTest(end=end), self.assertRaises(ValueError):
                self.compare(through=end)
        for path in (self.control, self.first, self.last):
            raw = path.read_bytes()
            for content in (b'', raw[:-1], raw+raw, raw.split(b'\n', 1)[1], b'x'*65536+b'\n',
                            raw.replace(b'"step"', b'"step":1,"step"', 1),
                            raw.replace(b'0.001', b'1e500', 1), raw.replace(b'0.001', b'NaN', 1),
                            raw.replace(b'"lr"', b'"new"', 1)):
                path.write_bytes(content)
                with self.subTest(path=path, raw=content[:12]), self.assertRaises(ValueError):
                    self.compare()
            path.write_bytes(raw)
        with patch.object(traces, 'MAX_BYTES', max(p.stat().st_size for p in (self.control,self.first,self.last))):
            with self.assertRaisesRegex(ValueError, 'combined'):
                self.compare()

    def test_identical_late_rows_still_require_strict_measurements(self):
        for change in (b'"loss":1,"loss":2', b'"loss":1e500', b'"loss":NaN', b'"loss":"\xff"',
                       b'"loss":[[1]]', b'"loss":null', b'"other":1', b'"step":5', b'"loss":1,'):
            with self.subTest(change=change):
                line = b'{"step":5,"batch":[4,1],"lr":0.001,' + change + b'}\n'
                for path, rows in ((self.control, self.rows[:4]), (self.last, self.rows[2:4])):
                    self.write(path, rows)
                    with path.open('ab') as stream:
                        stream.write(line)
                with self.assertRaisesRegex(ValueError, 'Control.*step 5'):
                    self.compare()

    def test_changed_attempt_field_set_and_late_wrong_tolerance_type(self):
        for change in ({'new': 5}, {'lr': 1}):
            with self.subTest(change=change):
                self.write(self.last, [*self.rows[2:4], dict(self.rows[4], **change)])
                with self.assertRaisesRegex(ValueError, 'step 5|Only float'):
                    self.compare(limits={'lr': [1, 0]})

    def test_growth_at_eof_refused_after_reading_the_original_bytes(self):
        original = traces._Trace.line

        def append(reader):
            if reader.count == 5 and reader.label == 'Control':
                with self.control.open('ab') as stream:
                    stream.write(b'{}\n')
            return original(reader)

        with patch.object(traces._Trace, 'line', append), self.assertRaisesRegex(ValueError, 'Control grew'):
            self.compare()

    def test_changed_or_linked_logs_refused_even_after_an_earlier_difference(self):
        self.write(self.first, [dict(self.rows[0], loss=5.0), *self.rows[1:4]])
        original = traces._Trace.line

        def replace(reader):
            if reader.count == 3 and reader.label == 'Control':
                copy = self.root/'new'
                copy.write_bytes(self.first.read_bytes())
                copy.replace(self.first)
            return original(reader)

        with patch.object(traces._Trace, 'line', replace), self.assertRaisesRegex(ValueError, 'changed'):
            self.compare()
        moved = self.root/'data'
        self.last.rename(moved)
        self.last.symlink_to(moved)
        with self.assertRaises(folder.Unsafe):
            self.compare()
        self.last.unlink()
        moved.rename(self.last)
        renamed = self.root/'real'
        self.first.parent.rename(renamed)
        self.first.parent.symlink_to(renamed)
        with self.assertRaises((OSError, folder.Unsafe)):
            self.compare()

    def test_identifies_the_broken_attempt_and_update(self):
        run = self.chain[1][1]['run']
        self.last.write_bytes(self.last.read_bytes()+b'bad\n')
        with self.assertRaisesRegex(ValueError, run+'.*final step'):
            self.compare()
        self.last.write_bytes(b'bad\n')
        with self.assertRaisesRegex(ValueError, run+'.*step 3'):
            self.compare()
        self.last.unlink()
        with self.assertRaisesRegex(ValueError, run+'.*trace.jsonl'):
            self.compare()

    def test_same_file_cannot_supply_its_own_control(self):
        self.control.unlink()
        os.link(self.first, self.control)
        self.write(self.control, self.rows)
        with self.assertRaisesRegex(ValueError, 'distinct'):
            self.compare()
