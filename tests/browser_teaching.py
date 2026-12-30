"""Optional browser tests. Use Playwright with Chromium, or set CHROMIUM_PATH."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from revise_workbook import read_saved, report
from review_protocol import decode_response
from learner_cases import cases
import test_teaching_review
from tutor_review import revised_page
from tutor_server import WorkbookServer, _render


class TeachingBrowserTest(unittest.TestCase):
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

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

    def start(self, name):
        self.page.goto((ROOT / "examples" / (name + ".html")).as_uri())
        self.page.locator("#lesson").click()

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def export(self):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        text = download.value.path().read_text(encoding="utf-8")
        self.copy.write_text(text, encoding="utf-8")
        course, progress = read_saved(text)
        info = report(course, progress)
        self.assertEqual(self.page.evaluate("teachingHistory()"), info["teachingHistory"])
        self.assertEqual(self.page.evaluate("nextTeaching()"), info.get("teachingPlan"))
        return info

    def finish(self, answer, miss=False):
        p = self.page
        if miss:
            p.fill(".panel input", "111")
            self.click("Check answer")
        p.fill(".panel input", answer)
        self.click("Check answer")
        self.click("Continue")
        p.fill(".panel textarea", "I found the rate for one and checked the new total.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        return self.export()

    def next_session(self):
        self.page.locator("#lesson").click()
        self.click("Continue")

    def four_sessions(self):
        p = self.page
        self.start("ratios")
        for i, answer in enumerate(("49", "40", "27", "54")):
            if i:
                self.next_session()
            expected = "Worked example" if i % 2 == 0 else "Visual explanation"
            self.assertEqual(p.inner_text(".teach-recommend h2"), expected)
            self.assertEqual(p.locator(".panel input").count(), 0)
            self.click("Show me")
            self.assertEqual(p.locator("pre.teach-example").count(), i % 2)
            self.click("Try it on my own")
            self.assertEqual(p.locator(".teach-example").count(), 0)
            info = self.finish(answer, miss=i % 2 == 0)
        return info

    def test_explore_compare_then_switch_on_a_setback(self):
        p = self.page
        info = self.four_sessions()
        plan = info["teachingPlan"]
        self.assertEqual((plan["method"], plan["reason"]), ("visual", "promising"))
        self.assertEqual(plan["stats"], [dict(method="worked", independent=0, attempts=2),
                                         dict(method="visual", independent=2, attempts=2)])
        self.click("Try another approach")
        self.assertEqual(self.export()["teachingPlan"]["reason"], "change")
        self.assertIn("Worked example", p.inner_text(".teach-preview"))
        self.click("Try another approach")
        self.assertEqual(self.export()["teachingPlan"], plan)
        p.locator("#history").click()
        p.locator(".teaching-progress > summary").click()
        self.assertIn("2 of 2", p.inner_text(".teaching-progress"))
        self.assertIn("0 of 2", p.inner_text(".teaching-progress"))
        p.get_by_text("Inspect 4 attempts", exact=True).click()
        self.assertIn("First answer · 111", p.inner_text(".teaching-progress"))
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
        self.next_session()
        self.assertIn("strongest record", p.inner_text(".teach-recommend"))
        self.click("Show me")
        self.click("Try it on my own")
        info = self.finish("45", miss=True)
        self.assertEqual(info["teachingPlan"]["reason"], "switch")
        self.assertEqual(info["teachingPlan"]["method"], "worked")
        self.assertEqual(info["teachingHistory"][-1]["outcome"], "miss")

    def test_skip_multiple_methods_and_hints_stay_out_of_first_try_totals(self):
        p = self.page
        self.start("ratios")
        self.click("Skip the explanation")
        info = self.finish("49")
        self.assertEqual(info["teachingHistory"][0]["outcome"], "skipped")
        self.next_session()
        self.click("Show me")
        p.get_by_text("Need another explanation?", exact=True).click()
        self.click("Visual explanation")
        self.click("Try it on my own")
        info = self.finish("40")
        self.assertEqual(info["teachingHistory"][-1]["outcome"], "mixed")
        self.next_session()
        self.click("Show me")
        self.click("Try it on my own")
        self.click("Hint")
        info = self.finish("27")
        self.assertEqual(info["teachingHistory"][-1]["outcome"], "supported")
        self.assertEqual([item["attempts"] for item in info["teachingPlan"]["stats"]], [0, 0])

    def test_preference_reload_backup_and_reset_preserve_actual_work(self):
        p = self.page
        self.start("ratios")
        p.locator("#history").click()
        self.click("Learner profile")
        p.locator(".teach-pref").select_option("visual")
        p.reload()
        self.assertEqual(p.locator(".teach-pref").input_value(), "visual")
        p.locator("#lesson").click()
        self.assertEqual(p.inner_text(".teach-recommend h2"), "Visual explanation")
        self.click("Worked example")
        self.export()
        p.goto(self.copy.as_uri())
        self.assertEqual(p.inner_text(".teach-heading"), "Worked example")
        self.click("Try it on my own")
        info = self.finish("49")
        self.assertEqual(info["teachingHistory"][0]["method"], "worked")
        self.assertEqual(info["teachingPlan"]["reason"], "preference")
        self.click("Helpful")
        self.assertEqual(self.export()["teachingHistory"][0]["feedback"], "helpful")
        self.click("Learner profile")
        p.locator(".profile-controls summary").click()
        p.once("dialog", lambda prompt: prompt.accept())
        self.click("Reset profile")
        reset = self.export()
        self.assertNotIn("teachingPreferences", reset)
        self.assertEqual(reset["teachingHistory"], [])
        self.assertEqual(reset["teachingPlan"]["reason"], "start")
        self.assertEqual(reset["history"], info["history"])

    def test_performance_feedback_can_guide_practice_without_becoming_a_grade(self):
        _, course, progress, _, _ = next(item for item in cases() if item[0] == "Nia")
        teaching = dict(minutes=1, level="core", options=[
            dict(method="contrast", title="Compare endings", explanation="Which explains the cause?",
                 example="I ran. I caught the bus. / I ran because the bus was leaving."),
            dict(method="experiment", title="Try two tellings", explanation="Take out the reason. What changes?",
                 example="Retell a missed connection with and without a reason for the change.")])
        for unit in course["paths"][0]["lessons"]:
            unit["steps"][0]["teaching"] = teaching
        progress["paths"][0]["log"][0]["attempts"][0]["teaching"] = dict(seen=["contrast"], done=True)
        self.copy.write_text(_render(course, progress), encoding="utf-8")
        self.page.goto(self.copy.as_uri())
        self.click("Helpful")
        info = self.export()
        self.assertEqual(info["teachingPlan"]["reason"], "helpful")
        self.assertEqual(info["teachingPlan"]["method"], "contrast")
        self.assertTrue(all(s["attempts"] == 0 for s in info["teachingPlan"]["stats"]))
        self.assertEqual(info["history"][0]["checks"][0]["status"], "reported")
        self.click("Try another approach")
        self.next_session()
        self.assertEqual(self.page.inner_text(".teach-recommend h2"), "Experiment")

    def test_unscored_rehearsals_rotate_across_all_three_approaches(self):
        self.start("ratios")
        methods = self.page.evaluate("""() => {
          const task={kind:'practice',objectiveId:'scale',minutes:3,
            teaching:{minutes:1,level:'core',options:['worked','visual','contrast'].map(method=>({method}))}};
          const events=[];
          for(let i=0;i<6;i++){
            const {method,stats}=recommendTeaching(task,1,events);
            if(stats.some(row=>row.attempts))throw Error('Credited a self-report');
            events.push({...teachingContext(task),method,outcome:'reported'});
          }
          return events.map(row=>row.method);
        }""")
        self.assertEqual(methods, ["worked", "visual", "contrast"] * 2)

    def test_review_button_and_resume_preserve_suggestion_and_actual_choice_separately(self):
        sample = test_teaching_review.TeachingReviewTests()
        sample.setUp()
        self.copy.write_text(sample.page(), encoding="utf-8")
        requests = []

        def reviewer(info):
            requests.append(info)
            return decode_response(info, json.dumps(sample.draft))

        server = WorkbookServer(self.copy, reviewer, provider="Example reviewer")
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        p = self.page
        p.goto(server.origin + server.route)
        self.assertFalse(requests)
        self.click("Review my work")
        p.get_by_text("Tutor feedback", exact=False).first.wait_for(timeout=12000)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["teachingPlan"]["method"], "visual")
        self.assertNotIn(sample.protected["prompt"], json.dumps(requests[0]))
        self.next_session()
        self.assertEqual(p.inner_text(".teach-recommend h2"), "Visual explanation")
        self.click("Worked example")
        self.click("Try it on my own")
        p.locator("#saveStatus", has_text="Saved to your private workbook").wait_for()
        # A second tab loads only what the connected workbook persisted.
        other = self.browser.new_page()
        self.addCleanup(other.close)
        other.goto(server.origin + server.route)
        self.assertIn(sample.protected["prompt"], other.inner_text(".panel", timeout=5000))
        course, progress = read_saved(self.copy.read_text(encoding="utf-8"))
        saved = progress["paths"][0]["log"][1]["attempts"][1]["teaching"]
        self.assertEqual(saved, dict(seen=["worked"], done=True))
        self.assertEqual(course["paths"][0]["lessons"][0]["tutor"]["teaching"]["method"], "visual")
        self.assertEqual(len(requests), 1)

    def test_reviewer_preserves_the_fresh_question_and_the_learner_can_override(self):
        sample = test_teaching_review.TeachingReviewTests()
        sample.setUp()
        reply = decode_response(sample.info(), json.dumps(sample.draft))
        self.copy.write_text(revised_page(sample.page(), reply), encoding="utf-8")
        self.page.goto(self.copy.as_uri())
        self.next_session()
        self.assertEqual(self.page.inner_text(".teach-recommend h2"), "Visual explanation")
        self.click("Worked example")
        self.assertEqual(self.page.locator(".panel input").count(), 0)
        self.click("Try it on my own")
        self.assertIn(sample.protected["prompt"], self.page.inner_text(".panel"))
        info = self.finish("12")
        self.assertEqual(info["teachingHistory"][-1]["method"], "worked")
        self.assertEqual(len(info["teachingHistory"]), 2)


if __name__ == "__main__":
    unittest.main()
