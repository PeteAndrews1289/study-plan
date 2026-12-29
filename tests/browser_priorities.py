"""Verify that evidence changes which practice survives the same time cut."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render
from learner_cases import written
from revise_workbook import read_saved


def vocabulary_course():
    """Same cost, lesson order and checks for every learner."""
    def check(topic, word, answer):
        task = written(word, f"Write {word} in Spanish.", answer, f"It starts with {answer[0]}.",
                       f"{word} translates to {answer}.")
        return dict(task, objectiveId=topic, label=topic, minutes=1)

    reflection = dict(kind="reflect", minutes=1, title="Your strategy", label="Reflect",
                      prompt="What helped?", rubric="Name a useful clue.")
    opening = dict(openingMinutes=1, review="Recall an earlier word.", advance="Name another word.")

    def practice(topic, model, word, answer):
        trace = dict(kind="trace", minutes=1, label="Model", title=topic,
                     prompt="Read the example.", lines=[[model, "Read", "Repeat"]])
        flex = dict(steps=[1], activity="Translate without a model.",
                    tradeoff=f"Skip the {topic} walkthrough.")
        return dict(**opening, flex=flex, steps=[trace, check(topic, word, answer), reflection])

    topics = ["colors", "numbers"]
    lessons = [
        dict(steps=[check("colors", "red", "rojo"), check("numbers", "one", "uno"), reflection]),
        practice("colors", "white = blanco", "green", "verde"),
        practice("numbers", "two = dos", "three", "tres"),
        dict(**opening, steps=[check("colors", "blue", "azul"), check("numbers", "four", "cuatro"), reflection]),
    ]
    rows = [[f"Day {i}", n, n, name, "Translate words.", "Recall without clues."]
            for i, (n, name) in enumerate([(3, "First checks"), (4, "Colors"),
                                           (4, "Numbers"), (4, "Final checks")], 1)]
    path = dict(name="Spanish", detail="Recall simple words.", goal="Translate from English.",
                omit="Skip grammar.", lessons=lessons,
                groups=[dict(label="Week", title="Vocabulary", sessions=rows)])
    return dict(id="vocabulary", subject="language", title="Vocabulary", request="Learn Spanish words.",
                question="Can you translate?", rhythm="Daily", facts=["Four sessions"], limit=15,
                objectives=[dict(id=t, label=t, area="Spanish", criterion=f"Translate {t}.") for t in topics],
                paths=[path])


class PriorityBrowserTest(unittest.TestCase):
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
        self.course = vocabulary_course()
        self.book = book = Path(temp.name) / "vocabulary.html"
        book.write_text(render(self.course), encoding="utf-8")
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.goto(book.as_uri())
        self.options = self.page.locator(".scope-choice select")
        self.apply = self.page.get_by_role("button", name="Apply schedule")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())

    def prepare(self, weak):
        page = self.page
        page.locator("#lesson").click()
        for topic, answer in [("colors", "rojo"), ("numbers", "uno")]:
            page.fill(".panel input", "unknown" if topic == weak else answer)
            page.get_by_role("button", name="Check answer").click()
            if topic == weak:
                page.get_by_role("button", name="Show a solution").click()
            page.get_by_role("button", name="Continue").click()
        page.fill(".panel textarea", "I used the first letter as a clue.")
        page.get_by_role("button", name="Compare my reasoning").click()
        page.get_by_role("button", name="I can explain it").click()
        statuses = page.evaluate("knowledgeMap().nodes.map(o => o.status)")
        self.assertEqual(statuses, ["retry" if t == weak else "independent" for t in ("colors", "numbers")])
        self.before = page.evaluate("log()")
        page.locator("#plan").click()
        page.get_by_role("button", name="Replan remaining lessons").click()
        minutes = page.locator('#scheduleEditor .schedule-input input[type="number"]')
        # Seven shared minutes leave room for only one of the two walkthroughs.
        minutes.nth(0).fill("7")
        minutes.nth(1).fill("0")
        self.assertEqual(self.options.evaluate_all("options => options.map(o => o.value)"), ["auto", "auto"])

    def assert_applied(self, deferred):
        self.assertTrue(self.apply.is_enabled())
        self.assertIsNone(self.page.evaluate("sessionState().scope"))
        self.apply.click()
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        course, progress = read_saved(download.value.path().read_text(encoding="utf-8"))
        self.assertEqual(course, self.course)
        state = progress["paths"][0]
        self.assertEqual(state["log"], self.before)
        self.assertEqual(state["scope"], {"version": 1, "deferred": [deferred]})
        self.assertEqual(state["schedule"]["slots"], [0, 0, 2])
        self.assertEqual(self.page.evaluate("path.lessons.map(u => u.steps[0].kind)"),
                         ["answer", "answer" if deferred == 2 else "trace",
                          "answer" if deferred == 3 else "trace", "answer"])
        self.assertEqual(self.page.evaluate("path.lessons.at(-1)"), course["paths"][0]["lessons"][-1])

    def test_keep_later_walkthrough_when_second_check_needed_solution(self):
        self.prepare("numbers")
        self.assert_applied(2)

    def test_same_schedule_keeps_earlier_walkthrough_when_evidence_reverses(self):
        self.prepare("colors")
        self.assert_applied(3)

    def test_optional_practice_has_priority_over_unrelated_required_checks(self):
        # Both lessons have a required number check. Only the second has optional
        # number practice. Each can give up one model plus one duplicate check.
        path = self.course["paths"][0]
        units = path["lessons"]
        for i, lesson in enumerate(units[1:3], 1):
            if i == 1:
                lesson["steps"].insert(1, units[0]["steps"][1])
            lesson["steps"].insert(-1, units[-1]["steps"][i - 1])
            lesson["flex"]["steps"] = [1, len(lesson["steps"]) - 1]
            minutes = 1 + len(lesson["steps"])
            path["groups"][0]["sessions"][i][1:3] = [minutes, minutes]
        self.course["limit"] = 18
        self.book.write_text(render(self.course), encoding="utf-8")
        self.page.reload()
        self.prepare("numbers")
        self.page.locator('#scheduleEditor .schedule-input input[type="number"]').first.fill("9")
        self.assert_applied(2)

    def test_learner_can_override_but_cannot_keep_both_without_more_time(self):
        self.prepare("numbers")
        self.options.first.select_option("keep")
        self.options.last.select_option("keep")
        self.assertTrue(self.apply.is_disabled())
        self.options.last.select_option("defer")
        self.assert_applied(3)


if __name__ == "__main__":
    unittest.main()
