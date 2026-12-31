"""Exercise delayed retention, lesson selection and portable history in Chromium."""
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
from test_learning_measurement import reviewed_story
from tutor_server import _render


class RetentionBrowserTest(unittest.TestCase):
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
        self.page = self.browser.new_page(viewport={"width": 375, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.first = datetime(2026, 2, 1, 12, tzinfo=timezone.utc)
        self.page.clock.set_fixed_time(self.first)

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def answer(self, value):
        self.page.fill(".panel input", value)
        self.click("Check answer")

    def finish(self, value):
        self.click("Skip the explanation")
        self.answer(value)
        self.click("Continue")
        self.page.fill(".panel textarea", "Multiply by the amount for one.")
        self.click("Compare my reasoning")
        self.click("I can explain it")

    def start(self, elapsed, *, performance=False, paired=False, retrieval=False):
        course = json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8"))
        if paired or retrieval:
            course["objectives"][0]["recallChecks"][0]["reviewFocus"] = "recall"
        if retrieval:
            del course["objectives"][0]["recallChecks"][1:]
        if performance:
            checks = course["objectives"][0]["recallChecks"]
            checks.insert(0, checks.pop())  # Offer the actual spoken exercise first.
        self.book.write_text(render(course), encoding="utf-8")
        self.page.goto(self.book.as_uri())
        self.page.locator("#lesson").click()
        self.finish("49")
        self.page.clock.set_fixed_time(self.first + elapsed)
        self.page.locator("#lesson").click()
        expected = "Double-check the seating chart" if performance else "Set out the napkins"
        if paired and elapsed >= timedelta(days=3):
            expected = "Buy ribbon for prizes"
        self.assertEqual(self.page.inner_text("h1"), expected)

    def saved(self, *, reopen=False):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        text = download.value.path().read_text(encoding="utf-8")
        book, progress = read_saved(text)
        now = self.page.evaluate("new Date().toISOString()")
        info = report(book, progress, now=now)
        self.assertIn("retention", list(info))
        self.assertEqual(self.page.evaluate("learningMeasurement()"), info["learningMeasurement"])
        self.assertEqual(self.page.evaluate("retentionReport()"), info["retention"])
        if reopen:
            copy = self.book.with_name(f"copy-{len(info['history'])}-{progress['revision']}.private.html")
            copy.write_text(text, encoding="utf-8")
            self.page.goto(copy.as_uri())
            self.assertEqual(self.page.evaluate("learningMeasurement()"), info["learningMeasurement"])
            self.assertEqual(self.page.evaluate("retentionReport()"), info["retention"])
        return info["retention"]["items"][0]

    def progress(self):
        self.page.locator("#history").click()
        panel = self.page.locator("#retention")
        self.assertTrue(panel.is_visible())
        self.assertIn("Scale a total at a constant rate", panel.inner_text())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
        return self.saved()

    def test_week_of_independent_recall_changes_the_next_question(self):
        self.start(timedelta(days=7))
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["baseline"]["outcome"], "independent")
        self.assertEqual(item["longestDays"], 7)
        self.assertEqual(item["afterWeek"], dict(independent=1, attempted=1))
        self.assertEqual(item["afterMonth"], dict(independent=0, attempted=0))
        self.assertEqual(item["action"], "transfer")
        self.assertNotIn("Buy ribbon for prizes", self.page.inner_text("#retention"))
        self.page.clock.set_fixed_time(self.first + timedelta(days=11))
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Buy ribbon for prizes")
        self.assertEqual(self.page.locator(".rail .minute").first.inner_text(), "1m")

    def test_correct_return_cannot_erase_a_missed_application(self):
        self.start(timedelta(days=3), paired=True)
        self.answer("14")
        self.click("Continue")
        self.click("Skip the explanation")
        self.answer("41")
        self.answer("40")
        self.click("Continue")
        self.page.fill(".panel textarea", "I need to revisit my calculation.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        self.saved(reopen=True)
        item = self.page.evaluate("learningMeasurement().items[0]")
        self.assertEqual(item["delayed"]["outcome"], "independent")
        self.assertEqual(item["latest"]["outcome"], "miss")
        self.assertEqual(item["action"], "retry")

    def test_story_review_compares_writing_without_certifying_the_speaker(self):
        for hint in (False, True):
            course, progress = reviewed_story()
            course["id"] = progress["id"] = "story-help" if hint else "story-alone"
            if hint:
                progress["paths"][0]["log"][0]["attempts"][2].update(hint=True, hintAfter=0)
            content = _render(course, progress)
            expected = report(*read_saved(content))["learningMeasurement"]
            copy = self.book.with_name(f"story-{hint}.html")
            copy.write_text(content, encoding="utf-8")
            self.page.goto(copy.as_uri())
            self.page.locator("#history").click()
            self.assertEqual(self.page.evaluate("learningMeasurement()"), expected)
            panel = self.page.inner_text("#learning-measurement")
            self.assertEqual("compared the two written responses" in panel, not hint)
            self.assertIn("Self-check to revisit" if hint else "Self-reported performance", panel)

    def test_workbook_compares_first_attempts_and_a_fresh_later_application(self):
        course = json.loads((ROOT / "examples/learning-check.json").read_text(encoding="utf-8"))
        self.book.write_text(render(course), encoding="utf-8")
        page = self.page
        page.goto(self.book.as_uri())
        page.locator("#lesson").click()
        self.assertIn("Before practice", page.inner_text(".measure-cue"))
        reason = page.locator(".learning-reason textarea")
        reason.fill("Fictional first explanation")
        self.answer("A")
        self.assertFalse(reason.is_editable())
        self.answer("B")
        self.click("Continue")
        self.click("Next step")
        self.click("Next step")
        self.click("Continue")
        self.assertIn("After practice", page.inner_text(".measure-cue"))
        self.answer("L")
        self.click("Continue")
        page.fill(".panel textarea", "J")
        self.click("Compare my reasoning")
        page.fill("#sessionMinutes", "6")
        self.click("I can explain it")
        page.locator("#history").click()
        self.saved(reopen=True)
        panel = page.locator("#learning-measurement")
        self.assertIn("First answer missed", panel.inner_text())
        self.assertIn("Reasoning unverified", panel.inner_text())
        state = page.evaluate("learningMeasurement()")
        self.assertEqual(state["timing"], dict(lessons=1, actual=6, planned=8, logged=1))
        self.assertTrue(state["items"][0]["pairs"][0]["comparable"])
        self.assertEqual(state["coverage"]["measured"], 0)
        self.assertNotIn("Fictional first explanation", json.dumps(state))
        page.clock.set_fixed_time(self.first + timedelta(days=3))
        page.locator("#lesson").click()
        self.answer("Q")
        self.click("Continue")
        self.answer("15")  # Copying Willow's clearance date misses the decision.
        self.assertIn("day after", page.inner_text(".panel"))
        self.answer("17")
        self.click("Continue")
        page.fill(".panel textarea", "Oak")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        page.locator("#history").click()
        self.saved(reopen=True)
        self.assertIn("Changed case", panel.inner_text())
        self.assertIn("After 3 days", panel.inner_text())
        self.assertEqual(page.evaluate("learningMeasurement().coverage.measured"), 1)
        self.assertEqual(page.evaluate("learningMeasurement().timing.planned"), 8)

    def test_looking_back_at_the_walkthrough_records_support_and_survives_export(self):
        course = json.loads((ROOT / "examples/learning-check.json").read_text(encoding="utf-8"))
        self.book.write_text(render(course), encoding="utf-8")
        page = self.page
        page.goto(self.book.as_uri())
        page.locator("#lesson").click()
        self.answer("B")
        self.click("Continue")
        self.click("Next step")
        self.click("Next step")
        self.click("Continue")
        self.click("Previous step")
        self.click("Continue")
        self.answer("L")
        self.click("Continue")
        page.fill(".panel textarea", "J")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        page.locator("#history").click()
        self.saved(reopen=True)
        pair = page.evaluate("learningMeasurement().items[0].pairs[0]")
        self.assertFalse(pair["comparable"])
        self.assertEqual(pair["after"]["outcome"], "supported")

    def test_changed_case_after_three_days_is_checked_separately_from_reasoning(self):
        self.start(timedelta(days=3), paired=True)
        self.answer("14")
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["afterThreeDays"]["transfer"], dict(independent=1, attempted=1))
        self.assertEqual(item["afterThreeDays"]["recall"]["attempted"], 0)
        self.assertEqual(item["action"], "explain")
        self.assertEqual(self.page.evaluate("learningMeasurement().items[0].action"), "explain")
        self.page.locator("#retention .retention-skill summary").click()
        text = self.page.inner_text("#retention")
        self.assertIn("Changed case", text)
        self.assertIn("check your reasoning separately", text)
        self.assertIn("what stayed the same", text)
        self.assertEqual(self.saved(reopen=True), item)
        self.page.clock.set_fixed_time(self.first + timedelta(days=7))
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Set out the napkins")

    def test_familiar_check_before_three_days_cannot_count_as_delayed_transfer(self):
        self.start(timedelta(days=3, milliseconds=-1), paired=True)
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["reviewFocus"], "recall")
        self.assertEqual(item["afterThreeDays"]["recall"]["attempted"], 0)
        self.assertEqual(item["afterThreeDays"]["transfer"]["attempted"], 0)
        self.page.clock.set_fixed_time(self.first + timedelta(days=7))
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Buy ribbon for prizes")

    def test_familiar_retrieval_alone_never_calls_for_transfer(self):
        self.start(timedelta(days=8), retrieval=True)
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        self.assertEqual(self.progress()["action"], "verify")
        self.assertIn("Try a fresh check", self.page.locator("#learning-measurement .measure-next").first.inner_text())
        self.page.locator("#retention .retention-skill summary").click()
        text = self.page.inner_text("#retention")
        self.assertIn("from memory", text)
        self.assertNotIn("Changed case", text)

    def test_reopen_results_from_retention_history_with_keyboard(self):
        self.start(timedelta(days=7))
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        initial = self.saved()
        self.page.get_by_role("button", name="View retention history").press("Enter")
        panel = self.page.locator("#retention")
        self.assertTrue(panel.locator("summary:focus").is_visible())
        self.assertEqual(panel.locator("li").count(), 2)
        panel.get_by_role("button", name="View lesson 2 results").press("Enter")
        self.assertIn("Make lemonade", self.page.locator(".report > .label").first.text_content())
        self.click("View retention history")
        panel.get_by_role("button", name="View lesson 1 results").press("Enter")
        self.assertIn("Buy wristbands", self.page.locator(".report > .label").first.text_content())
        self.assertEqual(self.saved(), initial)

    def test_miss_before_a_hint_survives_correction_and_the_main_exercise(self):
        self.start(timedelta(days=30))
        self.answer("28")
        self.click("Hint")
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["outcome"], "miss")
        self.assertEqual(item["afterMonth"], dict(independent=0, attempted=1))
        self.assertEqual(item["afterWeek"], dict(independent=0, attempted=1))
        self.assertIsNone(item["longestDays"])
        self.assertEqual(item["action"], "rebuild")
        self.assertIn("after missing the first try", self.page.inner_text("#learning-measurement .measure-next"))
        self.page.clock.set_fixed_time(self.first + timedelta(days=31))
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.inner_text("h1"), "Shorten the stage rehearsal")
        self.click("Skip this check")
        self.finish("27")
        self.assertEqual(self.progress()["action"], "rebuild")
        measured = self.page.evaluate("learningMeasurement()")
        self.assertEqual(measured["coverage"]["measured"], 1)
        self.assertEqual(measured["items"][0]["delayed"]["outcome"], "skipped")
        self.assertEqual(measured["items"][0]["action"], "retry")
        self.assertIn("skipped check", self.page.inner_text("#learning-measurement .measure-next"))

    def test_hint_before_first_try_is_neither_a_failure_nor_an_independent_success(self):
        self.start(timedelta(days=30))
        self.click("Hint")
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["outcome"], "supported")
        self.assertEqual(item["afterMonth"], dict(independent=0, attempted=0))
        self.assertEqual(item["action"], "rebuild")
        self.assertIn("before using any help", self.page.inner_text("#learning-measurement .measure-next"))

    def test_resuming_a_copy_after_the_threshold_cannot_inflate_the_original_gap(self):
        self.start(timedelta(days=7, minutes=-1))
        self.answer("20")
        before = self.saved(reopen=True)
        self.assertEqual(before["checks"], [])
        self.assertEqual(before["action"], "wait")
        self.page.clock.set_fixed_time(self.first + timedelta(days=8))
        self.page.reload()
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["gapDays"], 6)
        self.assertEqual(item["afterWeek"], dict(independent=0, attempted=0))
        self.assertEqual(item["action"], "verify")
        self.assertEqual(self.page.evaluate("learningMeasurement().items[0].action"), "verify")
        self.assertEqual(self.saved(reopen=True), item)
        self.assertTrue(self.page.locator("#retention").is_visible())

    def test_uninterrupted_month_since_last_exposure_and_prior_history_kept(self):
        self.start(timedelta(days=2))
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        self.page.clock.set_fixed_time(self.first + timedelta(days=32))
        self.page.locator("#lesson").click()
        self.answer("18")
        self.click("Continue")
        self.finish("27")
        item = self.progress()
        self.assertEqual([(v["fromLesson"], v["gapDays"]) for v in item["checks"]], [(1, 2), (2, 30)])
        self.assertEqual(item["longestDays"], 30)
        self.assertEqual(item["afterMonth"], dict(independent=1, attempted=1))
        self.assertEqual(item["afterWeek"], dict(independent=1, attempted=1))
        self.assertEqual(self.saved(reopen=True), item)

    def test_guessing_right_after_a_month_still_needs_verification(self):
        self.start(timedelta(days=30))
        self.click("Guessing")
        self.answer("20")
        self.click("Continue")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["outcome"], "uncertain")
        self.assertEqual(item["action"], "verify")
        self.assertEqual(item["afterMonth"], dict(independent=0, attempted=0))

    def test_skipping_does_not_turn_the_later_exercise_into_a_recall_measurement(self):
        self.start(timedelta(days=30))
        self.click("Skip this check")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["outcome"], "skipped")
        self.assertIsNone(item["longestDays"])
        self.assertEqual(item["afterMonth"], dict(independent=0, attempted=0))
        self.assertEqual(item["action"], "wait")

    def test_self_assessment_does_not_establish_a_month_of_unaided_recall(self):
        self.start(timedelta(days=30), performance=True)
        self.page.fill(".panel textarea", "Five rows of eight gives 40 seats.")
        self.page.locator("summary", has_text="Compare with the criteria").click()
        for box in self.page.locator(".checklist input").all():
            box.check()
        self.click("Record my self-check")
        self.finish("40")
        item = self.progress()
        self.assertEqual(item["checks"][0]["outcome"], "reported")
        self.assertEqual(item["action"], "observe")
        self.assertIsNone(item["longestDays"])
        self.assertEqual(item["afterMonth"], dict(independent=0, attempted=0))


if __name__ == "__main__":
    unittest.main()
