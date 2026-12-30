"""Exercise optional, learner-selected transfers in a real offline browser."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render
from learner_cases import cases
from revise_workbook import read_saved, report
from review_protocol import decode_response
from tutor_server import WorkbookServer, _render


def memory_file(*items):
    return dict(format="study-plan-memory", version=1, items=list(items))


class MemoryBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = sync_playwright().start()
        cls.browser = cls.tool.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tool.stop()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.page = self.browser.new_page(viewport={"width": 375, "height": 850})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.rows = self.page.locator(".memory-row")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assert_fits()

    def assert_fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def action(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def open_memory(self):
        self.page.locator("#history").click()
        self.action("Course memory").click()

    def open_file(self, html, name="fictional"):
        file = self.folder / (name + ".private.html")
        file.write_text(html, encoding="utf-8")
        self.page.goto(file.as_uri())
        self.open_memory()

    def download(self, button):
        with self.page.expect_download() as download:
            button.click()
        return download.value.path().read_text(encoding="utf-8")

    def backup(self):
        return self.download(self.page.locator("#backup"))

    def info(self):
        return report(*read_saved(self.backup()))

    def upload(self, payload):
        data = json.dumps(payload).encode("utf-8") if isinstance(payload, dict) else payload
        self.page.locator("#memoryFile").set_input_files(
            dict(name="selection.private.json", mimeType="application/json", buffer=data))

    def preview(self, payload):
        self.upload(payload)
        self.rows.first.wait_for()
        self.assertEqual(self.rows.count(), len(payload["items"]))
        self.assertEqual(self.rows.locator("input:checked").count(), 0)
        self.assertTrue(self.action("Keep selected").is_disabled())
        self.assert_fits()

    def choose(self, index):
        row = self.rows.nth(index)
        row.get_by_role("checkbox").check()
        return row

    def test_story_to_ratios_needs_two_choices_and_carries_no_raw_work(self):
        _, course, progress, _, _ = next(row for row in cases() if row[0] == "Nia")
        state = progress["paths"][0]
        state["profile"] = dict(goal="Presentation on Friday", project="Private employer",
                                preferences="Use short examples for my private project.")
        state["teachingPreferences"] = dict(target="visual")
        course["paths"][0]["lessons"][1]["steps"][0]["teaching"] = dict(
            minutes=1, level="core", options=[
                dict(method="visual", title="Link events", explanation="Use arrows.",
                     example="Storm → cancelled trip"),
                dict(method="worked", title="Connect causes", explanation="Give a reason.",
                     example="I stayed home because of the storm.")])
        self.open_file(_render(course, progress))
        p = self.page
        self.action("Prepare export").click()
        self.assertEqual(self.rows.locator("input:checked").count(), 0)
        self.assertTrue(self.action("Download selected").is_disabled())
        self.choose(0).locator("textarea").fill("Use short examples.")
        self.choose(1)
        self.choose(2)
        expected = memory_file(
            dict(kind="preference", text="Use short examples."),
            dict(kind="method", method="visual"),
            dict(kind="evidence", label=course["objectives"][0]["label"], outcome="reported"))
        self.assertEqual(json.loads(p.text_content("#memoryPreview")), expected)
        self.assert_fits()
        payload = json.loads(self.download(self.action("Download selected")))
        self.assertEqual(payload, expected)
        self.assertEqual(self.info()["learnerProfile"]["stated"], state["profile"])

        p.goto((ROOT / "examples/ratios.html").as_uri())
        self.open_memory()
        before = self.info()
        self.assertNotIn("courseMemory", before)
        self.preview(payload)
        self.assertEqual(self.info(), before)
        method = self.choose(1).locator("select")
        self.assertEqual(method.input_value(), "")
        self.assertTrue(self.action("Keep selected").is_disabled())
        method.select_option("scale")
        self.action("Keep selected").click()
        self.assertEqual(p.locator(".memory-kept").count(), 1)
        p.reload()
        after = self.info()
        saved = dict(version=1, items=[dict(kind="method", method="visual", target="scale")])
        self.assertEqual(after.pop("courseMemory"), saved)
        plan = after.pop("teachingPlan")
        self.assertEqual((plan["method"], plan["reason"]), ("visual", "memory"))
        self.assertEqual(plan, p.evaluate("nextTeaching()"))
        before.pop("teachingPlan")
        self.assertEqual(before, after)
        p.locator("#lesson").click()
        self.assertEqual(p.inner_text(".teach-recommend h2"), "Visual explanation")

    def test_same_label_needs_explicit_target_and_cannot_award_credit(self):
        course = json.loads((ROOT / "examples/market.json").read_text(encoding="utf-8"))
        label = "Check the price"
        for goal in course["objectives"][:2]:
            goal["label"] = label
        self.open_file(render(course))
        before = self.info()
        item = dict(kind="evidence", label=label, outcome="independent")
        self.preview(memory_file(item))
        target = self.choose(0).locator("select")
        self.assertEqual(target.input_value(), "")
        first = target.locator('option[value="one-piece"]').inner_text()
        second = target.locator('option[value="compare-packs"]').inner_text()
        self.assertNotEqual(first, second)
        target.select_option("compare-packs")
        self.action("Keep selected").click()
        self.open_file(self.backup(), "restored")
        current = self.info()
        self.assertEqual(current.pop("courseMemory")["items"], [dict(item, target="compare-packs")])
        self.assertEqual(current, before)
        self.action("Forget").click()
        self.assertEqual(self.info(), before)

    def test_cancel_discards_pending_choices_and_dismissed_work_is_unavailable(self):
        _, course, progress, _, _ = next(cases())
        self.open_file(_render(course, progress))
        before = self.info()
        self.action("Prepare export").click()
        self.choose(1)
        draft = json.loads(self.page.text_content("#memoryPreview"))
        self.assertEqual(draft["items"][0]["outcome"], "uncertain")
        self.action("Cancel").click()
        self.preview(draft)
        self.choose(0).locator("select").select_option("target")
        self.assertTrue(self.action("Keep selected").is_enabled())
        self.action("Cancel").click()
        self.assertEqual(self.info(), before)
        self.page.locator("#history").click()
        self.action("Learner profile").click()
        self.action("Dismiss").click()
        self.open_memory()
        self.action("Prepare export").click()
        self.assertEqual(self.rows.count(), 1)
        self.assertEqual(self.rows.locator("textarea").count(), 1)
        self.assertEqual(self.info()["history"], before["history"])

    def test_private_context_stays_local_to_one_path_and_out_of_new_exports(self):
        course = json.loads((ROOT / "examples/ang-cyber-board.json").read_text(encoding="utf-8"))
        other = deepcopy(course["paths"][0])
        other.update(id="separate", name="Other path", detail="Try a separate study path")
        course["paths"].append(other)
        self.open_file(render(course))
        p = self.page
        text = "Try </script><b id='raw-markup'>a new example</b> first."
        pref = dict(kind="preference", text=text)
        evidence = dict(kind="evidence", label="Speak to an audience", outcome="reported")
        self.preview(memory_file(pref, evidence))
        self.choose(0)
        self.choose(1).locator("select").select_option("*")
        self.action("Keep selected").click()
        self.assertIn(text, p.inner_text("body"))
        self.assertEqual(p.locator("#raw-markup").count(), 0)
        self.assertEqual(self.info()["courseMemory"]["items"], [pref, dict(evidence, target="")])
        self.action("Prepare export").click()
        self.assertNotIn(text, p.inner_text("body"))
        self.assertEqual(self.rows.locator("select").count(), 0)
        self.assertNotIn(text, p.locator(".memory-row textarea").input_value())
        p.locator("#history").click()
        self.action("Learner profile").click()
        p.locator(".profile-controls summary").click()
        profile = json.loads(self.download(self.action("Export profile")))
        self.assertEqual(profile, dict(version=1, stated={}, observations=[]))
        p.locator("#brief").click()
        p.get_by_role("button", name=other["detail"]).click()
        self.open_memory()
        self.assertNotIn("courseMemory", self.info())
        self.assertEqual(p.locator(".memory-kept").count(), 0)
        p.locator("#brief").click()
        p.get_by_role("button", name=course["paths"][0]["detail"]).click()
        self.open_memory()
        self.assertEqual(p.locator(".memory-kept").count(), 2)
        p.once("dialog", lambda prompt: prompt.accept())
        self.action("Forget all").click()
        self.assertNotIn("courseMemory", self.info())

    def test_new_preferences_can_be_separated_even_without_past_lessons(self):
        self.open_file((ROOT / "examples/drawing.html").read_text(encoding="utf-8"))
        before = self.info()
        self.action("Prepare export").click()
        self.choose(0).locator("textarea").fill("Label each diagram.")
        self.action("Add another preference").click()
        self.choose(1).locator("textarea").fill("Give me a hint first.")
        self.page.get_by_text("Add a teaching approach", exact=True).click()
        self.action("Visual explanation").click()
        self.assertFalse(self.rows.nth(2).get_by_role("checkbox").is_checked())
        self.choose(2)
        payload = json.loads(self.download(self.action("Download selected")))
        self.assertEqual(payload, memory_file(dict(kind="preference", text="Label each diagram."),
                                              dict(kind="preference", text="Give me a hint first."),
                                              dict(kind="method", method="visual")))
        self.assertEqual(self.info(), before)

    def test_connected_review_sends_only_kept_items_and_only_when_requested(self):
        name, course, progress, _, _ = next(cases())
        work = self.folder / "linked.private.html"
        work.write_text(_render(course, progress), encoding="utf-8")
        requests = []
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]

        def review(info):
            requests.append(info)
            return decode_response(info, json.dumps(draft))

        server = WorkbookServer(work, review, provider="Test reviewer")
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        p = self.page
        p.goto(server.origin + server.route)
        self.open_memory()
        kept = dict(kind="preference", text="Try a small example.")
        self.preview(memory_file(kept, dict(kind="preference", text="Unselected detail")))
        self.choose(0)
        self.action("Keep selected").click()
        p.locator("#history").click()
        p.locator("#reviewConsent", has_text="selected course memory").wait_for()
        self.assertEqual(requests, [])
        self.action("Review my work").click()
        p.get_by_text("Tutor feedback", exact=False).first.wait_for(timeout=12000)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["courseMemory"], dict(version=1, items=[kept]))
        self.assertNotIn("Unselected detail", json.dumps(requests))
        self.assertNotIn("Unselected detail", work.read_text(encoding="utf-8"))
        self.open_memory()
        self.action("Forget").click()
        p.locator("#saveStatus", has_text="Saved to your private workbook").wait_for()
        self.assertNotIn(kept["text"], work.read_text(encoding="utf-8"))
        self.assertEqual(len(requests), 1)

    def test_invalid_file_cannot_change_saved_items_and_reset_preserves_work(self):
        _, course, progress, _, _ = next(cases())
        self.open_file(_render(course, progress))
        pref = dict(kind="preference", text="Pause between steps.")
        self.preview(memory_file(pref))
        self.choose(0)
        self.action("Keep selected").click()
        before = self.info()
        for payload in (b"{", dict(version=1, stated={}, observations=[]),
                        dict(memory_file(pref), version=2), memory_file(dict(pref, raw="private")),
                        memory_file(dict(kind="method", method="visual", target="target")),
                        memory_file(dict(pref, text="a" * 501)), memory_file(pref, pref),
                        memory_file(*([pref] * 21)), b" " * 65537):
            with self.subTest(payload=str(payload)[:100]):
                self.open_memory()
                self.upload(payload)
                self.page.locator("#memoryStatus:not(:empty)").wait_for()
                self.assertEqual(self.rows.count(), 0)
                self.assertEqual(self.info(), before)
        p = self.page
        p.locator("#history").click()
        self.action("Learner profile").click()
        p.locator(".profile-controls summary").click()
        p.once("dialog", lambda prompt: prompt.accept())
        self.action("Reset profile").click()
        after = self.info()
        self.assertNotIn("courseMemory", after)
        self.assertEqual(before["history"], after["history"])


if __name__ == "__main__":
    unittest.main()
