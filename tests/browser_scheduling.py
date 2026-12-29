"""Optional browser tests. Use Playwright with Chromium, or set CHROMIUM_PATH."""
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
from revise_workbook import read_saved
from scheduling import preview_schedule


class SchedulingBrowserTest(unittest.TestCase):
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
        self.copy = Path(temp.name) / "snapshot.private.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.open_course("ratios")
        self.rows = self.page.locator("#scheduleEditor .schedule-input")
        self.dates = self.page.locator(".day .minute")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def open_course(self, name):
        source = self.copy.parent / (name + ".html")
        self.course = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        source.write_text(render(self.course), encoding="utf-8")
        self.page.goto(source.as_uri())

    def edit(self):
        self.page.locator("#plan").click()
        self.button("Replan remaining lessons").click()
        self.assertTrue(self.page.locator("#scheduleEditor").is_visible())

    def export(self, *, portable=False):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        text = download.value.path().read_text(encoding="utf-8")
        if portable:
            self.copy.write_text(text, encoding="utf-8")
        course, progress = read_saved(text)
        self.assertEqual(course, self.course)
        return progress["paths"][progress["active"]]

    def minutes(self, row, value):
        self.rows.nth(row).locator('input[type="number"]').fill(str(value))

    def preview(self, state):
        windows = self.rows.evaluate_all("""rows => rows.map(row => ({
            label: row.querySelector('input[type=text]').value,
            minutes: row.querySelector('input[type=number]').valueAsNumber
        }))""")
        expected = preview_schedule(self.course["paths"][0], state, self.course["limit"], windows)
        self.assertEqual(self.page.evaluate("windows => previewSchedule(windows)", windows), expected)
        self.assertEqual(self.button("Apply schedule").is_enabled(), expected["feasible"])
        self.assertTrue(self.page.inner_text("#schedulePreview").strip())
        return expected

    def test_shorter_scope_is_optional_portable_and_uses_the_same_workbook(self):
        self.open_course("spanish")
        self.edit()
        before = self.export()
        self.minutes(0, 9)
        self.assertIn("model conversation", self.page.inner_text("#schedulePreview"))
        select = self.page.locator(".scope-choice select")
        select.select_option("keep")
        self.assertTrue(self.button("Apply schedule").is_disabled())
        select.select_option("auto")
        self.assertEqual(self.export(), before)
        self.button("Cancel").click()
        self.assertEqual(self.export(), before)
        self.edit()
        self.minutes(0, 9)
        self.button("Apply schedule").click()
        after = self.export(portable=True)
        self.assertEqual(after["scope"], {"version": 1, "deferred": [1]})
        self.assertEqual(before["log"], after["log"])
        self.assertIn("model conversation", self.page.inner_text("#scheduleSummary"))
        self.assertEqual(self.page.evaluate("calendarWindows().map(w=>w.minutes)"), [9, 12])
        self.page.reload()
        self.assertEqual(self.export(), after)
        self.edit()
        self.minutes(0, 12)
        self.button("Apply schedule").click()
        self.assertNotIn("scope", self.export())
        self.page.goto(self.copy.as_uri())
        self.page.locator("#brief").click()
        preview = self.page.locator(".hero-start")
        self.assertIn("9 min", preview.locator(".row").inner_text().lower())
        self.assertIn(self.course["paths"][0]["lessons"][0]["flex"]["activity"], preview.inner_text())
        self.assertIn(after["schedule"]["windows"][0]["label"], preview.inner_text())
        preview.get_by_role("button", name="Start lesson 1").click()
        self.assertIn("Shorter lesson", self.page.inner_text(".panel"))
        self.assertEqual(self.page.evaluate("stepsFor(0).map(t=>t.kind)"), ["answer", "practice", "reflect"])
        self.edit()
        self.assertEqual(self.page.locator(".scope-choice").count(), 0)
        self.assertIn("9 reserved", self.page.inner_text("#schedulePreview"))
        self.button("Apply schedule").click()
        started = self.export(portable=True)
        self.assertTrue(started["log"][0]["shortened"])
        self.assertEqual(len(started["log"][0]["attempts"]), 3)
        self.page.reload()
        self.assertEqual(self.export(), started)

    def test_deadline_and_optional_scope_fit_together(self):
        self.open_course("spanish")
        self.edit()
        self.page.fill("#scheduleDeadline", "2028-02-29")
        self.assertTrue(self.button("Apply schedule").is_disabled())
        dates = self.rows.locator('input[type="date"]')
        dates.first.fill("2028-02-29")
        dates.last.fill("2028-03-01")
        self.assertTrue(self.button("Apply schedule").is_disabled())
        dates.last.fill("2028-02-28")
        self.assertTrue(self.button("Apply schedule").is_disabled())
        dates.last.fill("2028-02-29")
        self.minutes(0, 9)
        self.minutes(1, 11)
        self.assertTrue(self.button("Apply schedule").is_disabled())
        self.assertIn("final", self.page.inner_text("#schedulePreview").lower())
        self.minutes(1, 12)
        self.button("Apply schedule").click()
        after = self.export()
        self.assertEqual(after["schedule"]["deadline"], "2028-02-29")
        self.assertIn("2028-02-29", self.page.inner_text("#scheduleSummary"))
        self.assertEqual(self.page.locator('#calendarPanel input[type="date"]').first.input_value(), "2028-02-29")
        self.edit()
        self.assertEqual(dates.first.input_value(), "2028-02-29")
        self.page.fill("#scheduleDeadline", "")
        self.button("Apply schedule").click()
        saved = self.export()["schedule"]
        self.assertNotIn("deadline", saved)
        self.assertNotIn("date", saved["windows"][0])

    def test_earlier_deadline_removes_late_windows_only_on_request(self):
        self.open_course("spanish")
        self.edit()
        self.page.fill("#scheduleDeadline", "2028-04-20")
        dates = self.rows.locator('input[type="date"]')
        dates.first.fill("2028-04-19")
        dates.last.fill("2028-04-20")
        self.button("Apply schedule").click()
        original = self.export()
        self.edit()
        self.page.fill("#scheduleDeadline", "2028-04-19")
        self.button("Exclude later windows").click()
        self.assertIn("9 min short", self.page.inner_text("#schedulePreview"))
        self.assertTrue(self.button("Apply schedule").is_disabled())
        self.assertEqual(self.export(), original)
        self.minutes(0, 21)
        self.button("Apply schedule").click()
        self.page.locator("#lesson").click()
        self.edit()
        self.button("Apply schedule").click()
        after = self.export()
        self.assertEqual(after["log"][0]["scheduledDate"], "2028-04-19")
        self.assertEqual(after["schedule"]["fromLesson"], 2)
        self.assertEqual(self.page.evaluate("calendarWindows()[0].date"), "2028-04-19")

    def test_python_week_reclaims_thirty_minutes_without_moving_final_check(self):
        self.open_course("python-with-ai")
        self.edit()
        self.minutes(1, 20)
        self.button("Missed").nth(3).click()
        self.minutes(4, 40)
        self.button("Apply schedule").click()
        state = self.export()
        self.assertEqual(state["scope"]["deferred"], [2, 4, 5])
        self.assertEqual(state["schedule"]["slots"][:5], [0, 1, 2, 4, 4])
        self.assertEqual(self.page.evaluate("sessions(path).at(-1)"),
                         self.course["paths"][0]["groups"][-1]["sessions"][-1])
        self.assertEqual(self.page.evaluate("sum(sessions(path))"), 420)

    def test_hard_six_minute_cap_offers_a_replacement_window_without_extending(self):
        self.course["paths"][0]["maxWindowMinutes"] = 6
        capped = self.copy.parent / "six.html"
        capped.write_text(render(self.course), encoding="utf-8")
        self.page.goto(capped.as_uri())
        self.edit()
        self.button("Missed").first.click()
        self.assertEqual(self.page.locator("#schedulePreview button").count(), 0)
        self.minutes(1, 11)
        self.assertTrue(self.button("Apply schedule").is_disabled())
        self.minutes(1, 6)
        self.button("Add window").click()
        self.minutes(7, 6)
        self.button("Apply schedule").click()
        self.assertEqual(self.export()["schedule"]["slots"], [1, 2, 3, 4, 5, 6, 7])

    def test_missed_day_preview_cancel_and_apply(self):
        self.edit()
        before = self.export()
        self.assertEqual(self.rows.count(), 7)
        self.button("Missed").first.click()
        self.assertFalse(self.preview(before)["feasible"])
        self.minutes(1, 11)
        slots = [1, 1, 2, 3, 4, 5, 6]
        self.assertEqual(self.preview(before)["slots"], slots)
        self.assertEqual(self.export(), before)
        self.button("Cancel").click()
        self.assertTrue(self.page.locator("#scheduleEditor").is_hidden())
        self.assertEqual(self.export(), before)

        self.edit()
        self.assertEqual(self.preview(before)["slots"], list(range(7)))
        self.button("Missed").first.click()
        self.minutes(1, 11)
        self.button("Apply schedule").click()
        self.assertTrue(self.page.locator("#scheduleSummary").is_visible())
        after = self.export()
        self.assertEqual(after["log"], before["log"])
        self.assertEqual(after["schedule"]["slots"], slots)
        self.assertEqual(after["schedule"]["fromLesson"], 1)
        self.page.reload()
        self.assertEqual(self.export(), after)
        self.assertEqual(self.dates.count(), len(slots))
        for date, day in zip(self.dates.all_text_contents(), slots):
            self.assertIn("Day " + str(day + 1), date)

    def test_escaped_labels_survive_a_portable_copy_and_restore(self):
        self.edit()
        original = self.dates.all_text_contents()
        label = 'Friday </script><b id="injected">later</b>'
        self.rows.first.locator('input[type="text"]').fill(label)
        self.assertIn(label, self.page.inner_text("#schedulePreview"))
        self.assertEqual(self.page.locator("#injected").count(), 0)
        self.button("Apply schedule").click()
        applied = self.export(portable=True)
        self.page.goto(self.copy.as_uri())
        self.assertIn(label, self.dates.first.text_content())
        self.assertEqual(self.page.locator("#injected").count(), 0)
        self.page.once("dialog", lambda dialog: dialog.dismiss())
        self.button("Restore original dates").click()
        self.assertEqual(self.export(), applied)
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.button("Restore original dates").click()
        self.page.reload()
        self.assertEqual(self.dates.all_text_contents(), original)
        self.assertNotIn("schedule", self.export())

    def test_repeated_weekdays_across_sections_and_print(self):
        self.open_course("python-with-ai")
        self.edit()
        before = self.export()
        self.assertEqual(self.rows.count(), 15)
        self.assertTrue(self.preview(before)["feasible"])
        # Move Friday's lesson to the next Monday without moving its course section.
        self.rows.nth(4).get_by_role("button", name="Missed").click()
        self.minutes(5, 60)
        self.assertEqual(self.preview(before)["slots"][4:6], [5, 5])
        self.button("Apply schedule").click()
        self.assertIn("Week 2 · Mon", self.dates.last.text_content())
        self.page.locator(".strip button").nth(1).click()
        self.assertIn("Week 2 · Mon", self.dates.first.text_content())
        self.page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        self.assertEqual(self.dates.count(), 15)
        for index in (4, 5):
            self.assertIn("Week 2 · Mon", self.dates.nth(index).text_content())
        self.page.evaluate("window.dispatchEvent(new Event('afterprint'))")
        self.assertEqual(self.dates.count(), 5)
        self.assertEqual(self.export()["log"], before["log"])

    def test_suggested_extension_needs_confirmation_and_skips_missed_days(self):
        self.edit()
        before = self.export()
        self.button("Missed").first.click()
        self.button("Preview 11 min on Day 2").click()
        self.assertEqual(self.preview(before)["slots"], [1, 1, 2, 3, 4, 5, 6])
        self.assertEqual(self.export(), before)
        self.button("Cancel").click()
        self.assertEqual(self.export(), before)

    def test_fragmented_windows_cannot_split_a_lesson(self):
        self.edit()
        before = self.export()
        self.minutes(6, 3)
        self.button("Add window").click()
        self.rows.last.locator('input[type="text"]').fill("Saturday")
        self.minutes(7, 3)
        preview = self.preview(before)
        self.assertEqual(preview["unplaced"], 7)
        self.assertFalse(preview["feasible"])
        self.assertEqual(self.export(), before)
        self.minutes(7, 6)
        self.assertEqual(self.preview(before)["slots"], [0, 1, 2, 3, 4, 5, 7])
        self.minutes(7, 6.5)
        self.assertTrue(self.button("Apply schedule").is_disabled())
        self.minutes(7, 6)
        self.rows.last.locator('input[type="text"]').fill("Day 1")
        self.assertTrue(self.button("Apply schedule").is_disabled())
        self.button("Remove").last.click()
        self.minutes(6, 6)
        self.assertTrue(self.preview(before)["feasible"])

    def test_in_progress_lesson_keeps_its_time_date_and_answer(self):
        self.page.locator("#lesson").click()
        self.button("Skip the explanation").click()
        self.page.fill(".panel input", "49")
        self.edit()
        before = self.export()
        first = self.dates.first.text_content()
        self.assertEqual(self.rows.count(), 6)
        self.button("Missed").first.click()
        self.minutes(1, 12)
        self.assertEqual(self.preview(before)["reserved"], 5)
        self.button("Apply schedule").click()
        after = self.export(portable=True)
        self.assertEqual(after["schedule"]["fromLesson"], 2)
        self.assertEqual(after["log"], before["log"])
        self.assertEqual(self.dates.first.text_content(), first)
        self.page.goto(self.copy.as_uri())
        self.page.locator("#lesson").click()
        self.assertEqual(self.page.input_value(".panel input"), "49")

    def test_shared_window_reserves_started_work_even_after_restore(self):
        self.edit()
        self.button("Missed").first.click()
        self.minutes(1, 11)
        self.button("Apply schedule").click()
        self.page.locator("#lesson").click()
        self.edit()
        started = self.export()
        self.assertEqual(started["log"][0]["scheduledFor"], "Day 2")
        self.assertEqual(self.rows.first.locator('input[type="number"]').input_value(), "6")
        self.assertTrue(self.preview(started)["feasible"])
        self.button("Missed").first.click()
        self.button("Cancel").click()
        self.assertEqual(self.export(), started)
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.button("Restore original dates").click()
        self.assertEqual(self.export()["log"], started["log"])
        self.assertIn("Day 2", self.dates.first.text_content())

    def test_actual_overrun_cannot_be_fixed_by_adding_availability(self):
        self.page.locator("#lesson").click()
        self.button("Skip the explanation").click()
        self.page.fill(".panel input", "49")
        self.button("Check answer").click()
        self.page.get_by_role("button", name="Continue").click()
        self.page.fill(".panel textarea", "Each extra wristband costs seven dollars.")
        self.page.fill("#sessionMinutes", "7")
        self.button("Compare my reasoning").click()
        self.button("I can explain it").click()
        self.edit()
        before = self.export()
        self.minutes(0, 15)
        preview = self.preview(before)
        self.assertEqual(preview["used"], 7)
        self.assertEqual(preview["shortfall"], 2)
        self.assertEqual(self.page.locator("#schedulePreview button").count(), 0)
        self.assertFalse(preview["feasible"])
        self.assertEqual(self.export(), before)


if __name__ == "__main__":
    unittest.main()
