"""Only temporary synthetic adapters are executed in these tests."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tutor_batch as batch


class TutorBatch(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.first = self.root / "first"
        self.first.mkdir()
        self.receipt = self.root / "collection.private.json"
        self.adapter = self.root / "synthetic adapter.py"

    def test_shuffled_once_with_exact_input_isolated_workdirs_and_private_receipt(self):
        self.adapter.write_text("""
import codecs, json, os, sys
from pathlib import Path
assert len(sys.argv) == 1 and sys.dont_write_bytecode
assert all(codecs.lookup(s.encoding).name == 'utf-8' for s in (sys.stdin, sys.stdout))
assert not list(Path.cwd().iterdir())
Path('scratch').touch()
data = sys.stdin.buffer.read()
with Path(__file__).with_suffix('.log').open('a', encoding='utf-8') as log:
    print(json.dumps([json.loads(data)['n'], str(Path.cwd())]), file=log)
print(os.environ['SYNTHETIC_KEY'], file=sys.stderr)
sys.stdout.buffer.write(data)
""", encoding="utf-8")
        packets = {"Ada": '{ "n": 1, "text": "¿Qué?" }\r\n'.encode("utf-8"), "c02": b'{"n":2}'}
        with patch.object(batch.random, "shuffle", side_effect=lambda order: order.reverse()), \
                patch.dict(os.environ, SYNTHETIC_KEY="secret", PYTHONIOENCODING="ascii"):
            result = batch.collect(self.root, packets, self.adapter)
        self.assertEqual(result, dict(order=["c02", "Ada"], cases={"c02": "returned", "Ada": "returned"}))
        self.assertEqual(json.loads(self.receipt.read_bytes()), result)
        calls = [json.loads(line) for line in self.adapter.with_suffix(".log").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([n for n, cwd in calls], [2, 1])
        self.assertNotEqual(calls[0][1], calls[1][1])
        for _, cwd in calls:
            self.assertFalse(Path(cwd).exists())
        for key, raw in packets.items():
            self.assertEqual((self.first / (key + ".json")).read_bytes(), raw)
        if os.name == "posix":
            self.assertEqual(self.receipt.stat().st_mode & 0o077, 0)

    def test_record_invalid_outputs_and_continue_past_nonzero_without_retries(self):
        self.adapter.write_text(r"""
import json, sys
from pathlib import Path
mode = json.load(sys.stdin)
with Path(__file__).with_suffix('.log').open('a') as log:
    print(mode, file=log)
if mode == 'failed':
    print('discard partial output')
    sys.exit('private error details')
if mode == 'broken':
    sys.stdout.buffer.write(b'\xff\x00{bad\r\n')
if mode == 'huge':
    sys.stdout.buffer.write(b'x' * (1024 * 1024 + 25))
""", encoding="utf-8")
        packets = {k: json.dumps(k).encode() for k in ("failed", "empty", "broken", "huge")}
        with patch.object(batch.random, "shuffle", return_value=None):
            result = batch.collect(self.root, packets, self.adapter)
        self.assertEqual(result["cases"], dict(failed="nonzero", empty="returned", broken="returned", huge="oversized"))
        self.assertEqual(self.adapter.with_suffix(".log").read_text().splitlines(), list(packets))
        self.assertFalse((self.first / "failed.json").exists())
        self.assertEqual((self.first / "empty.json").read_bytes(), b"")
        self.assertEqual((self.first / "broken.json").read_bytes(), b"\xff\x00{bad\r\n")
        self.assertEqual((self.first / "huge.json").read_bytes(), b"x" * (1024 * 1024 + 1))
        self.assertEqual(json.loads(self.receipt.read_bytes()), result)

    def test_timeout_leaves_no_output_and_blocks_rerun_even_when_first_is_empty(self):
        self.adapter.write_text("import time\nprint('partial', flush=True)\ntime.sleep(10)\n", encoding="utf-8")
        packets = {"A": b" " * 200000 + b"{}"}
        with patch.object(batch, "TIMEOUT", 0.25):
            self.assertEqual(batch.collect(self.root, packets, self.adapter)["cases"], {"A": "timeout"})
        self.assertFalse(list(self.first.iterdir()))
        original = self.receipt.read_bytes()
        with patch.object(batch.subprocess, "run") as run, self.assertRaisesRegex(ValueError, "receipt"):
            batch.collect(self.root, packets, self.adapter)
        run.assert_not_called()
        self.assertEqual(self.receipt.read_bytes(), original)

    def test_launch_error_and_interruption_preserve_the_order_and_no_exception_details(self):
        self.adapter.touch()
        with patch.object(batch.subprocess, "run", side_effect=[OSError("private path"), KeyboardInterrupt]), \
                self.assertRaises(KeyboardInterrupt):
            batch.collect(self.root, {"a": b"{}", "b": b"{}"}, self.adapter)
        receipt = json.loads(self.receipt.read_bytes())
        first, second = receipt["order"]
        self.assertEqual(receipt, dict(order=[first, second], cases={first: "error", second: "pending"}))
        self.assertFalse(list(self.first.iterdir()))

    def test_preflight_rejects_invalid_adapter_case_ids_or_any_previous_attempt(self):
        self.adapter.touch()
        other = self.adapter.with_suffix(".txt")
        other.touch()
        packets = {"a": b"{}", "b": b"{}"}
        with patch.object(batch.subprocess, "run") as run:
            for script in (other, self.root / "absent.py"):
                with self.assertRaises(ValueError):
                    batch.collect(self.root, packets, script)
            for invalid in ({}, {"../a": b"{}"}, {"A": b"{}", "a": b"{}"}, {"NUL": b"{}"}):
                with self.assertRaises(ValueError):
                    batch.collect(self.root, invalid, self.adapter)
            (self.first / "b.json").write_bytes(b"untouched")
            with self.assertRaisesRegex(ValueError, "first"):
                batch.collect(self.root, packets, self.adapter)
        run.assert_not_called()
        self.assertEqual((self.first / "b.json").read_bytes(), b"untouched")
        self.assertFalse(self.receipt.exists())


if __name__ == "__main__":
    unittest.main()
