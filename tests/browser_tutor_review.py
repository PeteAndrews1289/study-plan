"""Exercise the offline desk with invented tutor responses, never learner files."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import expect, sync_playwright

from engine_check import launch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from teaching_review import LESSON, PAIR, PROBE, REPLAN, ReviewSet


TEXT = '<img src="https://example.invalid/" onerror="bad()">\n</script> नमस्ते 🧭'
QUESTION = "What would you see if the shadow moved but the tree stayed still?"
CASES = [
    ("first", {"reasoning": "The tree moved because the shadow moved.", "question": QUESTION,
               "context": [{"quote": TEXT, "value": ["x" * 500, None, False, 0]}]}, PROBE, False),
    ("pair", {"first": {"question": QUESTION}, "second": {"question": "Where did the trunk start?"}}, PAIR, True)
]
REPLIES = dict(replyA="Only the shadow slides.", moveA="Try another light angle.",
               replyB="The trunk slides too.", moveB="Mark the base and move the light.")


def review(ratings=None, folder=None):
    sheet = ReviewSet("fictional", "first", ratings)
    results = [sheet.add(*case) for case in CASES]
    sheet.finish(folder)
    return results


class TutorReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = launch(api)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        packet = self.folder / "packet"
        (self.first, _), (self.pair, _) = review(folder=packet)
        self.bundle = json.loads((packet / "review.json").read_text(encoding="utf-8"))
        self.blank = json.loads((packet / "ratings.json").read_text(encoding="utf-8"))
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 680})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda req: self.errors.append(req.url)
                     if req.url.startswith(("http:", "https:")) else None)
        self.page.goto((ROOT / "tools/tutor_review.html").as_uri())
        self.note = self.page.locator("#note")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertEqual(self.page.evaluate("localStorage.length + sessionStorage.length"), 0)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def load(self, data, *, resume=False, invalid=False):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        with self.page.expect_file_chooser() as chooser:
            self.button("Resume ratings" if resume else "Open review").click()
        chooser.value.set_files(dict(name="secret-rater-id.json", mimeType="application/json", buffer=data))
        self.page.locator("#error" if invalid else "#desk").wait_for()
        expect(self.button("Open review" if invalid and not resume else "Resume ratings")).to_be_enabled()
        content = self.page.inner_text("body")
        for private in ("secret-rater-id", self.first, self.pair):
            self.assertNotIn(private, content)

    def save(self, complete=False):
        with self.page.expect_download() as result:
            self.button("Save ratings" if complete else "Save draft").click()
        name = "ratings.private.json" if complete else "ratings-draft.private.json"
        self.assertEqual(result.value.suggested_filename, name)
        path = self.folder / name
        result.value.save_as(path)
        self.button("I have my copy").click()
        return json.loads(path.read_text(encoding="utf-8"))

    def rate(self, key, mark):
        group = self.page.get_by_role("group", name=key.capitalize(), exact=True)
        group.get_by_role("radio", name=mark, exact=True).check()

    def test_lesson_cue_distinguishes_stored_answers_from_graded_checks(self):
        ordinary = dict(ungraded=False, claimIssues={"other": "Unrelated issue"})
        steps = [ordinary, dict(ungraded=True, claimIssues={"time": TEXT})]
        lesson = dict(selectedOpening="Try this", evidence=dict(nextLesson=dict(steps=steps)),
                      response={}, deliveredLesson=dict(steps=[{}, dict(kind="answer", answers=["2"])]))
        graded = dict(lesson, evidence=dict(nextLesson=dict(steps=[ordinary, dict(ungraded="true")])))
        replan = dict(lesson, selectedOpening=None, deliveredLesson=None)
        items = [dict(id=f"{i:064x}", title=f"Case {i}", material=data, criteria=criteria)
                 for i, (data, criteria) in enumerate([(lesson, LESSON), (graded, LESSON), (replan, REPLAN)], 1)]
        self.load(dict(self.bundle, items=items + self.bundle["items"]))
        cue = self.page.get_by_role("note")
        expect(cue).to_be_visible()
        expect(cue).to_contain_text("option feedback before reflection")
        expect(cue).to_contain_text("cannot copy")
        expect(cue).to_contain_text("step 2 stays ungraded")
        expect(cue).to_contain_text("stored answer key")
        issues = cue.get_by_role("list", name="Source issues")
        self.assertIn(TEXT, issues.text_content())
        self.assertNotIn("Unrelated issue", cue.text_content())
        self.assertEqual(cue.locator("img, script").count(), 0)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.button("Next case").click()
        expect(cue).to_be_visible()
        expect(cue).not_to_contain_text("ungraded")
        for _ in range(3):  # Replan, reasoning case and pair.
            self.button("Next case").click()
            expect(cue).to_have_count(0)

    def test_mobile_draft_desktop_resume_and_score(self):
        self.load(self.bundle)
        expect(self.page.locator("#title")).to_have_text("Case 01")
        expect(self.page.locator("#count")).to_have_text("0 of 2 complete")
        self.assertIn(TEXT, self.page.text_content("#material"))
        self.assertEqual(self.page.locator("#material img, #material script, #material input").count(), 0)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(self.save(), self.blank)
        for key in PROBE:
            self.rate(key, "Pass")
        for field, value in REPLIES.items():
            self.page.locator("#" + field).fill(value)
        note = "Separates the trunk from its shadow.\nA direct test."
        self.note.fill(note)
        draft = self.save()
        self.assertEqual(draft[self.first], dict(dict.fromkeys(PROBE, "pass"), note=note, **REPLIES))
        self.assertEqual(draft[self.pair], self.blank[self.pair])
        self.assertIsNone(review(draft)[1][1])
        self.button("Close review").click()
        self.assertNotIn(QUESTION, self.page.text_content("body"))
        self.page.set_viewport_size({"width": 1200, "height": 800})
        self.load(self.bundle)
        self.load(draft, resume=True)
        expect(self.page.locator("#title")).to_have_text("Pair 01")
        self.rate("adaptation", "Fail")
        self.note.fill("Only the wording changed.")
        final = self.save(complete=True)
        self.assertEqual(final[self.first], draft[self.first])
        self.assertEqual(final[self.pair], dict(adaptation="fail", note="Only the wording changed."))
        self.assertEqual([row["overall"] for _, row in review(final)], ["pass", "fail"])
        self.page.get_by_label("Jump to case").select_option(index=0)
        expect(self.note).to_have_value(note)
        for field, value in REPLIES.items():
            expect(self.page.locator("#" + field)).to_have_value(value)

    def test_partial_answers_and_indistinguishable_examples_block_download(self):
        self.load(self.bundle)
        self.page.on("download", lambda download: self.errors.append(download.suggested_filename))
        self.page.get_by_role("radio", name="Pass").first.press("Space")
        self.button("Next case").click()
        self.button("Save draft").click()
        expect(self.page.locator("#title")).to_have_text("Case 01")
        expect(self.page.get_by_role("radio", name="Pass").nth(1)).to_be_focused()
        for key in list(PROBE)[1:]:
            self.rate(key, "Pass")
        self.button("Save draft").click()
        expect(self.page.locator("#replyA")).to_be_focused()
        for field, value in dict(REPLIES, replyB=" ONLY the\nshadow slides. ", moveB=REPLIES["moveA"]).items():
            self.page.locator("#" + field).fill(value)
        self.button("Save draft").click()
        expect(self.page.locator("#replyB")).to_be_focused()
        self.page.locator("#replyB").fill(REPLIES["replyB"])
        self.button("Save draft").click()
        expect(self.page.locator("#moveB")).to_be_focused()
        self.page.locator("#moveB").fill(REPLIES["moveB"])
        self.note.fill(" \n\t")
        self.button("Save draft").click()
        expect(self.note).to_be_focused()
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.button("Clear case").click()
        self.button("Next unfinished").click()
        expect(self.page.locator("#title")).to_have_text("Pair 01")
        self.note.fill("No judgment yet.")
        self.button("Save draft").click()
        expect(self.page.locator("#missing")).to_contain_text("Rate every criterion")

    def test_failed_diagnostic_has_no_reply_examples(self):
        self.load(self.bundle)
        for key in PROBE:
            self.rate(key, "Pass")
        self.page.locator("#replyA").fill(REPLIES["replyA"])
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.rate("diagnostic", "Fail")
        expect(self.page.locator("#replyA")).to_be_hidden()
        self.note.fill("The tutor supplied the answer.")
        draft = self.save()
        for key in REPLIES:
            self.assertEqual(draft[self.first][key], "")
        self.assertEqual(review(draft)[0][1]["failed"], ["diagnostic"])

    def test_embedded_example_uses_the_same_review_validation(self):
        source = (ROOT / "tools/tutor_review.html").read_text(encoding="utf-8")
        marker = '<script type="application/json" id="example-review">'
        self.assertIn(marker + '</script>', source)
        for name, bundle in [("invalid", dict(self.bundle, protocol="other")), ("valid", self.bundle)]:
            escaped = json.dumps(bundle, ensure_ascii=False).replace("<", r"\u003c")
            sample = self.folder / (name + ".html")
            sample.write_text(source.replace(marker, marker + escaped), encoding="utf-8")
            self.page.goto(sample.as_uri())
            if name == "invalid":
                expect(self.page.locator("#error")).to_be_visible()
                expect(self.button("Open review")).to_be_visible()
                continue
            expect(self.page.locator("#title")).to_have_text("Case 01")
            self.assertIn(TEXT, self.page.text_content("#material"))
            self.assertEqual(self.save(), self.blank)

    def test_rejects_invalid_review_or_foreign_draft_and_keeps_edits(self):
        item = self.bundle["items"][0]
        for data in (b"\xff", b'{"x":1}', dict(self.bundle, protocol="other"),
                     dict(self.bundle, items=[item, item]), dict(self.bundle, items=[]),
                     dict(self.bundle, items=[dict(item, criteria={"note": "Reserved"})]),
                     json.dumps(self.bundle).replace('"title":', '"title":"x","title":').encode()):
            self.load(data, invalid=True)
        self.load(self.bundle)
        self.note.fill("Keep these words.")
        bad = deepcopy(self.blank)
        bad["0"*64] = bad.pop(self.first)
        for data in (bad, {}, {self.first: self.blank[self.first]},
                     dict(self.blank, extra={}),
                     {**self.blank, self.first: dict(self.blank[self.first], grounding="pass")},
                     {**self.blank, self.first: dict(self.blank[self.first], different=None)},
                     {**self.blank, self.first: dict(self.blank[self.first], note="Only a note.")},
                     {**self.blank, self.first: dict(self.blank[self.first], replyA="Hidden text.")}):
            self.load(data, resume=True, invalid=True)
            expect(self.note).to_have_value("Keep these words.")
        self.page.once("dialog", lambda dialog: dialog.dismiss())
        self.button("Close review").click()
        expect(self.note).to_have_value("Keep these words.")


if __name__ == "__main__":
    unittest.main()
