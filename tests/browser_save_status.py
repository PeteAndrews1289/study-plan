"""Exercise delayed local save receipts and independent private backups in a browser."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from engine_check import launch

from test_upgrade import legacy
from revise_workbook import read_saved
from tutor_server import Handler, WorkbookServer, _render


class SaveStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = sync_playwright().start()
        cls.browser = launch(cls.tool)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tool.stop()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = Path(folder.name) / "working.private.html"
        self.data = legacy()
        self.book.write_text(_render(self.data["course"], self.data["progress"]), encoding="utf-8")
        server = WorkbookServer(self.book)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.errors = []
        self.page = self.browser.new_page(viewport={"width": 375, "height": 812})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(10000)
        self.page.on("pageerror", lambda err: self.errors.append(str(err)))
        self.page.clock.install()
        self.page.goto(server.origin + server.route)
        self.answer = self.page.locator(".panel textarea")
        self.assertEqual(self.answer.input_value(), "My first step was")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def read(self, path):
        html = path.read_text(encoding="utf-8")
        course, progress = read_saved(html)
        self.assertEqual(course, self.data["course"])
        log = progress["paths"][0]["log"]
        self.assertEqual(log[0], self.data["progress"]["paths"][0]["log"][0])
        if path != self.book:
            self.assertNotIn(self.page.url, html)
            self.assertEqual(progress["revision"], 0)
            self.assertNotEqual(progress["copy"], self.data["progress"]["copy"])
        return log[1]["attempts"][0]["warmup"]["response"]

    def recover(self, text):
        page = self.page
        original = self.book.read_bytes()
        with page.expect_download() as result:
            page.locator("#saveAlert").get_by_role("button", name="Save this tab separately").click()
        name = result.value.suggested_filename
        self.assertTrue(name.endswith(".private.html"))
        self.assertIn(name, page.locator("#saveAlert + #copyReceipt").inner_text())
        saved = self.book.with_name(name)
        self.assertFalse(saved.exists())
        result.value.save_as(saved)
        self.assertEqual(self.read(saved), text)
        offline = self.browser.new_page(offline=True)
        self.addCleanup(offline.close)
        offline.on("pageerror", lambda err: self.errors.append(str(err)))
        offline.goto(saved.as_uri())
        self.assertEqual(offline.locator(".panel textarea").input_value(), text)
        self.assertEqual(self.book.read_bytes(), original)

    def stalled_write(self, partial):
        page = self.page
        accepted, release = threading.Event(), threading.Event()
        reply = Handler.reply
        posts = []

        def hold_receipt(handler, code, data, html=False):
            if not handler.path.endswith("/save"):
                return reply(handler, code, data, html)
            posts.append(code)
            # The server has already committed the first edit. Delay the response
            # before its headers or in the middle of reading the acknowledgement.
            if partial:
                handler.send_response(code)
                handler.send_header("Content-Type", "application/json")
                handler.send_header("Content-Length", str(len(json.dumps(data))))
                handler.end_headers()
                handler.wfile.write(b"{")
            accepted.set()
            release.wait(10)
            if not partial:
                reply(handler, code, data)

        with patch.object(Handler, "reply", hold_receipt):
            try:
                self.answer.fill("First edit")
                self.assertTrue(accepted.wait(5))
                self.answer.fill("Newer edit")
                page.clock.fast_forward(16000)
                page.locator("#saveAlert", has_text="confirm").wait_for(timeout=3000)
            finally:
                release.set()
            self.assertFalse(page.evaluate("writing || canStore"))
            self.answer.fill("Latest edit")
            page.clock.fast_forward(30000)
            self.recover("Latest edit")
        self.assertEqual(posts, [200])
        self.assertEqual(self.read(self.book), "First edit")

    def test_missing_save_receipt_stops_writes_and_keeps_latest_edits(self):
        self.stalled_write(partial=False)

    def test_incomplete_save_receipt_also_times_out(self):
        self.stalled_write(partial=True)

    def hold_request(self, page, path):
        held = []

        def hold(route):
            held.append(route)
            page.evaluate("path => {document.body.dataset.held = path}", path)

        page.route("**/" + path, hold)
        return held

    def wait_for_receipts(self, page):
        # Firefox can reject Playwright's wait_for_function polling script
        # under the workbook's CSP. Read the flags directly from the test
        # process, even when the page's clock is paused.
        deadline = time.monotonic() + 10
        while page.evaluate("() => checkRunning || writing"):
            if time.monotonic() >= deadline:
                self.fail("A held save or status response never finished.")
            page.wait_for_timeout(25)

    def hold_status(self, page):
        self.wait_for_receipts(page)
        held = self.hold_request(page, "status")
        page.evaluate("() => {checkUpdate()}")
        page.locator("body[data-held='status']").wait_for()
        return held[0]

    def test_late_status_cannot_report_a_failed_save_as_successful(self):
        page = self.page
        status = self.hold_status(page)
        page.route("**/save", lambda route: route.fulfill(status=409, json={}))
        self.answer.fill("Unconfirmed change")
        page.locator("#saveAlert").wait_for()
        warning = page.locator("#saveStatus").inner_text()
        status.fulfill(json=page.evaluate("({version:edition,revision:snapshot.revision})"))
        self.wait_for_receipts(page)
        self.assertEqual(page.locator("#saveStatus").inner_text(), warning)
        self.recover("Unconfirmed change")

    def test_a_late_save_cannot_clear_a_replacement_warning(self):
        page = self.page
        status = self.hold_status(page)
        writes = self.hold_request(page, "save")
        self.answer.fill("Save in flight")
        page.locator("body[data-held='save']").wait_for()
        response = writes[0].fetch()
        self.assertEqual(response.status, 200)
        status.fulfill(status=409, json={})
        page.locator("#saveAlert", has_text="replaced").wait_for()
        warning = page.locator("#saveStatus").inner_text()
        writes[0].fulfill(response=response)
        self.wait_for_receipts(page)
        self.assertEqual(page.locator("#saveStatus").inner_text(), warning)
        self.recover("Save in flight")

    def test_slow_status_can_recover_without_resending_edits(self):
        page = self.page
        status = self.hold_status(page)
        page.clock.fast_forward(16000)
        page.locator("#saveStatus", has_text="Session unavailable").wait_for(timeout=3000)
        # Finish the intercepted request after the workbook has given up on it.
        status.abort()
        page.unroute("**/status")
        with page.expect_response(page.url + "status"):
            page.clock.fast_forward(2501)
        page.locator("#saveStatus", has_text="Saved to your private workbook").wait_for()
        self.assertEqual(self.read(self.book), "My first step was")


if __name__ == "__main__":
    unittest.main()
