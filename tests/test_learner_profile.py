"""Personalization follows the learner's actual work across subjects and models."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import cases
from revise_workbook import read_saved, report
from test_source_check import confirmed
from tutor_server import _render


def decision(lesson=1, check=1, status="corrected", **extra):
    value = dict(lesson=lesson, check=check, status=status)
    if status == "corrected":
        value["text"] = "I misread the quantity."
    value.update(extra)
    return value


class LearnerProfileTests(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, _, _ = next(cases())
        self.path = self.course["paths"][0]
        self.state = self.progress["paths"][0]
        self.lesson = self.path["lessons"][0]
        self.entry = self.state["log"][0]
        self.prefs = self.state["personalization"] = dict(version=1, clearedThrough=0, decisions=[])

    def report(self):
        return report(*read_saved(_render(self.course, self.progress)))

    def test_existing_books_need_no_new_metadata_and_no_objective(self):
        del self.state["personalization"]
        del self.course["objectives"]
        for lesson in self.path["lessons"]:
            del lesson["steps"][0]["objectiveId"]
        self.entry["attempts"][0].pop("confidence")
        self.state["profile"] = dict(project="  Family breakfast ", experience="", goal="Cook")
        profile = self.report()["learnerProfile"]
        self.assertEqual(profile["version"], 1)
        self.assertEqual(profile["stated"], dict(project="Family breakfast", goal="Cook"))
        item, = profile["observations"]
        self.assertEqual(item["date"], self.entry["finished"])
        self.assertEqual((item["status"], item["task"], item["check"]), ("tentative", "Pancakes", 1))
        self.assertNotIn("objectiveId", item)
        self.assertIn("variation", item["interpretation"])

    def test_decisions_are_isolated_by_path_without_changing_evidence(self):
        self.state["profile"] = dict(preferences="I like diagrams.")
        self.course["paths"].append(deepcopy(self.path))
        self.progress["paths"].append(dict(week=0, log=deepcopy(self.state["log"])))
        raw = self.report()
        self.prefs["decisions"] = [decision(targetLesson=2, text="  I was interrupted. ",
                                            approach="compare")]
        view = self.report()
        self.assertEqual(view["history"], raw["history"])
        self.assertEqual(view["confidenceHistory"], raw["confidenceHistory"])
        correction = dict(lesson=1, check=1, objectiveId="target", status="corrected",
                          text="I was interrupted.", approach="compare")
        self.assertEqual(view["openingCorrection"], correction)
        self.assertEqual(view["learnerProfile"]["observations"],
                         [dict(correction, task="Pancakes", date=self.entry["finished"])])
        self.progress["active"] = 1
        other = self.report()
        self.assertEqual(other["learnerProfile"]["stated"], {})
        self.assertNotIn("openingCorrection", other)
        self.assertNotIn("interrupted", json.dumps(other))
        self.assertEqual(other["learnerProfile"]["observations"][0]["status"], "tentative")

    def test_only_last_check_of_a_repeated_objective_gets_the_tutor_interpretation(self):
        first = self.lesson["steps"][0]
        first["minutes"] = 2
        self.lesson["steps"].insert(1, dict(first, minutes=1))
        self.entry["attempts"].insert(1, deepcopy(self.entry["attempts"][0]))
        self.entry.update(step=2, unlocked=2)
        self.lesson["tutor"] = dict(skills=[dict(objectiveId="target", skill="Scale",
                                                  status="independent", evidence="Did you count pairs?",
                                                  probe="Try with seven.")])
        one, two = self.report()["learnerProfile"]["observations"]
        self.assertIn("fresh example", one["interpretation"])
        self.assertEqual(two["interpretation"], "Did you count pairs?")
        self.prefs["decisions"] = [decision(check=2, targetLesson=2),
                                    decision(check=1, status="dismissed", targetLesson=2)]
        data = self.report()
        self.assertNotIn("count pairs", json.dumps(data))
        self.assertEqual(data["openingCorrection"],
                         dict(lesson=1, check=1, status="dismissed", objectiveId="target"))
        corrected, = data["learnerProfile"]["observations"]
        self.assertEqual(corrected["check"], 2)
        self.prefs["decisions"] = [decision(check=1, status="confirmed"),
                                    decision(check=2, status="removed")]
        data = self.report()
        self.assertEqual(data["learnerProfile"]["observations"], [dict(one, status="confirmed")])
        self.assertNotIn("openingCorrection", data)
        self.assertNotIn("count pairs", json.dumps(data))

    def test_earlier_correction_is_retained_without_rewriting_started_lessons(self):
        _, self.course, self.progress, _, _ = next(x for x in cases() if x[0] == "Omar")
        state = self.progress["paths"][0]
        state["personalization"] = dict(version=1, clearedThrough=0, decisions=[decision(targetLesson=2)])
        data = self.report()
        self.assertNotIn("openingCorrection", data)
        one, two = data["learnerProfile"]["observations"]
        self.assertEqual((one["status"], two["lesson"]), ("corrected", 2))
        self.assertIn("self-assessment", two["interpretation"])
        state["personalization"].update(clearedThrough=1, decisions=[])
        self.assertEqual(self.report()["learnerProfile"]["observations"], [two])
        state["personalization"]["clearedThrough"] = 2
        self.assertEqual(self.report()["learnerProfile"]["observations"], [])
        self.assertEqual(data["history"], self.report()["history"])

    def test_started_opening_keeps_only_its_original_reference_after_reset(self):
        _, self.course, self.progress, _, _ = next(x for x in cases() if x[0] == "Hana")
        state = self.progress["paths"][0]
        state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        second = state["log"][1]
        second["finished"] = None
        original = dict(lesson=1, check=1, status="corrected", approach="trace")
        second["profileOpening"] = original
        data = self.report()
        self.assertEqual(data["learnerProfile"]["observations"], [])
        self.assertNotIn("openingCorrection", data)
        for override in [dict(lesson=2), dict(check=False), dict(text="Removed note"),
                         dict(status="dismissed"), dict(approach="other")]:
            second["profileOpening"] = dict(original, **override)
            with self.subTest(fields=override), self.assertRaises(ValueError):
                self.report()

    def test_neutral_opening_is_a_text_free_snapshot_for_later_lessons(self):
        _, self.course, self.progress, _, _ = next(x for x in cases() if x[0] == "Hana")
        state = self.progress["paths"][0]
        first, second = state["log"][:2]
        second["finished"] = None
        previous = self.report()
        second["neutralOpening"] = True
        self.assertEqual(self.report(), previous)
        second["profileOpening"] = dict(lesson=1, check=1, status="dismissed")
        with self.assertRaises(ValueError):
            self.report()
        del second["profileOpening"]
        for value in [False, 1, "practice", None, dict(text="Private")]:
            second["neutralOpening"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.report()
        del second["neutralOpening"]
        first["neutralOpening"] = True
        with self.assertRaises(ValueError):
            self.report()

    def test_confirming_a_suggestion_does_not_confirm_a_later_tutor_opinion(self):
        self.prefs["decisions"] = [decision(status="confirmed")]
        previous = self.report()["learnerProfile"]
        self.lesson["tutor"] = dict(focus="Review portion sizes.", skills=[
            dict(objectiveId="target", skill="Scale", status="independent",
                 evidence="Counted three pairs.", probe="How much per portion?")])
        self.assertEqual(self.report()["learnerProfile"], previous)
        self.prefs["decisions"][0]["origin"] = "tutor"
        item, = self.report()["learnerProfile"]["observations"]
        self.assertEqual(item["interpretation"], "Review portion sizes.")
        self.assertEqual(item["status"], "confirmed")
        del self.lesson["tutor"]
        fallback, = self.report()["learnerProfile"]["observations"]
        self.assertEqual(fallback, dict(previous["observations"][0], status="tentative"))

    def related_review(self):
        first = self.lesson["steps"][0]
        first["minutes"] = 2
        self.course["objectives"].append(dict(self.course["objectives"][0], id="related"))
        self.lesson["steps"].insert(1, dict(first, minutes=1, objectiveId="related"))
        self.entry["attempts"].insert(1, deepcopy(self.entry["attempts"][0]))
        self.entry.update(step=2, unlocked=2)
        self.lesson["tutor"] = dict(focus="Review a misunderstood rule.", adaptation=dict(
            objectiveId="related"), skills=[dict(objectiveId=k, skill="Test", status="independent",
                                                 evidence=k + " result", probe="Count again.")
                                            for k in ("target", "related")])

    def test_general_focus_never_resurfaces_via_another_check_after_a_correction(self):
        self.related_review()
        before = self.report()["learnerProfile"]["observations"]
        self.assertEqual(before[0]["interpretation"], "target result")
        self.assertEqual(before[1]["interpretation"], self.lesson["tutor"]["focus"])
        self.prefs["decisions"] = [decision()]
        active = self.report()["learnerProfile"]["observations"]
        self.assertNotIn("misunderstood", json.dumps(active))
        self.assertNotIn("target result", json.dumps(active))
        self.assertEqual(active[1]["interpretation"], "related result")

    def test_replacing_a_retired_focus_requires_fresh_confirmation(self):
        self.related_review()
        selected = decision(check=2, status="confirmed", origin="tutor")
        self.prefs["decisions"] = [selected]
        before = self.report()["learnerProfile"]["observations"][1]
        self.assertEqual(before["status"], "confirmed")
        self.assertEqual(before["interpretation"], self.lesson["tutor"]["focus"])
        self.prefs["decisions"].append(decision())
        changed = self.report()["learnerProfile"]["observations"][1]
        self.assertEqual(changed, dict(before, status="tentative", interpretation="related result"))
        self.assertEqual(selected["origin"], "tutor")
        self.prefs["decisions"] = [decision(), dict(selected, origin="evidence")]
        confirmed = dict(changed, status="confirmed")
        self.assertEqual(self.report()["learnerProfile"]["observations"][1], confirmed)
        self.prefs["decisions"].pop(0)
        self.assertEqual(self.report()["learnerProfile"]["observations"][1], confirmed)

    def test_retiring_a_focus_keeps_confirmations_when_text_is_unchanged(self):
        self.related_review()
        self.prefs["decisions"] = [decision(status="confirmed", origin="tutor"),
                                    decision(check=2, status="removed")]
        first, = self.report()["learnerProfile"]["observations"]
        self.assertEqual((first["status"], first["interpretation"]), ("confirmed", "target result"))
        self.lesson["tutor"]["focus"] = "related result"
        self.prefs["decisions"] = [decision(check=2, status="confirmed", origin="tutor"),
                                    decision(status="dismissed")]
        last, = self.report()["learnerProfile"]["observations"]
        self.assertEqual((last["status"], last["interpretation"]), ("confirmed", "related result"))

    def test_actual_route_ignores_diagnostic_trace_and_reflection(self):
        task = self.lesson["steps"][0]
        task["minutes"] = 1
        variant = dict(task, title="Variant")
        trace = dict(kind="trace", minutes=1, label="See", title="Demo", prompt="Trace.",
                     lines=[["Mix", "Count", "One"]])
        self.lesson["steps"].insert(0, trace)
        self.lesson["diagnostic"] = dict(
            probes=[dict(task, title="Starting check")], guidedReason="Start here.",
            practice=dict(reason="Practice.", steps=self.lesson["steps"]),
            challenge=dict(reason="Try.", steps=[trace, variant, self.lesson["steps"][-1]]))
        self.entry["attempts"].insert(0, dict(tries=[], criteria=[], ok=False, shown=False, hint=False))
        self.entry.update(step=2, unlocked=2, diagnostic=dict(route="challenge", attempts=[
            dict(input="180", hint=False, result="correct", confidence=None, criteria=None)]))
        self.prefs["decisions"] = [decision()]
        item, = self.report()["learnerProfile"]["observations"]
        self.assertEqual((item["check"], item["task"]), (1, "Variant"))
        self.prefs["decisions"] = [decision(check=2)]
        with self.assertRaises(ValueError):
            self.report()

    def test_expired_evidence_loses_its_interpretation_and_correction(self):
        self.course = confirmed()
        self.progress["id"] = self.course["id"]
        path = self.course["paths"][0]
        path["lessons"].append(dict(deepcopy(path["lessons"][0]), openingMinutes=1,
                                    review="Try an update.", advance="Choose a harder task."))
        path["groups"][0]["sessions"].append(["Next", 5, 5, "Apply", "Speak", "Review"])
        self.course["limit"] += 5
        self.entry["attempts"][0].update(tries=["30"])
        self.entry["attempts"].insert(1, dict(tries=[], criteria=[True], ok=True,
                                                hint=False, shown=False))
        self.entry.update(step=2, unlocked=2)
        self.prefs["decisions"] = [decision(targetLesson=2), decision(check=2, status="confirmed")]
        with patch("source_check._as_of", return_value="2026-03-10"):
            self.assertEqual(len(self.report()["learnerProfile"]["observations"]), 2)
            self.assertEqual(self.report()["openingCorrection"]["check"], 1)
        with patch("source_check._as_of", return_value="2026-04-01"):
            data = self.report()
        self.assertNotIn("misread", json.dumps(data))
        self.assertNotIn("openingCorrection", data)
        remaining, = data["learnerProfile"]["observations"]
        self.assertEqual((remaining["check"], remaining["status"]), (2, "confirmed"))

    def test_incomplete_or_unattempted_work_cannot_anchor_decisions(self):
        for finished, tries, shown in [(None, ["180"], False), ("today", [], False),
                                       ("today", [], True)]:
            self.entry["finished"] = finished
            self.entry["attempts"][0].update(tries=tries, shown=shown)
            self.prefs["decisions"] = []
            self.assertEqual(self.report()["learnerProfile"]["observations"], [])
            self.prefs["decisions"] = [decision()]
            with self.assertRaises(ValueError):
                self.report()

    def test_validate_untrusted_fields_and_references(self):
        for invalid in [None, dict(goal=["a"]), dict(project="🚲" * 901), dict(ability="expert")]:
            self.state["profile"] = invalid
            with self.assertRaises(ValueError):
                self.report()
        self.state["profile"] = dict(project="🚲" * 900)
        self.report()
        for invalid in [dict(version=True), dict(clearedThrough=True), dict(clearedThrough=2),
                        dict(active=True), dict(decisions=""), dict(decisions=[decision(), decision()]),
                        dict(clearedThrough=1, decisions=[decision()])]:
            self.state["personalization"] = dict(self.prefs, **invalid)
            with self.subTest(fields=list(invalid)), self.assertRaises(ValueError):
                self.report()
        self.state["personalization"] = self.prefs
        for invalid in [decision(lesson=2), decision(check=True), decision(lesson=0), decision(check=0),
                        decision(targetLesson=True), decision(targetLesson=3), decision(targetLesson=1),
                        decision(status="tentative"), decision(status="removed", text="x"),
                        decision(status="confirmed", targetLesson=2), decision(status="dismissed", text="x"),
                        decision(status="confirmed", origin="unknown"), decision(origin="offline"),
                        decision(status="removed", approach="trace"), decision(approach="unknown"),
                        decision(text=" \t"), decision(text="x" * 1201), decision(text=True),
                        decision(interpretation="Teacher says...")]:
            self.prefs["decisions"] = [invalid]
            with self.subTest(fields=list(invalid)), self.assertRaises(ValueError):
                self.report()


if __name__ == "__main__":
    unittest.main()
