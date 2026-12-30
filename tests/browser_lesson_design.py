"""Subject-specific aids should follow the learner's place without grading practice."""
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


class LessonDesign(unittest.TestCase):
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
        self.book = Path(temp.name) / "lesson.html"
        self.page = self.browser.new_page(viewport={"width": 320, "height": 700})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.panel = self.page.locator(".panel")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def assert_fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def start(self, name):
        course = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        self.steps = course["paths"][0]["lessons"][0]["steps"]
        self.book.write_text(render(course), encoding="utf-8")
        self.page.goto(self.book.as_uri())
        self.page.locator(".hero-start .btn").click()
        self.assert_fits()

    def click(self, name):
        self.panel.get_by_role("button", name=name).click()

    def predict(self):
        self.panel.locator(".choice").nth(self.steps[0]["correct"]).click()
        self.click("Continue")

    def test_forced_colors_keeps_a_selection_cue_after_focus_moves(self):
        self.page.emulate_media(forced_colors="active")
        self.start("archive")
        self.click("Next step")
        self.click("Continue")
        for selector in (".choice", ".confidence button"):
            controls = self.panel.locator(selector)
            controls.first.press("Space")
            self.page.keyboard.press("Tab")
            style = "el => getComputedStyle(el).textDecorationLine"
            self.assertEqual(controls.first.evaluate(style), "underline")
            self.assertNotEqual(controls.nth(1).evaluate(style), "underline")
        self.assert_fits()

    def test_each_market_record_has_its_price_in_reach_on_short_screens(self):
        self.page.set_viewport_size({"width": 320, "height": 568})
        self.start("market")
        self.click("Skip this check")
        title = self.panel.locator("h1")
        for index, doc in enumerate(self.steps[0]["documents"]):
            if index:
                self.panel.get_by_role("button", name="Next step").press("Enter")
            self.assertTrue(title.evaluate("el => el === document.activeElement"))
            self.assertTrue(title.evaluate("el => {const b=el.getBoundingClientRect();return b.top>=0 && b.bottom<=innerHeight}"))
            self.assertIn(doc["caption"], self.page.locator("#" + title.get_attribute("aria-describedby")).inner_text())
            self.assert_fits()

    def test_records_hide_the_interpretation_across_reveal_backup_and_print(self):
        self.start("archive")
        p = self.page
        observation, explanation, result = self.steps[0]["lines"][0]
        self.assertIn(observation, self.panel.inner_text())
        self.assertEqual(p.locator("figure [data-mark]").text_content(), "12 May 1934")
        self.assertFalse(self.panel.locator(".reveal-note strong").is_visible())
        before = p.evaluate("log()")
        self.panel.locator(".reveal-note summary").press("Enter")
        self.assertIn(result, self.panel.inner_text())
        self.assertIn(explanation, self.panel.inner_text())
        self.assertEqual(before, p.evaluate("log()"))
        p.emulate_media(media="print")
        self.assertFalse(self.panel.locator(".reveal-note").is_visible())
        p.emulate_media(media="screen")
        self.click("Next step")
        self.assertEqual(p.locator("figure [data-mark]").text_content(), "4 April 1931")
        with p.expect_download() as result:
            p.locator("#backup").click()
        result.value.save_as(self.book)
        p.goto(self.book.as_uri())
        self.assertEqual(p.locator("figure [data-mark]").text_content(), "4 April 1931")
        self.assertFalse(self.panel.locator(".reveal-note strong").is_visible())
        self.click("Start again")
        self.assertEqual(p.locator("figure [data-mark]").text_content(), "12 May 1934")
        self.assertEqual(before, p.evaluate("log()"))
        self.assert_fits()

    def test_an_unfamiliar_subject_keeps_lesson_text_literal_inside_a_document(self):
        data = json.loads((ROOT / "examples/archive.json").read_text(encoding="utf-8"))
        data.update(subject="bookbinding", id="bookbinding-notes")
        step = data["paths"][0]["lessons"][0]["steps"][0]
        raw = '</script><img src=x onerror="document.title=1">'
        step["documents"][0].update(art="ledger", caption=raw, mark="<img", title="أثر", question="Which fold?")
        self.book.write_text(render(data), encoding="utf-8")
        p = self.page
        p.goto(self.book.as_uri())
        p.locator("#lesson").click()
        self.assertEqual(p.locator(".source-print [data-mark]").text_content(), "<img")
        self.assertIn(raw, p.locator(".source-print").inner_text())
        self.assertEqual(p.locator(".source-print img").count(), 0)
        self.assertEqual(p.locator("h1").inner_text(), "أثر")
        self.assert_fits()

    def test_code_trace_reveals_one_line_at_a_time_before_experiment(self):
        self.start("python-with-ai")
        program = self.panel.locator(".program")
        self.assertTrue(program.is_visible())
        for line in self.steps[0]["code"].splitlines():
            self.assertIn(line, program.inner_text())
        self.assertNotIn("60", program.inner_text())
        self.assertFalse(self.panel.locator(".feedback").is_visible())
        lab = self.panel.locator(".type-lab")
        self.assertEqual(lab.count(), 0)
        self.predict()
        lines = self.steps[1]["lines"]
        for i, (line, _, value) in enumerate(lines):
            self.assertIn(line, program.inner_text())
            self.assertFalse(self.panel.locator(".trace").is_visible())
            self.assertFalse(lab.is_visible())
            note = self.panel.locator("summary", has_text="Trace this line")
            if i:
                self.assertTrue(note.evaluate("el => el === document.activeElement"))
            note.press("Enter")
            self.assertIn(value, self.panel.inner_text())
            self.assert_fits()
            if i + 1 < len(lines):
                self.assertNotIn(lines[i + 1][0], program.inner_text())
                self.assertNotIn(lines[i + 1][2], self.panel.inner_text())
                self.assertEqual(lab.count(), 0)
                self.click("Next line")

        sliders = lab.locator('input[type="range"]')
        self.assertEqual(sliders.evaluate_all("els => els.map(el => el.valueAsNumber)"), [30, 2])
        self.assertIn("3030", lab.inner_text())
        self.assertRegex(lab.inner_text(), r"\b60\b")
        before = self.page.evaluate("log()")
        self.page.keyboard.press("Tab")
        self.assertTrue(sliders.first.evaluate("el => el === document.activeElement"))
        self.page.keyboard.press("Tab")
        self.assertTrue(sliders.last.evaluate("el => el === document.activeElement"))
        self.page.keyboard.press("ArrowRight")
        self.assertEqual(sliders.last.input_value(), "3")
        self.assertIn("303030", lab.inner_text())
        self.assertRegex(lab.inner_text(), r"\b90\b")
        self.assertEqual(self.page.evaluate("log()"), before)
        self.assert_fits()
        self.click("Continue")
        self.assertIn(self.steps[2]["title"], self.panel.inner_text())

    def test_language_rehearsal_keeps_the_cue_and_restores_the_current_phrase(self):
        self.start("spanish")
        self.assertTrue(self.panel.locator(".phrasebook").is_visible())
        for i, (phrase, explanation, cue) in enumerate(self.steps[0]["lines"]):
            if i:
                self.click("Next step")
            self.assertIn(phrase, self.panel.inner_text())
            self.assertIn(explanation, self.panel.inner_text())
            self.click("Hide phrase")
            self.assertNotIn(phrase, self.panel.inner_text())
            self.assertNotIn(explanation, self.panel.inner_text())
            self.assertIn(cue, self.panel.inner_text())
            self.assert_fits()
            if i == 1:
                self.page.reload()
            else:
                self.click("Show phrase")
            self.assertIn(phrase, self.panel.inner_text())
            self.assertIn(explanation, self.panel.inner_text())
        self.click("Continue")
        self.assertIn(self.steps[1]["title"], self.panel.inner_text())

    def test_drawing_keeps_the_viewpoint_as_the_guide_develops(self):
        self.start("drawing")
        study = self.panel.locator(".rim-study")
        self.assertEqual(study.count(), 0)
        self.predict()
        angle = study.get_by_role("slider", name="Eye height")
        dots = study.locator("svg circle")
        self.assertEqual(dots.count(), 2)
        original = angle.input_value()
        angle.press("ArrowRight")
        adjusted = angle.input_value()
        self.assertNotEqual(original, adjusted)
        for _ in range(2):
            self.click("Next step")
            self.assertEqual(dots.count(), 4)
            self.assertEqual(angle.input_value(), adjusted)
            self.assert_fits()
        self.click("Continue")
        self.assertEqual(study.count(), 0)


if __name__ == "__main__":
    unittest.main()
