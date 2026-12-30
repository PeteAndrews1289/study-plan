"""Exercise keyboard focus and print privacy in the actual offline demos."""
import os
from pathlib import Path
import unittest

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class KeyboardAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = api.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 600})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3000)

    def lesson(self, name):
        self.page.goto((ROOT / "examples" / f"{name}.html").as_uri())
        self.page.locator("#lesson").press("Enter")
        expect(self.page.get_by_role("heading", level=1)).to_be_focused()

    def button(self, name):
        return self.page.get_by_role("button", name=name)

    def feedback(self, action):
        panel = self.page.locator(".panel")
        message = panel.get_by_role("status")
        expect(message).to_be_focused()
        expect(message).to_be_in_viewport()
        self.page.keyboard.press("Tab")
        expect(self.button(action)).to_be_focused()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_gallery_links_name_their_workbooks(self):
        self.page.goto((ROOT / "site/index.html").as_uri())
        for subject in ("map", "shape", "graph"):
            expect(self.page.get_by_role("link", name=f"Open {subject} workbook")).to_be_visible()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_hint_returns_to_the_answer(self):
        self.lesson("market")
        self.button("Hint").press("Enter")
        field = self.page.get_by_role("textbox", name="Cents per peach")
        expect(field).to_be_focused()
        expect(field).to_have_accessible_description(self.page.locator(".probe .feedback").inner_text())

    def test_enter_on_correct_answer_reaches_continue(self):
        self.lesson("ratios")
        self.button("Skip the explanation").press("Enter")
        self.page.get_by_role("textbox", name="Total dollars").fill("49")
        self.page.keyboard.press("Enter")
        self.feedback("Continue")

    def test_choice_retry_reflection_and_print(self):
        self.lesson("archive")
        p = self.page
        self.button("Next step").press("Enter")
        expect(self.button("Continue")).to_be_focused()
        p.keyboard.press("Enter")
        p.keyboard.press("Tab")
        expect(self.button("A. Ferry landing")).to_be_focused()
        p.keyboard.press("Space")
        self.button("Check my answer").press("Enter")
        self.feedback("Show the explanation")
        self.button("B. Ferry landing").press("Space")
        self.button("Check my answer").press("Enter")
        self.feedback("Continue")
        p.keyboard.press("Enter")
        notes = p.locator(".panel textarea").first
        notes.fill("A fictional private note.")
        self.button("Compare my reasoning").press("Enter")
        self.feedback("I can explain it")
        p.emulate_media(media="print")
        expect(notes).to_be_hidden()
        expect(p.locator(".panel .lead")).to_be_visible()
        p.emulate_media(media="screen")
        expect(notes).to_have_value("A fictional private note.")


if __name__ == "__main__":
    unittest.main()
