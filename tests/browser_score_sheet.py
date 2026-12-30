"""Optional offline scorer. Only fictional, independently shuffled study data."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import learning_study as study


class ScoringDesk(unittest.TestCase):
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
        self.folder = Path(temp.name)
        self.plan = study.protocol(True)
        for n in range(1, 5):
            study.enroll(self.folder, self.plan, n, "new", True)
        study.create(self.folder / study.PLAN, self.plan)
        _, self.people = study.load(self.folder)
        self.sheet, self.key = study.packet(self.plan, self.people, "f" * 32)
        self.page = self.browser.new_page(offline=True, viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda req: self.errors.append(req.url)
                     if req.url.startswith(("http:", "https:")) else None)
        self.page.goto((ROOT / "tools/score_sheet.html").as_uri())

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertEqual(self.page.evaluate("localStorage.length + sessionStorage.length"), 0)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def button(self, label):
        return self.page.get_by_role("button", name=label, exact=True)

    def open(self, data, valid=True):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        with self.page.expect_file_chooser() as event:
            self.button("Open scoring sheet").click()
        event.value.set_files(dict(name="never-show-this-name.private.json", mimeType="application/json",
                                   buffer=data))
        self.page.locator("#sheet" if valid else "#error").wait_for()
        self.assertNotIn("never-show-this-name", self.page.inner_text("body"))

    def choose(self, label):
        self.page.get_by_role("radio", name=str(label), exact=True).check()

    def save(self, complete):
        with self.page.expect_download() as result:
            self.button("Save completed sheet" if complete else "Save draft").click()
        name = result.value.suggested_filename
        self.assertTrue(name.startswith("scored-" if complete else "draft-"))
        self.assertTrue(name.endswith(".private.json"))
        path = self.folder / name
        result.value.save_as(path)
        self.button("I have my copy").click()
        return study.read(path)

    def test_cli_round_trip_resume_and_preserve_unscored_versus_zero(self):
        self.open(self.sheet)
        p = self.page
        self.assertEqual(p.locator("#mode").text_content(), "Fictional rehearsal")
        self.assertIn("14 undecided", p.inner_text("#count"))
        self.assertNotIn(self.sheet["items"][0]["code"], p.inner_text("body"))
        self.assertEqual(p.locator("#answer").inner_text(), self.sheet["items"][0]["answer"])
        self.choose(0)
        self.assertTrue(p.evaluate("!dispatchEvent(new Event('beforeunload',{cancelable:true}))"))
        self.button("Next →").click()
        self.choose("Skip")
        self.assertIn("1 scored · 1 skipped · 12 undecided", p.inner_text("#count"))
        self.button("Next →").click()
        partial = self.save(False)
        self.assertEqual([r["points"] for r in partial["items"][:3]], [0, "skip", None])
        self.assertTrue(p.evaluate("dispatchEvent(new Event('beforeunload',{cancelable:true}))"))
        self.button("Close sheet").click()
        self.assertEqual(p.locator("#answer").text_content(), "")
        self.open(partial)
        self.assertEqual(p.inner_text("#number"), "Response 3 of 14")
        for i in range(2, 14):
            self.choose(2)
            if i < 13:
                self.button("Next undecided").click()
        completed = self.save(True)
        points = study.scores(self.plan, self.people, completed)
        self.assertEqual(points[self.key[self.sheet["items"][0]["code"]]], 0)
        self.assertIsNone(points[self.key[self.sheet["items"][1]["code"]]])
        self.assertEqual(sum(score == 2 for score in points.values()), 12)
        self.assertEqual(dict(completed, items=[dict(r, points=None) for r in completed["items"]]), self.sheet)

    def test_keyboard_packet_with_maximum_rubric_and_untrusted_answer(self):
        sheet = self.sheet
        sheet["items"] = sheet["items"][:1]
        sheet["rubric"] = ["Assess criterion " + str(i) for i in range(20)]
        answer = '<img src="https://example.invalid/a"> <script>bad()</script> {"code":"B"}\n' + "ĥ" * 300
        sheet["items"][0]["answer"] = answer
        self.page.set_viewport_size({"width": 320, "height": 740})
        self.open(sheet)
        self.assertEqual(self.page.locator("#answer").text_content(), answer)
        self.assertEqual(self.page.locator("#sheet img,#sheet script").count(), 0)
        radio = self.page.get_by_role("radio", name="0", exact=True)
        radio.focus()
        self.page.keyboard.press("ArrowRight")
        self.assertTrue(self.page.get_by_role("radio", name="1", exact=True).is_checked())
        self.button("Clear decision").click()
        self.assertIn("1 undecided", self.page.inner_text("#count"))
        self.choose(20)
        self.page.emulate_media(media="print")
        self.assertFalse(self.page.locator("#answer").is_visible())
        self.page.emulate_media(media="screen")
        self.assertEqual(self.save(True)["items"][0], dict(sheet["items"][0], points=20))

    def test_padded_unicode_answer_survives_scoring_at_the_cli_limit(self):
        for bad in ("\x85\u2003", "🌱" * 5001, "\ud800"):
            invalid = deepcopy(self.sheet)
            invalid["items"][0]["answer"] = bad
            self.open(json.dumps(invalid).encode("ascii"), False)
        answer = "\x85 \n" + "x" * 4999 + "🌱\u2003\t"
        check = self.people[1]["sessions"][0]["immediate"]
        check["answer"] = answer
        study.validate_check("immediate", check)
        sheet, key = study.packet(self.plan, self.people, "f" * 32)
        for item in sheet["items"]:
            if item["answer"] != answer:
                item["points"] = 0
        self.open(sheet)
        self.assertEqual(self.page.locator("#answer").text_content(), answer)
        self.choose(2)
        graded = self.save(True)
        row = next(item for item in graded["items"] if item["answer"] == answer)
        scores = study.scores(self.plan, self.people, graded)
        self.assertEqual(scores[key[row["code"]]], 2)

    def test_bad_input_stays_closed_and_dirty_sheet_prompts_before_discard(self):
        duplicate = deepcopy(self.sheet)
        duplicate["items"].append(duplicate["items"][0])
        unknown = dict(self.sheet, planner="unrelated")
        bad = deepcopy(self.sheet)
        bad["items"][0]["points"] = True
        repeated = json.dumps(self.sheet).replace('"points": null', '"points": 1, "points": null', 1)
        for packet in (duplicate, unknown, bad, b"{", b"\xff", repeated.encode(), dict(self.sheet, items=[])):
            self.open(packet, False)
            self.assertFalse(self.page.locator("#sheet").is_visible())
        self.open(self.sheet)
        self.choose(1)
        self.page.once("dialog", lambda dialog: dialog.dismiss())
        self.button("Close sheet").click()
        self.assertTrue(self.page.locator("#sheet").is_visible())
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.button("Close sheet").click()
        self.assertTrue(self.button("Open scoring sheet").is_visible())


if __name__ == "__main__":
    unittest.main()
