"""Prepare a study request offline with no sign-in, network or saved draft."""
from pathlib import Path
import unittest
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

from engine_check import launch


BRIEF = (Path(__file__).resolve().parents[1] / "site/plan.html").as_uri()


class CourseBrief(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.addClassCleanup(cls.play.stop)
        cls.browser = launch(cls.play)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.errors = []
        p = self.page = self.browser.new_page(offline=True, viewport={"width": 1240, "height": 820})
        self.addCleanup(p.close)
        p.on("pageerror", lambda error: self.errors.append(str(error)))
        p.on("request", lambda req: self.errors.append(req.url) if req.url.startswith("http") else None)
        p.set_default_timeout(3000)
        p.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true})")
        p.goto(BRIEF)
        self.rows = p.locator("#windows .window")
        self.fits()

    def fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def tearDown(self):
        self.fits()
        self.assertNotIn("jacaranda", unquote(self.page.url).lower())
        self.assertEqual(self.page.evaluate("localStorage.length + sessionStorage.length"), 0)
        self.assertEqual(self.errors, [])

    def test_uneven_windows_and_a_different_assistant_after_editing(self):
        p = self.page
        self.assertTrue(p.is_checked("#chat"))
        self.assertEqual(self.rows.count(), 1)
        self.assertEqual(self.rows.first.locator(".count").input_value(), "1")
        p.fill("#goal", "Draw a jacaranda tree")
        p.fill("#now", "I can draw leaves")
        p.fill("#constraints", "Pencil only")
        self.rows.first.locator(".count").fill("3")
        self.rows.first.locator(".minutes").fill("25")
        self.rows.first.locator(".when").fill("Before lunch")
        p.click("#more")
        self.assertEqual(self.rows.count(), 2)
        self.rows.last.locator(".minutes").fill("20")
        self.rows.last.locator(".when").fill("Saturday")
        p.click("#compose")
        self.assertTrue(p.is_visible("#result"))
        brief = p.input_value("#prompt")
        for phrase in ("Draw a jacaranda tree", "I can draw leaves", "Pencil only",
                       "Before lunch", "Saturday", "95 minutes"):
            self.assertIn(phrase, brief)
        self.assertNotIn("$study-plan", brief)
        self.assertIn("a short reading and a worked example", brief)
        self.assertIn("missing prerequisite", brief)
        p.click("#edit")
        self.rows.last.locator(".remove").click()
        self.assertEqual(self.rows.count(), 1)
        p.check("#workbook")
        p.click("#compose")
        revised = p.input_value("#prompt")
        self.assertIn("$study-plan", revised)
        self.assertIn("one follow-up", revised)
        self.assertIn("75 minutes", revised)
        self.assertNotIn("Saturday", revised)

    def test_a_missing_goal_or_time_never_creates_a_made_up_schedule(self):
        p = self.page
        p.click("#compose")
        self.assertFalse(p.is_visible("#result"))
        p.fill("#goal", "Recognize a jacaranda by its leaves")
        self.assertEqual(self.rows.first.locator(".minutes").input_value(), "")
        p.click("#compose")
        self.assertFalse(p.is_visible("#result"))
        p.check("#unknown")
        p.click("#compose")
        self.assertIn("jacaranda", p.input_value("#prompt"))
        self.assertNotIn("0 minutes", p.input_value("#prompt"))

    def test_copy_needs_a_user_action_and_uses_only_the_current_request(self):
        p = self.page
        p.evaluate("""() => {
          window.writes = [];
          Object.defineProperty(navigator, 'clipboard', {
            value: {writeText: async text => window.writes.push(text)}
          });
        }""")
        p.fill("#goal", "Recognize a jacaranda")
        p.fill(".minutes", "20")
        p.click("#compose")
        self.assertEqual(p.evaluate("writes.length"), 0)
        p.click("#edit")
        p.fill("#goal", "Shade the leaves")
        p.click("#compose")
        p.click("#copy")
        self.assertEqual(p.evaluate("writes"), [p.input_value("#prompt")])
        self.assertNotIn("jacaranda", p.input_value("#prompt"))
        self.assertTrue(p.locator(".worksheet").is_hidden())
        p.emulate_media(media="print")
        self.assertFalse(p.is_visible("#result"))
        self.assertFalse(p.is_visible("#draft"))
        self.assertTrue(p.locator(".worksheet").is_visible())
        self.assertIn("study-plan/plan.html", p.inner_text(".worksheet"))
        self.assertEqual(p.locator(".worksheet tbody tr").count(), 3)
        self.assertNotIn("Shade the leaves", p.inner_text("body"))
        p.emulate_media(media="screen")
        self.assertIn("Shade the leaves", p.input_value("#prompt"))

    def test_only_whole_positive_minutes_and_counts_can_be_scheduled(self):
        p = self.page
        p.fill("#goal", "Draw a jacaranda")
        for count, duration in [("1", "0"), ("0", "5"), ("1.5", "7"), ("2", "-8"), ("1", "5.5")]:
            p.fill(".count", count)
            p.fill(".minutes", duration)
            p.click("#compose")
            self.assertFalse(p.is_visible("#result"))
            self.assertFalse(p.inner_text("#total"))
        p.fill(".minutes", "35")
        p.check("#unknown")
        p.click("#compose")
        self.assertNotIn("35 minutes", p.input_value("#prompt"))
        p.click("#edit")
        p.uncheck("#unknown")
        self.assertEqual(p.input_value(".minutes"), "35")

    def test_phone_plain_text_manual_copy_and_clear(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 568})
        goal = 'Paint a jacaranda </textarea><b id="untrusted">in spring</b>'
        p.fill("#goal", goal)
        self.rows.first.locator(".minutes").fill("12")
        self.fits()
        p.click("#compose")
        prompt = p.locator("#prompt")
        self.assertIn(goal, prompt.input_value())
        self.assertFalse(prompt.is_editable())
        self.assertEqual(p.locator("#untrusted").count(), 0)
        self.fits()
        p.locator("#copy").press("Enter")
        self.assertTrue(prompt.evaluate("e => e.selectionStart === 0 && e.selectionEnd === e.value.length"))
        p.click("#edit")
        p.click("#clear")
        self.assertEqual(p.input_value("#goal"), "")
        self.assertEqual(prompt.input_value(), "")


if __name__ == "__main__":
    unittest.main()
