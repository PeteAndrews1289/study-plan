"""Evidence for an interactive explanation is the new task that follows it."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render, validate, validate_step
from learner_cases import attempt
from revise_workbook import read_saved, report
from teaching import recommend_teaching
from test_recall import stamp
from tutor_server import _render


DEMO = ROOT / "examples/visuals/compare.json"


class Trial:
    def __init__(self):
        self.course = json.loads(DEMO.read_text(encoding="utf8"))
        self.lessons = self.course["paths"][0]["lessons"]
        self.goal = self.course["objectives"][0]
        self.log = [None]*len(self.lessons)
        self.state = dict(week=0, log=self.log)
        self.progress = dict(id=self.course["id"], version=1, format=2, revision=1,
                             active=0, current=0, page="result", paths=[self.state])

    def step(self, i):
        return self.lessons[i]["steps"][0]

    def record(self, i, method, miss=False, day=None, recall=None, **options):
        task = self.step(i)
        correct = task["answers"][0]
        result = attempt(*(["0", correct] if miss else [correct]), **options)
        if method is not None:
            result["teaching"] = dict(seen=[method] if isinstance(method, str) else method, done=True)
        attempts = [result, attempt(ok=False)]
        if i:
            attempts.insert(0, recall or attempt(ok=False))
        j = len(attempts)-1
        entry = dict(started=stamp(day or i+1), finished=stamp(day or i+1), actual=None, notes="", self="ready",
                     step=j, unlocked=j, attempts=attempts)
        if recall:
            entry["recallOpening"] = dict(objectiveId=self.goal["id"], check=1)
        self.log[i] = entry
        return result

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return report(*read_saved(self.page()), now=stamp(20))

    def plan(self):
        return self.info()["teachingPlan"]


class VisualTeaching(unittest.TestCase):
    def setUp(self):
        self.book = Trial()

    def test_reproducible_opt_in_and_private_question_guard(self):
        b = self.book
        self.assertEqual(render(b.course), DEMO.with_suffix(".html").read_text(encoding="utf8"))
        self.assertEqual(b.plan()["reason"], "baseline")
        step = b.step(0)
        visual = step["teaching"]["options"][1]
        for change in [dict(purpose=""), dict(purpose="a"*241), dict(method="experiment"),
                       dict(visual=dict(visual["visual"], version=3)),
                       dict(visual=dict(visual["visual"], description=step["prompt"])),
                       dict(purpose=step["prompt"]), dict(answer="keep this secret")]:
            step["teaching"]["options"][1] = dict(visual, **change)
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                validate(b.course)

    def test_portable_authoring_example_is_valid(self):
        guide = (SKILL / "references/adaptive-visuals.md").read_text(encoding="utf8")
        task = json.loads(guide.split("```json")[1].split("```")[0])
        validate_step(task, {"date-window"})

    def test_a_setback_does_not_restore_a_consistently_weaker_visual(self):
        b = self.book
        for i, method in enumerate(("worked", "visual", "worked", "visual", "worked")):
            b.record(i, method, miss=i in (1, 3, 4))
        plan = b.plan()
        self.assertEqual(plan["visualTrial"]["pattern"], "behind")
        self.assertEqual((plan["method"], plan["reason"]), ("worked", "visual-behind"))
        b.state["teachingPreferences"] = {"runtime": "visual"}
        self.assertEqual(b.plan()["method"], "visual")

    def test_evidence_and_alternate_trials_drive_future_lessons(self):
        b = self.book
        b.record(0, "worked", miss=True)
        self.assertEqual(b.plan()["reason"], "visual-gap")
        self.assertEqual(b.plan()["method"], "visual")
        b.record(1, "visual")
        trial = b.plan()["visualTrial"]
        self.assertEqual(trial["format"], "diagram")
        self.assertEqual(trial["lastPair"], dict(beforeLesson=1, before="miss",
                                                afterLesson=2, after="independent"))
        self.assertEqual(trial["pattern"], "early")
        self.assertEqual(b.plan()["method"], "worked")
        b.record(2, "worked", miss=True)
        b.record(3, "visual")
        plan = b.plan()
        self.assertEqual(plan["visualTrial"]["pattern"], "ahead")
        self.assertEqual((plan["method"], plan["reason"]), ("visual", "promising"))
        b.record(4, "visual", miss=True)
        self.assertEqual(b.plan()["method"], "worked")
        self.assertEqual(b.plan()["reason"], "visual-rethink")
        b.record(5, "worked", miss=True)
        info = b.info()
        self.assertNotIn("teachingPlan", info)
        self.assertEqual(info["visualComparisons"][0]["visual"]["independent"], 2)

    def test_interactive_formats_and_text_only_visual_never_pool(self):
        b = self.book
        b.record(0, "visual")
        old = b.step(1)["teaching"]["options"][1]
        graph = json.loads((DEMO.parent / "relations.json").read_text(encoding="utf8"))
        old["visual"] = graph["paths"][0]["lessons"][0]["steps"][0]["visual"]
        self.assertEqual(b.plan()["visualTrial"]["visual"]["attempts"], 0)
        b.record(1, "visual", miss=True)
        self.assertEqual(b.plan()["visualTrial"]["visual"]["attempts"], 1)
        del b.step(2)["teaching"]["options"][1]["visual"]
        del b.step(2)["teaching"]["options"][1]["purpose"]
        self.assertNotIn("visualTrial", b.plan())
        self.assertEqual(b.plan()["stats"][1]["attempts"], 0)
        self.assertEqual(len(b.info()["visualComparisons"]), 2)

    def test_inconclusive_evidence_never_awards_credit(self):
        cases = [
            ("visual", dict(hint_after=0), "supported"), ("visual", dict(rating="guessing"), "uncertain"),
            (["visual", "worked"], {}, "mixed"), ([], {}, "skipped"), ("visual", dict(ungraded=True), "ungraded")]
        for method, args, outcome in cases:
            with self.subTest(outcome=outcome):
                b = Trial()
                b.record(0, method, **args)
                self.assertEqual(b.info()["teachingHistory"][0]["outcome"], outcome)
                self.assertEqual(b.plan()["visualTrial"]["visual"]["attempts"], 0)
        b = self.book
        b.record(0, "worked")
        b.step(1)["prompt"] = b.step(0)["prompt"]
        b.record(1, "visual")
        self.assertEqual(b.info()["teachingHistory"][-1]["outcome"], "repeated")
        self.assertEqual(b.plan()["visualTrial"]["visual"]["attempts"], 0)

    def test_prior_ordinary_struggle_can_suggest_but_never_score_a_visual(self):
        b = self.book
        del b.step(0)["teaching"]
        b.record(0, None, miss=True)
        self.assertEqual(b.plan()["reason"], "visual-gap")
        self.assertEqual(b.plan()["visualTrial"]["alternative"]["attempts"], 0)
        b.state["teachingPreferences"] = {"runtime": "worked"}
        self.assertEqual(b.plan()["reason"], "preference")
        self.assertEqual(b.plan()["method"], "worked")
        del b.state["teachingPreferences"]
        b.state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        self.assertEqual(b.plan()["reason"], "baseline")

    def test_no_intervention_credit_for_display_or_feedback(self):
        b = self.book
        result = b.record(0, "visual", miss=True)
        result["teaching"]["feedback"] = "helpful"
        self.assertEqual(b.plan()["method"], "worked")
        result["teaching"]["feedback"] = "change"
        self.assertEqual(b.plan()["reason"], "change")
        result["teaching"]["textOnly"] = True
        self.assertEqual(b.info()["teachingHistory"][0]["outcome"], "fallback")
        self.assertEqual(b.plan()["visualTrial"]["visual"]["attempts"], 0)
        result["teaching"]["seen"] = ["worked"]
        with self.assertRaises(ValueError):
            b.info()

    def test_delayed_first_attempt_is_observed_separately_and_recomputed(self):
        b = self.book
        b.record(0, "visual")
        b.record(1, "worked", day=8, recall=attempt("44"))
        history = b.info()["teachingHistory"]
        self.assertEqual(history[0]["delayed"], dict(lesson=2, gapDays=7, outcome="independent"))
        self.assertNotIn("delayed", history[1])
        visual = b.plan()["visualTrial"]["visual"]
        self.assertEqual(visual["attempts"], 1)
        self.assertEqual(visual["delayed"], dict(independent=1, attempts=1))
        for opening in [attempt("44", rating="guessing"), attempt("44", hint_after=0),
                        attempt("4", "44", rating="unsure")]:
            b.record(1, "worked", day=8, recall=opening)
            self.assertNotIn("delayed", b.info()["teachingHistory"][0])
        b.record(1, "worked", day=8, recall=attempt("43", "44"))
        self.assertEqual(b.plan()["visualTrial"]["visual"]["delayed"], dict(independent=0, attempts=1))
        b.state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        self.assertNotIn("visualComparisons", b.info())
        self.assertEqual(b.plan()["visualTrial"]["visual"]["delayed"]["attempts"], 0)

    def test_delays_need_elapsed_time_and_no_intervening_practice(self):
        b = self.book
        b.record(0, "visual")
        b.record(1, "worked", day=1, recall=attempt("44"))
        with self.assertRaisesRegex(ValueError, "due recall"):
            b.info()
        b.record(1, "worked", day=2)
        b.record(2, "visual", day=9, recall=attempt("44"))
        info = b.info()["teachingHistory"]
        self.assertNotIn("delayed", info[0])
        self.assertEqual(info[1]["delayed"]["gapDays"], 7)
        extra = deepcopy(b.step(1))
        del extra["teaching"]
        extra.update(prompt="Another problem", minutes=1)
        b.lessons[1]["steps"].insert(1, extra)
        b.step(1)["minutes"] -= 1
        b.log[1]["attempts"].insert(-1, attempt(extra["answers"][0]))
        b.log[1].update(step=3, unlocked=3)
        self.assertNotIn("delayed", b.info()["teachingHistory"][1])

    def test_change_is_tentative_and_teaching_time_matters(self):
        task = self.book.step(0)
        common = dict(objectiveId=task["objectiveId"], kind="answer", level="core",
                      minutes=task["minutes"], teachingMinutes=2)
        events = []
        for i, method in enumerate(["visual", "worked"]*2):
            event = dict(common, method=method, lesson=i+1, outcome="independent")
            if method == "visual":
                event.update(visualFormat="diagram", outcome="miss")
            events.append(event)
        choose = lambda: recommend_teaching(task, 1, events, {})
        self.assertEqual(choose()["visualTrial"]["pattern"], "behind")
        self.assertEqual(choose()["method"], "worked")
        events[0]["outcome"] = events[2]["outcome"] = "independent"
        self.assertEqual(choose()["visualTrial"]["pattern"], "similar")
        events[0]["teachingMinutes"] = 1
        events[1]["level"] = "advanced"
        self.assertEqual(choose()["visualTrial"]["pattern"], "early")
        events[3]["delayed"] = dict(lesson=5, gapDays=3, outcome="miss")
        self.assertEqual(choose()["reason"], "visual-gap")


if __name__ == "__main__":
    unittest.main()
