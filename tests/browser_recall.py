"""Delayed review in a real browser. Install Playwright and Chromium or set CHROMIUM_PATH."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render
from revise_workbook import read_saved, report


class RecallBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = sync_playwright().start()
        cls.browser = cls.tool.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tool.stop()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "course.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.now = datetime(2026, 3, 3, 0, 30, tzinfo=timezone.utc)

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def answer(self, value):
        self.page.fill(".panel input", value)
        self.click("Check answer")

    def reflect(self, text, minutes=None):
        self.page.fill(".panel textarea", text)
        if minutes is not None:
            self.page.fill("#sessionMinutes", str(minutes))
        self.click("Compare my reasoning")
        self.click("I can explain it")

    def finish(self, answer, minutes=None):
        self.click("Skip the explanation")
        self.answer(answer)
        self.click("Continue")
        self.reflect("Multiply the number of items by the amount for one.", minutes)

    def open_course(self, name, elapsed):
        self.course = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        self.book.write_text(render(self.course), encoding="utf-8")
        self.page.clock.set_fixed_time(self.now - elapsed)
        self.page.goto(self.book.as_uri())
        self.page.locator("#lesson").click()

    def start(self, elapsed, minutes=None):
        self.open_course("ratios", elapsed)
        self.finish("49", minutes)
        self.page.clock.set_fixed_time(self.now)

    def export(self, portable=False):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        text = download.value.path().read_text(encoding="utf-8")
        if portable:
            copy = self.book.with_name("copy.private.html")
            copy.write_text(text, encoding="utf-8")
        course, progress = read_saved(text)
        self.assertEqual(course, self.course)
        now = self.page.evaluate("new Date().toISOString()")
        info = report(course, progress, now=now)
        self.assertEqual(self.page.evaluate("spacedReview()"), info["spacedReview"])
        if portable:
            self.page.goto(copy.as_uri())
        return info, progress["paths"][0]["log"]

    def test_less_than_two_days_and_started_lesson_never_replaced(self):
        # The label "Day 2" and even two midnight boundaries are not two full days.
        self.start(timedelta(days=2, minutes=-1))
        self.page.locator("#history").click()
        self.assertTrue(self.page.locator("#spacedReview").is_visible())
        info, _ = self.export()
        self.assertFalse(info["spacedReview"]["items"][0]["due"])
        self.assertIsNone(info["spacedReview"]["next"])
        self.page.locator("#lesson").click()
        heading = self.page.inner_text("h1")
        self.page.clock.set_fixed_time(self.now + timedelta(days=3))
        self.page.reload()
        self.assertEqual(self.page.inner_text("h1"), heading)
        _, log = self.export()
        self.assertNotIn("recallOpening", log[1])

    def test_delayed_start_uses_only_existing_minute_and_survives_copy(self):
        self.start(timedelta(days=2))
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Set out the napkins")
        self.assertEqual(self.page.locator(".rail .minute").first.inner_text(), "1m")
        self.click("Confident")
        self.answer("20")
        info, log = self.export(portable=True)
        self.assertEqual(log[1]["recallOpening"], dict(objectiveId="scale", check=1))
        self.assertEqual(info["history"][1]["session"][2], 6)
        self.assertNotIn("recallChecks", info["objectives"][0])
        self.assertEqual(self.page.inner_text("h1"), "Set out the napkins")
        self.click("Continue")
        self.finish("40")
        info, after = self.export()
        self.assertEqual(after[0], log[0])
        self.assertEqual(after[1]["attempts"][0]["tries"], ["20"])
        item = info["spacedReview"]["items"][0]
        self.assertEqual((item["status"], item["intervalDays"]), ("independent", 4))
        self.assertEqual(self.page.locator(".totals strong").all_text_contents()[:2], ["2 / 2", "0"])
        self.page.clock.set_fixed_time(self.now + timedelta(days=3))
        self.assertIsNone(self.export()[0]["spacedReview"]["next"])
        self.page.clock.set_fixed_time(self.now + timedelta(days=4))
        self.assertEqual(self.export()[0]["spacedReview"]["next"], dict(objectiveId="scale", check=2))

    def test_help_before_correct_answer_shortens_delay(self):
        self.start(timedelta(days=3))
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Set out the napkins")
        self.click("Hint")
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        info, _ = self.export()
        item = info["spacedReview"]["items"][0]
        self.assertEqual((item["status"], item["intervalDays"]), ("supported", 1))
        self.assertEqual(self.page.locator(".totals strong").all_text_contents()[:2], ["1 / 2", "1"])
        self.assertNotIn("each graded check on the first try", self.page.inner_text(".report"))
        self.page.clock.set_fixed_time(self.now + timedelta(days=1))
        self.page.locator("#lesson").click()
        _, log = self.export()
        self.assertEqual(log[2]["recallOpening"], dict(objectiveId="scale", check=2))

    def test_skipping_consumes_the_prompt_without_advancing_recall(self):
        self.start(timedelta(days=3))
        self.page.locator("#history").click()
        self.assertTrue(self.page.locator("#spacedReview").is_visible())
        info, _ = self.export()
        before = info["spacedReview"]["items"][0]
        self.assertTrue(before["due"])
        self.page.locator("#lesson").click()
        self.click("Skip this check")
        self.page.reload()
        during, log = self.export()
        self.assertTrue(log[1]["attempts"][0]["skipped"])
        self.assertEqual(during["spacedReview"]["items"][0]["dueAt"], before["dueAt"])
        self.finish("40")
        after, _ = self.export()
        item = after["spacedReview"]["items"][0]
        for key in ("lesson", "status", "intervalDays", "dueAt"):
            self.assertEqual(item[key], before[key])
        self.assertEqual(item["remainingChecks"], before["remainingChecks"] - 1)
        self.assertIsNone(after["spacedReview"]["next"])
        self.page.clock.set_fixed_time(self.now + timedelta(days=1))
        next_day, _ = self.export()
        self.assertEqual(next_day["spacedReview"]["next"], dict(objectiveId="scale", check=2))

    def test_overrun_blocks_a_due_opening(self):
        self.start(timedelta(days=3), minutes=7)
        self.page.locator("#history").click()
        self.assertTrue(self.page.locator("#spacedReview").is_visible())
        info, _ = self.export()
        self.assertTrue(info["spacedReview"]["items"][0]["due"])
        self.assertIsNone(info["spacedReview"]["next"])
        self.page.locator("#lesson").click()
        self.assertNotIn("recallOpening", self.export()[1][1])

    def test_performance_stays_self_reported(self):
        self.open_course("market", timedelta(days=3))
        self.click("Skip this check")
        while self.page.get_by_role("button", name="Next step").count():
            self.click("Next step")
        self.click("Continue")
        self.answer("65")
        self.click("Continue")
        for index in (0, 2):
            self.page.locator(".choice").nth(index).click()
            self.click("Check my answer")
            self.click("Continue")
        self.reflect("Noah charges 47 cents per lime, Ivy charges 48.")
        self.page.clock.set_fixed_time(self.now)
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Two signs for kiwis")
        self.page.fill(".panel textarea", "The larger pack costs 55 cents per kiwi instead of 60.")
        self.page.locator("summary", has_text="Compare with the criteria").click()
        for box in self.page.locator(".checklist input").all():
            box.check()
        self.click("Record my self-check")
        info, _ = self.export()
        self.assertEqual(info["history"][1]["recallCheck"]["status"], "reported")


if __name__ == "__main__":
    unittest.main()
