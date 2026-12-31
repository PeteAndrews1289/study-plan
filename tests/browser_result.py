"""Exercise the lesson summary before, during and after a tutor review."""
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

import test_teaching_review as fixture
from test_teaching_review import ROOT
from build_workbook import render
from learner_cases import cases
from answer_cases import sample
from feedback_cases import reviewed as feedback_review
from test_adaptive_feedback import declined_question
from test_answer_review import draft as answer_draft
from tutor_review import evidence, revised_page
from review_protocol import decode_response
from revise_workbook import read_saved
from tutor_server import WorkbookServer, _render


class ResultBrowserTests(unittest.TestCase):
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
        self.book = Path(temp.name) / "course.private.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(9000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def action(self, title):
        return self.page.get_by_role("button", name=title).first

    def layout(self, target):
        for width in (320, 390, 1320):
            self.page.set_viewport_size({"width": width, "height": 844})
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            self.assertTrue(target.is_visible())
            box = target.bounding_box()
            if width >= 390:
                self.assertLessEqual(box["y"] + box["height"], 844)

    def open_reflection(self):
        page = self.page
        course = json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8"))
        self.book.write_text(render(course), encoding="utf-8")
        page.goto(self.book.as_uri())
        page.locator("#lesson").click()
        self.action("Show me").click()
        self.action("Try it on my own").click()
        for item in ("111", "49"):
            page.fill(".panel input", item)
            self.action("Check answer").click()
        self.action("Continue").click()
        page.fill(".panel textarea", "I compared the cost of one wristband.")

    def saved_log(self):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        _, progress = read_saved(download.value.path().read_text(encoding="utf-8"))
        return progress["paths"][0]["log"]

    def test_feedback_choice_survives_reload_and_auto_removes_the_preference(self):
        self.open_reflection()
        p = self.page
        summary = p.locator(".feedback-choice summary")
        summary.click()
        choice = p.get_by_role("combobox", name="Feedback for this lesson")
        self.assertEqual(choice.input_value(), "")
        for value in ("direct", "brief", ""):
            with self.subTest(value=value):
                choice.select_option(value)
                p.reload()
                summary.click()
                self.assertEqual(choice.input_value(), value)
                entry = self.saved_log()[0]
                if value:
                    self.assertEqual(entry["feedbackPreference"], value)
                else:
                    self.assertNotIn("feedbackPreference", entry)

    def check_optional_warmup(self, action, mode):
        p = self.page
        html = feedback_review(action)
        lessons = read_saved(html)[0]["paths"][0]["lessons"]
        prompt = lessons[2][mode]
        self.book.write_text(html, encoding="utf-8")
        p.goto(self.book.as_uri())
        sheet = p.locator(f'.tutor-sheet[data-feedback-action="{action}"]')
        self.assertIn("next warm-up · optional " + action, sheet.inner_text().lower())
        self.assertNotIn(prompt, p.inner_text(".report"))
        start = self.action("Start lesson 3")
        self.layout(start)
        start.click()
        self.assertEqual(p.inner_text(".panel .lead"), prompt)
        self.assertIn("ungraded", p.inner_text(".panel"))
        response = p.get_by_role("textbox", name="Your warm-up response")
        self.layout(response)
        self.assertTrue(self.action("Continue").is_enabled())
        answer = "I traced the path back in the opposite direction."
        response.fill(answer)
        p.reload()
        self.assertEqual(response.input_value(), answer)
        note = self.saved_log()[2]["attempts"][0]["warmup"]
        self.assertEqual(note, dict(response=answer, prompt=prompt,
                                    objectiveId=lessons[1]["tutor"]["feedbackMove"]["objectiveId"]))

    def test_optional_question_runs_only_in_the_scheduled_warmup(self):
        self.check_optional_warmup("question", "review")

    def test_optional_challenge_runs_only_in_the_scheduled_warmup(self):
        self.check_optional_warmup("challenge", "advance")

    def test_correct_result_keeps_its_score_while_the_review_questions_the_reasoning(self):
        html = feedback_review("explain")
        course, progress = read_saved(html)
        tutor = course["paths"][0]["lessons"][1]["tutor"]
        self.book.write_text(html, encoding="utf-8")
        p = self.page
        p.goto(self.book.as_uri())
        sheet = p.locator('.tutor-sheet[data-feedback-action="explain"]')
        self.assertIn("Correct answer. Recheck the reasoning.", sheet.inner_text())
        self.assertIn(tutor["focus"], sheet.inner_text())
        self.assertEqual(p.inner_text(".tutorCard").count(tutor["focus"]), 1)
        self.assertIn("1 / 1", p.inner_text(".report .totals"))
        self.layout(self.action("Start lesson 3"))
        p.reload()
        self.assertIn("Correct answer. Recheck the reasoning.", sheet.inner_text())
        self.assertEqual(self.saved_log()[1]["attempts"], progress["paths"][0]["log"][1]["attempts"])
        p.locator("#history").click()
        self.assertIn("correct first try without help", p.inner_text(".objectives"))
        self.assertEqual(p.inner_text('[data-objective="target"] .status'), "On your own")

    def test_declined_question_stays_out_of_the_next_lesson_after_reload(self):
        page = self.page
        for preference in ("brief", "direct"):
            with self.subTest(preference=preference):
                course, progress, body = declined_question(preference)
                progress["copy"] = "declined-" + preference
                scheduled = course["paths"][0]["lessons"][2]["review"]
                declined = body["next"]["review"]
                original = _render(course, progress)
                reply = decode_response(evidence(*read_saved(original)), json.dumps(body))
                self.book.write_text(revised_page(original, reply), encoding="utf-8")
                page.goto(self.book.as_uri())
                sheet = page.locator(".tutor-sheet")
                self.assertEqual(sheet.get_attribute("data-feedback-action"), "explain")
                self.assertNotIn(declined, page.inner_text(".report"))
                self.action("Start lesson 3").click()
                self.assertEqual(page.inner_text(".panel .lead"), scheduled)
                page.reload()
                self.assertEqual(page.inner_text(".panel .lead"), scheduled)
                self.assertNotIn(declined, page.inner_text(".panel"))
                self.assertEqual(self.saved_log()[1]["feedbackPreference"], preference)
                page.locator("#history").click()
                goal = page.locator('[data-objective="target"]')
                goal.locator("summary").first.click()
                self.assertIn(scheduled, goal.inner_text())
                self.assertNotIn(declined, goal.inner_text())

    def test_tutor_result_distinguishes_a_disputed_key_from_unsound_reasoning(self):
        original = _render(*sample())
        info = evidence(*read_saved(original))
        reviewed = revised_page(original, decode_response(info, json.dumps(answer_draft())))
        self.book.write_text(reviewed, encoding="utf-8")
        p = self.page
        p.goto(self.book.as_uri())
        rows = p.locator(".answer-reviews .worked")
        rows.first.wait_for()
        self.assertEqual(rows.count(), 8)
        self.assertIn("Valid answer · Method not shown", rows.nth(0).inner_text())
        self.assertIn("original record stays unchanged", rows.nth(0).inner_text())
        self.assertIn("Valid answer · Reasoning needs work", rows.nth(3).inner_text())
        self.assertIn("Question unclear", rows.nth(5).inner_text())
        self.assertIn("The key is wrong.", rows.nth(7).inner_text())
        self.assertIn("original workbook checks", p.inner_text(".result-lead"))
        self.assertNotIn("Correct answer. Recheck the reasoning.", p.inner_text(".tutor-sheet"))
        for width in (320, 390, 1280):
            p.set_viewport_size({"width": width, "height": 844})
            self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.reload()
        rows.first.wait_for()
        self.assertEqual(rows.count(), 8)

    def test_retry_keeps_attempts_and_action_ahead_of_the_optional_survey(self):
        self.open_reflection()
        self.action("Compare my reasoning").click()
        self.action("I can explain it").click()
        p = self.page
        self.assertIn("second try", p.inner_text(".report h1"))
        self.assertEqual(p.locator(".result-change bdi").all_text_contents(), ["111", "49"])
        self.assertIn("0 / 1", p.inner_text(".report .totals"))
        self.assertIn("6 min", p.inner_text(".result-next"))
        action = self.action("Start lesson 2")
        self.layout(action)
        self.assertLess(action.bounding_box()["y"], self.action("Helpful").bounding_box()["y"])
        self.assertNotIn("Two raffle tickets cost", p.inner_text(".result-next"))
        p.emulate_media(media="print")
        self.assertTrue(p.locator(".report").is_hidden())
        p.emulate_media(media="screen")
        self.action("Try another approach").click()
        self.assertEqual(p.locator(".teach-preview").count(), 1)
        p.reload()
        self.assertIn("second try", p.inner_text(".report h1"))
        action.focus()
        p.keyboard.press("Enter")
        self.assertIn("Two raffle tickets cost", p.inner_text(".panel"))

    def connected(self, provider):
        sample = fixture.TeachingReviewTests()
        sample.setUp()
        self.book.write_text(sample.page(), encoding="utf-8")
        requests = []

        def reviewer(info):
            requests.append(info)
            return decode_response(info, json.dumps(sample.draft))

        server = WorkbookServer(self.book, reviewer, provider=provider)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.page.goto(server.origin + server.route)
        self.page.locator("#reviewButton:enabled").wait_for()
        return requests

    def test_review_choice_includes_disclosure_and_separate_continue_action(self):
        requests = self.connected("Demo reviewer")
        p = self.page
        review = p.locator("#reviewButton")
        proceed = self.action("Continue without review")
        self.layout(review)
        self.layout(proceed)
        consent = p.locator("#reviewConsent")
        self.assertEqual(review.get_attribute("aria-describedby"), "reviewConsent")
        for word in ("Demo reviewer", "profile", "answers", "notes", "charges"):
            self.assertIn(word, consent.inner_text())
        self.assertLess(consent.bounding_box()["y"], review.bounding_box()["y"])
        self.assertEqual(requests, [])
        review.focus()
        p.keyboard.press("Enter")
        p.get_by_text("Tutor feedback", exact=False).first.wait_for(timeout=12000)
        self.assertEqual(len(requests), 1)
        self.layout(self.action("Start lesson 2"))
        self.assertIn("Let's try a diagram next.", p.inner_text(".tutorCard"))
        self.assertEqual(p.locator("#reviewConsent").count(), 0)

    def test_time_change_and_continuing_do_not_send_a_review(self):
        requests = self.connected("Codex")
        p = self.page
        self.assertIn("Codex allowance", p.inner_text("#reviewConsent"))
        p.get_by_text("Less time for the next lesson?", exact=True).click()
        p.locator(".nextMinutes").select_option("4")
        p.locator("#saveStatus", has_text="Saved to your private workbook").wait_for()
        self.assertIn("request a 4 min lesson", p.inner_text(".review-choice summary"))
        self.assertIn("5 min planned", p.inner_text(".result-next h2"))
        p.once("dialog", lambda dialog: dialog.accept())
        self.action("Continue without review").click()
        self.assertEqual(requests, [])
        self.assertTrue(p.locator(".lesson").is_visible())

    def test_unconfirmed_save_cannot_send_a_review(self):
        p = self.page
        p.clock.install()
        requests = self.connected("Demo reviewer")
        writes = []
        p.route("**/save", lambda route: writes.append(route))
        p.get_by_text("Less time for the next lesson?", exact=True).click()
        with p.expect_request(p.url + "save"):
            p.locator(".nextMinutes").select_option("4")
        self.assertTrue(p.locator("#reviewButton").is_disabled())
        p.clock.fast_forward(16000)
        p.locator("#saveAlert").wait_for(timeout=3000)
        p.clock.fast_forward(30000)
        self.assertTrue(p.locator("#reviewButton").is_disabled())
        self.assertEqual(len(writes), 1)
        self.assertEqual(requests, [])

    def test_replaced_file_stops_review_and_preserves_the_open_tab_for_export(self):
        requests = self.connected("Demo reviewer")
        p = self.page
        course, original = read_saved(self.book.read_text(encoding="utf-8"))
        # Another export takes this filename while the old tab still shows its lesson.
        replacement = json.loads(json.dumps(original))
        replacement["copy"] = "other-export"
        replacement["paths"][0]["log"][0]["notes"] = "Another learner's reflection"
        self.book.write_text(_render(course, replacement), encoding="utf-8")
        before = self.book.read_bytes()
        p.locator("#saveAlert", has_text="was replaced").wait_for()
        self.assertTrue(p.locator("#reviewButton").is_disabled())
        self.assertEqual(requests, [])
        with p.expect_download() as download:
            p.locator("#backup").click()
        _, saved = read_saved(download.value.path().read_text(encoding="utf-8"))
        self.assertEqual(saved["paths"][0]["log"], original["paths"][0]["log"])
        self.assertEqual(self.book.read_bytes(), before)

    def test_practice_is_self_rated_and_hint_is_not_credited_as_independent(self):
        for name, text in (("Nia", "self-check"), ("Ben", "hint")):
            _, course, progress, _, _ = next(c for c in cases() if c[0] == name)
            path = self.book.with_name(name + ".private.html")
            path.write_text(_render(course, progress), encoding="utf-8")
            self.page.goto(path.as_uri())
            self.assertIn(text, self.page.inner_text(".report h1").lower())
            self.assertNotIn("first try", self.page.inner_text(".report h1").lower())
            self.layout(self.action("Start lesson 2"))


if __name__ == "__main__":
    unittest.main()
