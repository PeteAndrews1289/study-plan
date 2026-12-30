"""A new subject, keyboard-only controls, real progress copies and no solution before the attempt."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render, embed_progress
from revise_workbook import read_saved


class CoachBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.book = Path(directory.name) / "scene.html"
        self.p = self.browser.new_page(viewport={"width": 320, "height": 660})
        self.addCleanup(self.p.close)
        self.errors = []
        self.p.on("pageerror", lambda e: self.errors.append(str(e)))
        self.p.set_default_timeout(2200)
        self.panel = self.p.locator(".lesson .panel")
        self.course = json.loads((SKILL / "references/starter.json").read_text(encoding="utf-8"))
        self.help = dict(reading=dict(title="Track entrances", text="Keep a list of names.",
                                      example="Bird enters and Bee enters. Two puppets now share the stage."),
                         prerequisite=dict(title="What is a cue?", text="A cue tells us what happens next."),
                         rephrase="Name the puppet still on stage when the bell rings.",
                         probe=dict(prompt="Which cue takes a puppet off stage?",
                                    comparison="Only an exit takes a puppet away."),
                         transfer=dict(prompt="Bat enters twice with an exit in between. Is Bat present?",
                                       comparison="Yes. The second entrance brings Bat back."),
                         commitFirst=True)

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.p.locator("#saveAlert").is_hidden())
        self.assertTrue(self.p.evaluate("document.documentElement.scrollWidth<=innerWidth"))

    def begin(self):
        self.course["paths"][0]["lessons"][0]["steps"][1]["coach"] = self.help
        self.base = render(self.course)
        self.book.write_text(self.base, encoding="utf-8")
        self.p.goto(self.book.as_uri())
        self.p.locator(".hero-start .btn").click()
        for action in ("Next step", "Next step", "Continue"):
            self.press(action)

    def press(self, name):
        self.panel.get_by_role("button", name=name).first.press("Enter")

    def record(self):
        data = self.p.evaluate("JSON.parse(JSON.stringify(snapshot))")
        _, progress = read_saved(embed_progress(self.base, data))
        return progress["paths"][0]["log"][0]["attempts"][1]

    def test_explanation_and_prerequisite_are_optional_persistent_support(self):
        self.begin()
        self.assertNotIn("Bird enters", self.panel.inner_text())
        self.press("Rephrase")
        self.assertFalse(self.record()["hint"])
        self.press("Read first")
        self.assertIn("Bird enters", self.panel.inner_text())
        self.press("Back to the question")
        self.press("Need a refresher")
        self.assertIn("A cue tells us", self.panel.inner_text())
        self.press("Show choices")
        self.p.reload()
        self.panel.locator(".choice").nth(1).press("Space")
        self.press("Check my answer")
        self.assertIn("Completed with help", self.panel.inner_text())
        saved = self.record()
        self.assertTrue(saved["coach"]["borrowed"] and saved["coach"]["read"])
        self.assertEqual(saved["hintAfter"], 0)
        self.assertTrue(saved["hint"] and saved["ok"])
        self.assertNotIn("commit", saved["coach"])

    def test_changed_case_commits_only_the_first_explanation_and_revisiting_counts_as_help(self):
        from revise_workbook import check_evidence
        trace, task, _ = self.course["paths"][0]["lessons"][0]["steps"]
        trace["teaches"] = ["track-entrances"]
        task["learning"] = dict(purpose="apply", uses=["track-entrances"])
        self.help.pop("commitFirst")
        self.begin()
        field = self.panel.locator(".learning-reason textarea")
        field.fill("The last name wins.")
        self.assertNotIn("last name", json.dumps(check_evidence(task, self.record(), {})))
        self.p.reload()
        self.assertEqual(field.input_value(), "The last name wins.")
        self.panel.locator(".choice").first.click()
        self.press("Check my answer")
        self.assertTrue(field.evaluate("e=>e.readOnly"))
        self.press("Previous step")
        self.assertEqual(self.record()["hintAfter"], 1)
        self.press("Continue")
        self.assertIn("revisited", self.panel.inner_text())
        self.panel.locator(".choice").nth(1).click()
        self.press("Check my answer")
        self.p.reload()
        saved = self.record()
        item = check_evidence(task, saved, {})
        self.assertEqual(item["learning"]["beforeFeedback"], "The last name wins.")
        self.assertTrue(item["learning"]["revisited"])
        self.assertEqual(item["learning"]["nextAction"], "retry-unaided")
        self.assertEqual(item["status"], "supported")
        self.assertTrue(field.evaluate("e=>e.readOnly"))
        self.p.emulate_media(media="print")
        self.assertFalse(field.is_visible())

    def test_reading_list_alone_is_free_but_reopening_the_demo_records_support(self):
        trace, task, _ = self.course["paths"][0]["lessons"][0]["steps"]
        trace["teaches"] = ["cast"]
        task["learning"] = dict(purpose="recall", uses=["cast"])
        self.begin()
        self.p.locator(".topic-index summary").click()
        self.assertFalse(self.record()["hint"])
        self.p.locator(".topic-jump").first.click()
        saved = self.record()
        self.assertTrue(saved["hint"] and saved["revisited"])
        self.assertEqual(saved["hintAfter"], 0)
        self.press("Continue")
        self.assertEqual(self.panel.locator(".learning-reason").count(), 0)

    def test_first_thought_single_probe_and_transfer_survive_reload(self):
        self.begin()
        self.assertEqual(self.panel.locator(".choice").count(), 0)
        self.panel.locator("textarea").fill("Maybe Doe")
        self.press("Unsure")
        self.p.reload()
        self.press("Show choices")
        self.assertEqual(self.panel.locator("textarea").count(), 0)
        self.panel.locator(".choice").first.press("Space")
        self.press("Check my answer")
        self.assertNotIn("Only an exit", self.panel.inner_text())
        self.panel.locator(".coach-case textarea").fill("An exit")
        self.panel.locator(".choice").nth(1).press("Space")
        self.press("Check my answer")
        self.press("Compare reasoning")
        self.assertIn("Only an exit", self.panel.inner_text())
        self.panel.locator(".coach-follow summary").press("Enter")
        self.assertNotIn("second entrance", self.panel.inner_text())
        self.panel.locator(".coach-case textarea").fill("Bat returned")
        self.panel.get_by_role("button", name="Compare reasoning").last.press("Enter")
        self.p.reload()
        self.assertTrue(self.panel.locator(".coach-case textarea").evaluate("el=>el.readOnly"))
        self.assertIn("second entrance", self.panel.inner_text())
        self.p.emulate_media(media="print")
        self.assertNotIn("second entrance", self.panel.inner_text())
        self.assertNotIn("Maybe Doe", self.panel.inner_text())
        self.p.emulate_media(media="screen")
        saved = self.record()
        self.assertEqual(saved["tries"], [0, 1])
        self.assertFalse(saved["hint"])
        self.assertEqual(saved["coach"], dict(commit="Maybe Doe", commitConfidence="unsure", options=True,
                                              skippedReading=True, probe="An exit", comparedProbe=True,
                                              transfer="Bat returned", comparedTransfer=True))

    def test_correct_click_never_opens_a_probe_or_awards_a_written_explanation(self):
        self.help.pop("commitFirst")
        self.begin()
        self.panel.locator(".choice").nth(1).click()
        self.press("Check my answer")
        self.assertNotIn("Before you retry", self.panel.inner_text())
        self.assertFalse(self.record()["hint"])
        self.assertNotIn("coach", self.record())
        self.assertNotIn("second entrance", self.panel.inner_text())

    def test_walkthrough_teaches_before_asking_while_the_solution_stays_closed(self):
        first = self.course["paths"][0]["lessons"][0]["steps"][0]
        first["coach"] = dict(reading=self.help["reading"])
        self.book.write_text(render(self.course), encoding="utf-8")
        self.p.goto(self.book.as_uri())
        self.p.locator(".hero-start .btn").click()
        self.assertIn("Bird enters", self.panel.inner_text())
        self.assertNotIn(first["lines"][0][1], self.panel.inner_text())
        self.panel.locator(".reveal-note summary").press("Enter")
        self.assertIn(first["lines"][0][1], self.panel.inner_text())
        self.assertFalse(self.p.evaluate("log()[0].attempts[0].hint"))

    def test_topic_index_groups_reached_work_and_keeps_attempts_on_mobile(self):
        first,check,_ = self.course["paths"][0]["lessons"][0]["steps"]
        first["topic"] = dict(title="Who is present?", objectives=["cast"], sections=[
            dict(title="Follow the cue", text="Listen for an entrance."),
            dict(title="Update the cast", text="Remove the name on exit.")],
            example=dict(title="Two arrivals", text="Owl and Duck enter. Both remain."))
        self.base = render(self.course)
        self.book.write_text(self.base, encoding="utf-8")
        self.p.goto(self.book.as_uri())
        self.p.locator(".hero-start .btn").click()
        menu = self.p.locator(".topic-index")
        self.assertIn("Owl and Duck", self.panel.inner_text())
        self.assertNotIn(first["lines"][0][1], self.panel.inner_text())
        self.assertEqual(menu.locator("button").count(), 1)
        for action in ("Next step", "Next step", "Continue"):
            self.press(action)
        self.panel.locator(".choice").nth(1).click()
        menu.locator("summary").press("Enter")
        self.assertIn(check["title"], menu.inner_text())
        menu.locator("button").first.press("Enter")
        self.assertIn("Owl and Duck", self.panel.inner_text())
        menu.locator("summary").press("Enter")
        menu.get_by_role("button", name="Return to step 2").click()
        self.assertEqual(self.record()["selection"], 1)
        self.assertFalse(self.record()["ok"])
