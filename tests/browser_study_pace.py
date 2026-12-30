"""Exercise the workbook's per-check estimates, separate from the mock clock."""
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


class PaceBrowserTest(unittest.TestCase):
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
        self.book = Path(temp.name) / "pace.html"
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 600})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.add_init_script("""
          window.elapsedMs=0;
          Object.defineProperty(performance,'now',{value:()=>elapsedMs});
          window.hidePage=hidden=>{
            Object.defineProperty(document,'hidden',{configurable:true,value:hidden});
            document.dispatchEvent(new Event('visibilitychange'));
          };
        """)

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=innerWidth"))

    def start(self, teaching=(), reading=()):
        course = json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8"))
        for i, lesson in enumerate(course["paths"][0]["lessons"]):
            if i not in teaching:
                for key in ("teaching", "teaches", "learning"):
                    lesson["steps"][0].pop(key, None)
            if i in reading:
                lesson["steps"][0]["coach"] = dict(reading=dict(
                    title="Find one share", text="Divide by the original count, then multiply by the new count.",
                    example="Ten pens cost $20. One pen costs $2, so four cost $8."))
        self.book.write_text(render(course), encoding="utf-8")
        self.page.goto(self.book.as_uri())
        self.page.click("#lesson")

    def click(self, text):
        self.page.get_by_role("button", name=text).first.click()

    def wait(self, seconds):
        self.page.evaluate("s=>elapsedMs+=s*1000", seconds)

    def answer(self, value):
        self.page.fill(".panel input", value)
        self.click("Check answer")
        self.assertIsNone(self.page.evaluate("log()[current].attempts.at(-2).activeSeconds"))
        self.click("Continue")
        self.assertEqual(self.page.input_value("#sessionMinutes"), "")

    def finish(self):
        self.page.fill("#sessionMinutes", "7")
        self.page.fill(".panel textarea", "I checked the price for one and scaled it.")
        self.click("Compare my reasoning")
        self.click("I can explain it")

    def next_lesson(self):
        self.page.click("#lesson")
        self.click("Continue")

    def test_seconds_estimate_after_three_examples_survives_save_without_changing_grades(self):
        self.start()
        p = self.page
        for i, (seconds, value) in enumerate(((20, "49"), (25, "40"), (80, "27"))):
            if i:
                self.next_lesson()
            self.assertIn("Budget", p.text_content(".panel .label"))
            self.assertEqual(p.locator(".study-pace").count(), 0)
            self.wait(seconds)
            self.answer(value)
            self.assertIn(str(seconds) + " sec", p.inner_text(".study-pace"))
            self.finish()
        with p.expect_download() as download:
            p.click("#backup")
        exported = download.value.path().read_text(encoding="utf-8")
        history = report(*read_saved(exported))["history"]
        self.assertEqual([row["actual"] for row in history], [7, 7, 7])
        checks = [row["checks"][0] for row in history]
        self.assertEqual([check["activeSeconds"] for check in checks], [20, 25, 80])
        self.assertTrue(all(c["status"] == "independent" and c["stepMinutes"] == 4 for c in checks))
        self.book.write_text(exported, encoding="utf-8")
        p.reload()
        self.next_lesson()
        self.assertIn("20–30 sec from 3 similar steps", p.inner_text(".study-pace"))
        p.evaluate("sessionState().personalization={version:1,clearedThrough:3,decisions:[]};lesson()")
        self.assertEqual(p.locator(".study-pace").count(), 0)

    def test_hidden_time_navigation_and_revisits_do_not_inflate_the_sample(self):
        self.start()
        p = self.page
        self.wait(8)
        p.evaluate("hidePage(true)")
        self.wait(600)
        p.evaluate("hidePage(false)")
        self.wait(5)
        p.click("#plan")
        self.wait(600)
        p.click("#lesson")
        self.wait(4)
        self.answer("49")
        self.assertIn("17 sec", p.inner_text(".study-pace"))
        self.click("Previous step")
        self.wait(30)
        self.click("Continue")
        self.assertEqual(p.evaluate("log()[0].attempts[0].activeSeconds"), 17)

    def test_uncertain_incomplete_and_revealed_checks_omit_the_sample(self):
        self.start()
        self.wait(95)
        self.answer("49")
        self.finish()
        self.next_lesson()
        self.wait(15)
        self.page.reload()
        self.wait(10)
        self.answer("40")
        self.finish()
        self.next_lesson()
        self.wait(15)
        self.click("Hint")
        self.click("Show a solution")
        self.click("Continue")
        self.assertFalse(self.page.evaluate("log().some(row=>row?.attempts.some(a=>'activeSeconds' in a))"))

    def test_a_worked_example_counts_once_and_does_not_predict_a_bare_check(self):
        self.start(teaching=(0,))
        self.wait(8)
        self.click("Show me")
        self.wait(22)
        self.click("Try it on my own")
        self.wait(10)
        self.answer("49")
        self.assertIn("40 sec", self.page.inner_text(".study-pace"))
        self.finish()
        for value in ("40", "27"):
            self.next_lesson()
            self.wait(14)
            self.answer(value)
            self.finish()
        self.next_lesson()
        self.assertEqual(self.page.locator(".study-pace").count(), 0)

    def test_reading_estimate_is_based_on_readings_opened_not_just_offered(self):
        self.start(reading=(0, 1, 2, 3, 5))
        for i, value in enumerate(("49", "40", "27", "54")):
            if i:
                self.next_lesson()
            self.assertEqual(self.page.locator(".study-pace").count(), 0)
            if i != 1:
                self.click("Read first")
                self.wait(20)
                self.click("Back to the question")
            self.wait(10)
            self.answer(value)
            self.finish()
        self.next_lesson()
        self.assertEqual(self.page.locator(".study-pace").count(), 0)
        self.wait(10)
        self.answer("45")
        self.finish()
        self.next_lesson()
        self.assertIn("including reading from 3 similar steps", self.page.inner_text(".study-pace"))

    def test_fluent_learner_sees_time_without_optional_reading(self):
        self.start(reading=(0, 1, 2, 3))
        for value in ("49", "40", "27"):
            self.wait(20)
            self.answer(value)
            self.finish()
            self.next_lesson()
        self.assertIn("without reading from 3 similar steps", self.page.inner_text(".study-pace"))

    def test_protected_mock_keeps_its_own_timer(self):
        data = json.loads((ROOT / "examples/mock-exam.json").read_text(encoding="utf-8"))
        self.book.write_text(render(data), encoding="utf-8")
        p = self.page
        p.goto(self.book.as_uri())
        p.click("#lesson")
        self.click("Start timed practice")
        self.wait(13)
        p.locator(".mock-choice input").first.check()
        self.click("Next question")
        self.wait(25)
        p.fill("#mockResponse", "2")
        self.click("Submit attempt")
        self.click("Confirm submission")
        self.click("Continue to reflection")
        self.assertFalse(p.evaluate("log()[0].attempts.some(a=>'activeSeconds' in a)"))
        self.assertEqual(p.locator(".study-pace").count(), 0)


if __name__ == "__main__":
    unittest.main()
