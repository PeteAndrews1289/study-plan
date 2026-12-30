"""Check the public demo boundary without a network or GitHub account."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_demo import NAVIGATION, SAMPLERS, VISUAL_COURSES, build, study


class DemoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.output = self.folder / "public demo"
        self.source = self.folder / "source"
        (self.source / "site").mkdir(parents=True)
        for filename in ("index.html", "plan.html"):
            shutil.copyfile(ROOT / "site" / filename, self.source / "site" / filename)
        self.examples = self.source / "examples"
        self.examples.mkdir()
        shutil.copytree(ROOT / "examples/visuals", self.examples / "visuals")
        for name in study.EXAMPLES:
            for ext in ("json", "html"):
                shutil.copyfile(ROOT / "examples" / f"{name}.{ext}", self.examples / f"{name}.{ext}")
        shutil.copyfile(ROOT / "examples/rate-changes.html", self.examples / "rate-changes.html")

    def test_only_clean_allowlisted_examples_and_the_index_are_staged(self):
        for extra in ("examples/session.private.html", "examples/notes.json", "site/request.private.json"):
            (self.source / extra).write_text("Private notes", encoding="utf-8")
        (self.examples / "visuals/old.private.html").write_text("Private backup", encoding="utf8")
        self.output.mkdir()
        build(self.output, self.source)
        expected = {"examples/" + name + ".html" for name in (*study.EXAMPLES, "rate-changes")}
        expected |= {f"examples/visuals/{name}.html" for name in (*VISUAL_COURSES, *SAMPLERS.values())}
        actual = {f.relative_to(self.output).as_posix() for f in self.output.rglob("*") if f.is_file()}
        self.assertEqual(actual, expected | {"index.html", "plan.html"})
        self.assertEqual((self.output / "plan.html").read_bytes(), (ROOT / "site/plan.html").read_bytes())
        index = (self.output / "index.html").read_text(encoding="utf-8")
        offline = (ROOT / "site/index.html").read_text(encoding="utf-8")
        files = set(re.findall(r'href="\.\./(examples/[^"]+)"', offline))
        self.assertEqual(files, expected)
        self.assertEqual(index, offline.replace('href="../examples/', 'href="examples/'))
        self.assertIn('href="plan.html"', index)
        self.assertEqual(set(re.findall(r'href="(examples/[^"]+)"', index)), expected)
        for filename in expected:
            page = (self.output / filename).read_text(encoding="utf-8")
            nav = NAVIGATION.replace("../index.html", "../../index.html") if "/visuals/" in filename else NAVIGATION
            self.assertEqual(page.count(nav), 1)
            self.assertEqual(page.replace(nav, ""), (self.source / filename).read_text(encoding="utf-8"))

    def test_rejects_nested_private_data_modified_samplers_and_broken_links(self):
        for target, old, new, error in (
                ("examples/visuals/compare.json", "{", '{"tutor":{},', "learner data"),
                ("examples/visuals/maps.html", "<body>", "<body>stale", "Rebuild"),
                ("site/index.html", "examples/market.html", "examples/backup.private.html", "Unexpected link")):
            path = self.source / target
            original = path.read_text(encoding="utf8")
            with self.subTest(target=target):
                path.write_text(original.replace(old, new, 1), encoding="utf8")
                with self.assertRaisesRegex(ValueError, error):
                    build(self.output, self.source)
                self.assertFalse(self.output.exists())
                path.write_text(original, encoding="utf8")

    def test_stale_html_or_saved_workbook_fails_before_staging(self):
        page = self.examples / "ratios.html"
        original = page.read_text(encoding="utf-8")
        with_progress = original.replace('id="progress" type="application/json">null',
                                         'id="progress" type="application/json">{"paths":[]}')
        for changed in (original + "stale", with_progress):
            page.write_text(changed, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Rebuild"):
                build(self.output, self.source)
            self.assertFalse(self.output.exists())

    def test_rejects_reviews_and_progress_inside_a_course(self):
        source = self.examples / "market.json"
        initial = source.read_text(encoding="utf-8")
        for key in ("tutor", "progress", "memory", "deferredActivity", "schedule", "scheduledDate",
                    "startedAt", "submittedAt", "lessonFeedback"):
            course = json.loads(initial)
            course["paths"][0]["lessons"][0][key] = {"notes": "fictional"}
            source.write_text(json.dumps(course), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "learner data"):
                build(self.output, self.source)
            self.assertFalse(self.output.exists())

    def test_existing_output_is_never_overwritten(self):
        self.output.mkdir()
        index = self.output / "index.html"
        index.write_bytes(b"previous site")
        with self.assertRaisesRegex(ValueError, "empty"):
            build(self.output, self.source)
        self.assertEqual(index.read_bytes(), b"previous site")

    def test_linked_output_parent_is_rejected(self):
        dest = self.folder / "elsewhere"
        dest.mkdir()
        try:
            self.output.symlink_to(dest, target_is_directory=True)
        except (NotImplementedError, OSError):
            if os.name != "nt":
                raise
            shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
            subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:TEST_LINK "
                            "-Target $env:TEST_TARGET -ErrorAction Stop | Out-Null"],
                           env=dict(os.environ, TEST_LINK=str(self.output), TEST_TARGET=str(dest)),
                           check=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            self.addCleanup(self.output.rmdir)
        with self.assertRaisesRegex(ValueError, "link"):
            build(self.output / "nested", self.source)
        self.assertFalse(any(dest.iterdir()))


if __name__ == "__main__":
    unittest.main()
