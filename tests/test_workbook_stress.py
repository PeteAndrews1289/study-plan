"""Exercise workbook count/byte limits offline. No model or network access."""
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from workbook_stress import benchmark, diagram, fixture
from review_protocol import decode_response
from revise_workbook import read_saved
from tutor_invoke import generate
from tutor_server import Handler, _render
from visual_engine import VisualBook, compile_visual


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def post(path, endpoint, body):
    """Run the local POST handler over a byte stream, including the real save."""
    handler = Handler.__new__(Handler)
    handler.server = Mock(book=path, route="/session/", host="127.0.0.1", origin="http://127.0.0.1")
    handler.server.start_review.return_value = (202, {"state": "running"})
    handler.command = "POST"
    handler.path = handler.server.route + endpoint
    handler.headers = Message()
    handler.headers["Origin"] = handler.server.origin
    handler.headers["Host"] = handler.server.host
    handler.headers["Content-Type"] = "application/json"
    handler.headers["Content-Length"] = str(len(body))
    handler.rfile = BytesIO(body)
    handler.connection = Mock()
    handler.reply = Mock()
    handler.do_POST()
    handler.reply.assert_called_once()
    return handler.reply.call_args[0][0], handler.server.start_review.call_count


class WorkbookStressTests(unittest.TestCase):
    def test_generated_history_and_editable_last_lesson(self):
        course, state = fixture(192)
        self.assertEqual((course, state), read_saved(_render(course, state)))
        self.assertEqual(len(course["objectives"]), 64)
        self.assertEqual(sum("tutor" in item for item in course["paths"][0]["lessons"]), 190)
        self.assertFalse(state["paths"][0]["log"][-1]["finished"])
        small = benchmark(3, 1)
        self.assertEqual(small["completed"], 2)
        self.assertEqual(set(small["median_ms"]), {"build", "read", "evidence"})
        self.assertNotIn("history", small)

    def test_visual_count_excludes_exact_repeats(self):
        book = VisualBook()
        for n in range(1, 65):
            book.include(diagram(n), 1)
        book.include(diagram(2), 1)
        self.assertEqual(len(book.plans), 64)
        with self.assertRaisesRegex(ValueError, "64 different"):
            book.include(diagram(65), 1)

    def test_visual_table_and_aggregate_budget(self):
        self.assertEqual(len(compile_visual(diagram(1, 256), 1)["frames"]), 256)
        with self.assertRaisesRegex(ValueError, "256 combinations"):
            compile_visual(diagram(1, 257), 1)
        baseline = VisualBook()
        baseline.include(diagram(1), 1)
        # Simulate the preceding plans' compiled byte count, keeping the last plan real.
        for extra in (0, 1):
            book = VisualBook()
            book.size = 3_000_000 - baseline.size + extra
            if extra:
                with self.assertRaisesRegex(ValueError, "3 MB"):
                    book.include(diagram(1), 1)
            else:
                book.include(diagram(1), 1)
                self.assertEqual(book.size, 3_000_000)

    def test_codex_input_counts_utf8_bytes_before_starting_any_process(self):
        reply = dict(mode="review", skills=[], feedback=dict(observed="Counted.", focus="Rows.",
                                                             plan="Find capacity.", verify="Try again."))

        def simulate(cmd, **options):
            # The byte limit applies to evidence before a long trusted guide
            # is moved from the Windows command line into the same pipe.
            payload = options["input"]
            if cmd[-1] == "-":
                guide, payload = payload.split(b"\n\n<stdin>\n")
                self.assertTrue(guide)
                payload, tail = payload.split(b"\n</stdin>\n")
                self.assertEqual(tail, b"")
            self.assertEqual(len(payload), 320000)
            self.assertEqual(json.loads(payload), {"number": 1, "history": info["history"]})
            result = Path(cmd[cmd.index("--output-last-message")+1])
            result.write_bytes(encoded(reply))
            return subprocess.CompletedProcess(cmd, 0)

        info = dict(number=1, history=[dict(reflection="café")])
        info["history"][0]["reflection"] += "a" * (320000 - len(encoded(info)))
        info["basis"] = "original"
        with patch("tutor_invoke.subprocess.run", side_effect=simulate) as run:
            self.assertEqual(generate("dummy", info)["basis"], "original")
            info["history"][0]["reflection"] += "x"
            with self.assertRaisesRegex(RuntimeError, "too long"):
                generate("dummy", info)
            self.assertEqual(run.call_count, 1)

    def test_one_mib_raw_reply_includes_whitespace(self):
        info = dict(number=1, basis="original")
        good = encoded(dict(mode="review", skills=[], feedback=dict(observed="Counting café seats.",
                            focus="Rows.", plan="Recount.", verify="Check totals."))).ljust(1024**2, b" ")
        self.assertEqual(decode_response(info, good)["basis"], "original")
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            decode_response(info, good+b" ")

    def test_oversize_save_preserves_the_old_copy_and_valid_retry_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / "fixture.private.html"
            course, state = fixture(3)
            original = _render(course, state).encode("utf-8")
            book.write_bytes(original)
            state["revision"] += 1
            state["paths"][0]["log"][-1]["attempts"][-2]["input"] = "19"
            body = encoded(dict(version=1, revision=3, progress=state)).ljust(8*1024**2, b" ")
            self.assertEqual(post(book, "save", body+b" "), (413, 0))
            self.assertEqual(book.read_bytes(), original)
            self.assertEqual(post(book, "save", body), (200, 0))
            self.assertEqual(read_saved(book.read_text(encoding="utf-8")), (course, state))

    def test_review_trigger_and_model_reply_have_different_budgets(self):
        body = encoded(dict(version=1, revision=3, number=1)).ljust(512, b" ")
        self.assertEqual(post(None, "review", body+b" "), (413, 0))
        self.assertEqual(post(None, "review", body), (202, 1))


if __name__ == "__main__":
    unittest.main()
