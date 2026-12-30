"""Exercise private and shared feedback on ordinary workbook steps."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

from engine_check import launch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render
from revise_workbook import read_saved, report
from tutor_review import evidence
from tutor_server import WorkbookServer, initialize


class LessonFeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = launch(cls.play)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.page = self.browser.new_page(offline=True, viewport={"width": 375, "height": 812})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.editor = self.page.locator(".lesson-feedback")
        self.issue = self.editor.get_by_label("What needs work?")
        self.note = self.editor.get_by_label("Note for this step")
        self.share = self.editor.get_by_label("Include in tutor review")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def start(self, source=SKILL / "references/starter.json"):
        book = self.folder / source.with_suffix(".html").name
        book.write_text(render(json.loads(source.read_text(encoding="utf-8"))), encoding="utf-8")
        self.page.goto(book.as_uri())
        self.page.locator("#lesson").click()

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def open_feedback(self):
        if self.editor.get_attribute("open") is None:
            self.editor.locator("summary").press("Enter")
        self.issue.wait_for()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def export(self):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        target = self.folder / "saved.private.html"
        download.value.save_as(target)
        return read_saved(target.read_text(encoding="utf-8"))

    def test_private_reading_note_survives_a_copy_without_unlocking_or_printing(self):
        self.start(ROOT / "docs/labs/defensive-cyber.json")
        page = self.page
        before = page.evaluate("log()")
        self.open_feedback()
        self.assertFalse(self.share.is_checked())
        self.assertEqual(self.note.get_attribute("maxlength"), "400")
        self.issue.select_option("missing")
        note = "What does a gap in the reader log mean? </textarea><b>Private</b>"
        self.note.fill(note)
        expected = dict(issue="missing", note=note, share=False)
        before[0]["attempts"][0]["lessonFeedback"] = expected
        self.assertEqual(page.evaluate("log()"), before)
        page.emulate_media(media="print")
        self.assertTrue(self.editor.is_hidden())
        page.emulate_media(media="screen")
        page.reload()
        self.open_feedback()
        self.assertEqual(self.note.input_value(), note)
        course, saved = self.export()
        self.assertEqual(saved["paths"][0]["log"], before)
        self.assertNotIn(note, json.dumps(report(course, saved)))
        page.goto((self.folder / "saved.private.html").as_uri())
        self.open_feedback()
        self.assertEqual(self.note.input_value(), note)
        self.assertFalse(self.share.is_checked())
        self.editor.get_by_role("button", name="Remove feedback").click()
        page.reload()
        self.assertNotIn("lessonFeedback", page.evaluate("log()[0].attempts[0]"))
        self.open_feedback()
        self.assertEqual(self.note.input_value(), "")

    def test_feedback_belongs_to_one_step_and_only_shared_text_reaches_the_tutor(self):
        self.start()
        self.open_feedback()
        self.issue.select_option("pace-slow")
        self.note.fill("Private pacing observation")
        self.click("Next step")
        self.click("Next step")
        self.click("Continue")
        self.click("Finch")
        before = self.page.evaluate("log()")
        self.open_feedback()
        self.assertEqual(self.note.input_value(), "")
        self.issue.select_option("unclear")
        shared = "Could the bell ring before the final exit?"
        self.note.fill(shared)
        self.share.check()
        before[0]["attempts"][1]["lessonFeedback"] = dict(issue="unclear", note=shared, share=True)
        self.assertEqual(self.page.evaluate("log()"), before)
        self.click("Check my answer")
        self.click("Continue")
        self.open_feedback()
        self.assertFalse(self.share.is_checked())
        self.page.get_by_label("Explain it in your own words").fill("Doe and Finch are still present.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        review = evidence(*self.export())
        self.assertEqual(review["history"][0]["checks"][0]["status"], "independent")
        self.assertIn(shared, json.dumps(review))
        self.assertNotIn("Private pacing observation", json.dumps(review))
        finished = self.page.locator(".report .lesson-feedback")
        self.assertEqual(finished.count(), 2)
        choice = finished.filter(has_text="Step 2")
        choice.locator("summary").press("Enter")
        self.assertEqual(choice.get_by_label("Note for this step").input_value(), shared)
        choice.get_by_label("Include in tutor review").uncheck()
        self.page.reload()
        self.assertEqual(finished.count(), 2)
        self.assertNotIn(shared, json.dumps(evidence(*self.export())))
        choice.locator("summary").press("Enter")
        choice.get_by_role("button", name="Remove feedback").click()
        self.assertEqual(finished.count(), 1)
        self.assertEqual(self.page.evaluate("log()[0].attempts[1].tries"), [1])
        self.click("Start lesson 2")
        self.assertEqual(self.editor.count(), 0)
        self.click("Continue")
        self.open_feedback()
        self.assertEqual(self.note.input_value(), "")

    def test_writing_feedback_does_not_inflate_the_pace_estimate(self):
        page = self.page
        page.add_init_script("""
            window.elapsed = 0;
            Object.defineProperty(performance, 'now', {value: () => elapsed});
        """)
        self.start()
        for action in ("Next step", "Next step", "Continue"):
            self.click(action)
        page.evaluate("elapsed += 6000")
        self.open_feedback()
        self.issue.select_option("disputed")
        self.note.fill("The previous example left me unsure.")
        page.evaluate("elapsed += 65000")
        self.click("Finch")
        page.evaluate("elapsed += 4000")
        self.click("Check my answer")
        self.click("Continue")
        self.assertEqual(page.evaluate("log()[0].attempts[1].activeSeconds"), 10)

    def test_no_feedback_on_diagnostic_or_exam(self):
        self.start(ROOT / "examples/market.json")
        self.page.locator(".probe input").wait_for()
        self.assertEqual(self.editor.count(), 0)
        self.click("Skip this check")
        self.open_feedback()
        self.start(ROOT / "examples/mock-exam.json")
        self.assertEqual(self.editor.count(), 0)
        self.click("Practice without timer")
        self.page.locator("#mockSession").wait_for()
        self.assertEqual(self.editor.count(), 0)

    def test_connected_profile_reset_keeps_the_note_and_revokes_sharing(self):
        target = self.folder / "workbook.private.html"
        initialize(target, SKILL / "references/starter.json")
        server = WorkbookServer(target)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        page = self.page
        page.context.set_offline(False)
        page.goto(server.origin + server.route)
        page.locator("#lesson").click()
        self.open_feedback()
        self.issue.select_option("unclear")
        self.note.fill("What counts as an exit?")
        self.share.check()

        def saved():
            # The connected launcher allows a full 15 seconds for a save receipt.
            page.locator("#saveStatus").filter(has_text="Saved to your private workbook").wait_for(timeout=16000)
            progress = read_saved(target.read_text(encoding="utf-8"))[1]
            return progress["paths"][0]["log"][0]["attempts"][0]

        original = saved()
        self.assertTrue(original["lessonFeedback"]["share"])
        page.locator("#history").click()
        self.click("Learner profile")
        page.locator(".profile-controls summary").click()
        page.once("dialog", lambda dialog: dialog.accept())
        self.click("Reset profile")
        original["lessonFeedback"]["share"] = False
        self.assertEqual(saved(), original)
        page.reload()
        page.locator("#lesson").click()
        self.open_feedback()
        self.assertEqual(self.note.input_value(), "What counts as an exit?")
        self.assertFalse(self.share.is_checked())


if __name__ == "__main__":
    unittest.main()
