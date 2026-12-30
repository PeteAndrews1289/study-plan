"""Exercise the real profile UI in Chromium using only fictional work."""
from copy import deepcopy
import json
import threading
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import cases
from review_exchange import adapter
from review_protocol import normalize
from revise_workbook import report
from tutor_review import evidence, read_saved, revised_page
from tutor_server import WorkbookServer, _render


class ProfileBrowserTest(unittest.TestCase):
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
        self.file = Path(temp.name) / "example.private.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(6000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def export(self):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        return download.value.path().read_text(encoding="utf-8")

    def open_case(self, name="Ada", reviewed=False):
        _, course, progress, _, _ = next(row for row in cases() if row[0] == name)
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        text = _render(course, progress)
        if reviewed:
            text = revised_page(text, normalize(evidence(course, progress), self.draft))
        self.file.write_text(text, encoding="utf-8")
        self.page.goto(self.file.as_uri())
        self.click("Learner profile")

    def correct(self, reason, approach="compare"):
        self.click("Correct")
        self.page.locator(".profile-edit textarea").fill(reason)
        self.page.locator(".profile-edit select").select_option(approach)
        self.click("Save correction")

    def test_check_a_tutor_suggestion_from_results_and_retire_it(self):
        self.open_case(reviewed=True)
        p = self.page
        p.set_viewport_size({"width": 320, "height": 720})
        p.click("#history")
        self.click("View results")
        self.assertIn("Scale one ingredient", p.inner_text(".result-next"))
        memo = p.locator(".tutor-sheet")
        feedback = self.draft["feedback"]
        for field in ("observed", "focus", "plan", "verify"):
            self.assertIn(feedback[field], memo.inner_text())
        probe = self.draft["next"]["review"]
        self.assertNotIn(probe, p.inner_text("main"))
        p.locator(".result-opening summary").press("Enter")
        self.assertIn(probe, p.inner_text(".result-opening"))
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        self.click("Check this suggestion")
        self.assertTrue(p.locator(".profile-note h3:focus").count())
        self.assertIn(feedback["focus"], p.inner_text(".profile-note"))
        self.correct("Let me compare the proportions.")
        p.click("#history")
        self.click("View results")
        self.assertFalse(p.get_by_role("button", name="Check this suggestion").count())
        self.assertNotIn(feedback["focus"], p.inner_text(".tutorCard"))
        self.assertEqual(p.locator(".result-opening").count(), 0)
        p.locator(".tutorCard summary").click()
        self.assertIn(feedback["focus"], p.inner_text(".tutorCard"))
        self.assertIsNone(p.evaluate("log()[1]"))

    def test_compare_the_warm_up_before_saving_a_correction(self):
        self.open_case(reviewed=True)
        p = self.page
        p.set_viewport_size({"width": 320, "height": 720})
        self.click("Edit my details")
        self.assertTrue(p.locator("aside .profile textarea").first.evaluate("el => el === document.activeElement"))
        self.assertLess(p.locator(".profile-next").bounding_box()["y"], p.locator("aside").bounding_box()["y"])
        self.click("Correct")
        p.locator(".profile-edit textarea").fill("Give me an example with prices.")
        preview = p.locator(".correction-preview")
        p.select_option(".profile-edit select", "compare")
        proposed = preview.locator(".prompt").inner_text()
        self.assertIn("Compare your original", proposed)
        self.assertIn("lesson 2", preview.inner_text().lower())
        p.select_option(".profile-edit select", "demonstrate")
        self.assertNotEqual(proposed, preview.locator(".prompt").inner_text())
        self.click("Cancel")
        self.assertTrue(preview.is_hidden())
        self.assertEqual(self.profile_export()["observations"][0]["status"], "tentative")
        self.assertIn(self.draft["next"]["review"], p.inner_text(".profile-next"))
        self.correct("Give me an example with prices.")
        self.assertIn(proposed, p.inner_text(".profile-next"))
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        p.emulate_media(media="print")
        self.assertTrue(p.locator(".profile-layout").is_hidden())
        p.emulate_media(media="screen")
        self.click("Start lesson 2")
        self.assertIn(proposed, p.inner_text(".panel .lead"))

    def profile_export(self):
        self.page.locator(".profile-controls summary").click()
        with self.page.expect_download() as download:
            self.click("Export profile")
        result = json.loads(download.value.path().read_text(encoding="utf-8"))
        self.assertEqual(result, evidence(*read_saved(self.export()))["learnerProfile"])
        self.page.locator(".profile-controls summary").click()
        return result

    def reset(self):
        self.page.locator(".profile-controls summary").click()
        self.page.once("dialog", lambda prompt: prompt.accept())
        self.click("Reset profile")

    def test_correct_after_review_backup_resume_and_reset_preserve_attempts_and_opening(self):
        self.open_case(reviewed=True)
        p = self.page
        original = read_saved(self.file.read_text(encoding="utf-8"))[1]["paths"][0]["log"][0]
        self.assertIn(self.draft["feedback"]["focus"], p.inner_text(".profile-idea"))
        self.assertIn(self.draft["next"]["review"], p.inner_text(".profile-next"))
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
        p.locator(".profile-note summary").click()
        self.assertIn("180", p.inner_text(".profile-note"))
        self.click("Confirm")
        self.assertEqual(self.profile_export()["observations"][0]["status"], "confirmed")
        self.click("Undo")
        self.assertEqual(p.inner_text(".profile-tag"), "Tentative")
        p.locator("aside .profile textarea").first.fill("Scale an order without help.")
        reason = "Show me two methods. </script><b>Try this</b>"
        self.correct(reason)
        p.locator(".profile-next summary").click()
        self.assertIn(self.draft["next"]["review"], p.inner_text(".profile-next details"))
        p.reload()
        self.assertEqual(p.inner_text(".profile-tag"), "Corrected")
        self.assertIn("Compare two approaches", p.inner_text(".profile-next"))
        self.assertIn("1 min opening · 5 min total", p.inner_text(".profile-next").lower())
        self.assertEqual(p.locator(".profile-idea b").count(), 0)
        data = self.profile_export()
        self.assertEqual(data["stated"]["goal"], "Scale an order without help.")
        self.assertEqual(data["observations"][0]["text"], reason)
        backup = self.file.with_name("backup.private.html")
        backup.write_text(self.export(), encoding="utf-8")
        p.goto(backup.as_uri())
        self.assertIn(reason, p.inner_text(".profile-idea"))
        self.click("Start lesson 2")
        opening = p.inner_text(".panel .lead")
        self.assertIn("Compare your original", opening)
        p.locator(".panel textarea").fill("I can divide first.")
        p.locator("#history").click()
        self.click("Learner profile")
        self.reset()
        self.assertEqual(self.profile_export(), dict(version=1, stated={}, observations=[]))
        p.locator("#lesson").click()
        self.assertEqual(p.inner_text(".panel .lead"), opening)
        self.assertEqual(p.locator(".panel textarea").input_value(), "I can divide first.")
        course, progress = read_saved(self.export())
        log = progress["paths"][0]["log"]
        self.assertEqual(log[0], original)
        self.assertEqual(log[1]["profileOpening"], dict(lesson=1, check=1, status="corrected", approach="compare"))
        self.assertNotIn(reason, json.dumps(progress))
        self.assertIn("tutor", course["paths"][0]["lessons"][0])

    def test_dismiss_restore_remove_and_neutral_opening(self):
        self.open_case("Nia", reviewed=True)
        p = self.page
        p.locator(".profile-note summary").click()
        self.assertIn("Self-check", p.inner_text(".profile-note"))
        self.click("Dismiss")
        self.assertIn("Try a fresh check", p.inner_text(".profile-next"))
        self.assertEqual(self.profile_export()["observations"], [])
        p.get_by_text("Dismissed suggestions", exact=False).click()
        self.click("Restore")
        self.assertEqual(p.inner_text(".profile-tag"), "Tentative")
        p.once("dialog", lambda prompt: prompt.accept())
        self.click("Remove")
        self.assertEqual(self.profile_export()["observations"], [])
        self.assertIn("Start with a fresh check", p.inner_text(".profile-next"))
        self.click("Start lesson 2")
        p.reload()
        self.assertEqual(p.inner_text("h1"), "Start with a fresh check")
        self.assertTrue(read_saved(self.export())[1]["paths"][0]["log"][1]["neutralOpening"])

    def test_choose_an_earlier_observation_without_changing_scores(self):
        self.open_case("Eli")
        p = self.page
        p.locator(".profile-pick select").select_option("1-1")
        self.assertIn("Postcards", p.inner_text(".profile-note"))
        self.correct("I compared the day before the year.", "trace")
        self.assertIn("Walk through the steps", p.inner_text(".profile-next"))
        info = evidence(*read_saved(self.export()))
        self.assertEqual(info["openingCorrection"]["lesson"], 1)
        self.assertEqual(info["confidenceHistory"][0]["outcome"], "miss")
        self.assertEqual(self.profile_export()["observations"][1]["status"], "tentative")
        self.assertEqual(p.locator(".profile-pick select").input_value(), "1-1")

    def test_correct_during_an_unfinished_lesson_without_assessing_it_early(self):
        _, course, progress, _, _ = next(row for row in cases() if row[0] == "Hana")
        second = progress["paths"][0]["log"][1]
        second.update(finished=None, actual=None, step=0, unlocked=0, self="")
        progress["page"] = "profile"
        self.file.write_text(_render(course, progress), encoding="utf-8")
        p = self.page
        p.goto(self.file.as_uri())
        self.assertEqual(p.locator(".profile-next").count(), 0)
        self.assertIn("Finish it to see the next opening", p.inner_text("body"))
        self.correct("Compare a singular and plural subject.")
        self.assertIn("Lesson 03", p.inner_text(".profile-next").title())
        self.assertEqual(p.locator(".profile-next button").count(), 0)
        course, progress = read_saved(self.export())
        self.assertEqual(progress["paths"][0]["log"][1], second)
        self.assertNotIn("openingCorrection", evidence(course, progress))

    def test_switching_paths_keeps_their_profiles_separate_in_an_older_book(self):
        _, course, progress, _, _ = next(cases())
        alternate = deepcopy(course["paths"][0])
        alternate.update(name="New kitchen", detail="Use the second study path")
        course["paths"].append(alternate)
        progress["paths"].append(dict(week=0, log=[None, None]))
        self.file.write_text(_render(course, progress), encoding="utf-8")
        p = self.page
        p.goto(self.file.as_uri())
        self.click("Learner profile")
        p.locator("aside .profile textarea").first.fill("Prepare lunch.")
        self.correct("Double the order.")
        p.locator("#brief").click()
        self.click(alternate["detail"])
        p.locator("#history").click()
        self.click("Learner profile")
        self.assertEqual(self.profile_export(), dict(version=1, stated={}, observations=[]))
        p.locator("aside .profile textarea").first.fill("Prepare dessert.")
        p.reload()
        self.assertEqual(self.profile_export()["stated"], dict(goal="Prepare dessert."))
        p.locator("#brief").click()
        self.click(course["paths"][0]["detail"])
        p.locator("#history").click()
        self.click("Learner profile")
        first = self.profile_export()
        self.assertEqual(first["stated"], dict(goal="Prepare lunch."))
        self.assertEqual(first["observations"][0]["text"], "Double the order.")

    def test_button_sends_current_correction_only_when_requested(self):
        name, course, progress, _, _ = next(cases())
        self.file.write_text(_render(course, progress), encoding="utf-8")
        folder = self.file.parent
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        draft.pop("adaptation")
        draft["correction"] = dict(lesson=1, check=1)
        draft["next"]["review"] = "Compare dividing first with tripling first for two and six rolls."
        (folder / "reply.private.json").write_text(json.dumps(draft), encoding="utf-8")
        script = folder / "test-adapter.py"
        script.write_text("import sys\nfrom pathlib import Path\np=Path(__file__).parent\n"
                          "(p/'received').write_bytes(sys.stdin.buffer.read())\n"
                          "sys.stdout.buffer.write((p/'reply.private.json').read_bytes())\n", encoding="utf-8")
        server = WorkbookServer(self.file, adapter(script), provider=script.name)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        p = self.page
        p.goto(server.origin + server.route)
        p.get_by_role("button", name="Learner profile", exact=True).click(timeout=12000)
        self.correct("I need two methods.")
        self.click("Back to progress")
        p.get_by_text("test-adapter.py", exact=False).first.wait_for()
        self.assertNotIn("Codex", p.inner_text("#reviewConsent"))
        self.assertFalse((folder / "received").exists())
        self.click("Review my work")
        p.get_by_text("Tutor feedback", exact=False).first.wait_for(timeout=12000)
        packet = json.loads((folder / "received").read_text(encoding="utf-8"))
        self.assertEqual(packet["evidence"]["openingCorrection"]["text"], "I need two methods.")
        self.click("Learner profile")
        self.assertEqual(p.inner_text(".profile-tag"), "Corrected")
        self.assertIn(draft["next"]["review"], p.inner_text(".profile-next"))
        self.click("Start lesson 2")
        self.assertIn(draft["next"]["review"], p.inner_text(".panel .lead"))
        p.locator(".panel textarea").fill("Compare the quantities after each step.")
        saved = report(*read_saved(self.export()))
        self.assertEqual(saved["history"][1]["warmup"]["response"], "Compare the quantities after each step.")
        # The download can finish before the last keystroke reaches the launcher.
        p.locator("#saveStatus").filter(has_text="Saved to your private workbook").wait_for(timeout=16000)
        synced = report(*read_saved(self.file.read_text(encoding="utf-8")))
        self.assertEqual(synced["history"][1]["warmup"]["response"], saved["history"][1]["warmup"]["response"])


if __name__ == "__main__":
    unittest.main()
