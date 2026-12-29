"""Fictional histories test the same map rules across subjects and review hosts."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate
from learner_cases import attempt, cases, written
from revise_workbook import read_saved, report
from tutor_server import _render


def goal(key, *before):
    return dict(id=key, label="A shared label", area="Example", criterion="Demonstrate it.",
                prerequisites=list(before))


def quick():
    return dict(written("One serving", "Four servings use 100 g. Grams in one?", "25",
                        "Share equally.", "The amount is 25 g."), minutes=1, label="Try")


class KnowledgeMapTests(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, _, _ = next(cases())
        self.path = self.course["paths"][0]
        self.log = self.progress["paths"][0]["log"]
        self.base = dict(goal("base"), quickCheck=quick())
        self.course["objectives"].append(self.base)
        self.course["objectives"][0]["prerequisites"] = ["base"]
        self.path["lessons"][0]["steps"][0]["objectiveId"] = "base"

    def report(self):
        return report(*read_saved(_render(self.course, self.progress)))

    def view(self):
        return self.report()["knowledgeMap"]

    def start(self, opening, finished=True):
        decision = self.view()["recommendation"]
        self.log[1] = dict(self.log[0], attempts=[opening, attempt("12"), attempt(ok=False, shown=True)],
                           step=2 if finished else 0, unlocked=2 if finished else 0,
                           finished="tomorrow" if finished else None, mapOpening=decision)
        return self.log[1]

    def test_validation_rejects_unknown_duplicate_and_cyclic_edges(self):
        for refs in (None, "base", [None], ["other"], ["base", "base"], ["target"]):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                validate(dict(self.course, objectives=[dict(goal("target"), prerequisites=refs), self.base]))
        self.base["prerequisites"] = ["target"]
        with self.assertRaisesRegex(ValueError, "Cycle"):
            validate(self.course)

    def test_quick_checks_need_a_fresh_self_contained_task(self):
        for extra in [dict(minutes=0), dict(objectiveId="target"), dict(readings=[]),
                      dict(claimIds=[]), dict(kind="reflect", rubric="Compare."),
                      dict(prompt="  " + self.path["lessons"][1]["steps"][0]["prompt"].upper())]:
            self.base["quickCheck"] = dict(quick(), **extra)
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                validate(self.course)

    def test_linear_graph_with_shared_branches_does_not_enumerate_paths(self):
        # The shared diamond repeats at every level. A recursive path walk would explode.
        goals = self.course["objectives"]
        self.base["prerequisites"] = ["a0", "b0"]
        for i in range(1050):
            for prefix in ("a", "b"):
                goals.append(goal(prefix + str(i), "a" + str(i + 1), "b" + str(i + 1)))
        goals.extend([goal("a1050"), goal("b1050")])
        self.assertEqual(self.view()["recommendation"]["objectiveId"], "a1050")
        goals[-1]["prerequisites"].append("target")
        with self.assertRaisesRegex(ValueError, "Cycle"):
            validate(self.course)

    def test_closed_evidence_and_help_determine_the_next_check(self):
        for work, status, help_used in [
            (attempt("180"), "independent", "none"),
            (attempt("180", rating="guessing"), "uncertain", "none"),
            (attempt("180", rating="unsure"), "uncertain", "none"),
            (attempt("180", hint_after=0), "supported", "hint"),
            (attempt("170", "180"), "supported", "retry"),
            (attempt("170", shown=True), "retry", "solution"),
            (attempt("170"), "retry", "none"),  # Even if the saved ok flag says true.
            (attempt("180", ungraded=True), "ungraded", "none"),
        ]:
            with self.subTest(status=status, help=help_used):
                self.log[0]["attempts"][0] = work
                view = self.view()
                target, base = view["nodes"]
                self.assertEqual(target["status"], "untested")
                self.assertEqual(base, dict(objectiveId="base", prerequisites=[], status=status,
                                            lesson=1, check=1, kind="check", help=help_used))
                expected = None if status in ("independent", "ungraded") else dict(
                    objectiveId="base", forObjectiveId="target", status=status, quickCheck=True)
                self.assertEqual(view["recommendation"], expected)

    def test_depth_then_need_then_authored_order(self):
        goals = self.course["objectives"]
        goals.extend([goal("unrelated"), goal("other")])
        goals[0]["prerequisites"] = ["other", "base"]
        self.assertEqual(self.view()["recommendation"]["objectiveId"], "base")
        self.log[0]["attempts"][0] = attempt(ok=False)
        self.assertEqual(self.view()["recommendation"]["objectiveId"], "other")
        self.base["prerequisites"] = ["prior"]
        goals.append(goal("prior"))
        self.assertEqual(self.view()["recommendation"]["objectiveId"], "prior")
        self.log[0]["attempts"][0] = attempt("180")
        self.assertEqual(self.view()["recommendation"]["objectiveId"], "other")
        # Independent work on the dependent stops remediation without upgrading its ancestors.
        self.path["lessons"][0]["steps"][0]["objectiveId"] = "target"
        view = self.view()
        self.assertIsNone(view["recommendation"])
        self.assertEqual(view["nodes"][1]["status"], "untested")

    def test_unrelated_paths_started_lessons_and_tutor_narratives_do_not_supply_evidence(self):
        self.path["lessons"][0]["tutor"] = dict(focus="You know this perfectly.")
        self.progress["paths"].append(dict(week=0, log=[None, None]))
        self.course["paths"].append(deepcopy(self.path))
        self.assertEqual(self.view()["nodes"][1]["status"], "uncertain")
        self.start(attempt("25"), finished=False)
        self.assertIsNone(self.view()["recommendation"])
        self.assertEqual(self.view()["nodes"][1]["status"], "uncertain")
        self.progress["active"] = 1
        self.assertEqual([node["status"] for node in self.view()["nodes"]], ["untested", "untested"])
        self.assertIsNone(self.view()["recommendation"])

    def test_map_check_has_its_own_history_without_leaking_keys_or_renumbering(self):
        self.assertNotIn("25 g", json.dumps(self.report()))
        entry = self.start(attempt("25", rating="confident"))
        report = self.report()
        row = report["history"][1]
        self.assertEqual(len(row["checks"]), 1)
        self.assertEqual(row["checks"][0]["objectiveId"], "target")
        self.assertEqual(row["mapCheck"]["confidence"], "confident")
        self.assertEqual(row["mapCheck"]["status"], "independent")
        self.assertEqual(len(report["confidenceHistory"]), 2)
        observations = report["learnerProfile"]["observations"]
        self.assertEqual(len(observations), 3)
        self.assertEqual((observations[-1]["kind"], observations[-1]["check"]), ("opening", 2))
        self.assertEqual(observations[-2]["check"], 1)
        base = report["knowledgeMap"]["nodes"][1]
        self.assertEqual((base["lesson"], base["kind"], base["status"]), (2, "opening", "independent"))
        self.assertNotIn("25 g", json.dumps(report))
        entry["attempts"][0] = attempt("20", "25")
        self.assertEqual(self.view()["nodes"][1]["status"], "supported")

    def test_quick_choice_and_practical_evidence_are_distinct(self):
        self.base["quickCheck"] = dict(kind="choice", minutes=1, label="Try", title="Check",
                                       choices=["A", "B"], correct=1, feedback=["No", "Yes"], prompt="Pick B.")
        entry = self.start(attempt(1))
        check = self.report()["history"][1]["mapCheck"]
        self.assertEqual(check["attempts"], ["B"])
        self.assertEqual(check["choices"], ["A", "B"])
        self.assertNotIn("correct", check)
        self.assertNotIn("feedback", check)
        self.assertEqual(self.view()["nodes"][1]["status"], "independent")
        for bad in [attempt(True), attempt(-1), attempt(0), attempt(1, 1)]:
            entry["attempts"][0] = bad
            with self.assertRaises(ValueError):
                self.report()
        self.base["quickCheck"] = dict(kind="practice", minutes=1, label="Try", title="Check",
                                       prompt="Try it aloud.", hint="Pause.", criteria=["Clear", "Brief"])
        entry["attempts"][0] = attempt(criteria=[None, True])
        self.assertEqual(self.view()["nodes"][1]["status"], "reported")
        self.assertEqual(self.report()["history"][1]["mapCheck"]["status"], "reported")

    def add_later_lesson(self):
        self.course["limit"] += 5
        self.path["groups"][0]["sessions"].append(deepcopy(self.path["groups"][0]["sessions"][1]))
        self.path["lessons"].append(deepcopy(self.path["lessons"][1]))
        self.log.append(None)

    def test_next_plan_changes_when_the_same_gap_is_closed_without_help(self):
        self.add_later_lesson()
        entry = self.start(attempt("20", "25", hint_after=1))
        entry["attempts"][1] = attempt("13", "12")
        self.assertEqual(self.view()["recommendation"],
                         dict(objectiveId="base", forObjectiveId="target", status="supported", quickCheck=False))
        entry["attempts"][0] = attempt("25")
        self.assertIsNone(self.view()["recommendation"])
        # Later independent work overrides the earlier miss even if the learner
        # still needs help applying that foundation to the larger task.
        self.assertEqual([node["status"] for node in self.view()["nodes"]], ["supported", "independent"])

    def test_reviewer_sees_the_attempted_code_example_without_its_key(self):
        self.base["quickCheck"].update(prompt="What number prints?", code="print(100 // 4)")
        self.assertNotIn("print(100 // 4)", json.dumps(self.report()))
        self.start(attempt("25"))
        check = self.report()["history"][1]["mapCheck"]
        self.assertEqual(check["code"], "print(100 // 4)")
        self.assertNotIn("answers", check)
        self.assertNotIn("success", check)

    def test_skipped_check_keeps_prior_status_and_cannot_be_reused_for_credit(self):
        self.add_later_lesson()
        entry = self.start(attempt(ok=False, skipped=True))
        entry["attempts"][1] = attempt("13", "12")
        report = self.report()
        self.assertEqual(report["history"][1]["skippedMapCheck"], "base")
        self.assertNotIn("mapCheck", report["history"][1])
        self.assertEqual(report["knowledgeMap"]["nodes"][1]["lesson"], 1)
        self.assertFalse(report["knowledgeMap"]["recommendation"]["quickCheck"])
        self.log[2] = deepcopy(entry)
        with self.assertRaisesRegex(ValueError, "available quick check"):
            self.report()

    def test_quick_check_must_fit_and_a_free_response_is_ungraded(self):
        self.base["quickCheck"]["minutes"] = 2
        self.assertFalse(self.view()["recommendation"]["quickCheck"])
        entry = self.start(attempt(ok=False, warmup=dict(
            objectiveId="base", prompt="Describe your approach.", response="I divided first.")))
        self.assertTrue(self.report()["history"][1]["warmup"]["ungraded"])
        self.assertEqual(self.view()["nodes"][1]["status"], "uncertain")
        entry["mapOpening"]["quickCheck"] = True
        with self.assertRaisesRegex(ValueError, "available quick check"):
            self.report()

    def test_forged_or_conflicting_snapshots_cannot_supply_evidence(self):
        entry = self.start(attempt("25"))
        original = entry["mapOpening"]
        for changes in [dict(objectiveId="target"), dict(forObjectiveId="base"), dict(other="text"),
                        dict(status="independent"), dict(quickCheck=1)]:
            entry["mapOpening"] = dict(original, **changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.report()
        entry["mapOpening"] = original
        entry["neutralOpening"] = True
        with self.assertRaises(ValueError):
            self.report()
        del entry["neutralOpening"]
        for bad in [attempt("26"), attempt(ok=True), attempt("25", ok=False),
                    attempt("25", skipped=True), attempt("25", "25"), attempt(25)]:
            entry["attempts"][0] = bad
            with self.subTest(tries=bad["tries"]), self.assertRaises(ValueError):
                self.report()

    def test_conflicting_source_never_creates_an_automatic_gap_or_quick_task(self):
        from test_source_review import SourceReviewTests
        sample = SourceReviewTests()
        sample.setUp()
        self.course, self.progress = sample.course, sample.progress
        self.course["objectives"][2]["prerequisites"] = ["time"]
        self.assertEqual(self.view()["nodes"][0]["status"], "ungraded")
        self.assertIsNone(self.view()["recommendation"])
        self.course["objectives"][0]["quickCheck"] = quick()
        with self.assertRaisesRegex(ValueError, "linked claims"):
            self.report()

    def test_probes_and_resolved_variants_keep_distinct_references(self):
        from test_objective_review import ObjectiveReviewTest
        sample = ObjectiveReviewTest()
        sample.setUp()
        self.course, self.progress = sample.course, sample.progress
        self.course["objectives"][1]["prerequisites"] = ["write"]
        sample.first["diagnostic"]["probes"][0]["objectiveId"] = "write"
        sample.probe.update(confidence="unsure")
        sample.entry["diagnostic"]["route"] = "practice"
        read, say, write = self.view()["nodes"]
        self.assertEqual((read["kind"], read["status"]), ("check", "retry"))
        self.assertEqual(say["status"], "reported")
        self.assertEqual((write["kind"], write["status"]), ("probe", "uncertain"))
        self.assertEqual(self.view()["recommendation"]["objectiveId"], "write")
        sample.probe.update(result="skip")
        sample.entry["diagnostic"]["route"] = "guided"
        self.assertEqual(self.view()["nodes"][2]["status"], "untested")


if __name__ == "__main__":
    unittest.main()
