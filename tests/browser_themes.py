"""Check cover art, accessible navigation, subject continuity and private print views."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

from engine_check import launch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render


class WorkbookThemes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = launch(cls.play)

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
            if override == "another-field":
                data.pop("illustration", None)  # Exercise the fallback for an unknown subject.
        book = self.directory / (Path(name).name + ".html")
        book.write_text(render(data), encoding="utf8")
        self.page.goto(book.as_uri())
        return data

    def fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_cover_is_decorative_and_ink_follows_the_lesson(self):
        for name, subject in [("spanish", "language"), ("drawing", "art"), ("python-with-ai", "code"),
                              ("ratios", "math"), ("mock-interview", "interview"), ("storytelling", "story"),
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

    def test_preset_is_independent_of_the_subject_and_survives_a_backup(self):
        for name, subject, preset in (("market", "story", "produce"), ("archive", "art", "postcard")):
            with self.subTest(name=name):
                self.open(name, subject)
                self.page.set_viewport_size({"width": 390, "height": 844})
                with self.page.expect_download() as saved:
                    self.page.locator("#backup").click()
                copy = self.directory / (name + ".private.html")
                saved.value.save_as(copy)
                self.page.goto(copy.as_uri())
                self.assertEqual(self.page.locator("body").get_attribute("data-study"), subject)
                self.assertEqual(self.page.locator(".bookplate [data-plate]").get_attribute("data-plate"), preset)
                self.assertTrue(self.page.locator(".bookplate").is_visible())
                self.assertEqual(self.page.locator(".bookplate").get_attribute("aria-hidden"), "true")
                self.fits()

    def test_small_illustrations_yield_space_to_actions_on_phones_and_print(self):
        self.open("archive")
        p = self.page
        for page_id in ("plan", "history"):
            p.set_viewport_size({"width": 1200, "height": 820})
            p.locator("#" + page_id).click()
            plate = p.locator(".bookplate")
            self.assertTrue(plate.is_visible())
            self.assertEqual(plate.get_attribute("aria-hidden"), "true")
            self.assertEqual(plate.locator("[data-plate]").get_attribute("data-plate"), "postcard")
            p.emulate_media(media="print")
            self.assertFalse(plate.is_visible())
            p.emulate_media(media="screen")
            p.set_viewport_size({"width": 320, "height": 568})
            self.assertFalse(plate.is_visible())
            self.fits()

    def test_illustrated_courses_include_only_their_own_ink_on_each_screen(self):
        for name in ("pluto", "visuals/compare"):
            drawing = self.open(name)["illustration"]
            self.page.set_viewport_size({"width": 390, "height": 844})
            plate = self.page.locator(".bookplate")
            self.assertTrue(plate.is_visible())
            self.assertEqual(plate.locator("[data-plate]").count(), 1)
            self.assertEqual(plate.locator("[data-plate] path").count(), len(drawing["layers"]))
            self.fits()
            self.page.set_viewport_size({"width": 320, "height": 568})
            bounds = self.page.locator(".hero-start .btn").evaluate("""button => ({
                bottom: button.getBoundingClientRect().bottom,
                picture: document.querySelector(".hero-start .bookplate").getBoundingClientRect().top,
                height: innerHeight,
                font: getComputedStyle(document.querySelector(".cover-copy h1")).fontFamily
            })""")
            self.assertLessEqual(bounds["bottom"], bounds["height"], (name, bounds))
            self.assertLess(bounds["bottom"], bounds["picture"], (name, bounds))
            self.fits()
            self.page.emulate_media(media="print")
            self.assertFalse(plate.is_visible())
            self.page.emulate_media(media="screen")

    def test_new_subject_art_survives_backup_without_changing_the_lesson(self):
        data = json.loads((ROOT / "examples/market.json").read_text(encoding="utf-8"))
        drawing = {"version": 1, "layers": [["rose", "M 80 140 L 220 10 L 360 140 Z"],
                                            ["dots", "M 140 140 L 220 40 L 300 140 Z", "night", 2]]}
        data.update(subject="needlework", illustration=drawing)
        book = self.directory / "triangle.html"
        book.write_text(render(data), encoding="utf-8")
        self.page.goto(book.as_uri())
        with self.page.expect_download() as saved:
            self.page.locator("#backup").click()
        copy = self.directory / "different.private.html"
        saved.value.save_as(copy)
        from revise_workbook import read_saved
        self.assertEqual(read_saved(copy.read_text(encoding="utf-8"))[0], data)
        self.page.goto(copy.as_uri())
        for view in ("plan", "history", "brief"):
            self.page.locator("#" + view).click()
            plate = self.page.locator(".bookplate")
            self.assertEqual(plate.get_attribute("aria-hidden"), "true")
            paths = plate.locator('[data-plate="custom"] path')
            self.assertEqual(paths.count(), 2)
            self.assertEqual(paths.first.get_attribute("d"), drawing["layers"][0][1])
            self.assertEqual(paths.last.get_attribute("fill"), "url(#plate-dots)")
            self.fits()
        self.page.set_viewport_size({"width": 320, "height": 568})
        self.fits()
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.locator("body").get_attribute("data-study"), "reading")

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
        course = self.open("python-with-ai")
        p = self.page
        p.locator("#plan").click()
        self.assertEqual(p.locator(".strip button").count(), 3)
        self.assertTrue(p.locator(".section-name").is_hidden())
        p.locator(".strip button").nth(1).press("Enter")
        self.assertEqual(p.locator(".strip [aria-pressed=true] strong").inner_text(), "Connect the pieces")
        self.assertTrue(p.get_by_role("button", name="Start lesson 1").is_visible())
        p.emulate_media(media="print")
        p.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        self.assertEqual(p.locator(".day:visible").count(), 15)
        self.assertEqual(p.locator(".section-name:visible").count(), 3)
        text = p.locator("#planLessons").text_content()
        for group in course["paths"][0]["groups"]:
            for session in group["sessions"]:
                self.assertNotIn(session[4], text)
                self.assertNotIn(session[5], text)
        self.assertFalse(p.locator(".day .check:visible, header:visible, footer:visible").count())
        p.evaluate("window.dispatchEvent(new Event('afterprint'))")
        p.emulate_media(media="screen")
        self.assertEqual(p.locator(".day").count(), 5)
        self.assertEqual(p.locator(".day .check").count(), 0)
        self.assertEqual(p.locator(".day h3").first.inner_text(), "Trace a loop")

    def test_first_lesson_is_reachable_before_controls_without_exposing_checks(self):
        p = self.page
        p.set_viewport_size({"width": 390, "height": 844})
        for name in ("drawing", "python-with-ai"):
            course = self.open(name)
            p.locator("#plan").click()
            days = p.locator(".day")
            self.assertEqual(p.locator(".strip").count(), int(name == "python-with-ai"))
            start = days.first.get_by_role("button", name="Start lesson 1")
            box = start.bounding_box()
            self.assertLessEqual(box["y"] + box["height"], 844)
            end = days.last.bounding_box()
            for control in (p.locator("#calendarPanel"), p.locator("#scheduleSummary")):
                self.assertGreaterEqual(control.bounding_box()["y"], end["y"] + end["height"])
            for session in course["paths"][0]["groups"][0]["sessions"]:
                self.assertNotIn(session[4], p.locator("#planLessons").text_content())
                self.assertNotIn(session[5], p.locator("#planLessons").text_content())
            start.press("Enter")
            p.locator("#plan").click()
            self.assertTrue(days.first.get_by_role("button", name="Resume lesson 1").is_visible())
            self.assertNotIn(course["paths"][0]["groups"][0]["sessions"][0][5],
                             p.locator("#planLessons").text_content())

    def test_only_a_finished_session_can_reveal_its_check_on_screen(self):
        course = self.open("ratios")
        sessions = course["paths"][0]["groups"][0]["sessions"]
        p = self.page
        p.locator("#lesson").click()
        p.get_by_role("button", name="Skip the explanation").click()
        p.fill(".panel input", "49")
        p.get_by_role("button", name="Check answer").click()
        p.get_by_role("button", name="Continue").click()
        p.fill(".panel textarea", "I found seven dollars per wristband.")
        p.fill("#sessionMinutes", "7")
        p.get_by_role("button", name="Compare my reasoning").click()
        p.get_by_role("button", name="I can explain it").click()
        p.locator("#plan").click()
        self.assertIn(sessions[0][5], p.locator(".day .check").inner_text())
        self.assertNotIn(sessions[1][5], p.locator("#planLessons").text_content())
        self.assertIn("exceeds", p.locator(".plan-warnings").inner_text())
        self.assertLess(p.locator(".plan-warnings").bounding_box()["y"],
                        p.locator("#planLessons").bounding_box()["y"])
        p.get_by_role("button", name="Check my schedule").press("Enter")
        self.assertEqual(p.evaluate("document.activeElement.innerText"), "Replan remaining lessons")
        p.keyboard.press("Enter")
        p.get_by_role("button", name="Check my schedule").press("Enter")
        self.assertEqual(p.evaluate("document.activeElement.id"), "scheduleDeadline")
        p.get_by_role("button", name="Cancel").click()
        p.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        self.assertNotIn(sessions[0][5], p.locator("#planLessons").text_content())
        p.evaluate("window.dispatchEvent(new Event('afterprint'))")
        self.assertIn(sessions[0][5], p.locator(".day .check").inner_text())

    def assert_same_ink(self, selector, count):
        styles = self.page.locator(selector + ":visible").evaluate_all("""els => els.map(el => {
            const s = getComputedStyle(el);
            return [s.backgroundColor, s.color, s.borderColor, s.boxShadow];
        })""")
        self.assertEqual(len(styles), count)
        self.assertEqual(styles, [styles[0]] * count)

    def test_print_hides_keyboard_focus_on_a_selected_answer(self):
        self.open("archive")
        p = self.page
        p.click("#lesson")
        for name in ("Next step", "Continue"):
            p.get_by_role("button", name=name).click()
        chosen = p.locator(".panel .choice").nth(1)
        p.locator(".panel .choice").first.focus()
        p.keyboard.press("Tab")
        p.keyboard.press("Space")
        self.assertEqual(chosen.get_attribute("aria-pressed"), "true")
        self.assertTrue(chosen.evaluate("el => el.matches(':focus-visible')"))
        p.emulate_media(media="print")
        self.assert_same_ink(".panel .choice", 3)
        self.assertEqual(chosen.evaluate("el => getComputedStyle(el).outlineStyle"), "none")

    def test_print_keeps_mock_options_indistinguishable_after_a_choice(self):
        self.open("mock-exam")
        p = self.page
        p.click("#lesson")
        p.get_by_role("button", name="Practice without timer").click()
        chosen = p.locator(".mock-choice input").first
        chosen.check()
        p.emulate_media(media="print")
        self.assertTrue(chosen.is_hidden())
        self.assert_same_ink(".mock-choice", 3)
        p.emulate_media(media="screen")
        self.assertTrue(chosen.is_checked())

    def test_print_keeps_map_pins_without_highlighting_the_selected_place_or_solution(self):
        self.open("visuals/atlas")
        p = self.page
        p.click("#lesson")
        p.get_by_role("button", name="Locate Bordeaux").click()
        for _ in range(2):
            p.get_by_role("button", name="Next step").click()
        p.click(".instrument-note summary")
        note = p.locator(".instrument-note p")
        self.assertIn("Choose Bordeaux", note.inner_text())
        p.emulate_media(media="print")
        self.assertTrue(note.is_hidden())
        self.assertTrue(p.locator(".atlas-info").is_hidden())
        for selector in (".atlas-pin", ".atlas-row", ".atlas-pin span", ".atlas-row b", ".atlas-name"):
            with self.subTest(selector=selector):
                self.assert_same_ink(selector, 5)
        p.emulate_media(media="screen")
        self.assertTrue(note.is_visible())
        self.assertIn("Bordeaux", p.inner_text(".atlas-info"))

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
