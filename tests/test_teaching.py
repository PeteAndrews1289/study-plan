"""A teaching decision belongs to one learner, objective and comparable task."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import attempt, cases
from revise_workbook import read_saved, report
from teaching import recommend_teaching
from tutor_server import _render


def spec():
    return dict(level="core", minutes=1, options=[
        dict(method="worked", title="One step at a time", explanation="Divide the total by the count.",
             example="A set of two costs eight, so one costs four."),
        dict(method="visual", title="Show the groups", explanation="Each box has four dots.",
             example="[....] [....] → [....]")])


def exposure(*seen):
    return dict(seen=list(seen), done=True)


class TeachingTests(unittest.TestCase):
    def setUp(self):
        self.load("Ada")

    def load(self, name):
        _, self.course, self.progress, _, _ = next(entry for entry in cases() if entry[0] == name)
        self.lessons = self.course["paths"][0]["lessons"]
        self.state = self.progress["paths"][0]
        self.log = self.state["log"]
        self.work = self.log[0]["attempts"][0]
        for lesson, entry in zip(self.lessons, self.log):
            lesson["steps"][0]["teaching"] = spec()
            if entry:
                entry["attempts"][-2]["teaching"] = exposure("worked")

    def report(self):
        return report(*read_saved(_render(self.course, self.progress)))

    def test_no_assumptions_or_provider_requirements_for_existing_workbooks(self):
        for lesson in self.lessons:
            del lesson["steps"][0]["teaching"]
        del self.work["teaching"]
        info = self.report()
        self.assertNotIn("teachingHistory", info)
        self.assertNotIn("teachingPreferences", info)
        self.assertNotIn("teachingPlan", info)

    def test_first_opening_and_unfinished_check_cannot_contribute_evidence(self):
        original = self.log[0]
        self.log[0] = None
        info = self.report()
        self.assertEqual(info["teachingHistory"], [])
        self.assertEqual(info["teachingPlan"]["method"], "worked")
        self.assertEqual(info["teachingPlan"]["reason"], "start")
        self.log[0] = dict(original, step=0, unlocked=0, finished=None)
        info = self.report()
        self.assertNotIn("teachingPlan", info)
        self.assertEqual(info["teachingHistory"], [])
        self.work.clear()
        self.work.update(attempt(ok=False, teaching=dict(seen=["visual"], done=False)))
        self.assertEqual(self.report()["teachingHistory"], [])

    def test_report_recomputes_the_actual_method_and_first_attempt(self):
        self.work.update(attempt("360", "180", rating="confident", hint_after=1,
                                 teaching=exposure("visual")))
        data = self.report()
        self.assertEqual(data["teachingHistory"], [dict(
            lesson=1, check=1, objectiveId="target", level="core", kind="answer", minutes=3,
            teachingMinutes=1, method="visual", outcome="miss")])
        self.assertEqual(data["teachingPlan"], dict(
            objectiveId="target", level="core", kind="answer", stepNumber=1, method="worked",
            reason="explore", stats=[dict(method="worked", independent=0, attempts=0),
                                     dict(method="visual", independent=0, attempts=1)]))
        self.assertTrue(data["history"][0]["checks"][0]["checked"])

    def test_unsupported_comparisons_never_affect_scores(self):
        for method, marks, expected in [
            (exposure("visual"), attempt("180", hint_after=0), "supported"),
            (exposure("worked"), attempt("180", hint=True), "supported"),
            (exposure("worked"), attempt(shown=True), "supported"),
            (exposure("visual"), attempt("180", rating="guessing"), "uncertain"),
            (exposure("visual"), attempt("180", rating="unsure"), "uncertain"),
            (exposure("worked", "visual"), attempt("180"), "mixed"),
            (exposure(), attempt("180"), "skipped"),
            (exposure("worked"), attempt("180", ungraded=True), "ungraded"),
        ]:
            with self.subTest(result=expected):
                self.work.clear()
                self.work.update(marks, teaching=method)
                info = self.report()
                self.assertEqual(info["teachingHistory"][0]["outcome"], expected)
                self.assertEqual(sum(s["attempts"] for s in info["teachingPlan"]["stats"]), 0)
        self.load("Nia")
        data = self.report()
        self.assertEqual(data["teachingHistory"][0]["outcome"], "reported")
        self.assertEqual(data["teachingPlan"]["method"], "visual")
        self.assertEqual(data["teachingPlan"]["stats"][0]["attempts"], 0)

    def test_rewording_only_whitespace_or_reordering_choices_cannot_create_a_fresh_case(self):
        self.load("Gus")
        first, second = (lesson["steps"][0] for lesson in self.lessons[:2])
        second.update(prompt="  " + first["prompt"].upper().replace(" ", "\t \n") + " ",
                      choices=first["choices"][::-1], correct=1 - first["correct"])
        self.log[1]["attempts"][1] = attempt(second["correct"], teaching=exposure("visual"))
        info = self.report()
        self.assertEqual([event["outcome"] for event in info["teachingHistory"]],
                         ["uncertain", "repeated"])
        self.state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        events = self.report()["teachingHistory"]
        self.assertEqual([(e["lesson"], e["outcome"]) for e in events], [(2, "repeated")])
        second["code"] = "changed data"
        self.assertEqual(self.report()["teachingHistory"][0]["outcome"], "independent")

    def test_resolved_diagnostic_route_and_prior_probe_can_change_freshness(self):
        from test_objective_review import ObjectiveReviewTest
        sample = ObjectiveReviewTest()
        sample.setUp()
        self.course, self.progress = sample.course, sample.progress
        d = sample.first["diagnostic"]
        task = d["challenge"]["steps"][0]
        task["teaching"] = spec()
        sample.entry["attempts"][0]["teaching"] = exposure("worked")
        event, = self.report()["teachingHistory"]
        self.assertEqual((event["kind"], event["objectiveId"], event["outcome"]),
                         ("choice", "read", "independent"))
        d["probes"][0] = {k: v for k, v in task.items() if k != "teaching"}
        d["probes"][0]["minutes"] = 1
        sample.probe["input"] = "1"
        self.assertEqual(self.report()["teachingHistory"][0]["outcome"], "repeated")

    def test_skipped_diagnostic_counts_as_seen_but_unvisited_follow_up_does_not(self):
        from test_objective_review import ObjectiveReviewTest
        sample = ObjectiveReviewTest()
        sample.setUp()
        self.course, self.progress = sample.course, sample.progress
        task = sample.first["steps"][0]
        probes = sample.first["diagnostic"]["probes"]
        probes.append(dict(task, minutes=1))
        task["teaching"] = spec()
        sample.entry["diagnostic"]["route"] = "guided"
        sample.probe.update(input="", result="skip")
        sample.entry["attempts"][0] = attempt(0, teaching=exposure("visual"))
        self.course["paths"][0]["groups"][0]["sessions"][0][1:3] = [7, 7]
        self.course["limit"] += 1
        self.assertEqual(self.report()["teachingHistory"][0]["outcome"], "independent")
        probes.reverse()
        for result in ("new", "skip"):
            sample.probe["result"] = result
            with self.subTest(result=result):
                self.assertEqual(self.report()["teachingHistory"][0]["outcome"], "repeated")

    def test_profile_reset_and_other_paths_start_clean(self):
        self.work["confidence"] = "confident"
        self.course["paths"].append(deepcopy(self.course["paths"][0]))
        self.progress["paths"].append(dict(week=0, log=[None, None]))
        self.state["teachingPreferences"] = dict(target="worked")
        self.assertEqual(self.report()["teachingPlan"]["reason"], "preference")
        self.progress["active"] = 1
        report = self.report()
        self.assertEqual(report["teachingHistory"], [])
        self.assertNotIn("teachingPreferences", report)
        self.assertEqual(report["teachingPlan"]["reason"], "start")
        self.progress["active"] = 0
        self.state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        del self.state["teachingPreferences"]
        self.assertEqual(self.report()["teachingHistory"], [])
        self.assertEqual(self.report()["teachingPlan"]["reason"], "start")
        self.assertTrue(self.work["ok"])

    def test_preference_overrides_comparison_only_when_available(self):
        self.work["confidence"] = "confident"
        self.assertEqual(self.report()["teachingPlan"]["method"], "visual")
        self.state["teachingPreferences"] = dict(target="worked")
        info = self.report()
        self.assertEqual(info["teachingPlan"]["method"], "worked")
        self.assertEqual(info["teachingPreferences"], dict(target="worked"))
        self.lessons[0]["steps"][0]["teaching"]["options"].append(
            dict(method="experiment", title="Try a batch", explanation="Measure twice.",
                 example="Test one serving, then double the batch."))
        self.state["teachingPreferences"] = dict(target="experiment")
        self.assertEqual(self.report()["teachingPlan"]["method"], "visual")
        for prefs in [None, [], {"fake": "worked"}, {"target": True}, {"target": "better"},
                      {"target": "analogy"}, {"target": ["worked"]}]:
            self.state["teachingPreferences"] = prefs
            with self.assertRaises(ValueError):
                self.report()

    def test_subjective_feedback_changes_practice_without_awarding_credit(self):
        self.load("Nia")
        record = self.work["teaching"]
        record["feedback"] = "helpful"
        info = self.report()
        self.assertEqual(info["teachingHistory"][0]["feedback"], "helpful")
        self.assertEqual(info["teachingPlan"]["method"], "worked")
        self.assertEqual(info["teachingPlan"]["reason"], "helpful")
        self.assertEqual(sum(s["attempts"] for s in info["teachingPlan"]["stats"]), 0)
        record["feedback"] = "change"
        changed = self.report()
        self.assertEqual(changed["teachingPlan"]["method"], "visual")
        self.assertEqual(changed["teachingPlan"]["reason"], "change")
        self.assertEqual(changed["knowledgeMap"], info["knowledgeMap"])
        self.state["teachingPreferences"] = {"target": "worked"}
        self.assertEqual(self.report()["teachingPlan"]["reason"], "preference")
        del self.state["teachingPreferences"]
        self.work["ungraded"] = True
        self.assertNotIn("feedback", self.report()["teachingHistory"][0])
        self.assertEqual(self.report()["teachingPlan"]["reason"], "start")
        self.state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        self.assertEqual(self.report()["teachingHistory"], [])
        self.assertEqual(self.report()["teachingPlan"]["reason"], "start")

    def test_feedback_only_for_one_exposure_in_a_completed_lesson(self):
        for record in [dict(exposure(), feedback="change"),
                       dict(exposure("worked", "visual"), feedback="helpful"),
                       dict(exposure("visual"), feedback="poor"),
                       dict(exposure("worked"), feedback=None)]:
            self.work["teaching"] = record
            with self.subTest(record=record), self.assertRaises(ValueError):
                self.report()
        self.work["teaching"] = dict(exposure("worked"), feedback="helpful")
        self.log[0]["finished"] = None
        with self.assertRaises(ValueError):
            self.report()

    def test_reject_untrusted_decisions_skipped_explanations_and_unseen_work(self):
        for invalid in [None, dict(seen=["worked"], done=1), dict(seen=["worked"], done=False),
                        exposure("unknown"), exposure("worked", "worked"), exposure("analogy"),
                        dict(seen=["worked"], done=True, outcome="independent"), dict(seen=[], done=None)]:
            with self.subTest(record=invalid), self.assertRaises(ValueError):
                self.work["teaching"] = invalid
                self.report()
        del self.work["teaching"]
        with self.assertRaises(ValueError):
            self.report()
        self.work["teaching"] = exposure("worked")
        self.log[0]["attempts"][1]["teaching"] = exposure("worked")
        with self.assertRaises(ValueError):
            self.report()
        del self.log[0]["attempts"][1]["teaching"]
        missing = attempt("180")
        del missing["hint"]
        for invalid in [attempt("wrong"), attempt("180", "wrong"), attempt("180", ok=False),
                        missing, attempt(ok=False), attempt(""), attempt("180", hintAfter=0)]:
            self.work.clear()
            self.work.update(invalid, teaching=exposure("worked"))
            with self.assertRaises(ValueError):
                self.report()

    def test_unscored_practice_rotates_all_methods_without_granting_credit(self):
        self.load("Nia")
        task = self.lessons[1]["steps"][0]
        task["teaching"]["options"].append(dict(
            method="experiment", title="Test a pause", explanation="Pause before the decision.",
            example="I missed my bus. [pause] I ran to catch the train."))
        history = []
        for expected in ("worked", "visual", "experiment", "worked", "visual", "experiment"):
            plan = recommend_teaching(task, 1, history, {})
            self.assertEqual(plan["method"], expected)
            self.assertEqual(sum(row["attempts"] for row in plan["stats"]), 0)
            history.append(dict(objectiveId="target", level="core", kind="practice", minutes=3,
                                teachingMinutes=1, method=expected, outcome="reported"))
        # Mixed exposure cannot be attributed to the first method displayed.
        history.append(dict(history[0], outcome="mixed"))
        history.append(dict(history[1], outcome="reported"))
        self.assertEqual(recommend_teaching(task, 1, history, {})["method"], "worked")

    def test_compare_like_with_like_and_reconsider_after_a_setback(self):
        task = self.lessons[1]["steps"][0]
        template = dict(objectiveId="target", level="core", kind="answer", minutes=3, teachingMinutes=1)
        events = []

        def choose():
            return recommend_teaching(task, 1, events, {})

        def add(method, outcome, **changes):
            events.append(dict(template, method=method, outcome=outcome, **changes))

        for changes in [dict(minutes=4), dict(teachingMinutes=2), dict(kind="choice"),
                        dict(level="advanced"), dict(objectiveId="different")]:
            add("worked", "independent", **changes)
        self.assertEqual(choose()["reason"], "start")
        add("worked", "independent")
        self.assertEqual(choose()["method"], "visual")
        add("visual", "miss")
        self.assertEqual(choose()["reason"], "explore")
        self.assertEqual(choose()["method"], "worked")
        add("worked", "independent")
        add("visual", "miss")
        self.assertEqual(choose()["reason"], "promising")
        self.assertEqual(choose()["method"], "worked")
        add("worked", "miss")
        self.assertEqual(choose()["method"], "visual")
        self.assertEqual(choose()["reason"], "switch")
        add("visual", "independent")
        self.assertEqual(choose()["reason"], "promising")
        add("visual", "independent")
        self.assertEqual(choose()["reason"], "explore")


if __name__ == "__main__":
    unittest.main()
