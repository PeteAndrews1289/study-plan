"""Check the learner record in a phone-sized browser and on desktop."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from test_follow_up import DUE, follow_up_example
from learner_cases import cases
from revise_workbook import read_saved
from tutor_server import _render


class ProgressBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = sync_playwright().start()
        cls.browser = cls.api.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.api.stop()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "story.private.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844}, offline=True,
                                          locale="en-US", timezone_id="America/New_York")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(6500)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def visible_above_fold(self, selector):
        node = self.page.locator(selector).first
        self.assertTrue(node.is_visible(), selector)
        self.assertTrue(node.evaluate("el => el.getBoundingClientRect().bottom <= innerHeight"), selector)

    def click(self, label):
        self.page.get_by_role("button", name=label).first.click()

    def ratios(self):
        p = self.page
        p.clock.set_fixed_time(datetime(2026, 1, 5, 14, 30, tzinfo=timezone.utc))
        p.goto((ROOT / "examples/ratios.html").as_uri())
        p.locator("#lesson").click()
        self.click("Show me")
        self.click("Try it on my own")
        for answer in ("111", "49"):
            p.fill(".panel input", answer)
            self.click("Check answer")
        self.click("Continue")
        p.fill(".panel textarea", "I checked the price of one item.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        p.locator("#history").click()

    def test_latest_work_comes_before_analysis_and_no_empty_comparison_is_drawn(self):
        self.ratios()
        p = self.page
        self.assertIn("No time entered", p.inner_text(".record-time"))
        self.assertIn("36 min", p.inner_text(".record-time"))
        self.assertNotIn("0 sessions", p.inner_text("main"))
        self.assertIn("Jan 6", p.inner_text(".next-lesson"))
        self.assertNotIn("Two raffle tickets", p.inner_text("main"))
        self.assertNotIn("Paint signs", p.inner_text("main"))
        for width in (390, 1320, 320):
            p.set_viewport_size({"width": width, "height": 844})
            self.visible_above_fold(".next-lesson .btn")
            self.visible_above_fold(".record-entry button")
            self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        self.assertEqual(p.locator(".teaching-progress").count(), 1)
        p.locator(".teaching-progress > summary").press("Enter")
        self.assertIn("0 of 1", p.inner_text(".teaching-progress"))
        self.assertFalse(p.locator(".teach-track").count())
        self.assertNotIn("No trials yet", p.inner_text(".teaching-progress"))
        p.locator(".record-entry button").press("Enter")
        self.assertIn("Buy wristbands", p.locator(".report > .label").first.text_content())

    def test_due_review_explains_its_time_without_starting_the_lesson(self):
        self.ratios()
        p = self.page
        p.clock.set_fixed_time(datetime(2026, 1, 7, 14, 30, tzinfo=timezone.utc))
        p.reload()
        self.assertIn("Review due", p.inner_text(".next-lesson"))
        self.assertIn("first 1 min", p.inner_text(".next-lesson"))
        self.assertFalse(p.evaluate("!!log()[1]"))
        self.visible_above_fold(".next-lesson .btn")
        self.assertNotIn("Set out the napkins", p.inner_text("main"))
        p.locator("#spacedReview > summary").press("Enter")
        self.assertIn("Next up", p.inner_text("#spacedReview"))
        p.locator(".next-lesson .btn").press("Enter")
        self.assertIn("Set out the napkins", p.inner_text("h1"))

    def test_optional_return_is_first_and_not_printed(self):
        p = self.page
        p.clock.set_fixed_time(datetime.fromisoformat(DUE.replace("Z", "+00:00")))
        self.book.write_text(_render(*follow_up_example()), encoding="utf-8")
        p.goto(self.book.as_uri())
        self.assertIn("Thu, Jan 8", p.inner_text("#followUp"))
        self.assertIn("4:04 AM", p.inner_text("#followUp"))
        self.visible_above_fold("#followUp .actions .btn")
        self.visible_above_fold(".record-entry button")
        self.assertIn("5 min", p.inner_text(".record-time"))
        self.assertIn("Time logged", p.inner_text(".record-time"))
        self.click("Open return check")
        p.locator("#followUp input").fill("144")
        self.click("Submit without help")
        self.assertIn("0 min", p.inner_text(".record-time"))
        self.assertIn("Correct on your own", p.inner_text("#followUp"))
        p.emulate_media(media="print")
        self.assertFalse(p.locator("#view > :visible").count())
        p.emulate_media(media="screen")

    def test_open_older_results_and_export_without_changing_answers(self):
        _, course, progress, _, _ = next(row for row in cases() if row[0] == "Eli")
        progress["page"] = "history"
        expected = progress["paths"][0]["log"]
        self.book.write_text(_render(course, progress), encoding="utf-8")
        p = self.page
        p.goto(self.book.as_uri())
        self.assertIn("Diaries", p.inner_text(".record-work > .record-entry"))
        p.locator(".record-previous > summary").press("Enter")
        self.assertIn("Postcards", p.inner_text(".record-previous"))
        p.locator(".record-previous button").press("Enter")
        self.assertIn("Postcards", p.locator(".report > .label").first.text_content())
        with p.expect_download() as download:
            p.locator("#backup").click()
        _, state = read_saved(download.value.path().read_text(encoding="utf-8"))
        self.assertEqual(state["paths"][0]["log"], expected)


if __name__ == "__main__":
    unittest.main()
