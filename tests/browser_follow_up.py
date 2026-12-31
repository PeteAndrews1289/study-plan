"""Exercise the delayed return on a narrow offline browser with a controlled clock."""
from datetime import datetime
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from test_follow_up import DUE, LATE, follow_up_example, linked_example
from revise_workbook import read_saved, report
from source_check import claim_issues
from tutor_server import _render


class ReturnBrowserTests(unittest.TestCase):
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
        self.folder = Path(temp.name)
        self.page = self.browser.new_page(offline=True, viewport={"width": 360, "height": 760})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(4500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda r: self.errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
        self.panel = self.page.locator("#followUp")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def time(self, value):
        self.page.clock.set_fixed_time(datetime.fromisoformat(value.replace("Z", "+00:00")))

    def start(self, value=DUE, kind="answer", scenario=None):
        self.time(value)
        course, progress = scenario or follow_up_example(kind)
        self.initial = progress["paths"][0]["log"]
        source = self.folder / "example.private.html"
        source.write_text(_render(course, progress), encoding="utf-8")
        self.page.goto(source.as_uri())
        self.page.locator("#history").click()

    def click(self, name):
        self.panel.get_by_role("button", name=name).first.click()

    def saved(self, copy=None):
        with self.page.expect_download() as result:
            self.page.locator("#backup").click()
        text = result.value.path().read_text(encoding="utf-8")
        course, progress = read_saved(text)
        self.assertEqual(progress["paths"][0]["log"], self.initial)
        now = self.page.evaluate("new Date().toISOString()")
        with patch("revise_workbook.claim_issues", return_value=claim_issues(course, now[:10])):
            summary = report(course, progress, now=now)
            info = summary["followUp"]
        if "learningMeasurement" in summary:
            self.assertEqual(self.page.evaluate("learningMeasurement()"), summary["learningMeasurement"])
        self.assertEqual(self.page.evaluate("followUpReport()"), info)
        if copy:
            file = self.folder / (copy + ".private.html")
            file.write_text(text, encoding="utf-8")
            self.page.goto(file.as_uri())
            self.assertEqual(self.page.evaluate("followUpReport()"), info)
        return info

    def test_wait_for_a_full_week_then_submit_and_resume_only_the_result(self):
        self.start("2026-01-08T09:03:59.999Z")
        self.assertEqual(self.saved()["status"], "waiting")
        self.assertNotIn("tarts", self.panel.inner_text())
        self.assertEqual(self.panel.locator("input").count(), 0)
        self.time(DUE)
        self.click("Check availability")
        self.assertEqual(self.saved()["status"], "ready")
        self.click("Open return check")
        self.click("Submit without help")
        self.assertIn("Enter an answer", self.panel.inner_text())
        self.panel.locator("input").fill("144")
        self.assertEqual(self.saved("draft")["status"], "open")
        self.assertEqual(self.panel.locator("input").input_value(), "144")
        self.click("Submit without help")
        result = self.saved("completed")
        self.assertEqual((result["outcome"], result["gapDays"]), ("independent", 7))
        self.assertIn("Correct on your own", self.panel.inner_text())
        self.assertEqual(self.panel.locator("input,button").count(), 0)
        self.page.emulate_media(media="print")
        self.assertFalse(self.panel.is_visible())
        self.page.emulate_media(media="screen")

    def test_short_final_return_asks_for_verification_in_learning_checks(self):
        course, progress = follow_up_example()
        course["paths"][0]["followUp"]["afterDays"] = 3
        self.start("2026-01-04T09:04:00.000Z", scenario=(course, progress))
        self.click("Open return check")
        self.panel.locator("input").fill("144")
        self.click("Submit without help")
        self.assertEqual(self.saved("completed")["action"], "verify")
        self.assertEqual(self.page.evaluate("learningMeasurement().items[0].action"), "verify")

    def test_return_route_rechecks_dates_without_opening_or_losing_an_answer(self):
        self.start("2026-01-08T09:03:59.999Z")
        page = self.page
        page.locator("#lesson").click()
        self.assertEqual(page.locator("nav [aria-current]").get_attribute("id"), "lesson")
        self.assertIn("local time", page.inner_text(".result-next"))
        self.assertEqual(self.saved("waiting")["status"], "waiting")
        self.assertNotIn("tarts", page.inner_text("main"))
        page.locator(".result-next .btn").press("Enter")
        self.assertTrue(self.panel.locator("h2:focus").count())
        self.assertGreaterEqual(self.panel.locator(".label").bounding_box()["y"], 0)
        self.assertFalse(self.panel.locator("input").count())
        self.time(DUE)
        self.click("Check availability")
        page.locator("#brief").click()
        self.assertIn("1 of 1 lesson complete", page.inner_text(".hero-start"))
        self.assertIn("is ready", page.inner_text(".hero-start"))
        self.assertNotIn("tarts", page.inner_text("main"))
        # A ready preview is not permission to start early after a clock change.
        self.time("2026-01-08T09:03:59.999Z")
        page.locator(".hero-start .btn").press("Enter")
        self.assertTrue(self.panel.locator("h2:focus").count())
        self.assertNotIn("Open return check", self.panel.inner_text())
        self.time(DUE)
        page.locator("#lesson").click()
        page.reload()
        self.assertIn("is ready", page.inner_text(".result-next"))
        page.locator(".result-next .btn").click()
        page.once("dialog", lambda d: d.dismiss())
        self.click("Decline check")
        self.assertEqual(self.saved()["status"], "ready")
        self.assertFalse(page.evaluate("sessionState().followUp"))
        self.click("Open return check")
        self.panel.locator("input").fill("144")
        page.locator("#brief").click()
        self.assertEqual(self.saved("resume")["status"], "open")
        self.assertIn("Continue check", page.inner_text(".hero-start"))
        self.time("2026-01-08T09:03:59.999Z")
        page.reload()
        self.assertIn("device clock", page.inner_text(".hero-start"))
        self.assertNotIn("Continue check", page.inner_text(".hero-start"))
        self.time(DUE)
        page.reload()
        page.locator(".hero-start .btn").press("Enter")
        self.assertEqual(self.panel.locator("input").input_value(), "144")
        self.click("I guessed")
        self.assertTrue(self.panel.locator("h2:focus").count())
        page.locator("#lesson").click()
        self.assertIn("Return check complete", page.inner_text(".result-next"))
        self.time(LATE)
        self.assertEqual(self.saved("later")["outcome"], "uncertain")
        page.locator(".result-next .btn").press("Enter")
        self.assertEqual(self.panel.locator("input,button").count(), 0)

    def test_museum_lesson_and_optional_return_fill_twelve_minutes(self):
        path = Path(__file__).resolve().parents[1] / "examples/archive.html"
        self.time("2026-01-01T09:00:00.000Z")
        self.page.goto(path.as_uri())
        self.page.locator("#lesson").click()
        def choose(text):
            self.page.get_by_role("button", name=text).first.click()
        choose("Next step")
        choose("Continue")
        self.page.locator(".choice").nth(1).click()
        choose("Check my answer")
        choose("Continue")
        self.page.locator(".panel textarea").first.fill("The register dates the donation. Look for the exposure log.")
        self.time("2026-01-01T09:09:00.000Z")
        choose("Compare my reasoning")
        choose("I can explain it")
        self.page.locator("#history").click()
        self.assertIn("3 min left", self.page.locator("main").inner_text())
        self.assertNotIn("binder", self.page.locator("main").inner_text().lower())
        self.time("2026-01-08T09:09:00.000Z")
        self.click("Check availability")
        self.click("Open return check")
        self.panel.locator(".choice").first.click()
        self.click("Submit without help")
        self.page.reload()
        self.assertIn("After 7 days", self.panel.inner_text())
        self.assertIn("Correct on your own", self.panel.inner_text())
        self.assertIn("0 min left", self.page.locator("main").inner_text())

    def test_late_hint_counts_as_support_even_after_reload(self):
        self.start(LATE)
        self.click("Open return check")
        self.click("Show hint")
        self.saved("hint")
        self.assertNotIn("Submit without help", self.panel.inner_text())
        self.panel.locator("input").fill("144")
        self.click("Submit with help")
        result = self.saved()
        self.assertEqual((result["outcome"], result["late"], result["gapDays"]), ("supported", True, 9))

    def test_choice_marked_unsure_is_not_unaided_recall(self):
        self.start(kind="choice")
        self.click("Open return check")
        self.panel.locator(".choice").first.click()
        self.click("I guessed")
        self.assertEqual(self.saved("choice")["outcome"], "uncertain")
        self.assertIn("Uncertain answer", self.page.locator("#learning-measurement").inner_text())
        self.assertEqual(self.page.evaluate("learningMeasurement().coverage.measured"), 0)

    def test_performance_has_criteria_and_no_objective_credit(self):
        self.start(kind="practice")
        self.click("Open return check")
        self.panel.locator("textarea").fill("I described the storm and why we went inside.")
        self.click("Submit without help")
        self.assertEqual(self.saved("story")["outcome"], "reported")
        self.assertIn("Self-reported performance", self.page.locator("#learning-measurement").inner_text())
        self.assertEqual(self.page.evaluate("learningMeasurement().coverage.measured"), 0)
        self.panel.locator("summary").click()
        self.assertIn("Only you observed it", self.panel.inner_text())

    def test_decline_and_miss_do_not_look_like_failed_questions(self):
        for label, status in [("Decline check", "declined"), ("I missed", "missed")]:
            with self.subTest(label=label):
                self.start(LATE)
                self.page.once("dialog", lambda d: d.accept())
                self.click(label)
                result = self.saved(status)
                self.assertEqual(result["status"], status)
                self.assertNotIn("outcome", result)
                self.assertEqual(self.panel.locator("button").count(), 0)
                self.page.locator("#brief").click()
                self.assertIn("Return check " + status, self.page.inner_text(".hero-start"))
                self.page.evaluate("localStorage.clear()")

    def test_deadline_or_expired_source_while_typing_prevents_scoring(self):
        course, progress = follow_up_example()
        course["paths"][0]["followUp"]["deadline"] = "2026-01-08"
        self.start(scenario=(course, progress))
        self.click("Open return check")
        self.panel.locator("input").fill("144")
        self.time(LATE)
        self.click("Submit without help")
        self.assertEqual(self.saved()["status"], "missed")
        self.start("2026-03-18T09:04:00.000Z", scenario=linked_example())
        self.click("Open return check")
        self.panel.locator("input").fill("30")
        self.time("2026-04-01T00:01:00.000Z")
        self.click("Submit without help")
        self.assertEqual(self.saved()["reason"], "source")
        self.assertNotIn("Correct on your own", self.panel.inner_text())

    def test_visible_reservation_and_actual_overrun(self):
        course, progress = follow_up_example(finished=False)
        self.start(scenario=(course, progress))
        self.assertIn("Includes 5 min", self.panel.inner_text())
        self.page.locator("#plan").click()
        self.assertEqual(self.page.inner_text(".timebox .plan-total strong"), "14 min")
        self.assertIn("Includes 5 min", self.page.inner_text(".timebox"))
        self.page.get_by_role("button", name="Replan remaining lessons").click()
        self.assertIn("Includes 5 min", self.page.locator("#schedulePreview").inner_text())
        course, progress = follow_up_example()
        progress["paths"][0]["log"][0]["actual"] = 5
        self.page.evaluate("localStorage.clear()")
        self.start(scenario=(course, progress))
        self.assertEqual(self.saved()["reason"], "time")
        self.assertEqual(self.panel.locator("button").count(), 0)
        self.page.locator("#lesson").click()
        self.assertIn("Return check unavailable", self.page.inner_text(".result-next"))
        self.assertIn("remaining minutes", self.page.inner_text(".result-next"))


if __name__ == "__main__":
    unittest.main()
