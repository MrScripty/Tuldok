"""Pure stdlib relay tests use synthetic logs, not trial participants or research."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / 'docs/plans/saved-evidence/relay.py'
spec = importlib.util.spec_from_file_location('saved_evidence_relay', MODULE)
relay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relay)


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.log = self.root / 'events.jsonl'

    def write(self, events, tail=b''):
        self.log.write_bytes(b''.join(json.dumps(e).encode() + b'\n' for e in events) + tail)

    def test_only_participant_responses_and_incremental_cursor(self):
        self.write([
            {'type': 'start', 'owner_secret': 'PRIVATE'},
            {'type': 'request', 'request': 'read methods.md', 'response': 'café',
             'accepted': True, 'owner_error': 'PRIVATE', 'ready_s': 1},
            {'type': 'request', 'request': 'bad', 'response': 'Refused', 'owner_error': '/PRIVATE/path'},
            {'type': 'request', 'request': 'rows K1 f64', 'response': None},
            {'type': 'end', 'status': 'timeout', 'owner_secret': 'PRIVATE'}])
        one = relay.transcript(self.log, limit=1)
        self.assertEqual(one['next_request'], 1)
        self.assertEqual(one['responses'][0]['response'], 'café')
        two = relay.transcript(self.log, after=one['next_request'])
        self.assertEqual(two['next_request'], 3)
        self.assertEqual(two['responses'], [{'request_number': 2, 'request': 'bad', 'response': 'Refused'}])
        self.assertEqual(two['withheld_requests'], [3])
        self.assertNotIn('PRIVATE', json.dumps([one, two]))
        self.assertEqual(relay.transcript(self.log, after=3)['responses'], [])

    def test_partial_last_line_waits_until_next_export(self):
        self.write([{'type': 'request', 'request': 'index', 'response': '{}'}], b'{"type":"request"')
        self.assertEqual(relay.transcript(self.log)['next_request'], 1)
        with self.log.open('ab') as f:
            f.write(b',"request":"read methods.md","response":"method"}\n')
        self.assertEqual(relay.transcript(self.log, after=1)['next_request'], 2)

    def test_bad_logs_and_out_of_range_cursor_are_refused(self):
        for raw in (b'[]\n', b'{"type":"request","request":1,"response":"x"}\n',
                    b'{"type":"request","request":"x","response":NaN}\n',
                    b'{"type":"request","type":"request"}\n'):
            self.log.write_bytes(raw)
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                relay.transcript(self.log)
        self.write([])
        with self.assertRaises(ValueError):
            relay.transcript(self.log, after=1)
        with self.assertRaises(ValueError):
            relay.transcript(self.log, after=-1)

    def test_source_symlinks_and_fifos_refused(self):
        self.write([])
        link = self.root / 'link'
        link.symlink_to(self.log)
        with self.assertRaises(OSError):
            relay.transcript(link)
        fifo = self.root / 'fifo'
        os.mkfifo(fifo)
        with self.assertRaises(ValueError):
            relay.transcript(fifo)

    def test_publication_is_private_complete_and_exclusive(self):
        report = {'format': 'tuldok_trial_relay_v1', 'responses': ['café']}
        path = self.root / 'relay.json'
        relay.publish(path, report)
        self.assertEqual(json.loads(path.read_bytes()), report)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            relay.publish(path, {'edited': True})
        self.assertEqual(json.loads(path.read_bytes()), report)
        link = self.root / 'destination-link'
        link.symlink_to(path)
        with self.assertRaises(FileExistsError):
            relay.publish(link, report)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ['destination-link', 'relay.json'])
