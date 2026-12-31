"""Exercise the release CLI with an isolated repository and home directory."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path(".agents/skills/study-plan")


class StudyCommands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # macOS may give us /var via a link. Resolve only our own temporary root.
        self.work = Path(temp.name).resolve()
        self.home = self.work / "test home"
        self.repo = self.work / "extracted repo"
        self.project = self.work / "other project"
        self.home.mkdir()
        self.project.mkdir()
        shutil.copytree(ROOT / SKILL, self.repo / SKILL, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(ROOT / "study.py", self.repo)
        (self.repo / "examples/visuals").mkdir(parents=True)
        (self.repo / "docs/labs").mkdir(parents=True)
        for source in (ROOT / "docs/labs").glob("*.json"):
            shutil.copy2(source, self.repo / "docs/labs")
        for source in (ROOT / "examples/visuals").glob("*.json"):
            shutil.copy2(source, self.repo / "examples/visuals")
        for name in ("drawing", "ang-cyber-board", "python-with-ai", "spanish", "market", "storytelling", "pluto", "ratios",
                     "mock-exam", "mock-interview", "archive", "press", "learning-check"):
            shutil.copy2(ROOT / "examples" / (name + ".json"), self.repo / "examples")

    def cli(self, *args, ok=True):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        result = subprocess.run([sys.executable, "-B", str(self.repo / "study.py"), *args],
                                cwd=self.work, env=env, text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        return result.stdout if ok else result.stderr

    def test_edit_and_rebuild_private_course_without_overwriting_earlier_work(self):
        source = self.work / "course.private.json"
        first = self.work / "course.private.html"
        self.assertIn("starter", self.cli("new"))
        self.assertEqual(source.read_bytes(), (self.repo / SKILL / "references/starter.json").read_bytes())
        self.cli("build")
        page = first.read_bytes()
        course = json.loads(source.read_bytes())
        course["title"] = "Private course title"
        source.write_text(json.dumps(course), encoding="utf-8-sig")
        self.assertIn("new output", self.cli("new", ok=False))
        self.assertIn("new output", self.cli("build", ok=False))
        second = self.work / "Rehearsal 2.private.html"
        result = self.cli("build", source, "--output", second)
        self.assertIn("Self-contained", result)
        self.assertNotIn(course["title"], result)
        self.assertIn(course["title"], second.read_text(encoding="utf-8"))
        self.assertNotIn(course["title"].encode(), page)
        self.assertEqual(first.read_bytes(), page)
        self.assertFalse((self.home / SKILL).exists())

    def test_both_builders_reject_duplicate_choices_and_untypable_answers(self):
        self.cli("new")
        source = self.work / "course.private.json"
        original = source.read_bytes()
        standalone = self.repo / SKILL / "scripts/build_workbook.py"
        for which, error in (("choice", "distinct choices"), ("answer", "single line")):
            course = json.loads(original)
            first, second = course["paths"][0]["lessons"]
            if which == "choice":
                first["steps"][1]["choices"][0] = "Finch"
            else:
                second["steps"][0]["answers"] = ["Cat\r\nDog"]
            source.write_text(json.dumps(course), encoding="utf-8")
            for script in (self.repo / "study.py", standalone):
                with self.subTest(command=script.name, problem=which):
                    output = self.work / f"{which}-{script.stem}.private.html"
                    args = [source, output] if script == standalone else ["build", source, "--output", output]
                    result = subprocess.run([sys.executable, "-B", script, *args], cwd=self.work,
                                            text=True, capture_output=True, timeout=20)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn(error, result.stderr)
                    self.assertFalse(output.exists())

    def test_keep_distinct_case_and_allow_keys_that_match_single_line_input(self):
        self.cli("new")
        source = self.work / "course.private.json"
        course = json.loads(source.read_bytes())
        first, second = course["paths"][0]["lessons"]
        first["steps"][1]["choices"][0] = "finch"
        second["steps"][0].update(answers=["\nOx\r", "2 +\n 1"], spacing="expression")
        source.write_text(json.dumps(course), encoding="utf-8")
        self.cli("build")

    def test_default_names_and_course_limits(self):
        self.cli("new", "unprotected.json", ok=False)
        self.assertFalse((self.work / "unprotected.json").exists())
        self.cli("new", "Creative class.private.json")
        self.cli("build", "Creative class.private.json", "--output", "ready.html", ok=False)
        self.assertFalse((self.work / "ready.html").exists())
        self.cli("build", "Creative class.private.json")
        self.assertTrue((self.work / "Creative class.private.html").is_file())
        source = self.work / "bad.json"
        course = json.loads((self.work / "Creative class.private.json").read_bytes())
        course["limit"] = 2
        source.write_text(json.dumps(course), encoding="utf-8")
        self.cli("build", source, ok=False)
        self.assertFalse((self.work / "bad.private.html").exists())
        source.write_text("{", encoding="utf-8")
        self.cli("build", source, ok=False)
        self.assertFalse((self.work / "bad.private.html").exists())

    def test_clean_user_install_from_another_directory_copies_only_the_skill(self):
        source = self.repo / SKILL
        expected = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
        (source / "assets/answer.private.html").write_text("private")
        (source / "secrets.txt").write_text("unrelated")
        self.assertIn("Installed", self.cli("install"))
        dest = self.home / SKILL
        self.assertEqual(expected, {p.relative_to(dest): p.read_bytes() for p in dest.rglob("*") if p.is_file()})
        os.utime(dest / "SKILL.md", (1000000000, 1000000000))
        self.assertIn("already current", self.cli("install"))
        self.assertEqual((dest / "SKILL.md").stat().st_mtime, 1000000000)

    def test_project_install_never_overwrites_changed_or_incomplete_work(self):
        args = ("install", "--project", str(self.project))
        self.cli(*args)
        dest = self.project / SKILL
        (dest / "SKILL.md").write_text("my work")
        self.assertIn("differs", self.cli(*args, ok=False))
        self.assertEqual((dest / "SKILL.md").read_text(), "my work")
        (dest / "SKILL.md").unlink()
        self.cli(*args, ok=False)
        self.assertFalse((dest / "SKILL.md").exists())
        self.assertFalse((self.home / SKILL).exists())
        self.cli("install", "--project", "missing", ok=False)
        self.assertFalse((self.work / "missing").exists())

    def test_broken_release_fails_before_creating_destination(self):
        (self.repo / SKILL / "scripts/tutor_invoke.py").unlink()
        self.assertIn("Missing skill file", self.cli("install", ok=False))
        self.assertFalse((self.home / ".agents").exists())

    def link_directory(self, path, target):
        try:
            path.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            # Standard Windows accounts can create junctions without developer mode.
            if os.name != "nt":
                raise
            shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
            subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:TEST_LINK "
                            "-Target $env:TEST_TARGET -ErrorAction Stop | Out-Null"],
                           env=dict(os.environ, TEST_LINK=str(path), TEST_TARGET=str(target)),
                           check=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            self.addCleanup(path.rmdir)

    def test_refuse_source_destination_and_private_directory_symlinks(self):
        self.link_directory(self.home / ".agents", self.project)
        self.cli("install", ok=False)
        self.link_directory(self.repo / ".private", self.project)
        self.cli("start", "drawing", "--no-open", "--idle-minutes", ".001", ok=False)
        self.assertEqual(list(self.project.iterdir()), [])
        (self.repo / SKILL / "agents").rename(self.project / "agents")
        self.link_directory(self.repo / SKILL / "agents", self.project / "agents")
        self.assertIn("link", self.cli("install", "--project", str(self.project), ok=False))
        self.assertFalse((self.project / ".agents").exists())

    def test_upgrade_uses_a_new_private_name_without_exposing_work_or_following_links(self):
        from test_upgrade import export, legacy
        original = self.project / "Mon cours 手描き.private.html"
        upgraded = self.project / "New version.private.html"
        before = export(legacy()).encode("utf-8")
        original.write_bytes(before)

        def run(book, output, ok=False):
            message = self.cli("upgrade", str(book.relative_to(self.work)),
                               "--output", str(output.relative_to(self.work)), ok=ok)
            for secret in (str(self.work), original.name, upgraded.name, "learner-private"):
                self.assertNotIn(secret, message)
            return message

        self.assertIn("Created", run(original, upgraded, ok=True))
        saved = upgraded.read_bytes()
        run(original, upgraded)
        run(original, original)
        run(original, self.project / "public.html")
        run(self.project / "missing.private.html", self.home / upgraded.name)
        self.link_directory(self.home / "linked", self.project)
        self.assertIn("link", run(self.home / "linked" / original.name, self.home / upgraded.name))
        self.assertIn("link", run(original, self.home / "linked" / "copy.private.html"))
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(upgraded.read_bytes(), saved)
        self.assertEqual(set(self.project.iterdir()), {original, upgraded})
        original.write_bytes(b"learner-private")
        run(original, self.home / upgraded.name)
        self.assertFalse((self.home / upgraded.name).exists())

    def test_doctor_list_and_version_do_not_install_or_show_personal_paths(self):
        version = self.cli("--version").strip()
        self.assertEqual(version, "Study Plan 1.0.0-alpha.5")
        metadata = (self.repo / SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
        self.assertIn('version: "{}"'.format(version.split()[-1]), metadata)
        report = self.cli("doctor")
        for word in ("Python", "Codex CLI", "absent"):
            self.assertIn(word, report)
        self.assertNotIn(str(self.work), report)
        listing = self.cli("list")
        self.assertIn("defensive-cyber", listing)
        self.assertIn("ai-engineering", listing)
        for name in ("drawing", "ang-cyber-board", "python-with-ai", "spanish", "market", "storytelling", "pluto", "ratios",
                     "mock-exam", "mock-interview", "archive", "press"):
            self.assertIn(name, listing)
        self.assertFalse((self.home / ".agents").exists())
        self.assertFalse((self.repo / ".private").exists())

    def test_start_and_resume_preserve_the_private_workbook(self):
        args = ("start", "drawing", "--no-open", "--idle-minutes", ".001")
        self.assertRegex(self.cli(*args), r"^http://127\.0\.0\.1:\d+/[\w-]+/\s*$")
        book = self.repo / ".private/drawing.private.html"
        saved = book.read_bytes()
        source = self.repo / "examples/drawing.json"
        replacement = json.loads(source.read_text(encoding="utf-8"))
        replacement["title"] = "A later release"
        source.write_text(json.dumps(replacement), encoding="utf-8")
        self.cli(*args)
        self.assertEqual(book.read_bytes(), saved)
        self.assertFalse((self.work / ".private").exists())

    def test_resume_opens_only_the_selected_working_copy(self):
        idle = ("--no-open", "--idle-minutes", ".001")
        self.cli("start", "drawing", *idle)
        original = self.repo / ".private/drawing.private.html"
        backup = self.project / "my course.private.html"
        shutil.copy2(original, backup)
        before = backup.read_bytes()
        original.unlink()
        relative = str(backup.relative_to(self.work))
        self.assertRegex(self.cli("resume", relative, *idle), r"^http://127\.0\.0\.1:\d+/[\w-]+/\s*$")
        self.assertFalse(original.exists())
        self.assertEqual(backup.read_bytes(), before)
        self.cli("resume", relative, "--reviewer", "missing.py", "--codex", *idle, ok=False)
        self.cli("resume", str(original), *idle, ok=False)
        self.assertFalse(original.exists())
        backup.write_text("partial", encoding="utf-8")
        self.cli("resume", relative, *idle, ok=False)
        self.assertEqual(backup.read_text(encoding="utf-8"), "partial")

    def test_start_accepts_all_visual_workbooks_and_preserves_source(self):
        listing = self.cli("list")
        for name in ("atlas", "compare", "relations", "fieldbook", "rehearsal"):
            with self.subTest(name=name):
                source = self.repo / "examples/visuals" / (name + ".json")
                original = source.read_bytes()
                self.assertIn(name, listing)
                self.cli("start", name, "--no-open", "--idle-minutes", ".001")
                book = self.repo / ".private" / (name + ".private.html")
                self.assertIn(json.loads(original)["title"], book.read_text(encoding="utf-8"))
                self.assertEqual(source.read_bytes(), original)
        self.cli("start", "visuals/atlas", "--no-open", "--idle-minutes", ".001", ok=False)

    def test_start_accepts_only_bundled_ids(self):
        self.cli("start", "../drawing", "--no-open", "--idle-minutes", ".001", ok=False)
        self.assertFalse((self.repo / ".private").exists())


if __name__ == "__main__":
    unittest.main()
