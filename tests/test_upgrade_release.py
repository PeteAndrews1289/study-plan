"""Release integrity checks use only disposable directories and invented data."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_release as release


class ArchiveTests(unittest.TestCase):
    def test_public_snapshot_excludes_private_workbooks_and_recordings(self):
        for path in ("examples/copy.private.html", ".private/log.json", "invite.private (2).json",
                     "study/slot-000001.reserved", "results.private.json", "tasks/recording.webm",
                     "learner-data/notes.md", ".env.local", "daily.ics",
                     "../escape", "C:/escape", "/escape", "docs/../bad", "bad\\name"):
            with self.subTest(name=path), self.assertRaises(ValueError):
                release.public_file(path, b"")
        name = "examples/lesson.html"
        good = b'<script id="progress" type="application/json">null</script>'
        release.public_file(name, good)
        for bad in (good * 2, good.replace(b"null", b'{"paths":[]}'), good + b'{"tutor":{}}'):
            with self.assertRaises(ValueError):
                release.public_file(name, bad)

    def test_repeatable_bytes_wrong_revision_extra_file_or_changed_content(self):
        files = {"study-plan/SKILL.md": b"lesson", "study-plan/scripts/read.py": b"example"}
        revision = b"1" * 40
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            a, b = folder / "first.zip", folder / "second.zip"
            release.write_archive(a, revision, files)
            release.write_archive(b, revision, dict(reversed(list(files.items()))))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            dest = folder / "unchecked"
            for want, expected in [(b"2" * 40, files), (revision, {"study-plan/SKILL.md": b"lesson"}),
                                   (revision, {**files, "study-plan/SKILL.md": b"stolen"})]:
                with self.assertRaises(ValueError):
                    release.verify_archive(a, want, expected, dest)
                self.assertFalse(dest.exists())
            release.verify_archive(a, revision, files, dest)
            self.assertEqual((dest / "study-plan/SKILL.md").read_bytes(), b"lesson")

    def test_output_location_and_version_guard_before_packaging(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            item = folder / "unrelated.txt"
            item.write_bytes(b"preserve")
            with self.assertRaisesRegex(ValueError, "new or empty"):
                release.release(folder)
            self.assertEqual(item.read_bytes(), b"preserve")
            with self.assertRaisesRegex(ValueError, "Expected tag"):
                release.release(folder / "new", tag="not-a-release")
        with self.assertRaisesRegex(ValueError, "outside"):
            release.release(ROOT / "tmp")

    def test_only_stable_tag_preparation_requires_reviewed_records(self):
        gate = release.require_release_evidence
        for tag in (None, "v0.9.0-beta.1", "v1.0.0-alpha.1"):
            gate(tag, {})
        tag = "v1.0.0"
        names = ("First use", "Equal time", "Devices and access", "New installation", "Supported release")
        path = "docs/release-readiness.md"
        rows = [f"| {name} | CLEAR | [Results](summary.md) |" for name in names]
        data = "\n".join(rows).encode()
        record = {"docs/summary.md": b"test fixture"}
        gate(tag, {path: data, **record})
        for case in (b"", data.replace(b"CLEAR", b"UNKNOWN", 1), data.replace(b"CLEAR", b"BLOCKED", 1),
                     data.replace(b"summary.md", b"release-readiness.md"), data + b"\n" + rows[0].encode(),
                     data.replace(b"summary.md", b"missing.md"), data.replace(b"summary.md", b"../outside.md"),
                     data.replace(rows[0].encode(), b"")):
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "First use"):
                gate(tag, {path: case, **record})


if __name__ == "__main__":
    unittest.main()
