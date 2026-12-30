"""A local sync collision can delay a disk operation without replaying a save."""
import errno
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from tutor_server import OpenWorkbook, initialize, read_saved, save


def windows_error(code):
    error = PermissionError(errno.EACCES, "Workbook unavailable")
    error.winerror = code
    return error


class WriteRetryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = Path(folder.name) / "lesson.private.html"
        initialize(self.book, ROOT / "examples/drawing.json")
        self.original = self.book.read_bytes()
        self.files = set(self.book.parent.iterdir())
        course, progress = read_saved(self.original.decode())
        self.opened = OpenWorkbook(course, progress)
        self.request = dict(version=progress["version"], revision=0,
                            progress=dict(progress, revision=1, memo="Same draft"))

    def write(self):
        return save(self.book, self.request, expected=self.opened)

    def tearDown(self):
        self.assertEqual(set(self.book.parent.iterdir()), self.files)

    @patch("tutor_server.time.sleep")
    def test_transient_failures_keep_one_prepared_file_and_commit_one_revision(self, sleep):
        replace = os.replace
        staged = []

        def delayed_replace(source, dest):
            staged.append(source)
            if len(staged) == 1:
                raise windows_error(32)
            return replace(source, dest)

        with patch("tutor_server.os.fsync", side_effect=[windows_error(33), None]) as sync, \
                patch("tutor_server.os.replace", side_effect=delayed_replace):
            self.assertEqual(self.write()["revision"], 1)
        self.assertEqual(sync.call_count, 2)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(len(staged), 2)
        self.assertEqual(staged[0], staged[1])
        self.assertEqual(read_saved(self.book.read_text(encoding="utf-8"))[1], self.request["progress"])
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.write()

    @patch("tutor_server.time.sleep")
    def test_read_retry_still_rejects_a_stale_identity(self, sleep):
        self.request["progress"]["copy"] = "different"
        with patch.object(Path, "read_text", side_effect=[windows_error(32), self.original.decode()]):
            with self.assertRaisesRegex(ValueError, "another workbook copy"):
                self.write()
        sleep.assert_called_once()
        self.assertEqual(self.book.read_bytes(), self.original)

    @patch("tutor_server.time.sleep")
    def test_do_not_overwrite_a_changed_book_during_a_retry(self, sleep):
        sleep.side_effect = lambda _: self.book.write_bytes(b"another file")
        with patch("tutor_server.os.replace", side_effect=windows_error(33)) as replace:
            with self.assertRaisesRegex(ValueError, "changed"):
                self.write()
        replace.assert_called_once()
        self.assertEqual(self.book.read_bytes(), b"another file")
        self.assertEqual(self.opened.revision, 0)

    @patch("tutor_server.time.sleep")
    def test_busy_file_has_a_short_limit_and_keeps_original(self, sleep):
        with patch("tutor_server.os.replace", side_effect=windows_error(32)) as replace:
            with self.assertRaises(PermissionError):
                self.write()
        self.assertGreater(sleep.call_count, 0)
        self.assertLessEqual(sum(call.args[0] for call in sleep.call_args_list), 0.5)
        self.assertEqual(replace.call_count, sleep.call_count + 1)
        self.assertEqual(self.book.read_bytes(), self.original)
        self.assertEqual(self.opened.revision, 0)

    @unittest.skipUnless(os.name == "nt", "Windows denies rename while a standard reader holds the file")
    @patch("tutor_server.time.sleep")
    def test_windows_open_reader_can_release_during_the_wait(self, sleep):
        with self.book.open("rb") as reader:
            sleep.side_effect = lambda _: reader.close()
            self.assertEqual(self.write()["revision"], 1)
        sleep.assert_called_once()
        self.assertEqual(read_saved(self.book.read_text(encoding="utf-8"))[1], self.request["progress"])

    @patch("tutor_server.time.sleep")
    def test_read_only_destination_access_denied_is_final(self, sleep):
        original_mode = self.book.stat().st_mode
        self.book.chmod(stat.S_IREAD)
        try:
            with patch("tutor_server.os.replace", side_effect=windows_error(5)) as replace:
                with self.assertRaises(PermissionError):
                    self.write()
                replace.assert_called_once()
                sleep.assert_not_called()
                self.assertEqual(self.book.read_bytes(), self.original)
        finally:
            self.book.chmod(original_mode)

    @patch("tutor_server.time.sleep")
    def test_permanent_errors_propagate_immediately_without_replacement(self, sleep):
        for name, error in (("fsync", OSError(errno.ENOSPC, "Disk full")),
                            ("fsync", windows_error(5)), ("replace", PermissionError())):
            with self.subTest(name=name, error=error), patch("tutor_server.os." + name, side_effect=error) as op:
                with self.assertRaises(type(error)):
                    self.write()
                op.assert_called_once()
                sleep.assert_not_called()
                self.assertEqual(self.opened.revision, 0)
                self.assertEqual(self.book.read_bytes(), self.original)
