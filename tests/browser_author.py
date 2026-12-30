"""Build an edited starter with the public CLI and study both routes offline."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from revise_workbook import read_saved, report


class AuthorBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name).resolve()
        self.book = folder / "course.private.html"
        self.study("new")
        source = folder / "course.private.json"
        self.course = json.loads(source.read_text(encoding="utf-8"))
        self.course["title"] = "My Saturday puppet show"
        source.write_text(json.dumps(self.course), encoding="utf-8")
        self.study("build")
        self.page = self.browser.new_page(offline=True, viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.goto(self.book.as_uri())
        self.assertEqual(self.page.inner_text(".hero h1"), self.course["title"])

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def study(self, *args):
        subprocess.run([sys.executable, "-B", str(ROOT / "study.py"), *args],
                       cwd=self.book.parent, check=True, stdout=subprocess.PIPE)

    def click(self, label):
        self.page.get_by_role("button", name=label).click()

    def reflect(self, note):
        self.click("Continue")
        self.page.fill(".panel textarea", note)
        self.click("Compare my reasoning")
        self.click("I can explain it")

    def first_lesson(self, retry):
        page = self.page
        page.locator(".hero-start .btn").click()
        for result in ("Fox", "Fox, Cat", "Cat"):
            self.assertFalse(page.locator(".reveal-note strong").is_visible())
            page.locator(".reveal-note summary").click()
            self.assertEqual(page.inner_text(".reveal-note strong"), result)
            self.click("Continue" if result == "Cat" else "Next step")
        if retry:
            self.click("Doe")
            self.click("Check my answer")
            self.assertFalse(page.get_by_role("button", name="Continue").is_visible())
            page.reload()
            self.assertTrue(page.locator("#copyChoice").is_hidden())
        self.click("Finch")
        self.click("Check my answer")
        self.reflect("Hare had left. Doe and Finch were still together.")
        self.assertIn("0 / 1" if retry else "1 / 1", page.inner_text(".report .totals"))
        lesson = self.course["paths"][0]["lessons"][1]
        self.assertNotIn(lesson["steps"][0]["prompt"], page.inner_text("main"))
        self.click("Start lesson 2")
        self.assertEqual(page.inner_text(".panel .lead"), lesson["review" if retry else "advance"])

    def test_reveal_only_renders_listed_parts_and_does_not_set_credit(self):
        page = self.page
        initial = page.locator(".bookplate [data-part]").evaluate_all("nodes=>nodes.map(e=>e.dataset.part)")
        self.assertEqual(set(initial), {"fox", "cat"})
        page.locator(".hero-start .btn").click()
        for group in ({"fox"}, {"fox", "cat"}, {"cat", "light"}):
            note = page.locator(".reveal-note")
            picture = note.locator(".bookplate")
            self.assertFalse(picture.is_visible())
            note.locator("summary").press("Enter")
            self.assertTrue(picture.is_visible())
            self.assertEqual(picture.get_attribute("aria-hidden"), "true")
            visible = picture.locator("[data-part]").evaluate_all("nodes=>nodes.map(e=>e.dataset.part)")
            self.assertEqual(set(visible), group)
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
            page.emulate_media(media="print")
            self.assertTrue(picture.is_hidden())
            page.emulate_media(media="screen")
            if "light" not in group:
                self.click("Next step")
        self.click("Continue")
        self.assertEqual(page.locator(".panel .bookplate").count(), 0)
        with page.expect_download() as download:
            page.locator("#backup").click()
        target = self.book.with_name("before-check.private.html")
        download.value.save_as(target)
        _, saved = read_saved(target.read_text(encoding="utf-8"))
        self.assertFalse(saved["paths"][0]["log"][0]["attempts"][1]["tries"])

    def test_first_try_opens_a_new_case_and_a_rebuild_starts_clean(self):
        self.first_lesson(retry=False)
        # The same course ID and browser can hold two distinct private builds.
        fresh = self.book.with_name("fresh.private.html")
        self.study("build", "--output", fresh.name)
        self.page.goto(fresh.as_uri())
        self.page.locator(".hero-start .btn").click()
        first, second = self.course["paths"][0]["lessons"]
        self.assertEqual(self.page.inner_text(".panel .lead"), first["steps"][0]["prompt"])
        self.page.goto(self.book.as_uri())
        self.assertEqual(self.page.inner_text(".panel .lead"), second["advance"])

    def test_retry_then_independent_transfer_survives_reload_and_backup(self):
        self.first_lesson(retry=True)
        page = self.page
        self.click("Continue")
        page.fill(".panel input", "Ox")
        self.click("Check answer")
        note = "Without the return there is nobody left. Bee and Ant also exited."
        self.reflect(note)
        page.reload()
        self.assertIn("All lessons complete", page.inner_text(".result-next"))
        self.assertIn("1 / 1", page.inner_text(".report .totals"))
        with page.expect_download() as download:
            page.locator("#backup").click()
        backup = self.book.with_name("backup.private.html")
        download.value.save_as(backup)
        course, progress = read_saved(backup.read_text(encoding="utf-8"))
        self.assertEqual(course, self.course)
        first, second = report(course, progress)["history"]
        self.assertEqual(second["reflection"], note)
        # Exploring the example, warming up and reflecting add no scored checks.
        self.assertEqual([len(row["checks"]) for row in (first, second)], [1, 1])
        self.assertEqual(first["checks"][0]["attempts"], ["Doe", "Finch"])
        self.assertEqual(first["checks"][0]["status"], "supported")
        self.assertEqual(second["checks"][0]["attempts"], ["Ox"])
        self.assertEqual(second["checks"][0]["status"], "independent")
        page.goto(backup.as_uri())
        self.assertIn("All lessons complete", page.inner_text(".result-next"))


if __name__ == "__main__":
    unittest.main()
