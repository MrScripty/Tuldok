"""Local scripted checks of the owner gateway; no agent trials."""
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1] / "docs/plans/case-context-trial/runner.py"
SPEC = importlib.util.spec_from_file_location("case_context_trial_runner", SOURCE)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class GatewayTests(unittest.TestCase):
    REV = "1" * 40
    INPUTS = {"packet/notes/methods.md": b"authored shared methods\n",
              "reports/development--candidate.json": b'{"pinned":true}\n'}

    def dispatch(self, request, route="candidate"):
        return runner.dispatch(request, route, self.REV, self.INPUTS)

    def test_shared_access_and_index_parity(self):
        for request in ("index", "read notes/methods.md"):
            self.assertEqual(self.dispatch(request, "flat"), self.dispatch(request))
        self.assertEqual(self.dispatch("read notes/methods.md")[1].encode(), self.INPUTS["packet/notes/methods.md"])
        manifest = json.loads(self.dispatch("index")[1])
        self.assertEqual(manifest["source_revision"], self.REV)
        self.assertEqual(manifest["files"], sorted(runner.PACKET))
        self.assertEqual(len(manifest["files"]), 11)

    def test_candidate_replays_exact_stdout_only(self):
        line = "case-context development candidate"
        ok, response = self.dispatch(line)
        self.assertTrue(ok)
        self.assertEqual(response.encode(), self.INPUTS["reports/development--candidate.json"])
        self.assertEqual(self.dispatch(line, "flat"), (False, runner.REFUSAL))

    def test_malformed_and_private_paths_always_refuse(self):
        attempts = [
            "", "read /etc/passwd", "read ../controls/rubric.md", "read controls/task.md",
            "read results/../notes/methods.md", "read ./notes/methods.md", "read notes/methods.md extra",
            "case-context unknown baseline", "case-context development alt", "case-context",
            "read notes/methods.md\nfinish example", "index\x00", "index\t",
            "\ud800", "🌱" * 130, "finish example",
        ]
        for route in ("flat", "candidate"):
            for request in attempts:
                with self.subTest(route=route, request=request):
                    self.assertEqual(self.dispatch(request, route), (False, runner.REFUSAL))

    def test_seed_balances_adjacent_blocks(self):
        for seed in (0, 1, 45, 42):
            order = runner.trial_order(seed)
            self.assertEqual(order, runner.trial_order(seed))
            self.assertEqual(len(order), 6)
            self.assertEqual([block for block, _ in order], [1, 1, 2, 2, 3, 3])
            self.assertEqual([route for _, route in order].count("flat"), 3)
            self.assertNotEqual(order[0][1], order[2][1])
            self.assertEqual(order[0][1], order[4][1])

    def test_session_logs_capped_and_refused_without_over_cap_payload(self):
        slot = {"id": "a" * 12, "block": 1, "route": "candidate"}
        allocation = {"launch_order": [slot], "fixture_revision": self.REV}
        inputs = {"controls/task.md": b"Task\n", **self.INPUTS}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            answer = root / "answer.md"
            answer.write_text("first submitted answer", encoding="utf-8")
            args = SimpleNamespace(out=root, trial_id=slot["id"])
            entries = ["", "request read ../no"] + ["request index"] * 20 + [f"finish {answer}"]
            with mock.patch.object(runner, "load", return_value=(allocation, inputs)), \
                    mock.patch("builtins.input", side_effect=entries), mock.patch("sys.stdout", new=io.StringIO()):
                runner.session(args)
                with self.assertRaisesRegex(ValueError, "never rerun"):
                    runner.session(args)
            result = json.loads((root / f"result-{slot['id']}.json").read_bytes())
            events = [json.loads(line) for line in (root / f"events-{slot['id']}.jsonl").read_bytes().splitlines()]
        self.assertEqual(result["requests"], 21)
        self.assertEqual(result["failed_requests"], 2)
        self.assertEqual(result["over_cap_requests"], 1)
        self.assertEqual(result["answer_words"], 3)
        self.assertEqual(result["answer"], "first submitted answer")
        self.assertEqual(sum("response" in e for e in events), 20)
        self.assertNotIn("response", next(e for e in events if e["type"] == "over-cap"))

    def test_invalid_utf8_refusal_cannot_poison_later_relay(self):
        slot = {"id": "a" * 12, "block": 1, "route": "candidate"}
        allocation = {"launch_order": [slot], "fixture_revision": self.REV}
        inputs = {"controls/task.md": b"Task\n", **self.INPUTS}
        invalid = b"request read \xff".decode("utf-8", "surrogateescape")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            args = SimpleNamespace(out=root, trial_id=slot["id"])
            with mock.patch.object(runner, "load", return_value=(allocation, inputs)), \
                    mock.patch("builtins.input", side_effect=["", invalid, "request index", "stop"]), \
                    mock.patch("sys.stdout", new=io.StringIO()):
                runner.session(args)
            events = [json.loads(line) for line in
                      (root / f"events-{slot['id']}.jsonl").read_bytes().splitlines()]
        requests = [event for event in events if event["type"] == "request"]
        # Exercise the same serialization boundary as the frozen relay.
        json.dumps(requests, ensure_ascii=False).encode("utf-8")
        self.assertEqual(requests[0]["request"], "<request is not valid UTF-8>")
        self.assertEqual(requests[0]["response"], runner.REFUSAL)
        self.assertFalse(requests[0]["accepted"])
        self.assertEqual(requests[1]["request"], "index")
        self.assertTrue(requests[1]["accepted"])

    def test_size_and_symlink_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = root / "raw"
            raw.write_bytes(b"x" * (runner.FILE_CAP + 1))
            with self.assertRaisesRegex(ValueError, "bounded"):
                runner.plain(raw, runner.FILE_CAP)
            link = root / "link"
            link.symlink_to(raw)
            with self.assertRaises(OSError):
                runner.plain(link, runner.FILE_CAP + 1)
        self.assertEqual(runner.FILE_CAP, 3072)
        self.assertEqual(runner.PACKET_CAP, 16384)


if __name__ == "__main__":
    unittest.main()
