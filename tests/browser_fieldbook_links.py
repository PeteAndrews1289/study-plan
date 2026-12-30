"""An experiment should lead to its own workbook path without replacing prior work."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_demo import SAMPLERS, build


class FieldbookLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        site = Path(folder.name).resolve() / "site"
        build(site)
        cls.books = site / "examples/visuals"
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = api.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def fresh_page(self):
        page = self.browser.new_page(offline=True, viewport={"width": 390, "height": 844})
        self.addCleanup(page.close)
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(self.assertEqual, errors, [])
        return page

    def paths(self, course):
        return json.loads((ROOT / "examples/visuals" / (course + ".json")).read_text(encoding="utf-8"))["paths"]

    def first_exercise(self, path):
        lesson = path["lessons"][0]
        if "diagnostic" in lesson:
            return lesson["diagnostic"]["probes"][0]["title"]
        return lesson["steps"][0]["title"]

    def test_each_experiment_opens_its_own_first_exercise(self):
        for course, gallery in SAMPLERS.items():
            paths = self.paths(course)
            for index, path in enumerate(paths):
                with self.subTest(course=course, path=path["name"]):
                    page = self.fresh_page()
                    page.goto((self.books / (gallery + ".html")).as_uri())
                    tabs = page.locator("nav button")
                    self.assertEqual(tabs.count(), len(paths))
                    tabs.nth(index).click()
                    title = path["lessons"][0]["steps"][0]["title"]
                    self.assertEqual(page.inner_text("#title"), title)
                    link = page.get_by_role("link", name="Open workbook")
                    fragment = urlsplit(link.get_attribute("href")).fragment
                    link.click()
                    self.assertEqual(page.inner_text(".hero-start h2"), path["groups"][0]["sessions"][0][3])
                    page.locator(".hero-start .btn").click()
                    self.assertEqual(page.inner_text(".panel h1"), self.first_exercise(path))
                    self.assertEqual(fragment, "path=" + str(index + 1))
                    page.close()

    def test_link_cannot_replace_a_draft_in_browser_or_private_copy(self):
        page = self.fresh_page()
        book = self.books / "fieldbook.html"
        path = self.paths("fieldbook")[-1]
        title = self.first_exercise(path)
        page.goto(book.as_uri())
        page.locator(".brief-choice .choice").last.click()
        page.locator(".hero-start .btn").click()
        self.assertEqual(page.inner_text(".panel h1"), title)
        answer = page.locator(".panel input")
        answer.fill("7")
        with page.expect_download(timeout=10000) as saved:
            page.locator("#backup").click(timeout=10000)
        copy = self.books / "draft.private.html"
        saved.value.save_as(copy)
        for source in (book, copy):
            with self.subTest(source=source.name):
                # Force a new document, not a same-page fragment change.
                page.goto("about:blank")
                page.goto(source.as_uri() + "#path=1")
                self.assertEqual(page.inner_text(".panel h1"), title)
                self.assertEqual(answer.input_value(), "7")
                self.assertTrue(page.locator("#saveAlert").is_hidden())
                self.assertEqual(page.locator(".path-notice").count(), int(source == book))

    def test_short_screen_starts_the_selected_path_before_the_illustration(self):
        page = self.fresh_page()
        page.set_viewport_size({"width": 320, "height": 568})
        for course in (*SAMPLERS, "rehearsal"):
            for index, path in enumerate(self.paths(course)):
                with self.subTest(course=course, index=index):
                    page.goto("about:blank")
                    page.goto((self.books / (course + ".html")).as_uri() + f"#path={index + 1}")
                    selected = page.locator(".brief-choice .choice[aria-pressed=true]")
                    self.assertIn(path["name"], selected.inner_text())
                    self.assertTrue(page.locator(".hero-start .bookplate").is_visible())
                    start = page.locator(".hero-start .btn").bounding_box()
                    self.assertLessEqual(start["y"] + start["height"], 568, start)
                    self.assertLess(start["y"], page.locator(".hero-start .bookplate").bounding_box()["y"])
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_progress_distinguishes_other_paths_and_their_prerequisites(self):
        page = self.fresh_page()
        page.goto((self.books / "fieldbook.html").as_uri() + "#path=1")
        page.locator("#history").click()
        self.assertEqual(page.locator(".objectives .status").all_text_contents(),
                         ["Still to check"] + ["Outside this plan"] * 5)
        page.locator("#plan").click()
        page.locator("summary").filter(has_text="Learning objectives").click()
        self.assertEqual(page.get_by_text("(outside this plan)").count(), 5)
        page.locator("#brief").click()
        page.locator(".brief-choice .choice").last.click()
        page.locator("#history").click()
        self.assertEqual(page.locator(".objectives .status").all_text_contents(),
                         ["Outside this plan"] * 3 + ["Still to check"] * 3)

    def test_new_experiment_offers_a_switch_and_keeps_each_answer_separate(self):
        page = self.fresh_page()
        book = (self.books / "fieldbook.html").as_uri()
        page.goto(book + "#path=4")
        page.locator(".hero-start .btn").click()
        page.locator(".panel input").fill("7")
        page.goto("about:blank")
        page.goto(book + "#path=1")
        self.assertEqual(page.locator(".panel input").input_value(), "7")
        note = page.locator(".path-notice")
        self.assertIn("Pottery", note.inner_text())
        note.get_by_role("button", name="View Sunlight").click()
        self.assertFalse(note.is_visible())
        self.assertIn("Sunlight", page.locator(".choice.selected").inner_text())
        page.locator(".brief-choice .choice").last.click()
        page.locator(".hero-start .btn").click()
        self.assertEqual(page.locator(".panel input").input_value(), "7")
        self.assertTrue(page.locator("#saveAlert").is_hidden())

    def test_print_gives_everyone_the_same_evidence_after_exploring(self):
        paths = self.paths("relations")
        for index, control in enumerate((".graph-control input", ".time-event", ".cause-option")):
            with self.subTest(path=paths[index]["name"]):
                page = self.fresh_page()
                page.goto((self.books / "relations.html").as_uri() + f"#path={index + 1}")
                page.locator(".hero-start .btn").click()
                data = paths[index]["lessons"][0]["steps"][0]["visual"]
                self.assertTrue(page.locator(".explorer-paper").is_hidden())
                page.emulate_media(media="print")
                before = page.inner_text(".explorer")
                page.emulate_media(media="screen")
                field = page.locator(control).last
                if index == 0:
                    field.press("End")
                    page.locator(".graph-data summary").click()
                else:
                    field.click()
                    if index == 2:
                        page.locator(".cause-start summary").click()
                page.emulate_media(media="print")
                self.assertEqual(page.inner_text(".explorer"), before)
                paper = page.locator(".explorer-paper")
                self.assertTrue(paper.is_visible())
                if index == 0:
                    self.assertEqual(paper.locator("tbody tr").count(), len(data["x"]["points"]))
                    self.assertIn("1260", paper.inner_text())
                    self.assertTrue(page.locator(".graph-cursor").is_hidden())
                    self.assertTrue(page.locator(".graph-control").is_hidden())
                elif index == 1:
                    records = paper.locator("li")
                    self.assertEqual(records.count(), len(data["events"]))
                    for row, event in enumerate(data["events"]):
                        for key in ("label", "title", "detail"):
                            self.assertIn(event[key], records.nth(row).inner_text())
                    self.assertTrue(page.locator(".time-note").is_hidden())
                else:
                    self.assertIn(data["assumption"], before)
                    for factor in data["factors"]:
                        self.assertIn(factor["label"], paper.inner_text())
                        for option in factor["options"]:
                            self.assertIn(option, paper.inner_text())
                    self.assertTrue(page.locator(".cause-flow").is_hidden())
                    self.assertTrue(page.locator(".cause-start").is_hidden())
                page.emulate_media(media="screen")
                if not index:
                    self.assertEqual(field.input_value(), str(len(data["x"]["points"]) - 1))
                    self.assertTrue(page.locator(".graph-table").is_visible())
                else:
                    self.assertEqual(field.get_attribute("aria-pressed"), "true")
                page.close()

    def test_invalid_route_stays_on_the_default_path(self):
        paths = self.paths("fieldbook")
        for value in ("0", "-1", str(len(paths) + 1), "2.5", "2extra"):
            with self.subTest(value=value):
                page = self.fresh_page()
                page.goto((self.books / "fieldbook.html").as_uri() + "#path=" + value)
                self.assertEqual(page.inner_text(".hero-start h2"), paths[0]["groups"][0]["sessions"][0][3])
                page.close()


if __name__ == "__main__":
    unittest.main()
