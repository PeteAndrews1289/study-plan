"""Check cover art, accessible navigation, subject continuity and private print views."""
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


class WorkbookThemes(unittest.TestCase):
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
        self.directory = Path(temp.name)
        self.errors = []
        self.page = self.browser.new_page(viewport={"width": 1220, "height": 850})
        self.addCleanup(self.page.close)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("request", lambda req: self.errors.append(req.url) if req.url.startswith("http") else None)
        self.page.set_default_timeout(2500)

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def open(self, name, override=None):
        data = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf8"))
        if override:
            data["subject"] = override
        book = self.directory / (Path(name).name + ".html")
        book.write_text(render(data), encoding="utf8")
        self.page.goto(book.as_uri())
        return data

    def fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_cover_is_decorative_and_ink_follows_the_lesson(self):
        for name, subject in [("spanish", "language"), ("drawing", "art"), ("python-with-ai", "code"),
                              ("market", "math"), ("mock-interview", "interview"), ("storytelling", "story"),
                              ("pluto", "reading")]:
            with self.subTest(subject=subject):
                self.open(name, "another-field" if subject == "reading" else None)
                self.assertEqual(self.page.locator(".bookplate").get_attribute("aria-hidden"), "true")
                self.assertEqual(self.page.locator(".bookplate [data-plate]").get_attribute("data-plate"), subject)
                ink = self.page.evaluate("getComputedStyle(document.body).getPropertyValue('--green')")
                for view in ("plan", "lesson", "history", "brief"):
                    self.page.locator("#" + view).click()
                    self.assertEqual(self.page.locator("body").get_attribute("data-study"), subject)
                    self.assertEqual(self.page.locator("nav [aria-current]").get_attribute("id"), view)
                    self.assertEqual(self.page.evaluate("getComputedStyle(document.body).getPropertyValue('--green')"), ink)
                    self.fits()

    def test_keyboard_opens_lesson_and_reaches_review(self):
        self.open("market")
        p = self.page
        p.locator("#brief").focus()
        p.keyboard.press("Tab")
        self.assertEqual(p.evaluate("document.activeElement.id"), "plan")
        p.keyboard.press("Enter")
        self.assertTrue(p.locator(".overview h1").evaluate("el=>el===document.activeElement"))
        p.locator("#lesson").focus()
        p.keyboard.press("Enter")
        self.assertTrue(p.locator("main h1").evaluate("el=>el===document.activeElement"))
        p.keyboard.press("Tab")
        self.assertTrue(p.get_by_role("textbox", name="Cents per peach").evaluate("el=>el===document.activeElement"))
        p.keyboard.type("80")
        p.locator("#history").press("Enter")
        self.assertTrue(p.locator(".next-lesson").is_visible())
        p.locator(".next-lesson .btn").press("Space")
        self.assertEqual(p.get_by_role("textbox", name="Cents per peach").input_value(), "80")

    def test_phone_and_tablet_with_multiple_paths_and_long_plans(self):
        for i, name in enumerate(("visuals/atlas", "python-with-ai", "storytelling")):
            self.open(name)
            for page_id in ("brief", "plan", "lesson", "history"):
                self.page.locator("#" + page_id).click()
                for width in (320, 450, 690, 730):
                    with self.subTest(course=name, view=page_id, width=width):
                        self.page.set_viewport_size({"width": width, "height": 812})
                        self.fits()
                        if page_id == "brief" and i and width <= 690:
                            start = self.page.locator(".hero-start .btn").bounding_box()
                            self.assertLessEqual(start["y"] + start["height"], 812)

    def test_print_plan_includes_each_session_without_future_keys_or_notes(self):
        self.open("python-with-ai")
        p = self.page
        p.locator("#plan").click()
        p.emulate_media(media="print")
        p.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        self.assertEqual(p.locator(".day:visible").count(), 15)
        self.assertFalse(p.locator(".day .check:visible, header:visible, footer:visible").count())
        p.evaluate("window.dispatchEvent(new Event('afterprint'))")
        p.emulate_media(media="screen")
        self.assertEqual(p.locator(".day .check:visible").count(), 5)

    def test_print_leaves_room_for_a_fresh_answer(self):
        self.open("market")
        p = self.page
        p.locator("#lesson").click()
        task = p.get_by_role("textbox", name="Cents per peach")
        task.fill("private draft")
        p.emulate_media(media="print")
        self.assertTrue(p.locator(".panel .lead").is_visible())
        self.assertTrue(p.locator(".panel input").first.is_hidden())
        p.emulate_media(media="screen")
        self.assertEqual(task.input_value(), "private draft")
        p.locator("#history").click()
        p.emulate_media(media="print")
        self.assertFalse(p.locator("#view > :visible").count())


if __name__ == "__main__":
    unittest.main()
