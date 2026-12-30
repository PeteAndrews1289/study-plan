"""Resume the same v0.3.0 history from browser storage and a private backup."""
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

from test_upgrade import ROOT, export, legacy
from build_workbook import render
from learner_cases import cases
from revise_workbook import read_saved, report
from tutor_server import WorkbookServer, _render, save


class UpgradeBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        self.data = legacy()
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def download(self):
        with self.page.expect_download() as result:
            self.page.locator("#backup").click()
        return read_saved(result.value.path().read_text(encoding="utf-8"))

    def check_opening(self):
        course, state = self.download()
        old = self.data["progress"]
        self.assertEqual((state["active"], state["current"]), (old["active"], old["current"]))
        self.assertEqual(state["paths"], old["paths"])
        self.assertIn("Compare two approaches", self.page.inner_text(".panel"))
        self.assertEqual(self.page.locator(".panel textarea").input_value(), "My first step was")
        self.assertEqual(report(course, state)["teachingHistory"][0]["outcome"], "miss")

    def test_replace_workbook_in_same_browser_and_finish_next_task(self):
        # Both navigations stay in a single isolated, offline browser context.
        # Preserve the old storage key so a breaking key change fails this test.
        page = self.page
        url = "https://upgrade.invalid/examples/ratios.html"
        book = "<!doctype html><title>Old storage</title>"
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=book))
        page.goto(url)
        cached = dict(self.data["progress"], revision=self.data["browserRevision"])
        del cached["copy"]
        page.evaluate("([key,data])=>localStorage.setItem(key,JSON.stringify(data))",
                      [self.data["storageKey"], cached])
        book = render(json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8")))
        page.reload()
        self.check_opening()
        page.locator(".panel textarea").fill("My first step was to work out the cost of one.")
        self.click("Continue")
        self.click("Show me")
        self.click("Try it on my own")
        page.fill(".panel input", "40")
        self.click("Check answer")
        self.click("Continue")
        page.fill(".panel textarea", "I calculated the cost per item before scaling.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        page.reload()
        course, state = self.download()
        path = state["paths"][0]
        self.assertEqual(path["log"][0], cached["paths"][0]["log"][0])
        self.assertEqual(path["personalization"], cached["paths"][0]["personalization"])
        self.assertEqual([row["outcome"] for row in report(course, state)["teachingHistory"]],
                         ["miss", "independent"])

    def test_portable_copy_opens_offline_with_the_original_lesson_and_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / "upgrade.private.html"
            book.write_bytes(export(self.data).encode("utf-8"))
            save(book, dict(version=1, revision=0, progress=dict(self.data["progress"], revision=1)))
            self.page.goto(book.as_uri())
            self.check_opening()
            self.assertEqual(self.download()[0], self.data["course"])

    def test_rejected_tutor_reply_preserves_saved_work_and_offers_retry(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        book = Path(temp.name) / "case.private.html"
        _, course, state, _, _ = next(cases())
        book.write_bytes(_render(course, state).encode("utf-8"))
        calls = []

        def incomplete(info):
            calls.append(info["number"])
            return {"number": info["number"]}

        server = WorkbookServer(book, incomplete, provider="Local test")
        self.addCleanup(server.server_close)
        worker = threading.Thread(target=server.serve_forever, args=(0.01,))
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        self.page.goto(server.origin + server.route)
        self.assertFalse(calls)
        self.click("Review my work")
        self.page.get_by_role("button", name="Try review again").first.wait_for(timeout=12000)
        self.assertEqual(calls, [1])
        after, progress = read_saved(book.read_text(encoding="utf-8"))
        self.assertEqual(after, course)
        self.assertEqual(progress["paths"], state["paths"])


if __name__ == "__main__":
    unittest.main()
