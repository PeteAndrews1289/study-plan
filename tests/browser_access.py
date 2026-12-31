"""Exercise keyboard focus and print privacy in the actual offline demos."""
import json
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

    def test_four_openings_come_from_the_published_fictional_drafts(self):
        p = self.page
        p.goto((ROOT / "site/index.html").as_uri() + "#tutor")
        drafts = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))
        self.assertEqual(p.locator("#tutor input").count(), 4)
        for width in (320, 390, 768, 1240):
            p.set_viewport_size({"width": width, "height": 810})
            p.emulate_media(forced_colors="active" if width == 768 else "none")
            p.get_by_role("radio", name="Ada").focus()
            for index, name in enumerate(("Ada", "Ben", "Cleo", "Drew")):
                if index:
                    p.keyboard.press("ArrowRight")
                current = p.get_by_role("radio", name=name)
                expect(current).to_be_checked()
                expect(current).to_be_focused()
                item = p.locator("#tutor .case:visible")
                self.assertEqual(item.count(), 1)
                expected = drafts[name]["next"][drafts[name]["mode"]]
                self.assertEqual(item.locator("blockquote").inner_text(), expected)
                self.assertEqual(item.locator(".mistake").count(), int(name == "Cleo"))
                self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            p.keyboard.press("ArrowRight")
            expect(p.get_by_role("radio", name="Ada")).to_be_checked()
            p.locator('label[for="who-ben"]').click()
            expect(p.get_by_role("radio", name="Ben")).to_be_checked()
            p.locator('label[for="who-ada"]').click()
        self.assertEqual(p.evaluate("localStorage.length"), 0)

    def test_gallery_links_name_their_workbooks(self):
        self.page.goto((ROOT / "site/index.html").as_uri())
        for subject in ("map", "shape", "graph"):
            expect(self.page.get_by_role("link", name=f"Open {subject} workbook")).to_be_visible()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_unzipped_gallery_reaches_the_exercises_and_returns_from_the_planner(self):
        page = self.page
        home = (ROOT / "site/index.html").as_uri()
        page.goto(home)
        links = page.locator('a[href*="examples/"]').evaluate_all("links => links.map(a => a.href)")
        self.assertEqual(len(set(links)), 22)
        self.assertIn((ROOT / "examples/learning-check.html").as_uri(), links)
        for url in set(links):
            self.assertTrue(url.startswith((ROOT / "examples").as_uri() + "/"))
        page.get_by_role("link", name="Make my own course").click()
        page.get_by_role("link", name="Lesson library").first.click()
        self.assertEqual(page.url, home)
        page.get_by_role("link", name="Try the market lesson").click()
        self.assertTrue(page.locator(".hero-start .btn").is_visible())
        page.go_back()
        self.assertEqual(page.url, home)

    def test_gallery_budgets_match_the_first_session_of_each_path(self):
        self.page.goto((ROOT / "site/index.html").as_uri())
        entries = self.page.locator(".entry").all()
        self.assertTrue(entries)
        for link in entries:
            source = (ROOT / "site" / link.get_attribute("href")).resolve().with_suffix(".json")
            if source.name == "rate-changes.json":
                # Standalone planner starts with Tuesday of the three-day example.
                budgets = {15}
            else:
                paths = json.loads(source.read_text(encoding="utf8"))["paths"]
                budgets = {path["groups"][0]["sessions"][0][1] for path in paths}
            with self.subTest(course=source.stem):
                self.assertEqual(len(budgets), 1)
                minutes = budgets.pop()
                time = link.locator("time")
                self.assertEqual(time.get_attribute("datetime"), f"PT{minutes}M")
                expect(time).to_have_text(f"First session {minutes} min")

    def test_fieldbook_step_precedes_controls_and_returns_after_advancing(self):
        p = self.page
        p.emulate_media(reduced_motion="reduce")
        p.goto((ROOT / "examples/visuals/maps.html").as_uri())
        action = p.locator("#action")
        self.assertLess(action.bounding_box()["y"], p.locator("#demo").bounding_box()["y"])
        p.locator("#next").press("Enter")
        expect(action).to_be_focused()
        expect(action).to_be_in_viewport()
        p.locator("#why summary").press("Enter")
        p.locator("#source summary").press("Enter")
        p.emulate_media(media="print")
        expect(action).to_be_visible()
        expect(p.locator(".atlas-surface")).to_be_visible()
        expect(p.locator("#source")).to_be_hidden()
        expect(p.locator("#why")).to_be_hidden()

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
        expect(p.get_by_role("heading", level=1)).to_be_focused()
        p.keyboard.press("Tab")
        expect(p.locator(".reveal-note summary")).to_be_focused()
        p.keyboard.press("Tab")
        expect(p.locator(".prior-records>summary")).to_be_focused()
        p.keyboard.press("Tab")
        expect(self.button("Continue")).to_be_focused()
        p.keyboard.press("Enter")
        p.keyboard.press("Tab")
        expect(p.locator(".learning-reason textarea")).to_be_focused()
        p.keyboard.press("Tab")
        expect(self.button("A. Ferry landing")).to_be_focused()
        p.keyboard.press("Space")
        self.button("Check my answer").press("Enter")
        self.feedback("Choose again")
        p.keyboard.press("Enter")
        expect(p.get_by_role("group", name="Answer choices")).to_be_focused()
        p.keyboard.press("Tab")
        expect(self.button("A. Ferry landing")).to_be_focused()
        p.keyboard.press("Tab")
        expect(self.button("B. Ferry landing")).to_be_focused()
        p.keyboard.press("Space")
        expect(p.locator(".panel .feedback")).to_be_hidden()
        self.button("Check my answer").press("Enter")
        expect(p.locator(".panel .feedback")).to_contain_text("Correct after feedback")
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
