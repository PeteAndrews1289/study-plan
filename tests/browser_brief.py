"""Exercise the workbook cover on a phone, including saved and completed paths."""
from copy import deepcopy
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
from test_diagnostics import catalog_course


def two_paths():
    course = catalog_course()
    quick = deepcopy(course["paths"][0])
    quick.update(name="Quick lookup", detail="Practice without the opening check.")
    del quick["lessons"][0]["diagnostic"]
    quick["groups"][0]["sessions"][0][1:4] = [5, 5, "Locate a book"]
    course["paths"].append(quick)
    return course


class WorkbookBrief(unittest.TestCase):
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
        self.book = Path(temp.name) / "course.html"
        self.page = self.browser.new_page(viewport={"width": 375, "height": 812})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.start = self.page.locator(".hero-start")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def open_course(self, course):
        self.book.write_text(render(course), encoding="utf-8")
        self.page.goto(self.book.as_uri())

    def check_session(self, path, action="Start lesson 1"):
        _, _, minutes, title, *_ = path["groups"][0]["sessions"][0]
        text = self.start.inner_text()
        self.assertIn(title, text)
        self.assertRegex(text.lower(), rf"\b{minutes}\s*(?:m|min|minutes?)\b")
        self.assertTrue(self.start.get_by_role("button", name=action).is_visible())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_phone_start_plan_and_resume(self):
        course = json.loads((ROOT / "examples/market.json").read_text(encoding="utf-8"))
        path = course["paths"][0]
        self.open_course(course)
        self.check_session(path)
        action = self.page.locator(".hero .btn").first
        box = action.bounding_box()
        self.assertIsNotNone(box)
        self.assertLessEqual(box["y"] + box["height"], 812)
        action.click()
        answer = self.page.get_by_role("textbox", name="Cents per peach")
        answer.fill("80")
        self.page.locator("#brief").click()
        self.start.get_by_role("button", name="See my plan").click()
        self.assertTrue(self.page.get_by_role("heading", name=path["name"]).is_visible())
        self.page.locator("#brief").click()
        self.page.reload()
        self.check_session(path, "Resume lesson 1")
        self.start.get_by_role("button", name="Resume lesson 1").click()
        self.assertEqual(answer.input_value(), "80")

    def test_path_changes_refresh_task_duration_and_progress(self):
        course = two_paths()
        original, quick = course["paths"]
        self.open_course(course)
        self.check_session(original)
        self.page.get_by_role("button", name=quick["detail"]).click()
        self.check_session(quick)
        self.start.get_by_role("button", name="Start lesson 1").click()
        self.page.get_by_role("textbox", name="Your answer").fill("C")
        self.page.locator("#brief").click()
        self.page.get_by_role("button", name=original["detail"]).click()
        self.check_session(original)
        self.page.get_by_role("button", name=quick["detail"]).click()
        self.check_session(quick, "Resume lesson 1")

    def test_completed_course_opens_results(self):
        course = two_paths()
        self.open_course(course)
        self.page.get_by_role("button", name=course["paths"][1]["detail"]).click()
        self.start.get_by_role("button", name="Start lesson 1").click()
        self.page.get_by_role("textbox", name="Your answer").fill("C")
        self.page.get_by_role("button", name="Check answer").click()
        self.page.get_by_role("button", name="Continue").click()
        self.page.get_by_role("textbox", name="Explain it in your own words").fill("C is the shelf.")
        self.page.get_by_role("button", name="Compare my reasoning").click()
        self.page.get_by_role("button", name="I can explain it").click()
        self.page.locator("#brief").click()
        self.start.get_by_role("button", name="results").click()
        self.assertTrue(self.page.locator(".report").is_visible())
        self.assertEqual(self.page.locator("nav [aria-current]").get_attribute("id"), "lesson")
        self.assertIn("C is the shelf.", self.page.inner_text(".report"))
        self.page.get_by_role("button", name="View course progress").click()
        self.assertEqual(self.page.locator("nav [aria-current]").get_attribute("id"), "history")
        self.page.get_by_role("button", name="View results").click()
        self.assertIn("C is the shelf.", self.page.inner_text(".report"))


if __name__ == "__main__":
    unittest.main()
