"""Offline handoffs between isolated browser profiles and competing tabs."""
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import sync_playwright

from engine_check import launch

from test_upgrade import legacy
from revise_workbook import read_saved
from tutor_server import _render


class TransferTests(unittest.TestCase):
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
        self.folder = Path(temp.name)
        self.original = self.folder / "original.private.html"
        self.data = legacy()
        self.original.write_text(_render(self.data["course"], self.data["progress"]), encoding="utf-8")
        self.errors = []
        self.first = self.device()
        self.second = self.device()

    def device(self):
        context = self.browser.new_context(offline=True, viewport={"width": 375, "height": 812})
        self.addCleanup(context.close)
        context.set_default_timeout(5000)
        context.on("page", lambda page: page.on("pageerror", lambda e: self.errors.append(str(e))))
        context.on("request", lambda req: self.errors.append(req.url)
                   if req.url.startswith(("http:", "https:")) else None)
        return context.new_page()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def open(self, page, path, answer):
        page.goto(path.as_uri())
        self.assertEqual(page.locator(".panel textarea").input_value(), answer)
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def download(self, page, button="Save a copy with progress"):
        with page.expect_download() as result:
            page.get_by_role("button", name=button, exact=True).first.click()
        name = result.value.suggested_filename
        self.assertTrue(name.endswith(".private.html"))
        path = self.folder / name
        self.assertFalse(path.exists())
        result.value.save_as(path)
        course, progress = read_saved(path.read_text(encoding="utf-8"))
        self.assertEqual(course, self.data["course"])
        self.assertEqual(progress["revision"], 0)
        self.assertNotEqual(progress["copy"], self.data["progress"]["copy"])
        self.assertEqual(progress["paths"][0]["log"][0], self.data["progress"]["paths"][0]["log"][0])
        return path

    def test_two_offline_devices_diverge_and_restore_each_copy(self):
        a, b = self.first, self.second
        self.open(a, self.original, "My first step was")
        draft = "Compare 4 → 8 </script> <b>boxes</b>"
        a.locator(".panel textarea").fill(draft)
        handoff = self.download(a)
        self.open(b, handoff, draft)
        self.assertTrue(b.locator("#copyChoice").is_hidden())
        b.locator(".panel textarea").fill("Second device")
        self.open(a, handoff, draft)
        a.locator(".panel textarea").fill("First device")
        self.open(a, handoff, "First device")
        self.assertTrue(a.locator("#copyChoice").is_visible())
        self.assertEqual(a.locator("#copyChoice .copySummary strong").all_text_contents(),
                         ["Current browser", "Original file"])
        restored = self.download(a, "Restore file separately")
        a.get_by_role("button", name="Keep browser progress").click()
        self.assertTrue(a.locator("#copyChoice").is_hidden())
        self.assertEqual(a.locator(".panel textarea").input_value(), "First device")
        self.open(a, restored, draft)
        self.assertTrue(a.locator("#copyChoice").is_hidden())
        self.open(a, handoff, "First device")
        self.open(b, handoff, "Second device")
        self.open(a, self.download(b), "Second device")
        self.open(a, handoff, "First device")

    def test_distinct_builds_cannot_borrow_an_answer_or_draft_from_a_course_with_the_same_id(self):
        root = Path(__file__).resolve().parents[1]
        script = root / ".agents/skills/study-plan/scripts/build_workbook.py"
        course = json.loads((root / "examples/drawing.json").read_text(encoding="utf-8"))

        def build(name):
            source = self.folder / (name + ".json")
            source.write_text(json.dumps(course), encoding="utf-8")
            output = self.folder / (name + ".private.html")
            subprocess.run([sys.executable, "-B", str(script), str(source), str(output)], check=True)
            return output

        one = build("mug")
        course["title"] = "Look at another object"
        change = course["paths"][0]["lessons"][0]["steps"][0]
        change["prompt"] = "How does the oval change when you look straight down?"
        change["correct"] = 0
        two = build("bowl")
        page = self.first
        page.goto(one.as_uri())
        page.locator("#lesson").click()
        page.locator(".choice").nth(1).click()
        for label in ("Continue", "Next step", "Next step", "Continue"):
            page.get_by_role("button", name=label).first.click()
        page.locator(".panel textarea").first.fill("My mug draft.")
        page.reload()
        self.assertTrue(page.locator("#copyChoice").is_hidden())
        self.assertEqual(page.locator(".panel textarea").first.input_value(), "My mug draft.")
        page.goto(two.as_uri())
        self.assertTrue(page.locator(".hero h1").is_visible(), "New course opened with an old answer")
        page.locator("#lesson").click()
        self.assertIn(change["prompt"], page.inner_text(".panel"))
        self.assertFalse(page.locator(".panel textarea").count())
        self.open(page, one, "My mug draft.")

    def test_stale_tab_can_save_its_own_work_without_overwriting_the_winner(self):
        a = self.first
        b = a.context.new_page()
        self.open(a, self.original, "My first step was")
        self.open(b, self.original, "My first step was")
        self.assertTrue(a.locator("#saveAlert").is_hidden())
        a.locator(".panel textarea").focus()
        a.locator(".panel textarea").fill("Original tab")
        self.assertEqual(a.locator(".panel textarea").input_value(), "Original tab")
        b.locator("#saveAlert").wait_for()
        b.locator(".panel textarea").focus()
        b.locator(".panel textarea").fill("Competing tab")
        self.assertEqual(b.locator(".panel textarea").input_value(), "Competing tab")
        other = self.download(b, "Save this tab separately")
        b.get_by_role("button", name="I have my copy").click()
        b.get_by_role("button", name="Reload browser progress").click()
        b.locator("#saveAlert").wait_for(state="hidden")
        self.assertEqual(b.locator(".panel textarea").input_value(), "Original tab")
        self.open(self.second, other, "Competing tab")

    def test_changed_browser_content_with_same_revision_is_protected(self):
        page = self.first
        self.open(page, self.original, "My first step was")
        # Same-tab storage writes trigger no storage event. Only the save guard can detect this.
        saved = page.evaluate("""() => {
          const key=localStorage.key(0);
          const state=JSON.parse(localStorage.getItem(key));
          state.paths[0].log[1].attempts[0].warmup.response="Other browser work";
          localStorage.setItem(key,JSON.stringify(state));
          return localStorage.getItem(key);
        }""")
        page.locator(".panel textarea").fill("My draft")
        self.assertIn("another tab", page.inner_text("#saveAlert"))
        self.assertEqual(page.evaluate("localStorage.getItem(localStorage.key(0))"), saved)
        self.open(self.second, self.download(page), "My draft")

    def test_storage_failure_during_save_keeps_a_portable_draft(self):
        page = self.first
        self.open(page, self.original, "My first step was")
        before = page.evaluate("localStorage.getItem(localStorage.key(0))")
        page.evaluate("""() => {
          Storage.prototype.setItem=()=>{throw new DOMException('Full','QuotaExceededError')};
        }""")
        page.locator(".panel textarea").fill("Unsaved new answer")
        self.assertIn("could not save", page.inner_text("#saveAlert"))
        self.assertEqual(page.evaluate("localStorage.getItem(localStorage.key(0))"), before)
        self.open(self.second, self.download(page), "Unsaved new answer")
        guarded = "!window.dispatchEvent(new Event('beforeunload', {cancelable:true}))"
        self.assertTrue(page.evaluate(guarded))
        page.get_by_role("button", name="I have my copy").click()
        self.assertFalse(page.evaluate(guarded))
        page.locator(".panel textarea").fill("Further change")
        self.assertTrue(page.evaluate(guarded))

    def test_storage_blocked_on_open_falls_back_to_file(self):
        page = self.first
        page.add_init_script("""Object.defineProperty(window, 'localStorage', {
          get() { throw new DOMException('Blocked','SecurityError') }
        })""")
        self.open(page, self.original, "My first step was")
        self.assertIn("storage is unavailable", page.inner_text("#saveAlert"))
        page.locator(".panel textarea").fill("Working without storage")
        self.open(self.second, self.download(page), "Working without storage")

    def test_blocked_storage_offers_a_keyboard_backup_beside_the_warning(self):
        page = self.first
        page.set_viewport_size({"width": 320, "height": 568})
        page.add_init_script("""Object.defineProperty(window, 'localStorage', {
          get() { throw new DOMException('Blocked','SecurityError') }
        })""")
        self.open(page, self.original, "My first step was")
        self.assertNotIn("browser saves", page.inner_text("#localInfo"))
        action = page.locator("#saveAlert button")
        self.assertTrue(action.evaluate("el=>el.getBoundingClientRect().bottom<innerHeight"))
        page.locator(".panel textarea").fill("A temporary answer")
        with page.expect_download() as result:
            action.press("Enter")
        target = self.folder / result.value.suggested_filename
        result.value.save_as(target)
        receipt = page.locator("#saveAlert + #copyReceipt")
        self.assertIn(target.name, receipt.inner_text())
        check = receipt.get_by_role("button", name="I have my copy")
        self.assertTrue(check.evaluate("el=>el===document.activeElement"))
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth>innerWidth"))
        check.press("Enter")
        self.assertTrue(action.evaluate("el=>el===document.activeElement"))
        # Print styles hide the focused control. Test them after the keyboard sequence.
        page.emulate_media(media="print")
        self.assertTrue(page.locator("#saveAlert").is_hidden())
        self.assertTrue(receipt.is_hidden())
        page.emulate_media(media="screen")
        self.open(self.second, target, "A temporary answer")
        page.locator(".panel textarea").focus()
        page.locator(".panel textarea").fill("More work")
        self.assertEqual(page.locator(".panel textarea").input_value(), "More work")
        self.assertFalse(receipt.is_visible())
        self.download(page)
        self.assertTrue(page.locator("footer #copyReceipt").is_visible())
        self.assertEqual(page.locator("#copyReceipt").count(), 1)

    def test_malformed_browser_record_stays_untouched(self):
        page = self.first
        self.open(page, self.original, "My first step was")
        page.evaluate("localStorage.setItem(localStorage.key(0), 'corrupt')")
        page.reload()
        self.assertIn("incompatible", page.inner_text("#saveAlert"))
        self.assertEqual(page.locator(".panel textarea").input_value(), "My first step was")
        page.locator(".panel textarea").fill("Recovered from file")
        self.assertEqual(page.evaluate("localStorage.getItem(localStorage.key(0))"), "corrupt")
        self.open(self.second, self.download(page), "Recovered from file")


if __name__ == "__main__":
    unittest.main()
