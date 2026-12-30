"""Keep both public practice routes usable from the first phone screen."""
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
from revise_workbook import read_saved
from tutor_review import evidence


class PracticeExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def test_mobile_start_and_delayed_debrief_for_both_routes(self):
        for kind in ("exam", "interview"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temp:
                source = ROOT / "examples" / ("mock-" + kind + ".json")
                course = json.loads(source.read_text(encoding="utf-8"))
                unit = course["paths"][0]["lessons"][0]
                questions = unit["steps"][:-1]
                book = Path(temp) / source.with_suffix(".html").name
                book.write_text(render(course), encoding="utf-8")
                page = self.browser.new_page(viewport={"width": 375, "height": 812})
                self.addCleanup(page.close)
                page.set_default_timeout(3000)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))

                def click(label):
                    page.get_by_role("button", name=label, exact=True).click()

                page.goto(book.as_uri())
                action = page.locator(".hero .btn").first
                self.assertTrue(action.is_visible())
                self.assertLess(action.bounding_box()["y"] + action.bounding_box()["height"], 812)
                action.click()
                self.assertFalse(page.evaluate("!!log()[0]?.mock"))
                def return_to_practice(label):
                    page.locator("#brief").click()
                    self.assertIn(label, action.inner_text())
                    action.click()

                return_to_practice("Preview mock")
                click("Practice without timer")
                return_to_practice("Resume practice")
                for i, task in enumerate(questions):
                    self.assertNotIn(task["hint"], page.inner_text("main"))
                    if task["kind"] == "choice":
                        page.locator(".mock-choice input").nth(task["correct"]).check()
                    else:
                        value = task["answers"][0] if task["kind"] == "answer" else "Keep the desk staffed."
                        page.fill("#mockResponse", value)
                    if i + 1 < len(questions):
                        click("Next question")
                click("Submit attempt")
                click("Confirm submission")
                return_to_practice("Review answers")
                self.assertTrue(page.locator(".mock-debrief").is_visible())
                if kind == "interview":
                    page.locator(".mock-debrief input[type=checkbox]").first.check()
                click("Continue to reflection")
                return_to_practice("Resume reflection")
                page.locator(".panel textarea").first.fill("I would verify the assumptions.")
                click("Compare my reasoning")
                click("I can explain it")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                # The OS file handoff can stall under load even after the button is ready.
                with page.expect_download(timeout=10000) as saved:
                    page.locator("#backup").click(timeout=10000)
                self.assertIn(saved.value.suggested_filename, page.locator("#copyReceipt").inner_text())
                loaded = read_saved(saved.value.path().read_text(encoding="utf-8"))
                lesson = evidence(*loaded)["history"][0]
                self.assertEqual(lesson["mock"]["answered"], len(questions))
                self.assertEqual(lesson["mock"]["correct"], len(questions) if kind == "exam" else 0)
                self.assertEqual([c["status"] for c in lesson["checks"]],
                                 ["independent" if kind == "exam" else "reported"] * len(questions))
                self.assertFalse(errors)
                page.close()


if __name__ == "__main__":
    unittest.main()
