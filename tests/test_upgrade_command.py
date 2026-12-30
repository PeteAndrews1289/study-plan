"""An offline upgrade creates a distinct private copy without opening the old page."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_recovery import backups
from test_upgrade import ROOT, export, legacy, read_saved

sys.path.insert(0, str(ROOT))
import study


class UpgradeCommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.book = self.folder / "Former course.private.html"
        self.copy = self.folder / "Nouveau cours 手描き.private.html"
        self.book.write_bytes(export(legacy()).encode("utf-8"))
        self.addCleanup(setattr, sys, "path", sys.path[:])
        self.addCleanup(setattr, sys, "dont_write_bytecode", sys.dont_write_bytecode)

    def test_every_supported_capture_gets_its_own_new_identity(self):
        ids = set()
        for origin, data in backups():
            with self.subTest(origin=origin), redirect_stdout(io.StringIO()):
                old = ("<script>old_runtime()</script>" + export(data)).encode("utf-8-sig")
                self.book.write_bytes(old)
                self.book.chmod(stat.S_IREAD)
                destination = self.folder / (origin + ".private.html")
                try:
                    study.upgrade(self.book, destination)
                finally:
                    self.book.chmod(stat.S_IWRITE | stat.S_IREAD)
                html = destination.read_text(encoding="utf-8")
                course, state = read_saved(html)
                self.assertNotIn("old_runtime()", html)
                self.assertIn("<!doctype html>", html.lower())
                self.assertEqual(course, data["course"])
                self.assertNotIn(state["copy"], ids)
                self.assertNotEqual(state["copy"], data["progress"].get("copy"))
                ids.add(state["copy"])
                self.assertEqual(state, dict(data["progress"], copy=state["copy"], revision=0))
                self.assertEqual(self.book.read_bytes(), old)
                if os.name != "nt":
                    self.assertEqual(destination.stat().st_mode & 0o077, 0)

    def test_new_answer_rules_do_not_block_recovery_of_an_old_workbook(self):
        data = legacy()
        data["course"]["paths"][0]["lessons"][-1]["steps"][0]["answers"] = ["two\nlines"]
        self.book.write_bytes(export(data).encode("utf-8"))
        with redirect_stdout(io.StringIO()):
            study.upgrade(self.book, self.copy)
        course, progress = read_saved(self.copy.read_text(encoding="utf-8"))
        self.assertEqual(course, data["course"])
        self.assertEqual(progress["paths"], data["progress"]["paths"])

    def test_unusable_inputs_leave_no_output(self):
        data = legacy()
        malformed = [b"broken", (ROOT / "examples/drawing.html").read_bytes()]
        for changes in (dict(format=3), dict(revision=-1), dict(copy=""), dict(id="wrong")):
            malformed.append(export(dict(data, progress=dict(data["progress"], **changes))).encode("utf-8"))
        for payload in malformed:
            self.book.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "saved with progress"):
                study.upgrade(self.book, self.copy)
            self.assertEqual(self.book.read_bytes(), payload)
            self.assertEqual(list(self.folder.iterdir()), [self.book])

    def test_changed_history_during_render_is_rejected_before_writing(self):
        from tutor_server import _render

        def altered(course, state):
            state["paths"][0]["log"][0]["notes"] = "Unexpected edit"
            return _render(course, state)

        with patch("tutor_server._render", altered), self.assertRaisesRegex(ValueError, "saved with progress"):
            study.upgrade(self.book, self.copy)
        self.assertEqual(list(self.folder.iterdir()), [self.book])

    def test_interrupted_write_and_updated_source_never_publish(self):
        before = self.book.read_bytes()
        with patch("study.os.fsync", side_effect=OSError("disk full")), self.assertRaises(OSError):
            study.upgrade(self.book, self.copy)
        self.assertEqual(list(self.folder.iterdir()), [self.book])
        self.assertEqual(self.book.read_bytes(), before)
        with patch("study.os.fsync", side_effect=lambda _: self.book.write_bytes(b"new edit")):
            with self.assertRaisesRegex(ValueError, "source changed"):
                study.upgrade(self.book, self.copy)
        self.assertEqual(list(self.folder.iterdir()), [self.book])
        self.assertEqual(self.book.read_bytes(), b"new edit")

    def test_destination_appearing_mid_write_is_preserved(self):
        before = self.book.read_bytes()
        with patch("study.os.fsync", side_effect=lambda _: self.copy.write_bytes(b"other work")):
            with self.assertRaisesRegex(ValueError, "Another file"):
                study.upgrade(self.book, self.copy)
        self.assertEqual(self.copy.read_bytes(), b"other work")
        self.assertEqual(self.book.read_bytes(), before)
        self.assertEqual(set(self.folder.iterdir()), {self.book, self.copy})


if __name__ == "__main__":
    unittest.main()
