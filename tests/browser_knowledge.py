"""Optional browser tests. Use Playwright with Chromium, or set CHROMIUM_PATH."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from revise_workbook import read_saved, report
from learner_cases import cases
from tutor_review import evidence, revised_page
from tutor_server import _render


class KnowledgeBrowserTest(unittest.TestCase):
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

    def export(self, local=False):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        text = download.value.path().read_text(encoding="utf-8")
        self.copy.write_text(text, encoding="utf-8")
        book = read_saved(text)
        info = evidence(*book)
        self.assertEqual(self.page.evaluate("knowledgeMap()"), info["knowledgeMap"])
        if local:
            self.assertNotIn("openingGap", info)
            local_report = report(*book)
            self.assertEqual(len(local_report["history"]), len(info["history"]) + 1)
            return local_report
        return info

    def walkthrough(self):
        while self.page.get_by_role("button", name="Next step").count():
            self.click("Next step")
        self.click("Continue")

    def answer(self, value):
        self.page.fill(".panel input", value)
        self.click("Check answer")

    def reflect(self, text):
        self.page.fill(".panel textarea", text)
        self.click("Compare my reasoning")
        self.click("I can explain it")

    def perform(self, text):
        p = self.page
        p.fill(".panel textarea", text)
        p.locator("summary").filter(has_text="Compare with the criteria").click()
        for box in p.locator(".checklist input").all():
            box.check()
        self.click("Record my self-check")

    def market(self, support=True):
        p = self.page
        self.start("market")
        self.click("Skip this check")
        self.walkthrough()
        if support:
            self.answer("390")
            self.click("Hint")
        self.answer("65")
        self.click("Continue")
        for index in [0, 1, 2]:
            p.locator(".choice").nth(index).click()
            self.click("Check my answer")
            if index != 1:
                self.click("Continue")
        self.reflect("I compared the pack totals first, then I checked the price per item.")
        return self.export()

    def test_follow_links_and_close_a_gap_using_only_the_planned_opening(self):
        p = self.page
        before = self.market()
        gap = before["openingGap"]
        self.assertEqual(gap, dict(objectiveId="one-piece", forObjectiveId="explain-pick",
                                   status="supported", quickCheck=True))
        self.assertIn("Find the price of one piece", p.inner_text(".result-next"))
        self.assertNotIn("The missing price tag", p.text_content("main"))
        first = read_saved(self.copy.read_text(encoding="utf-8"))[1]["paths"][0]["log"][0]
        p.locator("#plan").click()
        self.assertIn("First 3 min", p.inner_text(".map-plan"))
        p.locator("#history").click()
        self.assertEqual(p.locator(".map-flow .map-link").all_text_contents(),
                         ["Find the price of one piece", "Compare two packs", "Explain your choice"])
        self.click("See the evidence")
        row = p.locator('[data-objective="one-piece"]')
        self.assertIn("390 → 65", row.inner_text())
        self.assertIn("hint", row.inner_text().lower())
        row.get_by_role("button", name="Compare two packs").click()
        self.assertTrue(p.locator('[data-objective="compare-packs"][open]').is_visible())
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
        self.click("Start lesson 2")
        self.assertIn("0–3 min", p.inner_text(".panel .label").lower())
        self.click("Confident")
        self.answer("48")
        p.reload()
        self.assertIn("The missing price tag", p.inner_text("h1"))
        during = self.export(local=True)
        self.assertEqual(during["history"][1]["mapCheck"]["attempts"], ["48"])
        self.assertEqual(during["knowledgeMap"]["nodes"][0]["status"], "supported")
        self.click("Continue")
        self.walkthrough()
        p.locator(".choice").nth(2).click()
        self.click("Check my answer")
        self.click("Continue")
        self.perform("Luis charges 45 cents for one lemon. Ava charges 47.")
        self.reflect("A smaller bag might cost less in total.")
        after = self.export()
        self.assertEqual(after["knowledgeMap"]["nodes"][0],
                         dict(objectiveId="one-piece", prerequisites=[], status="independent",
                              lesson=2, check=1, kind="opening", help="none"))
        self.assertEqual(len(after["history"][1]["checks"]), 2)
        course, progress = read_saved(self.copy.read_text(encoding="utf-8"))
        self.assertEqual(progress["paths"][0]["log"][0], first)
        self.assertEqual(course["paths"][0]["lessons"][1], before["nextLesson"])
        self.assertEqual(after["history"][1]["session"][2], 20)
        p.goto(self.copy.as_uri())
        p.locator("#history").click()
        self.assertEqual(p.inner_text('[data-objective="one-piece"] .status'), "On your own")
        self.click("Learner profile")
        self.assertIn("prerequisite check", p.inner_text(".profile-note").lower())
        self.click("Correct")
        p.fill(".profile-edit textarea", "That was a familiar price. Try a new pack size next time.")
        self.click("Save correction")
        updated = self.export()
        item = updated["learnerProfile"]["observations"][-1]
        self.assertEqual((item["kind"], item["check"], item["status"]), ("opening", 3, "corrected"))
        self.assertEqual(updated["knowledgeMap"], after["knowledgeMap"])

    def test_choice_probe_and_an_explicit_correction_take_different_paths(self):
        p = self.page
        before = self.market(support=False)
        self.assertEqual(before["openingGap"]["objectiveId"], "compare-packs")
        self.click("Learner profile")
        self.assertNotIn("A small pack holds 4 cucumbers", p.text_content("main"))
        self.assertNotIn("A choice of cucumber packs", p.text_content("main"))
        self.assertIn("Compare two packs", p.inner_text(".profile-next"))
        self.click("Correct")
        p.fill(".profile-edit textarea", "I want to trace the comparison first.")
        p.select_option(".profile-edit select", "trace")
        self.click("Save correction")
        info = self.export()
        self.assertNotIn("A small pack holds 4 cucumbers", p.text_content("main"))
        self.assertIn("openingCorrection", info)
        self.assertNotIn("openingGap", info)
        p.locator("#history").click()
        self.assertEqual(p.locator(".map-focus").count(), 0)
        self.click("Learner profile")
        self.click("Undo")
        self.assertNotIn("A small pack holds 4 cucumbers", p.text_content("main"))
        self.click("Start lesson 2")
        self.assertIn("A small pack holds 4 cucumbers", p.inner_text(".panel"))
        self.assertEqual(p.inner_text("h1"), "A choice of cucumber packs")
        p.locator(".choice").nth(1).click()
        self.click("Check my answer")
        self.assertEqual(self.export(local=True)["history"][1]["mapCheck"]["status"], "independent")

    def test_spanish_rehearsal_stays_self_reported(self):
        p = self.page
        self.start("spanish")
        self.walkthrough()
        self.answer("por favor")
        self.click("Continue")
        self.perform("Un té, por favor.")
        self.assertIn("Self-check", p.locator(".panel .feedback").last.inner_text())
        self.click("Continue")
        self.reflect("I kept the polite ending when I changed my order.")
        before = self.export()
        self.assertEqual(before["openingGap"]["status"], "reported")
        self.click("Start lesson 2")
        self.assertEqual(p.inner_text("h1"), "An evening visit")
        self.perform("Buenas noches. Un café, por favor. Gracias.")
        info = self.export(local=True)
        self.assertEqual(info["history"][1]["mapCheck"]["status"], "reported")
        self.assertEqual(self.page.locator(".rail .minute").first.inner_text(), "2m")

    def test_all_fictional_subjects_match_the_python_map(self):
        for name, course, progress, _, _ in cases():
            with self.subTest(name=name):
                original = course["objectives"][0]
                original["prerequisites"] = ["foundation"]
                course["objectives"].append(dict(id="foundation", label="First move", area="Practice",
                                                 criterion="Explain the first decision."))
                progress["page"] = "history"
                self.copy.write_text(_render(course, progress), encoding="utf-8")
                self.page.goto(self.copy.as_uri())
                info = self.export()
                if "openingGap" in info:
                    self.assertFalse(info["openingGap"]["quickCheck"])
                    self.assertIn("First move", self.page.inner_text(".map-focus"))
                    self.page.locator("#lesson").click()
                    self.assertIn("ungraded", self.page.inner_text(".panel"))
                    self.page.locator(".panel textarea").fill("A tentative attempt.")
                    self.assertTrue(self.export(local=True)["history"][-1]["warmup"]["ungraded"])

    def test_prepared_reviewer_check_round_trip_and_skip(self):
        info = self.market()
        prompt = info["openingProbe"]["prompt"]
        target = {key: info["openingGap"][key] for key in ("objectiveId", "forObjectiveId")}
        reply = dict(number=1, basis=info["basis"], mode="review", prerequisite=target,
                     feedback=dict(observed="You used a hint.", focus="Can you work out one price?",
                                   plan="Use a new market label.", verify="Compare two labels."),
                     skills=[dict(objectiveId="one-piece", status="supported",
                                  evidence="You got 65 with help.", probe=prompt)],
                     next=dict(lesson=dict(info["nextLesson"], review=prompt),
                               summary=["Compare", "Try a pair.", "Find one price."]))
        text = revised_page(self.copy.read_text(encoding="utf-8"), reply)
        self.copy.write_text(text, encoding="utf-8")
        self.page.goto(self.copy.as_uri())
        self.click("Start lesson 2")
        self.assertIn(prompt, self.page.inner_text(".panel"))
        self.click("Skip this check")
        self.page.reload()
        self.assertIn("A small bag can win", self.page.inner_text("h1"))
        self.page.locator("#history").click()
        self.assertEqual(self.page.locator(".map-focus").count(), 0)
        self.assertNotIn("Next opening", self.page.inner_text(".objectives"))
        self.click("Resume lesson 2")
        self.assertIn("A small bag can win", self.page.inner_text("h1"))
        current = self.export(local=True)
        self.assertEqual(current["history"][1]["skippedMapCheck"], "one-piece")
        self.assertNotIn("mapCheck", current["history"][1])
        self.assertEqual(current["knowledgeMap"]["nodes"], info["knowledgeMap"]["nodes"])


if __name__ == "__main__":
    unittest.main()
