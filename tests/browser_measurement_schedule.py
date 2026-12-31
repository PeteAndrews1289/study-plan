"""Replan a measured lesson locally without asking a tutor to rewrite the checks."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import RECIPES, attempt, learner
from revise_workbook import read_saved
from tutor_review import evidence
from tutor_server import WorkbookServer, _render


def measured_book(shorter):
    work = [(attempt("180"), "Tripled"), (attempt("12"), "Scaled")]
    _, course, progress, *_ = learner("Pat", RECIPES, work, None, "")
    progress.update(current=0)
    progress["paths"][0]["log"][1] = None
    path = course["paths"][0]
    unit = path["lessons"][1]
    check, reflection = unit["steps"]
    trace = dict(kind="trace", minutes=1, label="Study", title="A smaller batch",
                 prompt="Read each quantity.", lines=[["12 g for 4", "Divide by 4.", "3 g each"]])
    after = dict(check, prompt="Three rolls need 9 grams. How much for five?", answers=["15"],
                 success="Five rolls need 5 × 3 g.", hint="Find grams per roll.")
    unit["steps"] = [dict(check, minutes=1, measure="before"), trace,
                     dict(after, minutes=1, measure="after"), reflection]
    if shorter:
        unit["steps"].insert(3, dict(trace, prompt="Compare two scaling methods."))
        unit["flex"] = dict(steps=[4], activity="Scale two recipes.", tradeoff="Skip the extra comparison.")
        path["groups"][0]["sessions"][1][1:3] = [6, 6]
        course["limit"] += 1
    return _render(course, progress)


class MeasurementScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = api.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = Path(folder.name) / "schedule.html"
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)

    def open_schedule(self):
        self.page.get_by_text("Less time for the next lesson?", exact=True).click()
        self.page.get_by_role("button", name="Replan remaining lessons").click()
        self.page.get_by_label("Minutes for window 1").fill("5")

    def test_connected_shorter_option_preserves_the_comparison_and_review_boundary(self):
        self.book.write_text(measured_book(True), encoding="utf-8")
        requests = []
        server = WorkbookServer(self.book, requests.append, provider="Demo reviewer")
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.page.goto(server.origin + server.route)
        self.page.locator("#reviewButton:enabled").wait_for()
        self.assertEqual(self.page.locator("#reviewConsent").get_attribute("data-adapting"), "false")
        self.assertEqual(self.page.locator(".nextMinutes").count(), 0)
        self.open_schedule()
        self.assertIn("Skip the extra comparison.", self.page.inner_text("#schedulePreview"))
        self.page.get_by_role("button", name="Apply schedule").click()
        self.page.locator("#saveStatus", has_text="Saved to your private workbook").wait_for()
        course, progress = read_saved(self.book.read_text(encoding="utf-8"))
        self.assertEqual(progress["paths"][0]["scope"]["deferred"], [2])
        info = evidence(course, progress)
        self.assertTrue(info["nextMeasurement"])
        self.assertNotIn("nextLesson", info)
        self.assertNotIn("replan", info)
        self.assertEqual(info["availableNextMinutes"], 5)
        self.assertEqual(requests, [])

    def test_offline_fixed_pair_can_move_but_cannot_be_cut(self):
        self.book.write_text(measured_book(False), encoding="utf-8")
        self.page.goto(self.book.as_uri())
        self.open_schedule()
        self.assertEqual(self.page.locator(".scope-choice").count(), 0)
        self.assertTrue(self.page.get_by_role("button", name="Apply schedule").is_enabled())
        self.page.get_by_label("Minutes for window 1").fill("4")
        self.assertTrue(self.page.get_by_role("button", name="Apply schedule").is_disabled())
