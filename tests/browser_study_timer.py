"""Rehearse a facilitator's timing sheet without a server or real participants."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from learning_study import blank, validate_check


class StudyTimerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 680})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda r: self.errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
        self.start = datetime(2026, 12, 30, tzinfo=timezone.utc)
        self.page.clock.set_fixed_time(self.start)
        self.page.goto((ROOT / "tools/study_timer.html").as_uri())

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        self.assertTrue(self.page.evaluate("localStorage.length === 0 && sessionStorage.length === 0"))

    def elapsed(self, seconds):
        # No tick replay. Simulate returning from a backgrounded tab.
        self.page.clock.set_fixed_time(self.start + timedelta(seconds=seconds))
        self.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")

    def values(self):
        return self.page.locator("#log .line:visible").evaluate_all(
            "rows=>Object.fromEntries(rows.map(row=>[row.firstChild.innerText,JSON.parse(row.lastChild.innerText)]))")

    def protected(self):
        return self.page.evaluate("!window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")

    def test_keyboard_start_practice_and_short_teaching_cannot_extend_check(self):
        p = self.page
        self.assertEqual(p.inner_text("#time"), "15:00")
        self.assertEqual(p.inner_text("#allocation"), "20 min total")
        p.focus("#advance")
        p.keyboard.press("Enter")
        self.elapsed(12)
        p.focus("#first")
        p.keyboard.press("Space")
        p.click("#hint")
        p.click("#hint")
        p.click("#less")
        self.elapsed(125)
        p.click("#advance")
        self.assertTrue(p.is_hidden("#marks"))
        self.assertEqual(p.inner_text("#time"), "05:00")
        self.elapsed(425)
        self.assertEqual(p.inner_text("#time"), "00:00")
        self.assertIn("Time is up", p.inner_text("#status"))
        self.elapsed(426)
        self.assertEqual(p.inner_text("#time-label"), "Over by")
        p.click("#advance")
        self.assertIn("Independent check · 301 s · 1 s over", p.inner_text("#timing-notes"))
        self.assertEqual(self.values(), dict(seconds=426, teachingSeconds=125, firstAttemptSeconds=12, hints=1))
        data = blank("immediate")
        data.update(self.values(), answer="Synthetic", helped=False)
        validate_check("immediate", data)

    def test_custom_limits_and_fractional_teaching_overrun(self):
        p = self.page
        for value in ("0", "1.5", "", "1441"):
            p.fill("#teach", value)
            p.click("#advance")
            self.assertTrue(p.is_visible("#setup"))
            self.assertIn("whole minutes", p.inner_text("#status"))
        p.fill("#teach", "2")
        p.fill("#check", "3")
        self.assertEqual(p.inner_text("#allocation"), "5 min total")
        p.click("#advance")
        self.elapsed(120.25)
        p.click("#advance")
        self.assertEqual(p.inner_text("#time"), "03:00")
        self.elapsed(122.25)
        p.click("#advance")
        self.assertIn("Teaching · 121 s · 1 s over", p.inner_text("#timing-notes"))
        self.assertEqual(self.values(), dict(seconds=123, teachingSeconds=121, firstAttemptSeconds=None, hints=0))

    def test_each_stage_uses_the_same_limit_as_the_protocol(self):
        p = self.page
        for field in ("#teach", "#check", "#week"):
            if field == "#week":
                p.check("input[value=week]")
            p.fill(field, "1441")
            p.click("#advance")
            self.assertTrue(p.is_visible("#setup"))
            self.assertIn("1,440", p.inner_text("#status"))
            p.fill(field, "1440")
            self.assertEqual(p.inner_text("#status"), "")
            if field == "#check":
                self.assertEqual(p.inner_text("#allocation"), "2880 min total")
        p.click("#advance")
        self.assertEqual(p.inner_text("#time"), "1440:00")

    def test_last_fifteen_seconds_give_one_cue_without_moving_the_button_or_extending_time(self):
        p = self.page
        p.click("#advance")
        status = p.locator("#status")
        self.assertEqual(status.get_attribute("role"), "status")
        button = p.locator("#advance")
        for start, limit, activity in ((0, 900, "teaching"), (899, 300, "check")):
            self.elapsed(start + limit - 15.001)
            self.assertEqual(status.text_content(), "")
            top = button.bounding_box()["y"]
            self.elapsed(start + limit - 15)
            self.assertEqual(p.inner_text("#time"), "00:15")
            self.assertIn("Final 15 seconds", status.inner_text())
            self.assertIn(activity, status.inner_text())
            self.assertEqual(button.bounding_box()["y"], top)
            self.assertTrue(button.evaluate("b => b === document.activeElement"))
            # Retain the live text node so later ticks do not repeat the cue.
            cue = status.evaluate_handle("s => s.firstChild")
            self.elapsed(start + limit - 1)
            self.assertTrue(status.evaluate("(s, cue) => s.firstChild === cue", cue))
            p.keyboard.press("Enter")
            self.assertEqual(status.text_content(), "")
        self.assertEqual(self.values()["seconds"], 1198)
        self.assertEqual(self.values()["teachingSeconds"], 899)

    def test_separate_week_check(self):
        p = self.page
        p.check("input[value=week]")
        self.assertTrue(p.is_hidden("#teach"))
        self.assertEqual(p.inner_text("#time"), "05:00")
        p.fill("#week", "4")
        p.click("#advance")
        self.assertEqual(p.inner_text("#time"), "04:00")
        self.assertTrue(p.is_hidden("#marks"))
        self.elapsed(234)  # Return from a background tab during the final 15 seconds.
        self.assertIn("Final 15 seconds", p.inner_text("#status"))
        self.assertEqual(p.inner_text("#time"), "00:06")
        self.elapsed(240)
        self.assertIn("Time is up", p.inner_text("#status"))
        p.click("#advance")
        self.assertNotIn("over", p.inner_text("#timing-notes"))
        self.assertEqual(self.values(), {"seconds": 240})
        data = blank("week")
        data.update(self.values(), answer="Synthetic", helped=False, gapHours=168, practiced=False)
        validate_check("week", data)

    def test_confirm_clear_blank_print_and_unfinished_check(self):
        p = self.page
        self.assertFalse(self.protected())
        p.click("#advance")
        self.assertTrue(self.protected())
        self.elapsed(23)
        p.click("#first")
        p.click("#undo")
        p.click("#hint")
        p.click("#reset")
        self.assertTrue(p.evaluate("document.activeElement.id==='keep'"))
        self.elapsed(82)
        p.keyboard.press("Escape")
        self.assertEqual(self.values()["seconds"], 82)
        p.click("#end")
        data = blank("immediate")
        data.update(self.values())
        validate_check("immediate", data)
        self.assertEqual(data["teachingSeconds"], data["seconds"])
        self.assertIsNone(data["firstAttemptSeconds"])
        self.assertTrue(self.protected())
        p.emulate_media(media="print")
        self.assertTrue(p.is_visible("#paper"))
        self.assertTrue(p.is_hidden("main"))
        self.assertNotIn("82", p.inner_text("body"))
        p.emulate_media(media="screen")
        p.click("#reset")
        p.click("#clear")
        self.assertFalse(self.protected())
        self.assertTrue(p.is_visible("#setup"))
        self.assertEqual(p.text_content("#timing-notes"), "")
        p.click("#advance")
        self.assertEqual(self.values(), dict(seconds=0, teachingSeconds=0, firstAttemptSeconds=None, hints=0))

    def test_backwards_clock_warns_without_subtracting_time(self):
        p = self.page
        p.click("#advance")
        self.elapsed(41)
        self.elapsed(31)
        self.assertIn("clock moved backward", p.inner_text("#status"))
        self.assertEqual(self.values()["seconds"], 41)
        self.elapsed(889)
        self.assertIn("clock moved backward", p.inner_text("#status"))
        p.click("#end")
        self.assertIn("Verify", p.inner_text("#status"))


if __name__ == "__main__":
    unittest.main()
