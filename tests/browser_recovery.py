"""Rehearse a failed save, competing edits and a clean restart with real browser exports."""
import json
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from test_recovery import capture, next_write, rehearsal
from tutor_server import _render, read_saved, save, WorkbookServer


class BrowserRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = sync_playwright().start()
        cls.browser = cls.tool.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tool.stop()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book = self.root / "working.private.html"
        data = rehearsal()
        self.course = data["course"]
        self.draft = data["captures"][0]["progress"]
        self.book.write_bytes(_render(self.course, self.draft).encode("utf-8"))
        self.errors = []

    def tearDown(self):
        self.assertFalse(self.errors)

    def open_book(self, path, *, linked=False, blocked=False, clock=None):
        page = self.browser.new_page(offline=not linked, viewport={"width": 375, "height": 812})
        self.addCleanup(page.close)
        page.set_default_timeout(12000)
        if clock is not None:
            page.clock.set_fixed_time(datetime.fromisoformat(clock))
        page.on("pageerror", lambda err: self.errors.append(str(err)))
        if blocked:
            page.add_init_script("""Object.defineProperty(window, 'localStorage', {
              get() { throw new DOMException('Denied', 'SecurityError') }
            })""")
        if linked:
            server = WorkbookServer(path)
            self.addCleanup(server.server_close)
            thread = threading.Thread(target=server.serve_forever, args=(0.02,))
            thread.start()
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            page.goto(server.origin + server.route)
        else:
            page.goto(path.as_uri())
        return page

    def restore(self, name):
        data = capture(name)
        copy = self.root / (name + ".private.html")
        copy.write_bytes(_render(data["course"], data["progress"]).encode("utf-8"))
        page = self.open_book(copy, clock="2026-12-09T08:02:00+00:00")
        self.assertTrue(page.locator("#saveAlert").is_hidden())
        return page

    def test_drawing_observation_and_diagnostic_draft_resume_without_regrading(self):
        page = self.restore("v010-drawing")
        self.assertIn("near and far edges", page.locator(".panel").first.inner_text())
        page.get_by_role("button", name="Continue").first.click()
        self.assertIn("four dots", page.locator(".panel").first.inner_text())
        second = self.restore("v020-market")
        self.assertEqual(second.locator(".panel input").first.input_value(), "240")
        second.get_by_role("button", name="Check my answer").first.click()
        with second.expect_download() as result:
            second.locator("#backup").click()
        _, state = read_saved(result.value.path().read_text(encoding="utf-8"))
        diagnostic = state["paths"][0]["log"][0]["diagnostic"]
        self.assertEqual(diagnostic["attempts"][0]["input"], "240")
        self.assertTrue(diagnostic["attempts"][0]["result"])

    def test_return_task_restores_a_selection_without_counting_it_as_a_result(self):
        page = self.restore("v070-archive")
        status = page.evaluate("followUpReport()")
        self.assertEqual(status["status"], "open")
        page.locator("#followUp").get_by_role("button", name="Submit without help").click()
        self.assertIn("Correct on your own", page.locator("#followUp").inner_text())
        with page.expect_download() as result:
            page.locator("#backup").click()
        _, state = read_saved(result.value.path().read_text(encoding="utf-8"))
        self.assertEqual(state["paths"][0]["log"], capture("v070-archive")["progress"]["paths"][0]["log"])

    def test_upgrade_restores_the_saved_draft_with_separate_browser_storage(self):
        original = self.book.read_bytes()
        page = self.open_book(self.book)
        key = page.evaluate("storageKey")
        self.answer(page).fill("Newer change only in the browser")
        updated = self.root / "Nouvelle copie.private.html"
        subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parents[1] / "study.py"),
                        "upgrade", self.book.name, "--output", updated.name], cwd=self.root,
                       check=True, capture_output=True, timeout=12)
        page.goto(updated.as_uri())
        self.assertNotEqual(key, page.evaluate("storageKey"))
        self.assertEqual(self.answer(page).input_value(), "Quisiera devolver esta camisa.")
        self.answer(page).fill("Revised copy only")
        page.reload()
        self.assertEqual(self.answer(page).input_value(), "Revised copy only")
        page.goto(self.book.as_uri())
        self.assertEqual(self.answer(page).input_value(), "Newer change only in the browser")
        self.assertEqual(self.book.read_bytes(), original)

    def answer(self, page):
        return page.locator(".panel textarea").first

    def read(self, path):
        course, progress = read_saved(path.read_text(encoding="utf-8"))
        self.assertEqual(course, self.course)
        step = progress["paths"][0]["log"][0]["attempts"][0]
        self.assertTrue(step["hint"])
        self.assertEqual(step["hintAfter"], 0)
        return step["response"]

    def recover(self, page, text):
        with page.expect_download() as result:
            page.locator("#backup").click()
        saved = self.root / result.value.suggested_filename
        result.value.save_as(saved)
        self.assertNotEqual(saved, self.book)
        self.assertEqual(self.read(saved), text)
        self.assertNotIn(page.url, saved.read_text(encoding="utf-8"))
        return saved

    def test_interrupted_write_displays_warning_and_recovered_file_can_save_again(self):
        original = self.book.read_bytes()
        page = self.open_book(self.book, linked=True)
        self.assertEqual(self.answer(page).input_value(), "Quisiera devolver esta camisa.")
        with patch("tutor_server.atomic_write", side_effect=OSError("Write interrupted")):
            self.answer(page).fill("Un cambio de talla.")
            page.locator("#saveAlert", has_text="stopped saving").wait_for()
        self.assertEqual(self.book.read_bytes(), original)
        recovered = self.recover(page, "Un cambio de talla.")
        again = self.open_book(recovered, linked=True)
        self.assertEqual(self.answer(again).input_value(), "Un cambio de talla.")
        again.locator("#saveAlert").wait_for(state="hidden")
        with again.expect_response(lambda response: response.url == again.url + "save") as event:
            self.answer(again).fill("Un cambio de talla, por favor.")
        self.assertEqual(event.value.status, 200)
        self.assertEqual(self.read(recovered), "Un cambio de talla, por favor.")
        self.assertEqual(self.book.read_bytes(), original)

    def test_connected_stale_tab_can_rescue_draft_without_overwriting_newer_edit(self):
        page = self.open_book(self.book, linked=True)
        # Hold the automatic refresh so a saved edit races the tab's next write.
        page.route("**/status", lambda route: route.fulfill(json=dict(version=1, revision=0)))
        other = next_write(self.draft)
        other["progress"]["paths"][0]["log"][0]["attempts"][0]["response"] = "Other editor"
        save(self.book, other)
        self.answer(page).fill("This editor")
        page.locator("#saveAlert", has_text="changed while you were editing").wait_for()
        recovered = self.recover(page, "This editor")
        self.assertEqual(self.read(self.book), "Other editor")
        self.assertEqual(self.answer(self.open_book(recovered)).input_value(), "This editor")

    def test_unknown_cache_is_preserved_while_file_work_can_be_saved_separately(self):
        page = self.open_book(self.book)
        unsupported = json.dumps(dict(self.draft, format=99))
        page.evaluate("v => localStorage.setItem(localStorage.key(0), v)", unsupported)
        page.reload()
        page.locator("#saveAlert", has_text="incompatible").wait_for()
        self.assertEqual(self.answer(page).input_value(), "Quisiera devolver esta camisa.")
        self.answer(page).fill("Otra talla.")
        recovered = self.recover(page, "Otra talla.")
        self.assertEqual(page.evaluate("localStorage.getItem(localStorage.key(0))"), unsupported)
        self.assertEqual(self.answer(self.open_book(recovered)).input_value(), "Otra talla.")
        self.assertEqual(self.read(self.book), "Quisiera devolver esta camisa.")

    def test_denied_storage_requires_an_explicit_export_to_keep_the_draft(self):
        page = self.open_book(self.book, blocked=True)
        page.locator("#saveAlert", has_text="unavailable").wait_for()
        self.answer(page).fill("Necesito otra talla.")
        recovered = self.recover(page, "Necesito otra talla.")
        self.assertEqual(self.read(self.book), "Quisiera devolver esta camisa.")
        restored = self.open_book(recovered)
        self.assertEqual(self.answer(restored).input_value(), "Necesito otra talla.")
        self.answer(restored).fill("Una talla más, por favor.")
        restored.reload()
        self.assertEqual(self.answer(restored).input_value(), "Una talla más, por favor.")


if __name__ == "__main__":
    unittest.main()
