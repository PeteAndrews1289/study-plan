"""Unscored lesson tools on a small, offline display. The source stays plain text."""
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


class LessonTools(unittest.TestCase):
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
        self.file = Path(temp.name) / "lesson.html"
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 700})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("request", lambda r: self.errors.append(r.url)
                     if r.url.startswith(("http:", "https:")) else None)

    def open(self, example):
        course = json.loads((ROOT / "examples" / (example + ".json")).read_text(encoding="utf-8"))
        self.file.write_bytes(render(course).encode("utf-8"))
        self.page.goto(self.file.as_uri())
        self.page.locator(".hero-start .btn").click()
        self.initial = self.page.evaluate("log()")

    def assert_unchanged(self):
        self.assertFalse(self.errors)
        self.assertEqual(self.page.evaluate("log()"), self.initial)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_copy_long_listing_and_highlight_only_the_new_block(self):
        self.open("python-with-ai")
        source = "text = '<em>plain text</em>'\n\n" + "\n".join(
            "\tvalue_%d = '%s'" % (i, "x" * 72) for i in range(101))
        self.page.evaluate("""source => {
            const panel = document.querySelector('.panel');
            panel.replaceChildren();
            lessonCode(panel, source, 3);
        }""", source)
        program = self.page.locator(".program")
        self.assertEqual(program.locator("em").count(), 0)
        self.assertEqual(program.locator(".active-line").count(), 3)
        self.assertEqual(program.locator("[aria-current]").get_attribute("data-line"), "101")
        self.assertEqual(program.text_content(), source)
        selected = program.evaluate("""e => {
            const selection = getSelection();
            selection.selectAllChildren(e);
            return selection.toString();
        }""")
        # Firefox on Windows may serialize a selection with CRLF.
        self.assertEqual(selected.replace("\r\n", "\n"), source)
        self.assert_unchanged()

    def test_lab_waits_for_disclosure_and_tracks_both_controls(self):
        self.open("python-with-ai")
        self.page.evaluate("""() => {
            const panel = document.querySelector('.panel');
            panel.replaceChildren();
            typeExperiment(details(panel, 'Explanation'));
        }""")
        lab = self.page.locator(".type-lab")
        self.assertFalse(lab.is_visible())
        self.page.locator(".panel summary").press("Enter")
        first, last = lab.get_by_role("slider").all()
        first.press("End")
        first.press("Tab")
        self.assertTrue(last.evaluate("e=>e===document.activeElement"))
        last.press("End")
        self.assertIn('"99" + "99"', lab.inner_text())
        self.assertIn('"9999999999"', lab.inner_text())
        self.assertIn("99 + 99", lab.inner_text())
        self.assertIn("495", lab.inner_text())
        self.assert_unchanged()

    def test_no_cafe_assumption_and_no_hidden_phrase_in_earlier_lines(self):
        self.open("spanish")
        self.page.evaluate("""() => {
            const panel = document.querySelector('.panel');
            panel.replaceChildren();
            const lines = [['صباح الخير', 'Opening', 'Good morning'],
                           ['إلى اللقاء', 'Closing', 'See you later']];
            phraseBook(panel, {lines}, lines);
        }""")
        book = self.page.locator(".phrasebook")
        self.assertEqual(book.locator("svg").count(), 0)
        self.assertEqual(book.locator(".utterance").evaluate("e=>getComputedStyle(e).direction"), "rtl")
        book.locator("summary").press("Enter")
        flip = book.get_by_role("button")
        flip.press("Space")
        self.assertEqual(flip.get_attribute("aria-expanded"), "false")
        self.assertIn("See you later", book.inner_text())
        self.assertNotIn("صباح الخير", book.inner_text())
        self.assertNotIn("إلى اللقاء", book.inner_text())
        flip.press("Enter")
        self.assertIn("صباح الخير", book.inner_text())
        self.assertIn("إلى اللقاء", book.inner_text())
        self.assert_unchanged()


if __name__ == "__main__":
    unittest.main()
