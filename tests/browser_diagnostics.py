"""Optional browser tests. Use Playwright with Chromium, or set CHROMIUM_PATH."""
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
from revise_workbook import read_saved, report
from test_diagnostics import catalog_course
from tutor_review import evidence, revised_page
from tutor_server import WorkbookServer, initialize


class OpeningTest(unittest.TestCase):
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
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def start(self, name):
        self.page.goto((ROOT / "examples" / (name + ".html")).as_uri())
        self.page.locator("#lesson").click()

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def save_copy(self, review=False):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        download.value.save_as(self.copy)
        book = read_saved(self.copy.read_text(encoding="utf-8"))
        return evidence(*book) if review else report(*book)

    def statuses(self):
        self.page.locator("#history").click()
        return self.page.locator(".objectives .status").all_text_contents()

    def test_unaided_second_check_export_finish_and_tutor(self):
        p = self.page
        self.start("market")
        p.fill(".probe input", "80")
        self.click("Check my answer")
        p.locator(".choice").nth(1).click()
        p.reload()
        self.assertEqual(p.locator(".choice[aria-pressed=true]").inner_text()[-4:], "Rosa")
        self.assertIsNone(self.save_copy()["history"][0]["diagnostic"]["route"])
        self.click("Check my answer")
        first = p.inner_text("h1")
        self.assertEqual(self.save_copy()["history"][0]["diagnostic"]["route"], "challenge")
        p.goto(self.copy.as_uri())
        self.assertEqual(p.inner_text("h1"), first)
        while p.get_by_role("button", name="Next step").count():
            self.click("Next step")
        self.click("Continue")
        p.fill(".panel input", "50")
        self.click("Check answer")
        self.click("Continue")
        for _ in range(2):
            p.locator(".choice").nth(2).click()
            self.click("Check my answer")
            self.click("Continue")
        p.fill(".panel textarea", "I compared the price of one piece from each stall.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        info = self.save_copy(review=True)
        self.assertEqual(info["submittedLesson"]["steps"][0]["title"], first)
        self.assertEqual(self.statuses(), ["On your own", "On your own", "Still to check", "Outside this plan"])
        # Use a local draft, never a model. The tutor can change exercise names.
        reply = dict(number=1, basis=info["basis"], mode="advance",
                     feedback=dict(observed="You compared both.", focus="Explain.", plan="Apply.", verify="Show both."),
                     skills=[dict(objectiveId="one-piece", status="independent",
                                  evidence="You got 50 cents.", probe="Work backwards.")],
                     next=dict(lesson=info["nextLesson"], summary=["Explain", "Tell a friend.", "Check both."]))
        revised = revised_page(self.copy.read_text(encoding="utf-8"), reply)
        self.copy.write_text(revised, encoding="utf-8")
        p.reload()
        self.assertEqual(self.statuses()[0], "On your own")
        p.locator(".objectives > details > summary").first.click()
        self.assertIn("You got 50 cents.", p.inner_text(".objectives"))
        self.click("Start lesson 2")
        self.assertIn("Apply.", p.inner_text(".panel"))
        self.click("Continue")
        self.click("Next step")
        self.click("Continue")
        p.locator(".choice").nth(2).click()
        self.click("Check my answer")
        self.click("Continue")
        p.fill(".panel textarea", "Luis charges 45 cents per lemon and Ava charges 47.")
        self.assertFalse(p.locator(".checklist").is_visible())
        p.locator("summary").filter(has_text="Compare with the criteria").click()
        for box in p.locator(".checklist input").all():
            box.check()
        self.click("Record my self-check")
        p.fill(".panel textarea", "The smaller bag costs less in total.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        self.assertEqual(self.statuses(), ["On your own", "On your own", "Self-reported", "Outside this plan"])
        final = self.save_copy()["history"][1]["checks"][-1]
        self.assertIn("45 cents", final["beforeCriteria"])

    def test_numeric_minus_is_normalized_on_submission_and_survives_export(self):
        course = catalog_course()
        diagnostic = course["paths"][0]["lessons"][0]["diagnostic"]
        diagnostic["probes"][0].update(match="number", answers=["-1/2"])
        diagnostic["challenge"]["steps"][0].update(match="number", answers=["-2"])
        self.copy.write_text(render(course), encoding="utf-8")
        p = self.page
        p.goto(self.copy.as_uri())
        p.locator("#lesson").click()
        p.fill(".probe input", "−.5")
        self.click("Check my answer")
        p.locator(".probe .choice").nth(1).click()
        self.click("Check my answer")
        p.fill(".panel input", "4/−2")
        self.click("Check answer")
        row = self.save_copy()["history"][0]
        self.assertEqual(row["diagnostic"]["probes"][0]["response"], "-.5")
        self.assertEqual(row["checks"][0]["attempts"], ["4/-2"])
        self.assertEqual(row["checks"][0]["status"], "independent")
        p.reload()
        self.assertTrue(p.get_by_role("button", name="Continue").first.is_visible())

    def test_unfamiliar_course_without_subject_and_repeated_labels(self):
        self.copy.write_text(render(catalog_course()), encoding="utf-8")
        p = self.page
        p.goto(self.copy.as_uri())
        p.locator("#lesson").click()
        p.fill(".probe input", "B")
        self.click("Confident")
        p.locator(".probe input").press("Enter")
        self.assertIn("You felt sure", p.inner_text(".start-note"))
        self.assertIn("Check the letter", p.inner_text(".start-note"))
        self.assertEqual(self.statuses(), ["Check again", "Outside this plan"])
        self.assertEqual(p.locator(".objectives > details > summary").count(), 2)
        p.locator(".objectives > details > summary").first.click()
        self.assertIn("Objective sources", p.inner_text(".objectives"))

    def test_objective_scope_follows_probes_and_only_their_own_prerequisites(self):
        course = catalog_course()
        _, alternate = course["objectives"]
        def goal(key, *parents):
            result = dict(id=key, area="Library", label=key, criterion="Check " + key)
            if parents:
                result["prerequisites"] = list(parents)
            return result

        alternate["prerequisites"] = ["code"]
        course["objectives"].extend([goal("code", "index"), goal("index"),
                                     goal("other", "unrelated"), goal("unrelated")])
        unit = course["paths"][0]["lessons"][0]
        unit["diagnostic"]["probes"][1]["objectiveId"] = alternate["id"]
        self.copy.write_text(render(course), encoding="utf-8")
        self.page.goto(self.copy.as_uri())
        self.assertEqual(self.statuses(), ["Still to check"] * 4 + ["Outside this plan"] * 2)
        self.page.locator("#plan").click()
        self.page.locator("summary").filter(has_text="Learning objectives").click()
        self.assertEqual(self.page.get_by_text("(outside this plan)").count(), 2)
        self.assertEqual(self.page.get_by_text("(prerequisite)").count(), 2)
        self.assertTrue(self.page.evaluate("log().every(item => item === null)"))

    def test_hint_keeps_correct_answer_distinct_from_unaided(self):
        self.start("market")
        self.click("Hint")
        self.page.fill(".probe input", "80")
        self.page.reload()
        self.click("Check my answer")
        diag = self.save_copy()["history"][0]["diagnostic"]
        self.assertEqual(diag["route"], "practice")
        self.assertEqual(len(diag["probes"]), 1)
        self.assertEqual(self.statuses(), ["With help"] + ["Still to check"] * 2 + ["Outside this plan"])

    def test_guess_with_right_answer_still_needs_confirmation(self):
        self.start("market")
        self.page.fill(".probe input", "80")
        self.click("Guessing")
        self.click("Check my answer")
        self.assertEqual(self.save_copy()["history"][0]["diagnostic"]["route"], "practice")
        self.assertEqual(self.statuses()[0], "Check again")

    def test_skipping_followup_keeps_first_check_only(self):
        self.start("market")
        self.page.fill(".probe input", "80")
        self.click("Check my answer")
        self.click("Skip this check")
        self.assertEqual(self.save_copy()["history"][0]["diagnostic"]["route"], "guided")
        self.assertEqual(self.statuses(), ["On your own"] + ["Still to check"] * 2 + ["Outside this plan"])

    def test_new_learner_and_viewed_solution(self):
        self.start("market")
        self.click("I’m new to this")
        self.assertEqual(self.statuses(), ["Still to check"] * 3 + ["Outside this plan"])
        self.page.locator("#lesson").click()
        while self.page.get_by_role("button", name="Next step").count():
            self.click("Next step")
        self.click("Continue")
        self.click("Hint")
        self.click("Show a solution")
        self.assertEqual(self.statuses()[0], "Solution viewed")

    def test_spoken_work_on_connected_server(self):
        initialize(self.copy, ROOT / "examples/storytelling.json")
        server = WorkbookServer(self.copy)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        p = self.page
        p.set_viewport_size({"width": 1200, "height": 840})
        p.goto(server.origin + server.route)
        p.locator("#lesson").click()
        p.fill(".probe textarea", "I went back for my ticket.")
        self.click("Confident")
        self.click("Compare with criteria")
        p.locator(".checklist input").first.check()
        p.locator("#saveStatus").filter(has_text="Saved to").wait_for()
        p.reload()
        self.assertTrue(p.locator(".checklist input").first.is_checked())
        self.assertTrue(p.locator(".probe textarea").is_disabled())
        for box in p.locator(".checklist input").all():
            box.check()
        self.click("Record my self-check")
        p.locator("#saveStatus").filter(has_text="Saved to").wait_for()
        p.reload()
        info = report(*read_saved(self.copy.read_text(encoding="utf-8")))
        diag = info["history"][0]["diagnostic"]
        self.assertEqual(diag["route"], "practice")
        self.assertEqual(diag["probes"][0]["response"], "I went back for my ticket.")
        self.assertEqual(diag["probes"][0]["status"], "reported")
        self.assertEqual(self.statuses(), ["Self-reported", "Outside this plan"])


if __name__ == "__main__":
    unittest.main()
