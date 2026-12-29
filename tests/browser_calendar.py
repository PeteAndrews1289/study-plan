"""Exercise the opt-in calendar download in a local workbook."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render


class CalendarBrowserTest(unittest.TestCase):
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
        self.book = Path(temp.name) / "course.html"
        self.page = self.browser.new_page(viewport={"width": 375, "height": 844},
                                          timezone_id="America/Los_Angeles")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3000)
        self.page.clock.set_fixed_time(datetime(2026, 5, 6, 21, 14, tzinfo=timezone.utc))
        self.errors, self.requests, self.downloads = [], [], []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda req: self.requests.append(req.url))
        self.page.on("download", self.downloads.append)
        self.open_course("ratios")
        self.panel = self.page.locator("#calendarPanel")
        self.rows = self.panel.locator(".calendar-row")
        self.preview = self.panel.locator("#calendarPreview")
        self.review = self.button("Review events")
        self.download = self.button("Download .ics")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertFalse([url for url in self.requests if url.startswith(("https:", "http:"))])
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def open_course(self, name):
        course = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        self.book.write_text(render(course), encoding="utf-8")
        self.page.goto(self.book.as_uri())

    def show_calendar(self):
        self.page.locator("#plan").click()
        self.assertTrue(self.panel.is_visible())
        self.assertFalse(self.rows.first.is_visible())
        self.panel.locator("summary").click()

    def schedule(self, n, date, time):
        self.rows.nth(n).locator('input[type="date"]').fill(date)
        self.rows.nth(n).locator('input[type="time"]').fill(time)

    def export(self):
        with self.page.expect_download() as event:
            self.download.click()
        self.assertEqual(event.value.suggested_filename, "study-sessions.private.ics")
        data = event.value.path().read_bytes()
        self.assertTrue(data.startswith(b"BEGIN:VCALENDAR\r\n"))
        self.assertTrue(data.endswith(b"END:VCALENDAR\r\n"))
        for line in data.split(b"\r\n"):
            self.assertLessEqual(len(line), 75)
            self.assertNotIn(b"\n", line)
            self.assertNotIn(b"\r", line)
        return data.decode("utf-8").replace("\r\n ", "").split("\r\n")

    def test_review_then_explicit_download_only_includes_selected_windows(self):
        self.show_calendar()
        self.assertEqual(self.rows.count(), 7)
        self.assertIn("local time", self.panel.inner_text())
        before = self.page.evaluate("JSON.stringify(localStorage)")
        self.schedule(0, "2026-12-31", "23:58")
        self.schedule(2, "2027-01-01", "00:03")
        self.assertTrue(self.download.is_disabled())
        self.review.click()
        self.assertFalse(self.downloads)
        self.assertIn("2026-12-31", self.preview.inner_text())
        self.assertIn("23:58", self.preview.inner_text())
        self.assertIn("5 min", self.preview.inner_text())
        self.assertIn("6 min", self.preview.inner_text())
        self.assertIn("Study session", self.preview.inner_text())
        lines = self.export()
        self.assertEqual(lines.count("BEGIN:VEVENT"), 2)
        self.assertEqual(lines.count("END:VEVENT"), 2)
        self.assertEqual(lines.count("SUMMARY:Study session"), 2)
        self.assertEqual(lines.count("CLASS:PRIVATE"), 2)
        self.assertEqual(lines.count("DTSTAMP:20260506T211400Z"), 2)
        self.assertEqual(len({line for line in lines if line.startswith("UID:")}), 2)
        self.assertIn("DTSTART:20261231T235800", lines)
        self.assertIn("DURATION:PT5M", lines)
        self.assertIn("DTSTART:20270101T000300", lines)
        self.assertIn("DURATION:PT6M", lines)
        self.assertNotIn("fair", "".join(lines).lower())
        self.assertEqual(before, self.page.evaluate("JSON.stringify(localStorage)"))

    def test_incomplete_conflicting_and_edited_times_require_a_fresh_review(self):
        self.show_calendar()
        self.review.click()
        self.assertTrue(self.download.is_disabled())
        self.schedule(0, "2027-01-01", "23:58")
        self.schedule(1, "2027-01-02", "")
        self.review.click()
        self.assertTrue(self.download.is_disabled())
        self.assertIn("date and time", self.preview.inner_text())
        self.schedule(1, "2027-01-02", "00:02")
        self.review.click()
        self.assertTrue(self.download.is_disabled())
        self.assertIn("overlap", self.preview.inner_text())
        self.schedule(1, "2027-01-02", "00:03")
        self.review.click()
        self.assertTrue(self.download.is_enabled())
        self.schedule(0, "2027-01-03", "07:00")
        self.assertTrue(self.download.is_disabled())
        self.review.click()
        self.assertTrue(self.download.is_disabled())
        self.assertFalse(self.downloads)

    def test_title_is_plain_text_escaped_and_folded_by_utf8_bytes(self):
        self.show_calendar()
        self.schedule(0, "2026-11-01", "08:17")
        self.review.click()
        title = r"Study, practice; \ <i>one</i> " + "🎻音" * 18
        self.panel.locator('input[type=text]').fill(title)
        self.assertTrue(self.download.is_disabled())
        self.review.click()
        self.assertEqual(self.preview.locator("i").count(), 0)
        self.assertIn(title, self.preview.inner_text())
        lines = self.export()
        self.assertIn(r"SUMMARY:Study\, practice\; \\ <i>one</i> " + "🎻音" * 18, lines)
        self.page.reload()
        self.show_calendar()
        self.assertNotIn(title, self.panel.locator('input[type=text]').input_value())
        self.assertEqual(self.rows.first.locator('input[type=date]').input_value(), "")

    def test_revised_window_groups_only_pending_lessons(self):
        self.page.locator("#plan").click()
        self.button("Replan remaining lessons").click()
        self.button("Missed").first.click()
        self.page.locator('.schedule-input input[type=number]').nth(1).fill("15")
        self.button("Apply schedule").click()
        self.page.locator("#lesson").click()
        self.button("Skip the explanation").click()
        self.page.fill(".panel input", "49")
        self.show_calendar()
        self.assertEqual(self.rows.count(), 6)
        self.assertIn("Day 2", self.rows.first.inner_text())
        self.assertIn("11 min", self.rows.first.inner_text())
        self.assertIn("in progress", self.rows.first.inner_text())
        self.page.locator("#lesson").click()
        self.button("Check answer").click()
        self.page.get_by_role("button", name="Continue").click()
        self.page.fill(".panel textarea", "Private reasoning about wristbands")
        self.button("Compare my reasoning").click()
        self.button("I can explain it").click()
        self.show_calendar()
        self.assertIn("6 min", self.rows.first.inner_text())
        self.schedule(0, "2027-01-02", "09:00")
        self.review.click()
        lines = self.export()
        self.assertIn("DURATION:PT6M", lines)
        self.assertNotIn("wristbands", "".join(lines).lower())
        self.assertNotIn("Day 2", "".join(lines))

    def test_revised_dates_prefill_but_only_selected_events_must_fit_by_deadline(self):
        self.page.evaluate("""() => {
            sessionState().schedule = {
                version: 1, fromLesson: 1, deadline: '2027-01-02',
                windows: [
                    {label: 'Morning', date: '2027-01-01', minutes: 35},
                    {label: 'Evening', date: '2027-01-02', minutes: 6}
                ],
                slots: [0, 0, 0, 0, 0, 0, 1]
            };
        }""")
        self.show_calendar()
        self.assertEqual(self.rows.last.locator('input[type=date]').input_value(), "2027-01-02")
        self.rows.last.locator('input[type=time]').fill("23:55")
        self.review.click()
        self.assertTrue(self.download.is_disabled())
        self.assertIn("deadline", self.preview.inner_text())
        self.rows.last.locator('input[type=time]').fill("23:54")
        self.review.click()
        lines = self.export()
        self.assertIn("DTSTART:20270102T235400", lines)
        self.assertEqual(lines.count("BEGIN:VEVENT"), 1)

    def test_weekday_labels_are_distinct_and_print_omits_the_form(self):
        self.open_course("python-with-ai")
        self.show_calendar()
        self.assertEqual(self.rows.count(), 15)
        self.assertIn("Week 1 · Mon", self.rows.first.inner_text())
        self.assertIn("Week 2 · Mon", self.rows.nth(5).inner_text())
        self.page.emulate_media(media="print")
        self.assertFalse(self.panel.is_visible())


if __name__ == "__main__":
    unittest.main()
