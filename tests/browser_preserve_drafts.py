"""Move unfinished work between the local launcher and an offline tab."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from tutor_server import initialize, WorkbookServer, _render
from revise_workbook import read_saved


class VisibleDrafts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = api.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.book = self.folder / "original.private.html"
        initialize(self.book, ROOT / "examples/drawing.json")
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        server = WorkbookServer(self.book)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.page.goto(server.origin + server.route)
        self.page.locator("#lesson").click()
        self.page.locator(".choice").nth(1).click()
        self.click("Continue")
        self.click("Next step")
        self.click("Next step")
        self.click("Continue")

    def click(self, title):
        self.page.get_by_role("button", name=title).first.click()

    def backup(self, name):
        with self.page.expect_download() as result:
            self.page.locator("#backup").click()
        path = self.folder / (name + ".private.html")
        result.value.save_as(path)
        return path

    def open_offline(self):
        # The launcher may queue another disk write while we are filling the form.
        # Surface a real save failure immediately and check the original against the export.
        status = self.page.locator("#saveStatus")
        status.filter(has_text="Saved to your private workbook").or_(
            self.page.locator("#saveAlert:visible")
        ).first.wait_for(timeout=10000)
        self.assertEqual(status.inner_text(), "Saved to your private workbook")
        original = read_saved(self.book.read_text(encoding="utf-8"))[1]["paths"][0]["log"][0]
        path = self.backup("copy")
        self.page.close()
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 640})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.page.goto(path.as_uri())
        saved = read_saved(path.read_text(encoding="utf-8"))[1]["paths"][0]["log"][0]
        self.assertEqual(saved, original)
        return saved

    def text(self, name):
        return self.page.get_by_role("textbox", name=name)

    def test_practice_draft_remains_editable_before_criteria(self):
        original = "I flattened the lower rim. 手描き"
        updated = "I lowered the far edge."
        self.text("Your attempt").fill(original)
        saved = self.open_offline()
        self.assertEqual(saved["attempts"][2]["response"], original)
        self.assertFalse(self.page.locator(".checklist").is_visible())
        self.assertEqual(self.text("Your attempt").input_value(), original)
        self.text("Your attempt").fill(updated)
        self.page.locator("summary", has_text="Compare with the criteria").click()
        self.page.locator(".checklist input").first.check()
        self.text("Your attempt").fill("I changed my answer after comparison.")
        self.page.reload()
        self.assertTrue(self.page.locator(".checklist input").first.is_checked())
        after = read_saved(self.backup("revised").read_text(encoding="utf-8"))[1]
        attempt = after["paths"][0]["log"][0]["attempts"][2]
        self.assertEqual(attempt["beforeCriteria"], updated)
        self.assertEqual(attempt["response"], "I changed my answer after comparison.")

    def test_tutor_fields_visible_in_the_saved_copy(self):
        self.page.locator("summary", has_text="Compare with the criteria").click()
        self.click("Record my self-check")
        self.page.locator("summary", has_text="Add your work").click()
        self.text("Work to review").fill("My two ovals")
        self.text("What should the tutor focus").fill("What did I miss?")
        self.page.locator(".profile select").select_option("slower")
        saved = self.open_offline()
        self.assertEqual(saved["question"], "What did I miss?")
        self.assertEqual(self.page.locator(".panel .profile summary").count(), 1)
        self.page.locator(".panel .profile summary").click()
        self.assertEqual(self.text("Work to review").input_value(), "My two ovals")
        self.assertEqual(self.text("What should the tutor focus").input_value(), "What did I miss?")
        self.assertEqual(self.page.locator(".profile select").input_value(), "slower")
        self.page.emulate_media(media="print")
        self.assertFalse(self.text("Work to review").is_visible())

    def test_older_self_check_does_not_invent_a_before_response(self):
        course, saved = read_saved(self.backup("older").read_text(encoding="utf-8"))
        attempt = saved["paths"][0]["log"][0]["attempts"][2]
        attempt["criteria"] = [True]
        older = self.folder / "older.private.html"
        older.write_text(_render(course, saved), encoding="utf-8")
        self.page.goto(older.as_uri())
        selected = self.page.locator(".checklist input").first
        self.assertTrue(selected.is_visible() and selected.is_checked())
        self.text("Your attempt").fill("Added after my self-check.")
        toggle = self.page.locator("summary", has_text="Compare with the criteria")
        toggle.click()
        toggle.click()
        after = read_saved(self.backup("later").read_text(encoding="utf-8"))[1]
        updated = after["paths"][0]["log"][0]["attempts"][2]
        self.assertNotIn("beforeCriteria", updated)
        self.assertEqual(updated["response"], "Added after my self-check.")


if __name__ == "__main__":
    unittest.main()
