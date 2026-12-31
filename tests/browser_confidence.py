"""Optional Chromium tests for predictions and next openings. No live model."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from feedback_cases import draft
from learner_cases import attempt, cases
from revise_workbook import report
from test_adaptive_feedback import cold_return, review
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render


class ConfidenceBrowserTest(unittest.TestCase):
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
        self.page.set_default_timeout(3500)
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

    def test_cold_setback_changes_the_actual_opening_with_and_without_a_tutor(self):
        for case in ("confidence", "no-rating", "reviewed", "short-delay", "transfer"):
            with self.subTest(case=case):
                opening = attempt("west") if case in ("short-delay", "transfer") else attempt("east", "west")
                course, progress = cold_return(opening, day=4 if case == "short-delay" else 10, focus=None)
                course["id"] = progress["id"] = "cold-" + case
                expected = course["paths"][0]["lessons"][2]["review"]
                if case == "no-rating":
                    del progress["paths"][0]["log"][1]["attempts"][1]["confidence"]
                elif case == "reviewed":
                    body = draft("challenge")
                    del body["adaptation"]
                    course, progress = review(course, progress, body)
                    expected = body["next"]["review"]
                book = self.file.with_name(case + ".html")
                book.write_text(_render(course, progress), encoding="utf-8")
                self.page.goto(book.as_uri())
                self.assertEqual("Change one condition" in self.page.inner_text(".result-next"), case == "transfer")
                self.click("Start lesson 3")
                self.page.reload()
                if case != "transfer":
                    self.assertIn("ungraded practice", self.page.inner_text(".panel"))
                    self.assertIn("checked separately", self.page.inner_text(".panel"))
                if case == "transfer":
                    self.assertEqual(self.page.inner_text("h1"), "Change one condition")
                else:
                    self.assertEqual(self.page.inner_text(".panel .lead"), expected)
                    self.assertNotIn("You got this independently in two lessons", self.page.inner_text(".panel"))

    def test_rating_before_first_attempt_survives_correction_hint_and_backup(self):
        p = self.page
        p.goto((ROOT / "examples/market.html").as_uri())
        p.locator("#lesson").click()
        self.click("Skip this check")
        while p.get_by_role("button", name="Next step").count():
            self.click("Next step")
        self.click("Continue")
        p.fill(".panel input", "390")
        self.click("Unsure")
        self.click("Unsure")
        self.assertEqual(p.locator(".confidence [aria-pressed=true]").count(), 0)
        self.click("Confident")
        p.reload()
        self.assertEqual(p.locator(".confidence [aria-pressed=true]").inner_text(), "Confident")
        p.locator(".panel input").press("Enter")
        self.assertEqual(p.locator(".confidence").count(), 0)
        self.click("Hint")
        p.reload()
        self.assertEqual(p.locator(".confidence").count(), 0)
        p.fill(".panel input", "65")
        self.click("Check answer")
        self.click("Continue")
        for index in [0, 2]:
            p.locator(".choice").nth(index).click()
            self.assertFalse(p.locator(".panel .feedback").is_visible())
            self.click("Check my answer")
            self.click("Continue")
        p.fill(".panel textarea", "I divided the price by six.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        self.assertIn("Test your prediction", p.inner_text(".result-next"))
        text = self.export()
        info = evidence(*read_saved(text))
        first = info["confidenceHistory"][0]
        self.assertEqual((first["confidence"], first["outcome"]), ("confident", "miss"))
        self.assertEqual(info["adaptation"]["action"], "contrast")
        self.assertEqual(info["history"][0]["checks"][0]["attemptsBeforeHint"], 1)
        p.locator("#history").click()
        p.locator(".objectives summary").first.click()
        self.assertIn("confident → first try missed", p.inner_text(".objectives"))
        self.assertIn("Next opening", p.inner_text(".objectives"))
        self.click("Start lesson 2")
        self.assertIn("Six oranges in a net", p.inner_text(".panel"))
        p.reload()
        self.assertIn("Test your prediction", p.inner_text("h1"))

        # A reviewed copy should show the authored probe in the actual warm-up.
        prompt = "What changes if 210 cents buys two pears instead of one? Explain."
        lesson = dict(info["nextLesson"], review=prompt)
        reply = dict(number=1, basis=info["basis"], mode="review",
                     adaptation=dict(objectiveId="one-piece", action="contrast"),
                     feedback=dict(observed="You gave the total.", focus="Check the unit.",
                                   plan="Contrast a pair and a single.", verify=prompt),
                     skills=[dict(objectiveId="one-piece", status="supported",
                                  evidence="You divided on a retry.", probe=prompt)],
                     next=dict(lesson=lesson, summary=["Compare", "Try a pair.", "Find one price."]))
        self.file.write_text(revised_page(text, reply), encoding="utf-8")
        p.goto(self.file.as_uri())
        self.click("Start lesson 2")
        self.assertEqual(p.inner_text(".panel .lead"), prompt)
        self.assertIn("You felt confident", p.inner_text(".panel"))
        p.fill(".panel textarea", "I would split 210 equally.")
        p.reload()
        self.assertEqual(p.input_value(".panel textarea"), "I would split 210 equally.")
        book = read_saved(self.export())
        saved = evidence(*book)
        self.assertEqual(len(saved["history"]), 1)
        self.assertEqual(report(*book)["history"][1]["warmup"],
                         dict(prompt=prompt, response="I would split 210 equally.",
                              objectiveId="one-piece", ungraded=True))
        self.assertEqual(saved["confidenceHistory"], info["confidenceHistory"])
        self.assertNotIn("nextLesson", saved)

    def test_retry_caption_survives_reopening_a_draft_and_never_rates_the_new_choice(self):
        p = self.page
        p.goto((ROOT / "examples/archive.html").as_uri())
        p.locator("#lesson").click()
        self.click("Next step")
        self.click("Continue")
        p.locator(".choice").first.click()
        self.click("Confident")
        self.click("Check my answer")
        caption = p.locator(".prediction-record")
        self.assertEqual(caption.inner_text(), "First try · A · confident")
        self.assertIn("Try a different answer", p.inner_text(".panel .feedback"))
        retry = p.get_by_role("button", name="Choose again").bounding_box()
        self.assertLessEqual(retry["y"] + retry["height"], 844)
        self.click("Choose again")
        p.reload()
        self.assertEqual(caption.inner_text(), "First try · A · confident")
        self.assertEqual(p.locator(".choice[aria-pressed=true]").count(), 1)
        p.locator(".choice").nth(2).click()
        self.assertTrue(p.locator(".panel .feedback").is_hidden())
        self.file.write_text(self.export(), encoding="utf-8")
        p.goto(self.file.as_uri())
        self.assertEqual(caption.inner_text(), "First try · A · confident")
        self.assertEqual(p.locator(".choice").nth(2).get_attribute("aria-pressed"), "true")
        self.click("Check my answer")
        p.locator(".choice").nth(1).click()
        self.click("Check my answer")
        p.reload()
        self.assertEqual(caption.inner_text(), "First try · A · confident")
        self.assertIn("Correct after feedback", p.inner_text(".panel .feedback"))
        self.assertEqual(p.locator(".confidence").count(), 0)
        p.emulate_media(media="print")
        self.assertTrue(caption.is_hidden())
        p.emulate_media(media="screen")
        self.click("Continue")
        notes = p.locator(".panel textarea").first
        notes.fill("Look for the photographer’s own log.")
        self.click("Previous step")
        self.assertEqual(caption.inner_text(), "First try · A · confident")
        self.assertTrue(p.locator(".choice").first.is_disabled())
        self.click("Continue")
        self.assertEqual(notes.input_value(), "Look for the photographer’s own log.")
        _, saved = read_saved(self.export())
        result = saved["paths"][0]["log"][0]["attempts"][1]
        self.assertEqual(result["tries"], [0, 2, 1])
        self.assertEqual(result["confidence"], "confident")
        self.assertTrue(result["ok"])
        self.assertFalse(result["shown"])

    def test_hint_first_and_shown_solution_cannot_be_rated_afterwards(self):
        p = self.page
        p.goto((ROOT / "examples/market.html").as_uri())
        p.locator("#lesson").click()
        self.click("Hint")
        self.assertEqual(p.locator(".confidence").count(), 0)
        self.click("Skip this check")
        while p.get_by_role("button", name="Next step").count():
            self.click("Next step")
        self.click("Continue")
        self.click("Guessing")
        self.click("Hint")
        p.reload()
        self.assertEqual(p.locator(".confidence").count(), 0)
        self.click("Show a solution")
        self.click("Continue")
        self.click("Confident")
        self.click("Show the explanation")
        self.assertEqual(p.locator(".confidence").count(), 0)
        self.assertNotIn("First try", p.inner_text(".prediction-record"))
        self.assertIn("Solution shown", p.inner_text(".panel .feedback"))
        self.assertNotIn("Correct", p.inner_text(".panel .feedback"))
        book = read_saved(self.export())
        self.assertEqual(evidence(*book)["history"], [])
        info = report(*book)
        self.assertEqual(info["confidenceHistory"], [])
        self.assertEqual([x["confidence"] for x in info["history"][0]["checks"]],
                         ["guessing", "confident", None])

    def test_practical_rating_locked_on_comparison_is_only_a_report(self):
        p = self.page
        _, course, progress, _, _ = next(row for row in cases() if row[0] == "Nia")
        progress["paths"][0]["log"][0] = None
        progress["page"] = "brief"
        self.file.write_text(_render(course, progress), encoding="utf-8")
        p.goto(self.file.as_uri())
        p.locator("#lesson").click()
        p.fill(".panel textarea", "I missed the train so I walked.")
        self.click("Confident")
        p.locator("summary").filter(has_text="Compare with the criteria").click()
        p.locator(".confidence").wait_for(state="detached")
        p.reload()
        self.assertEqual(p.locator(".confidence").count(), 0)
        for box in p.locator(".checklist input").all():
            box.check()
        self.click("Record my self-check")
        self.click("I need another try")
        info = evidence(*read_saved(self.export()))
        self.assertEqual(info["confidenceHistory"][0]["outcome"], "reported")
        self.assertEqual(info["adaptation"]["action"], "observe")
        self.click("Start lesson 2")
        self.assertIn("Demonstrate it again", p.inner_text(".panel"))

    def test_offline_plans_match_tutor_across_all_fictional_histories(self):
        p = self.page
        for name, course, progress, expected, reason in cases():
            with self.subTest(learner=name):
                source = _render(course, progress)
                info = evidence(*read_saved(source))
                self.file.write_text(source, encoding="utf-8")
                p.goto(self.file.as_uri() + "?" + name)
                plan = p.evaluate("recommendation(countDone()-1)")
                self.assertEqual(plan and plan["action"], expected, reason)
                if plan:
                    del plan["task"]
                    self.assertEqual(plan, info["adaptation"])
                p.locator("#lesson").click()
                if plan:
                    self.assertIn(plan["reason"], p.inner_text(".panel"))
                elif info.get("requiredMode"):
                    self.assertIn(info["nextLesson"]["review"], p.inner_text(".panel"))
                self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))


if __name__ == "__main__":
    unittest.main()
