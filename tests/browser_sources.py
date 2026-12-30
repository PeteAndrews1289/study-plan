"""Optional browser coverage for source decisions and saved evidence. No web or model calls."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render
from revise_workbook import read_saved, report
from test_source_check import sample, confirmed
import test_source_review
from tutor_server import WorkbookServer, initialize
from tutor_review import evidence, revised_page


class SourceBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = sync_playwright().start()
        cls.browser = cls.tool.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tool.stop()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "book.private.html"
        self.page = self.browser.new_page(viewport={"width": 385, "height": 840})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def set_date(self, day):
        self.page.clock.set_fixed_time(datetime.fromisoformat(day).replace(tzinfo=timezone.utc))

    def open_course(self, course):
        self.file.write_text(render(course), encoding="utf-8")
        self.page.goto(self.file.as_uri())
        self.page.locator("#lesson").click()

    def click(self, text):
        self.page.get_by_role("button", name=text).first.click()

    def compare(self):
        self.page.fill(".panel textarea", "I named the change.")
        self.page.locator("summary").filter(has_text="Compare with the criteria").click()
        for item in self.page.locator(".checklist input").all():
            item.check()
        self.click("Record my self-check")

    def finish(self):
        self.page.fill(".panel textarea", "I could check the original rule again.")
        self.click("Compare my reasoning")
        self.click("I can explain it")

    def test_conflicting_limit_does_not_block_communication(self):
        p = self.page
        self.set_date("2026-03-10")
        self.open_course(sample())
        self.assertIn("Ask the organizer", p.inner_text(".source-warning"))
        self.assertEqual(p.locator(".panel input").count(), 0)
        p.fill(".panel textarea", "Which notice applies?")
        self.click("Continue ungraded")
        p.reload()
        self.compare()
        self.finish()
        self.assertIn("Which notice applies?", p.inner_text(".report"))
        p.locator("#history").click()
        self.assertEqual(p.locator(".objectives .status").all_text_contents(), ["Ungraded", "Self-reported"])
        with p.expect_download() as download:
            p.locator("#backup").click()
        snapshot = self.file.with_name("export.private.html")
        download.value.save_as(snapshot)
        info = evidence(*read_saved(snapshot.read_text(encoding="utf-8")))
        withheld, other = info["history"][0]["checks"]
        self.assertIsNone(withheld["checked"])
        self.assertEqual(withheld["discussion"], "Which notice applies?")
        self.assertEqual(other["status"], "reported")
        p.goto(snapshot.as_uri())
        self.assertEqual(p.locator(".objectives .status").first.inner_text(), "Ungraded")

    def test_print_keeps_source_warning_without_discussion_notes(self):
        self.set_date("2026-03-10")
        self.open_course(sample())
        p = self.page
        p.fill(".panel textarea", "My private question")
        p.emulate_media(media="print")
        self.assertIn("Discussion only", p.inner_text("main"))
        self.assertIn("Ask the organizer", p.inner_text("main"))
        self.assertTrue(p.locator(".panel textarea").is_hidden())

    def test_midnight_while_answer_is_open_prevents_grading(self):
        p = self.page
        self.set_date("2026-03-31")
        self.open_course(confirmed())
        p.fill(".panel input", "30")
        self.set_date("2026-04-01")
        self.click("Check answer")
        self.assertIn("Review due 2026-04-01", p.inner_text(".source-warning"))
        self.assertFalse(p.get_by_role("button", name="Continue ungraded").is_hidden())
        self.assertNotIn("Yes.", p.inner_text(".panel"))

    def test_expiry_relabels_saved_work_without_erasing_history(self):
        p = self.page
        self.set_date("2026-03-31")
        self.open_course(confirmed())
        p.fill(".panel input", "30")
        self.click("Check answer")
        self.click("Continue")
        self.compare()
        self.finish()
        self.set_date("2026-04-01")
        p.reload()
        self.assertIn("Historical result only", p.inner_text(".report"))
        self.assertIn("Earlier attempts · 30", p.inner_text(".report"))
        p.locator("#history").click()
        self.assertEqual(p.locator(".objectives .status").all_text_contents(),
                         ["Source check due", "Self-reported"])

    def test_expired_review_becomes_historical_before_the_next_opening(self):
        case = test_source_review.SourceReviewTests()
        case.setUp()
        case.course["sources"][1]["reviewOn"] = "2026-04-01"
        plan = "Always begin with your main point."
        opening = "Demonstrate the point-first rule in your opening."
        with patch("source_check._as_of", return_value="2026-03-31"):
            draft = case.reply()
            draft["feedback"]["plan"] = plan
            draft["next"]["lesson"]["review"] = opening
            draft["skills"].append(dict(objectiveId="time", status="unknown",
                                        evidence="The notices conflict.", probe="Confirm the limit."))
            self.file.write_text(revised_page(case.page(), draft), encoding="utf-8")

        p = self.page
        self.set_date("2026-03-31")
        p.goto(self.file.as_uri())
        p.locator("#history").click()
        # A timing conflict was already acknowledged when the tutor reviewed clarity.
        self.assertIn(plan, p.inner_text(".tutorCard"))
        self.assertNotIn("Invalid Date", p.inner_text("#view"))
        self.assertNotIn(opening, p.inner_text("#view"))
        p.get_by_text("Preview your tutor’s warm-up", exact=True).click()
        self.assertIn(opening, p.inner_text("#view"))

        self.set_date("2026-04-01")
        p.reload()
        self.assertNotIn(plan, p.inner_text(".tutorCard"))
        self.assertNotIn("Preview your tutor’s warm-up", p.inner_text("#view"))
        self.assertNotIn(opening, p.inner_text("#view"))
        p.locator(".tutorCard details summary").click()
        self.assertIn(plan, p.inner_text(".tutorCard"))
        p.locator("#lesson").click()
        self.assertNotIn(opening, p.inner_text(".panel"))
        self.assertNotIn(plan, p.inner_text(".panel"))

    def test_expiry_during_warmup_keeps_the_note_without_replaying_stale_advice(self):
        for reviewed, rated in ((False, True), (True, True), (True, False)):
            with self.subTest(reviewed=reviewed, rated=rated):
                case = test_source_review.SourceReviewTests()
                case.setUp()
                case.progress["copy"] = f"warmup-{reviewed}-{rated}"
                case.course["sources"][1]["reviewOn"] = "2026-04-01"
                if rated:
                    case.entry["attempts"][1]["confidence"] = "unsure"
                page = case.page()
                plan = "Always begin with your main point."
                prompt = "Give an example of a clear opening."
                if reviewed:
                    with patch("source_check._as_of", return_value="2026-03-31"):
                        draft = case.reply()
                        if rated:
                            draft["adaptation"] = dict(objectiveId="clarity", action="confirm")
                        draft["feedback"]["plan"] = plan
                        draft["next"]["lesson"]["review"] = draft["skills"][0]["probe"] = prompt
                        page = revised_page(page, draft)
                self.file.write_text(page, encoding="utf-8")
                p = self.page
                self.set_date("2026-03-31")
                p.goto(self.file.as_uri())
                p.locator("#lesson").click()
                note = "I opened with a short sentence."
                if rated:
                    p.fill(".panel textarea", note)
                    original = p.evaluate("log()[1].attempts[0].warmup")
                    prompt = original["prompt"]
                self.assertIn(prompt, p.inner_text(".panel"))
                if reviewed:
                    self.assertIn(plan, p.inner_text(".panel"))

                self.set_date("2026-04-01")
                if reviewed:
                    # The learner can leave the lesson open across midnight.
                    p.locator(".panel .btn").first.press("Tab")
                    self.assertIn("Warm-up on hold", p.inner_text(".panel"))
                p.reload()
                panel = p.inner_text(".panel")
                self.assertIn("Warm-up on hold", panel)
                self.assertNotIn(plan, panel)
                self.assertNotIn(prompt, panel)
                if rated:
                    self.assertIn(note, panel)
                    self.assertEqual(p.evaluate("log()[1].attempts[0].warmup"), original)
                self.click("Continue")
                self.click("Continue ungraded")
                self.click("Continue ungraded")
                self.compare()
                self.finish()
                self.assertEqual(p.evaluate("knowledgeMap().nodes.map(n=>n.status)"),
                                 ["ungraded", "ungraded", "reported"])

    def test_unverified_probe_cannot_trigger_a_challenge(self):
        course = sample()
        unit = course["paths"][0]["lessons"][0]
        probe = unit["steps"].pop(0)
        unit["diagnostic"] = dict(probes=[probe], guidedReason="Practice calmly.",
                                  practice=dict(reason="More.", steps=unit["steps"]),
                                  challenge=dict(reason="Try harder.", steps=unit["steps"]))
        self.open_course(course)
        self.assertEqual(self.page.locator(".probe input").count(), 0)
        self.click("Continue with guidance")
        self.page.reload()
        self.assertIn("Guided example", self.page.inner_text(".start-note"))
        self.assertIn("needs source confirmation", self.page.inner_text(".start-note"))

    def open_followup(self):
        course = confirmed()
        unit = course["paths"][0]["lessons"][0]
        first = unit["steps"].pop(0)
        second = dict(first, title="Add", prompt="One plus one?", answers=["2"], claimIds=[])
        unit["steps"][0]["minutes"] -= 1
        unit["diagnostic"] = dict(probes=[first, second], guidedReason="Go slowly.",
                                  practice=dict(reason="More.", steps=unit["steps"]),
                                  challenge=dict(reason="Try harder.", steps=unit["steps"]))
        self.set_date("2026-03-31")
        self.open_course(course)
        self.page.fill(".probe input", "30")
        self.click("Check my answer")
        self.page.fill(".probe input", "2")

    def test_expired_first_probe_cannot_unlock_challenge_via_independent_followup(self):
        self.open_followup()
        self.set_date("2026-04-01")
        self.click("Check my answer")
        self.assertIn("Review due", self.page.inner_text(".source-warning"))
        self.page.reload()
        self.click("Continue with guidance")
        self.assertIn("Guided example", self.page.inner_text(".start-note"))
        self.assertNotIn("both checks on your own", self.page.inner_text(".start-note"))
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        with patch("source_check._as_of", return_value="2026-04-01"):
            info = report(*read_saved(download.value.path().read_text(encoding="utf-8")))
        first, second = info["history"][0]["diagnostic"]["probes"]
        self.assertEqual((first["result"], second["result"]), ("ungraded", "skip"))

    def test_historical_route_survives_expired_first_probe_without_claiming_success(self):
        self.open_followup()
        self.click("Check my answer")
        self.assertIn("both checks on your own", self.page.inner_text(".start-note"))
        self.set_date("2026-04-01")
        self.page.reload()
        summary = self.page.inner_text(".start-note")
        self.assertIn("New challenge", summary)
        self.assertIn("saved route", summary)
        self.assertNotIn("both checks on your own", summary)

    def test_connected_example_records_only_the_unconfirmed_rule_as_ungraded(self):
        p = self.page
        self.set_date("2026-12-30")
        p.set_viewport_size({"width": 1200, "height": 850})
        p.on("dialog", lambda d: d.accept())
        initialize(self.file, ROOT / "examples/pluto.json")
        server = WorkbookServer(self.file)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        p.goto(server.origin + server.route)
        p.locator("#lesson").click()
        p.locator(".evidence-notes > summary").first.click()
        p.locator(".evidence-notes .readings > summary").first.click()
        self.assertIn("Checked 2026-12-30", p.inner_text(".panel"))
        self.assertIn("Effective 2006-08-24", p.inner_text(".panel"))
        self.click("Next step")
        record = p.inner_text(".reading-desk")
        self.assertIn("has cleared its orbital neighborhood", record)
        self.assertIn("has not cleared", record)
        self.click("Next step")
        record = p.inner_text(".reading-desk")
        self.assertIn("2006 vote (B6)", record)
        self.assertIn("FAQ", record)
        self.click("Continue")
        for index in [1, 0]:
            p.locator(".choice").nth(index).click()
            self.click("Check my answer")
            self.click("Continue")
        self.finish()
        p.locator("#lesson").click()
        self.click("Continue")
        self.assertIn("No organizer notice", p.inner_text(".source-warning"))
        self.click("Continue ungraded")
        self.compare()
        self.compare()
        self.finish()
        p.locator("#saveStatus").filter(has_text="Saved to").wait_for()
        with patch("source_check._as_of", return_value="2026-12-30"):
            info = evidence(*read_saved(self.file.read_text(encoding="utf-8")))
        self.assertEqual(list(info["claimIssues"]), ["event-duration"])
        self.assertEqual([x["status"] for x in info["history"][-1]["checks"]],
                         ["unknown", "reported", "reported"])


if __name__ == "__main__":
    unittest.main()
