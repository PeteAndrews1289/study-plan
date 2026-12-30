"""A damaged, nonempty file must never look like a new course."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import sync_playwright

from test_upgrade import legacy
from tutor_server import _render, MARKER


class EmbeddedRecoveryTests(unittest.TestCase):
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
        self.book = Path(temp.name) / "damaged.private.html"
        self.data = legacy()
        self.original = _render(self.data["course"], self.data["progress"])

    def test_unknown_or_damaged_seed_never_starts_fresh(self):
        progress = self.data["progress"]
        cases = {
            "future format": dict(progress, format=99),
            "other edition": dict(progress, version=99),
            "other course": dict(progress, id="unrelated"),
            "no paths": dict(progress, paths=[]),
            "null revision": dict(progress, revision=None),
            "damaged path": dict(progress, paths=[None]),
            "wrong revision": dict(progress, revision="0"),
            "negative revision": dict(progress, revision=-1),
            "malformed JSON": None,
        }
        for name, item in cases.items():
            with self.subTest(name=name):
                data = json.dumps(item) if item is not None else "{unfinished"
                start, end = self.original.split(MARKER, 1)
                source = start + MARKER + data + "</script>" + end.split("</script>", 1)[1]
                self.book.write_bytes(source.encode("utf-8"))
                page = self.browser.new_page(offline=True, viewport={"width": 375, "height": 812})
                try:
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto(self.book.as_uri())
                    warning = page.locator('#saveAlert:visible, [role="alert"]:visible').first
                    self.assertTrue(warning.is_visible(), "Show a recovery message")
                    self.assertRegex(warning.inner_text().lower(), r"copy|recover|backup")
                    self.assertEqual(page.evaluate("localStorage.length"), 0)
                    for selector in ("#lesson", "#backup"):
                        control = page.locator(selector)
                        self.assertTrue(control.is_hidden() or control.is_disabled(), selector)
                    self.assertFalse(errors)
                    self.assertEqual(self.book.read_bytes(), source.encode("utf-8"))
                finally:
                    page.close()

    def test_new_book_and_valid_saved_draft_still_open(self):
        legacy_copy = deepcopy(self.data["progress"])
        del legacy_copy["revision"]
        for item in (None, self.data["progress"], legacy_copy):
            with self.subTest(fresh=item is None):
                self.book.write_bytes(_render(self.data["course"], item).encode("utf-8"))
                page = self.browser.new_page(offline=True)
                try:
                    page.goto(self.book.as_uri())
                    self.assertTrue(page.locator("#saveAlert").is_hidden())
                    self.assertTrue(page.locator("#lesson").is_enabled())
                    if item is not None:
                        self.assertEqual(page.locator(".panel textarea").first.input_value(), "My first step was")
                finally:
                    page.close()


if __name__ == "__main__":
    unittest.main()
