"""Exercise timed and untimed rehearsals through a learner's browser."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render
from revise_workbook import read_saved, report
from tutor_server import WorkbookServer


def rehearsal(interview=False):
    """A first-option answer, a typed answer and a separate reflection minute."""
    mock = dict(kind="interview" if interview else "exam", brief="Plan a short workshop.")
    if interview:
        mock["followUps"] = [2]
        tasks = [
            dict(kind="practice", prompt="Describe your opening.", hint="Name your learners.",
                 criteria=["Introduce the audience.", "Set a goal."]),
            dict(kind="practice", prompt="The meeting is cut in half. What changes?",
                 hint="Prioritize.", criteria=["Keep the final check."]),
        ]
    else:
        tasks = [
            dict(kind="choice", prompt="Which duration is shorter?", choices=["Ten minutes", "One hour"],
                 correct=0, feedback=["An hour contains 60 minutes.", "Convert hours into minutes."]),
            dict(kind="answer", prompt="How many minutes in two hours?", answers=["120"],
                 hint="Double sixty.", retry="Convert both hours.", success="The hours have equal length."),
        ]
    goals = []
    for task, key in zip(tasks, ("opening", "timing")):
        task.update(minutes=1, title=key.title(), label=key.title(), objectiveId=key)
        goals.append(dict(id=key, area="Workshops", label=key.title(), criterion="Plan a feasible session."))
    tasks.append(dict(kind="reflect", minutes=1, label="Reflect", title="Reflection",
                      prompt="What will you try next?", rubric="Give one specific change."))
    row = ["Day 1", 3, 3, "Workshop", "Rehearse a plan.", "Check the schedule."]
    path = dict(name="Workshop", detail="Check your timing.", goal="Plan a workshop.", omit="No travel.",
                groups=[dict(label="Today", title="Workshop", sessions=[row])],
                lessons=[dict(mock=mock, steps=tasks)])
    return dict(id="workshop", title="Run a workshop", request="Practice workshop planning.",
                question="Which activities fit?", rhythm="Today", limit=3, facts=["Three minutes"],
                objectives=goals, paths=[path])


class MockPracticeBrowserTest(unittest.TestCase):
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
        self.book = Path(temp.name) / "workshop.private.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.start = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        self.page.clock.set_fixed_time(self.start)
        self.choices = self.page.locator(".mock-choice input[type=radio]")
        self.response = self.page.locator("#mockResponse")
        self.debrief = self.page.locator(".mock-debrief")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assert_fits()

    def assert_fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def open(self, interview=False, linked=False):
        self.course = rehearsal(interview)
        self.book.write_text(render(self.course), encoding="utf-8")
        url = self.book.as_uri()
        if linked:
            server = WorkbookServer(self.book)
            self.addCleanup(server.server_close)
            thread = threading.Thread(target=server.serve_forever, args=(0.01,))
            thread.start()
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            url = server.origin + server.route
        self.page.goto(url)
        self.page.click("#lesson")
        self.assertTrue(self.page.locator("#mockSession").is_visible())
        self.assertIsNone(self.page.evaluate("log()[0].mock"))
        self.assert_fits()

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def backup(self, index=0):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        text = download.value.path().read_text(encoding="utf-8")
        self.copy = self.book.with_name("snapshot.private.html")
        self.copy.write_text(text, encoding="utf-8")
        course, progress = read_saved(text)
        self.assertEqual(course, self.course)
        return progress["paths"][0]["log"][index]

    def linked_record(self):
        self.page.locator("#saveStatus", has_text="Saved to your private workbook").wait_for(timeout=10000)
        _, progress = read_saved(self.book.read_text(encoding="utf-8"))
        return progress["paths"][0]["log"][0]

    def submit(self):
        self.click("Submit attempt")
        self.assertIsNone(self.page.evaluate("log()[0].mock.submittedAt"))
        self.assertFalse(self.debrief.is_visible())
        self.click("Confirm submission")
        self.debrief.wait_for()
        self.assert_fits()

    def finish(self):
        self.click("Continue to reflection")
        self.page.reload()
        self.assertFalse(self.response.is_visible())
        self.assertEqual(self.choices.count(), 0)
        self.page.fill(".panel textarea", "Leave time for a final check.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        record = self.backup()
        self.assertTrue(record["finished"])
        self.assertTrue(record["mock"]["reviewed"])
        return record

    def test_brief_tracks_deadline_without_opening_the_answers(self):
        self.open()
        self.click("Start timed practice")
        self.choices.first.check()
        self.page.click("#brief")
        self.assertTrue(self.page.get_by_role("button", name="Resume practice").is_visible())
        self.page.clock.set_fixed_time(self.start + timedelta(minutes=3))
        review = self.page.get_by_role("button", name="Review answers")
        review.wait_for()
        self.assertNotIn("Double sixty.", self.page.inner_text("main"))
        review.click()
        self.debrief.wait_for()
        self.assertEqual(self.page.evaluate("log()[0].mock.submittedAt - log()[0].mock.startedAt"), 120000)

    def test_timed_exam_round_trip_and_single_submission(self):
        self.open()
        self.page.clock.set_fixed_time(self.start + timedelta(minutes=4))
        self.click("Start timed practice")
        self.assertTrue(self.page.locator(".mock-clock").is_visible())
        self.choices.first.check()
        self.click("Next question")
        self.response.fill("121")
        self.click("Previous question")
        self.assertTrue(self.choices.first.is_checked())
        self.click("Next question")
        self.assertEqual(self.response.input_value(), "121")
        self.assertNotIn("Double sixty.", self.page.inner_text("main"))
        draft = self.backup()
        self.assertTrue(draft["mock"]["timed"])
        self.assertEqual(draft["mock"]["startedAt"], int(self.start.timestamp() + 240) * 1000)
        for item in draft["attempts"][:2]:
            self.assertFalse(item["tries"] or item["shown"] or item["hint"] or item["ok"])
        self.page.goto(self.copy.as_uri())
        self.assertEqual(self.response.input_value(), "121")
        self.page.click("#history")
        self.assertNotIn("An hour contains", self.page.inner_text("main"))
        self.page.click("#lesson")
        self.assertEqual(self.page.evaluate("log()[0].mock"), draft["mock"])
        self.submit()
        self.assertIn("120", self.debrief.inner_text())
        locked = self.backup()
        self.assertEqual([a["tries"] for a in locked["attempts"][:2]], [[0], ["121"]])
        self.assertEqual([a["ok"] for a in locked["attempts"][:2]], [True, False])
        self.page.reload()
        self.assertTrue(self.debrief.is_visible())
        final = self.finish()
        self.assertEqual(final["attempts"][:2], locked["attempts"][:2])
        self.assertEqual(final["mock"]["submittedAt"], locked["mock"]["submittedAt"])
        self.assertEqual(self.page.evaluate("knowledgeMap().nodes.map(n=>n.status)"), ["independent", "retry"])

    def test_results_let_me_revisit_each_miss_without_reopening_the_exam(self):
        self.open()
        self.click("Practice without timer")
        self.choices.last.check()
        self.click("Next question")
        self.response.fill("119")
        self.assertEqual(self.page.locator(".review-miss").count(), 0)
        self.submit()
        record = self.finish()
        self.page.reload()
        self.page.click("#brief")
        self.click("See my results")
        self.assertEqual(self.page.locator("nav [aria-current]").get_attribute("id"), "lesson")
        self.page.set_viewport_size({"width": 320, "height": 720})
        misses = self.page.locator("details.review-miss")
        self.assertEqual(misses.count(), 2)
        for detail, name, given, key, explanation in (
            (misses.first, "Opening", "One hour", "Ten minutes", "An hour contains 60 minutes."),
            (misses.last, "Timing", "119", "120", "The hours have equal length."),
        ):
            summary = detail.locator("summary")
            self.assertIn(name, summary.inner_text())
            self.assertNotIn(key, detail.inner_text())
            summary.focus()
            self.page.keyboard.press("Enter")
            self.assertIn(given, detail.inner_text())
            self.assertIn(key, detail.inner_text())
            self.assertIn(explanation, detail.inner_text())
        self.assertIn("Convert hours into minutes.", misses.first.inner_text())
        self.assertEqual(self.page.locator(".review-miss input, .review-miss button").count(), 0)
        self.assertEqual(self.backup(), record)
        self.page.emulate_media(media="print")
        self.assertTrue(misses.first.is_hidden())
        self.page.emulate_media(media="screen")

    def test_unanswered_practice_has_a_rubric_without_a_self_rating(self):
        self.open(interview=True)
        self.click("Practice without timer")
        self.response.fill("Welcome.")
        self.click("Next question")
        self.submit()
        self.finish()
        details = self.page.locator("details.review-miss")
        self.assertEqual(details.count(), 1)
        details.locator("summary").click()
        self.assertIn("Keep the final check.", details.inner_text())
        self.assertNotIn("You wrote", details.inner_text())
        self.assertEqual(details.locator("input").count(), 0)

    def test_untimed_interview_withholds_follow_up_and_criteria(self):
        self.open(interview=True)
        self.click("Practice without timer")
        self.assertNotIn("meeting is cut", self.page.inner_text("main"))
        self.response.fill("Welcome to the <b>workshop</b>.")
        self.click("Next question")
        self.assertIn("meeting is cut", self.page.inner_text("main"))
        self.assertNotIn("Introduce the audience.", self.page.inner_text("main"))
        self.response.fill("I will keep the exit exercise.")
        self.page.clock.set_fixed_time(self.start + timedelta(hours=1))
        self.page.reload()
        self.assertEqual(self.response.input_value(), "I will keep the exit exercise.")
        record = self.backup()
        self.assertFalse(record["mock"]["timed"])
        self.assertIsNone(record["mock"]["submittedAt"])
        self.assertNotIn("Introduce the audience.", json.dumps(report(*read_saved(
            self.copy.read_text(encoding="utf-8")))))
        self.submit()
        self.assertIn("<b>workshop</b>", self.debrief.inner_text())
        self.assertIn("Introduce the audience.", self.debrief.inner_text())
        flags = self.debrief.locator("input[type=checkbox]")
        flags.first.check()
        flags.last.check()
        self.page.reload()
        self.assertTrue(flags.first.is_checked())
        final = self.finish()
        self.assertEqual([a["criteria"] for a in final["attempts"][:2]], [[True, False], [True]])
        self.assertEqual(self.page.evaluate("knowledgeMap().nodes.map(n=>n.status)"), ["reported", "reported"])

    def test_expiry_in_progress_submits_a_partial_attempt_once(self):
        self.open()
        self.click("Start timed practice")
        self.choices.first.check()
        self.page.clock.set_fixed_time(self.start + timedelta(minutes=2))
        self.debrief.wait_for()
        record = self.backup()
        self.assertEqual(record["mock"]["submittedAt"] - record["mock"]["startedAt"], 120000)
        self.assertEqual(record["attempts"][0]["tries"], [0])
        self.assertEqual(record["attempts"][1]["tries"], [])
        self.assertFalse(record["attempts"][1]["ok"])
        self.page.clock.set_fixed_time(self.start + timedelta(days=1))
        self.page.reload()
        self.assertEqual(self.backup(), record)
        self.finish()
        self.assertEqual(self.page.evaluate("knowledgeMap().nodes[1].status"), "untested")
        detail = self.page.locator("details.review-miss")
        detail.locator("summary").click()
        self.assertIn("120", detail.inner_text())
        self.assertNotIn("Your answer", detail.inner_text())

    def test_linked_reload_after_deadline_keeps_original_draft_and_cutoff(self):
        self.open(linked=True)
        self.click("Start timed practice")
        self.choices.last.check()
        self.click("Next question")
        self.response.fill("120")
        draft = self.linked_record()
        self.assertEqual(draft["attempts"][1]["input"], "120")
        self.assertIsNone(draft["mock"]["submittedAt"])
        # Advance the clock only in the new page. No timer in the old tab
        # can submit the draft before the server accepts the reload.
        self.page.add_init_script(f"Date.now = () => {draft['mock']['startedAt'] + 360000};")
        self.page.reload()
        self.debrief.wait_for()
        after = self.linked_record()
        self.assertEqual(after["mock"]["submittedAt"], draft["mock"]["startedAt"] + 120000)
        self.assertEqual([a["tries"] for a in after["attempts"][:2]], [[1], ["120"]])
        self.assertEqual([a["ok"] for a in after["attempts"][:2]], [False, True])

    def test_late_keystroke_cannot_change_the_submission_before_the_next_clock_tick(self):
        self.open(interview=True)
        self.click("Start timed practice")
        self.response.fill("My original answer.")
        # Model a throttled background tab. The first edit and a late clock
        # reading share the same event loop turn, before any timer can fire.
        self.response.evaluate("""box => {
            const late = Date.now() + 121000;
            Date.now = () => late;
            box.value = "Late edit";
            box.dispatchEvent(new Event("input", {bubbles: true}));
        }""")
        self.debrief.wait_for()
        record = self.backup()
        self.assertEqual(record["attempts"][0]["response"], "My original answer.")
        self.assertEqual(record["attempts"][1]["criteria"], [])
        self.assertFalse(record["attempts"][1]["ok"])

    def test_second_lesson_keeps_warmup_and_reflection_outside_timer(self):
        self.course = rehearsal()
        self.course["limit"] = 6
        path = self.course["paths"][0]
        path["groups"][0]["sessions"] = [
            ["Day 1", 2, 2, "Start", "Warm up.", "Check."],
            ["Day 2", 4, 4, "Rehearse", "Practice.", "Compare."]]
        unit = path["lessons"][0]
        unit.update(openingMinutes=1, review="Recall the units.", advance="Choose a longer example.")
        first = dict(unit["steps"][1], prompt="How many minutes in one hour?", answers=["60"])
        path["lessons"].insert(0, dict(steps=[first, unit["steps"][-1]]))
        self.book.write_text(render(self.course), encoding="utf-8")
        self.page.goto(self.book.as_uri())
        self.page.click("#lesson")
        self.page.fill(".panel input", "60")
        self.click("Check answer")
        self.click("Continue")
        self.page.fill(".panel textarea", "Keep the same units.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        self.page.click("#lesson")
        self.assertIsNone(self.page.evaluate("log()[1].mock"))
        self.click("Continue")
        self.click("Start timed practice")
        self.choices.first.check()
        self.page.clock.set_fixed_time(self.start + timedelta(minutes=2))
        self.debrief.wait_for()
        record = self.backup(1)
        self.assertEqual([a["tries"] for a in record["attempts"]], [[], [0], [], []])
        self.assertEqual(record["mock"]["submittedAt"] - record["mock"]["startedAt"], 120000)


if __name__ == "__main__":
    unittest.main()
