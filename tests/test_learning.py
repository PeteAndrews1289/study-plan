"""Reading links, credible evidence and changed cases in unfamiliar subjects."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import validate, validate_learning
from question_review import worksheet
from revise_workbook import check_evidence


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.course = json.loads((SKILL / "references/starter.json").read_text(encoding="utf8"))
        self.unit = self.course["paths"][0]["lessons"][0]
        self.trace, self.check, _ = self.unit["steps"]
        self.trace["teaches"] = ["cast", "entry"]
        self.check["learning"] = dict(purpose="apply", uses=["cast", "entry"])
        self.attempt = dict(tries=[1], hint=False, ok=True, shown=False)

    def test_link_must_be_to_a_real_earlier_explanation_in_this_route(self):
        validate(self.course)
        with self.assertRaisesRegex(ValueError, "earlier teaching"):
            validate_learning([self.check, self.trace])
        with self.assertRaisesRegex(ValueError, "once per route"):
            validate_learning([self.trace, self.trace])
        self.trace["claimIds"] = ["time"]
        with self.assertRaisesRegex(ValueError, "source claims"):
            validate_learning([self.trace, self.check])
        self.check["claimIds"] = ["time"]
        validate_learning([self.trace, self.check])

    def test_short_route_must_have_a_refresher_and_cannot_hide_an_invalid_full_route(self):
        self.unit["flex"] = dict(steps=[1], activity="Try it.", tradeoff="No demonstration.")
        with self.assertRaisesRegex(ValueError, "earlier teaching"):
            validate(self.course)
        self.check["coach"] = dict(prerequisite=dict(title="On stage", text="An exit removes one name."))
        validate(self.course)
        self.check["learning"]["uses"].append("never-taught")
        with self.assertRaisesRegex(ValueError, "earlier teaching"):
            validate(self.course)

    def test_linked_checks_cannot_masquerade_as_performances_or_standalone_recalls(self):
        self.check["learning"]["purpose"] = "perform"
        with self.assertRaisesRegex(ValueError, "practical task"):
            validate(self.course)
        self.check["learning"]["purpose"] = "recall"
        task = dict(self.check, prompt="A fresh scene")
        del task["objectiveId"]
        self.course["objectives"][0]["recallChecks"] = [task]
        with self.assertRaisesRegex(ValueError, "outside recallChecks"):
            validate(self.course)

    def test_a_protected_check_cannot_depend_on_hidden_or_rewritable_teaching(self):
        self.check["teaching"] = {}
        with self.assertRaisesRegex(ValueError, "own practice"):
            validate_learning([self.trace, self.check])
        del self.check["teaching"]
        self.check["claimIds"] = ["protected"]
        with self.assertRaisesRegex(ValueError, "source-protected"):
            validate_learning([self.trace, self.check])

    def test_only_submitted_reasons_are_visible_and_they_still_need_review(self):
        def signal(**updates):
            return check_evidence(self.check, dict(self.attempt, **updates), {})
        self.assertEqual(signal()["learning"]["nextAction"], "ask-why")
        item = signal(reasoning="I guessed the last animal.")
        self.assertEqual(item["learning"]["nextAction"], "inspect-work")
        self.assertEqual(item["learning"]["evidence"], "selection")
        for changes in [dict(tries=[], shown=True), dict(tries=[], ok=False), dict(ungraded=True)]:
            self.assertNotIn("PRIVATE", json.dumps(signal(reasoning="PRIVATE", **changes)))
        self.assertEqual(signal(hint=True)["learning"]["nextAction"], "retry-unaided")
        self.check["learning"]["purpose"] = "recall"
        self.assertEqual(signal()["learning"]["nextAction"], "recall-later")
        self.check["learning"]["purpose"] = "practice"
        self.assertEqual(signal()["learning"]["nextAction"], "change-case")

    def test_performance_needs_observation_and_accepts_an_accurate_first_attempt(self):
        data = json.loads((ROOT / "examples/drawing.json").read_text(encoding="utf8"))
        task = data["paths"][0]["lessons"][0]["steps"][2]
        row = next(r for r in worksheet(data)["items"] if r["view"].get("purpose") == "perform")
        self.assertIn("observable", row["challenge"])
        self.assertNotIn("changedFact", row["challenge"])
        attempt = dict(self.attempt, tries=[], criteria=[True] * len(task["criteria"]))
        item = check_evidence(task, attempt, {})
        self.assertEqual(item["learning"]["nextAction"], "observe")
        attempt["beforeCriteria"] = "The near and far edges look closer."
        self.assertEqual(check_evidence(task, attempt, {})["learning"]["nextAction"], "inspect-work")
