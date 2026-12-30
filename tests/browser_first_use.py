"""Exercise the offline first-use guide with a simulated clock and no learner data."""
import os
from pathlib import Path
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "tools/first_use.html").as_uri()


class FirstUseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.addClassCleanup(cls.play.stop)
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        p = self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 568})
        self.addCleanup(p.close)
        p.set_default_timeout(5000)
        self.errors = []
        p.on("pageerror", lambda exc: self.errors.append(str(exc)))
        p.on("request", lambda r: self.errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
        p.add_init_script("window.fakeNow = 1700000000000; Date.now = () => window.fakeNow;")
        p.goto(GUIDE)
        self.check_page()

    def check_page(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(self.page.url, GUIDE)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertTrue(self.page.evaluate("localStorage.length === 0 && sessionStorage.length === 0"))

    def tearDown(self):
        self.check_page()

    def elapsed(self, ms):
        # Jump directly to the observation as if the tab had been in the background.
        self.page.evaluate("""ms => {
            window.fakeNow = 1700000000000 + ms;
            window.dispatchEvent(new Event('focus'));
        }""", ms)

    def blank(self):
        p = self.page
        self.assertTrue(p.is_disabled("#start"))
        for key in ("consent", "publish", "explain"):
            self.assertFalse(p.is_checked("#" + key))
        self.assertEqual(p.input_value("#route"), "")
        self.assertTrue(p.is_hidden("#summary"))

    def begin(self, publish=False):
        p = self.page
        self.blank()
        p.check("#consent")
        self.assertTrue(p.is_enabled("#start"))
        if publish:
            p.check("#publish")
        p.focus("#start")
        p.keyboard.press("Enter")
        self.elapsed(73000)
        p.click("#first")
        self.check_page()

    def finish(self, outcome, publish=False):
        p = self.page
        self.elapsed(565000)
        p.click("#finish")
        self.assertTrue(p.is_visible("#summary"))
        summary = p.inner_text("#summary")
        self.assertIn(outcome, summary)
        self.assertEqual("Keep private" in summary, not publish)
        self.assertRegex(summary, r"\b(?:73\s*(?:s|seconds)|0?1:13)\b")
        self.check_page()

    def test_seven_minutes_inclusive_and_later_directions_leave_start_independent(self):
        self.begin()
        self.elapsed(420000)
        self.page.select_option("#route", "guided")
        self.elapsed(431000)
        self.page.click("#help")
        self.page.check("#explain")
        self.finish("Independent start")

    def test_one_millisecond_late_is_outside_the_window(self):
        self.begin()
        self.elapsed(420001)
        self.page.select_option("#route", "challenge")
        self.finish("After seven minutes")

    def test_earlier_directions_prevent_an_independent_start_and_permission_is_separate(self):
        self.begin(publish=True)
        self.elapsed(86000)
        self.page.click("#help")
        self.elapsed(91000)
        self.page.select_option("#route", "practice")
        self.finish("Needed directions", publish=True)

    def test_permission_can_be_withdrawn_without_losing_the_observation(self):
        self.begin(publish=True)
        self.elapsed(110000)
        self.page.select_option("#route", "challenge")
        self.finish("Independent start", publish=True)
        self.page.click("#revoke")
        self.assertFalse(self.page.is_checked("#publish"))
        self.assertTrue(self.page.is_hidden("#revoke"))
        self.assertIn("Keep private", self.page.inner_text("#summary"))
        self.assertIn("New challenge", self.page.inner_text("#observations"))

    def test_correcting_a_label_does_not_move_the_mark_and_backwards_clock_needs_review(self):
        self.begin()
        self.elapsed(398000)
        self.page.select_option("#route", "guided")
        self.elapsed(430000)
        self.page.select_option("#route", "practice")
        self.assertEqual(self.page.inner_text("#routeTime"), "06:38")
        self.elapsed(425000)
        self.finish("Verify the times")
        self.assertIn("Focused practice", self.page.inner_text("#summary"))

    def test_first_submission_without_a_route_is_unfinished(self):
        self.begin()
        self.finish("Did not reach an exercise")

    def test_print_is_blank_and_clearing_requires_confirmation(self):
        p = self.page
        p.emulate_media(media="print")
        self.assertTrue(p.is_visible("#paper"))
        paper = p.inner_text("#paper")
        self.assertTrue(paper.strip())
        p.emulate_media(media="screen")
        self.begin(publish=True)
        self.elapsed(187000)
        p.select_option("#route", "practice")
        p.check("#explain")
        self.finish("Independent start", publish=True)
        p.emulate_media(media="print")
        self.assertTrue(p.is_visible("#paper"))
        self.assertTrue(p.is_hidden("#summary"))
        self.assertEqual(p.inner_text("#paper"), paper)
        p.emulate_media(media="screen")
        p.click("#clear")
        self.assertTrue(p.is_visible("#discard"))
        self.assertEqual(p.input_value("#route"), "practice")
        p.click("#discard")
        self.blank()

    def test_reload_disposes_of_the_observation_and_permissions(self):
        self.begin(publish=True)
        self.elapsed(147000)
        self.page.select_option("#route", "challenge")
        self.page.check("#explain")
        self.check_page()
        self.page.reload()
        self.blank()


if __name__ == "__main__":
    unittest.main()
