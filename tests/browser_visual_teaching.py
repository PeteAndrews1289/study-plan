"""Real controls, observed transfer and consistency with the offline tutor report."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import sync_playwright

from test_visual_teaching import DEMO, Trial
from build_workbook import render
from revise_workbook import read_saved, report


class AdaptiveVisualBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "demo.html"
        self.page = self.browser.new_page(viewport=dict(width=375, height=844))
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.trial = Trial()

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=innerWidth"))

    def open(self, html=None):
        self.file.write_text(html or render(self.trial.course), encoding="utf8")
        self.page.goto(self.file.as_uri())

    def click(self, name):
        self.page.get_by_role("button", name=name).first.click()

    def export(self):
        with self.page.expect_download() as event:
            self.page.locator("#backup").click()
        saved = event.value.path().read_text(encoding="utf8")
        info = report(*read_saved(saved))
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
        p.fill(".panel textarea", "Only count the seconds shared by each neighboring pair once.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        return self.export()

    def test_first_miss_then_independent_transfer_then_repeat_comparison(self):
        self.open()
        p = self.page
        for i, answer in enumerate(("37", "38", "46", "41")):
            p.locator("#lesson").click()
            if i:
                self.click("Continue")
            expected = "Interactive diagram" if i%2 else "Worked example"
            self.assertEqual(p.locator(".teach-recommend h2").inner_text(), expected)
            self.click("Show me")
            self.assertNotIn(self.trial.step(i)["prompt"], p.locator(".panel").inner_text())
            if i%2:
                before = p.evaluate("log()")
                p.locator(".teach-visual input").last.press("Home")
                self.assertEqual(before, p.evaluate("log()"))
                self.assertEqual(p.locator(".visual-readouts strong").count(), 3)
                self.assertFalse(p.locator(".teach-visual details").evaluate("n=>n.open"))
                p.reload()
                self.assertTrue(p.locator(".teach-visual").is_visible())
            self.click("Try it on my own")
            self.assertEqual(p.locator(".teach-visual,.teach-example").count(), 0)
            info = self.finish(answer, miss=not i%2)
            if not i:
                self.assertEqual(info["teachingPlan"]["reason"], "visual-gap")
        self.assertEqual(info["teachingPlan"]["visualTrial"]["pattern"], "ahead")
        self.assertEqual(info["teachingPlan"]["reason"], "promising")
        self.click("Try another approach")
        self.assertEqual(self.export()["teachingPlan"]["method"], "worked")
        p.locator("#history").click()
        p.locator(".teaching-progress > summary").click()
        text = p.locator(".visual-findings").inner_text()
        self.assertIn("2 of 2", text)
        self.assertIn("0 of 2", text)
        self.assertIn("lesson 3 (missed)", text)
        self.assertIn("lesson 4 (correct)", text)
        self.assertIn("No eligible delayed checks", text)

    def test_setback_does_not_restore_a_weaker_visual(self):
        for i, method in enumerate(("worked", "visual", "worked", "visual", "worked")):
            self.trial.record(i, method, miss=i in (1, 3, 4))
        self.open(self.trial.page())
        self.assertEqual(self.export()["teachingPlan"]["reason"], "visual-behind")

    def test_delayed_recall_counts_in_both_reports(self):
        from learner_cases import attempt
        b = self.trial
        b.record(0, "visual")
        b.record(1, "worked", day=8, recall=attempt("44"))
        self.open(b.page())
        self.page.locator("#history").click()
        info = self.export()
        self.assertEqual(info["teachingHistory"][0]["delayed"]["gapDays"], 7)
        self.page.locator(".teaching-progress > summary").click()
        self.assertIn("Interactive diagram 1 of 1", self.page.locator(".visual-findings").inner_text())
        self.page.get_by_text("Inspect 2 attempts", exact=True).click()
        self.assertIn("after 7 days", self.page.locator(".teaching-progress").inner_text())

    def test_every_visual_format_can_be_offered_before_a_clean_task(self):
        self.page.set_viewport_size(dict(width=320, height=880))
        examples = json.loads((DEMO.parent / "relations.json").read_text(encoding="utf8"))
        for i, (path, title) in enumerate(zip(examples["paths"],
                                             ["Interactive graph", "Interactive timeline", "Cause & effect"])):
            b = self.trial
            b.course["id"] = "case-"+str(i)
            b.course["subject"] = "unknown-field"
            b.step(0)["teaching"]["options"][1]["visual"] = path["lessons"][0]["steps"][0]["visual"]
            self.open()
            self.page.locator("#lesson").click()
            self.click(title)
            self.assertTrue(self.page.locator(".teach-visual .explorer").is_visible())
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
            self.click("Try it on my own")
            self.assertEqual(self.page.locator(".explorer").count(), 0)
            info = self.finish("37")
            self.assertEqual(info["teachingHistory"][0]["visualFormat"], ("graph","timeline","scenario")[i])
            self.assertEqual(info["teachingPlan"]["visualTrial"]["visual"]["attempts"], 0)

    def test_map_explanation_uses_a_separate_trial_and_hides_for_the_question(self):
        task = self.trial.step(0)
        maps = json.loads((DEMO.parent / "atlas.json").read_text(encoding="utf8"))
        task["teaching"]["options"][1]["visual"] = maps["paths"][1]["lessons"][0]["steps"][0]["visual"]
        self.open()
        self.page.locator("#lesson").click()
        self.click("Interactive map")
        self.click("Locate Quito")
        self.assertNotIn(task["prompt"], self.page.locator(".panel").inner_text())
        self.click("Try it on my own")
        self.assertFalse(self.page.locator(".atlas").count())
        info = self.finish("37")
        self.assertEqual(info["teachingHistory"][0]["visualFormat"], "map")
        self.assertEqual(info["teachingPlan"]["visualTrial"]["visual"]["attempts"], 0)

    def test_text_fallback_never_counts_as_interactive(self):
        html = render(self.trial.course).replace('id="visuals"', 'id="unavailable"')
        self.open(html)
        self.page.locator("#lesson").click()
        self.click("Interactive diagram")
        self.assertTrue(self.page.locator(".teach-visual details").evaluate("n=>n.open"))
        self.click("Try it on my own")
        info = self.finish("37")
        self.assertEqual(info["teachingHistory"][0]["outcome"], "fallback")
        self.assertEqual(info["teachingPlan"]["visualTrial"]["visual"]["attempts"], 0)


if __name__ == "__main__":
    unittest.main()
