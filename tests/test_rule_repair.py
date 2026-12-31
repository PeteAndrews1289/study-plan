"""A correct result can only retire a faulty rule if it discriminates between methods."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))

from adaptive_feedback import choose_feedback, feedback_guide, pending_objectives
from answer_review import validate_findings
from feedback_cases import draft, sample
from review_protocol import decode_response, request
from revise_workbook import read_saved
from tutor_review import evidence, revised_page
from tutor_server import _render


def example():
    course, state = sample("challenge")
    first = course["paths"][0]["lessons"][0]
    state["paths"][0]["log"][0]["attempts"][0]["reasoning"] = (
        "I go south when the page is upright, otherwise west.")
    first["tutor"]["answerReviews"][0].update(
        method="flawed", explanation="You used the page rotation to choose the return heading.")
    reply = draft("challenge")
    reply["feedback"]["answerReviews"][0].update(
        methodQuote="reverses my westward walk",
        repair=dict(lesson=1, check=1, prediction="south"))
    return course, state, reply


def build():
    c, p, reply = example()
    return evidence(c, p), reply


def extra_check(info, *, ungraded=False, bare=False):
    history = info["history"][-1]
    check = dict(history["checks"][-1], prompt="Walk south from a gate. Which way takes you back?",
                 attempts=["north"], beforeFeedback="I reversed the walk south.")
    if bare:
        del check["beforeFeedback"]
    if ungraded:
        check["ungraded"] = True
    history["checks"].append(check)
    tasks = info["submittedLesson"]["steps"]
    tasks.insert(-1, dict(tasks[0], prompt=check["prompt"], answers=["north"]))
    if not ungraded:
        info["answerReviewTargets"].append(dict(check=len(history["checks"]), source="attempts[0]",
                                                 methodAvailable=not bare, firstMatched=True))
    info["feedbackGuide"] = feedback_guide(info)


class RuleRepairTests(unittest.TestCase):
    def test_changed_answer_with_compatible_shortcut_keeps_rule_open(self):
        course, state, reply = example()
        state["paths"][0]["log"][0]["attempts"][0]["reasoning"] = (
            "Always go east except after walking north. Then go south.")
        row = reply["feedback"]["answerReviews"][0]
        del row["repair"], row["methodQuote"]
        page = _render(course, state)
        info = evidence(*read_saved(page))
        self.assertEqual(info["feedbackGuide"]["openRules"], [dict(objectiveId="target", lesson=1, check=1)])
        self.assertIn("prediction", json.dumps(request(info)["responseSchema"]))
        updated, saved = read_saved(revised_page(page, decode_response(info, json.dumps(reply))))
        tutor = updated["paths"][0]["lessons"][1]["tutor"]
        self.assertEqual(tutor["feedbackMove"]["reason"], "recheck")
        skill = evidence(updated, saved)["learningMeasurement"]["items"][0]
        self.assertEqual((skill["action"], skill["openRules"]), ("repair", 1))
        self.assertFalse(tutor["feedbackMove"]["verified"])
        self.assertEqual(tutor["skills"][0]["status"], "unknown")
        self.assertEqual(saved["paths"], state["paths"])

    def test_same_answer_can_demonstrate_repair_and_only_the_reference_is_saved(self):
        course, state, reply = example()
        task = course["paths"][0]["lessons"][1]["steps"][0]
        task.update(prompt="Turn the page sideways. Walk north from a hut. Which heading takes you back?",
                    answers=["south"], success="Reverse the walk north.")
        attempt = state["paths"][0]["log"][1]["attempts"][1]
        attempt.update(tries=["south"], input="south", reasoning="South reverses north even on a turned page.")
        row = reply["feedback"]["answerReviews"][0]
        row.update(methodQuote="reverses north", explanation="Page rotation would give west, but you reversed north.")
        row["repair"]["prediction"] = "west"
        page = _render(course, state)
        info = evidence(*read_saved(page))
        response = decode_response(info, json.dumps(reply))
        updated, saved = read_saved(revised_page(page, response))
        tutor = updated["paths"][0]["lessons"][1]["tutor"]
        self.assertEqual(tutor["feedbackMove"]["reason"], "demonstrated")
        self.assertNotIn("openRules", evidence(updated, saved)["learningMeasurement"]["items"][0])
        finding = tutor["answerReviews"][0]
        self.assertNotIn("methodQuote", finding)
        self.assertEqual(finding["repair"], dict(lesson=1, check=1))
        self.assertEqual(saved["paths"], state["paths"])
        finding["repair"]["lesson"] = 2
        with self.assertRaisesRegex(ValueError, "earlier lesson"):
            read_saved(_render(updated, saved))

    def test_repair_requires_the_matching_open_rule_and_a_first_explanation(self):
        info, reply = build()
        for edit in (dict(check=2), dict(lesson=2), dict(lesson=True), dict(prediction="east"),
                     dict(prediction=" "), dict(prediction="s" * 241)):
            changed = deepcopy(reply)
            changed["feedback"]["answerReviews"][0]["repair"].update(edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                decode_response(info, json.dumps(changed))
        for edit in (dict(methodQuote=""), dict(methodQuote="I chose east."), dict(method="unseen"),
                     dict(result="ambiguous")):
            changed = deepcopy(reply)
            changed["feedback"]["answerReviews"][0].update(edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                decode_response(info, json.dumps(changed))

    def test_assisted_duplicated_ungraded_and_cross_objective_work_cannot_close_a_rule(self):
        for edit in (dict(hint=True), dict(solution=True), dict(attempts=["south", "east"]),
                     dict(dialogue=[dict(response="A later explanation")]), dict(objectiveId="another"),
                     dict(confidence="guessing"), dict(ungraded=True)):
            info, reply = build()
            info["history"][-1]["checks"][0].update(edit)
            info["feedbackGuide"] = feedback_guide(info)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                validate_findings(info, reply["feedback"])
        info, reply = build()
        info["history"][-1]["checks"][0]["prompt"] = info["history"][0]["checks"][0]["prompt"]
        info["feedbackGuide"] = feedback_guide(info)
        with self.assertRaises(ValueError):
            validate_findings(info, reply["feedback"])

    def test_ungraded_later_item_cannot_hide_a_correct_answer_with_a_faulty_rule(self):
        info = evidence(*sample("explain"))
        extra_check(info, ungraded=True)
        self.assertFalse(info["feedbackGuide"]["complete"])
        move = choose_feedback(info, draft("explain")["feedback"])
        self.assertEqual((move["action"], move["reason"], move["check"]), ("explain", "reasoning", 1))
        self.assertFalse(move["verified"])

    def test_earlier_repair_followed_by_a_bare_answer_survives_next_review(self):
        info, reply = build()
        extra_check(info, bare=True)
        feedback = reply["feedback"]
        feedback["answerReviews"].append(dict(check=2, result="valid", method="unseen", basis="",
                                              explanation="A correct result with no explanation."))
        validate_findings(info, feedback)
        self.assertEqual(pending_objectives(info, feedback), set())
        self.assertEqual(choose_feedback(info, feedback)["reason"], "unverified")
        info["history"][-1]["review"] = feedback
        info["history"].append(dict(info["history"][-1], number=3))
        self.assertEqual(feedback_guide(info)["recheck"], [])

    def test_same_lesson_repair_must_refer_to_an_actual_prior_flaw(self):
        info = evidence(*sample("explain"))
        extra_check(info)
        feedback = draft("explain")["feedback"]
        feedback["answerReviews"].append(dict(
            check=2, result="valid", method="sound", methodQuote="reversed the walk", basis="",
            explanation="The return is north. Always heading east fails.",
            repair=dict(lesson=2, check=1, prediction="east")))
        validate_findings(info, feedback)
        self.assertEqual(pending_objectives(info, feedback), set())
        feedback["answerReviews"][0]["method"] = "incomplete"
        with self.assertRaisesRegex(ValueError, "open rule"):
            validate_findings(info, feedback)

    def test_choice_needs_an_actual_different_option(self):
        info, reply = build()
        task = info["submittedLesson"]["steps"][0]
        task.update(kind="choice", choices=["west", "east", "south"], correct=1)
        validate_findings(info, reply["feedback"])
        for value in ("outside the list", "1", "east"):
            reply["feedback"]["answerReviews"][0]["repair"]["prediction"] = value
            with self.assertRaisesRegex(ValueError, "different listed choice"):
                validate_findings(info, reply["feedback"])

    def test_repair_of_one_rule_keeps_the_other_one_open_on_the_same_objective(self):
        info, reply = build()
        first = info["history"][0]
        second = deepcopy(first)
        second.update(number=2)
        second["checks"][0].update(prompt="Walk south. Which way back?", attempts=["north"],
                                    beforeFeedback="The way back always points north.")
        info["history"][-1]["number"] = 3
        info["history"].insert(1, second)
        info["feedbackGuide"] = feedback_guide(info)
        self.assertEqual([r["lesson"] for r in info["feedbackGuide"]["openRules"]], [1, 2])
        feedback = reply["feedback"]
        feedback["answerReviews"][0]["repair"].update(lesson=2, prediction="north")
        validate_findings(info, feedback)
        self.assertEqual(pending_objectives(info, feedback), {"target"})
        self.assertEqual(choose_feedback(info, feedback)["reason"], "recheck")
        info["history"][-1]["review"] = feedback
        info["history"].append(dict(info["history"][-1], number=4))
        self.assertEqual(feedback_guide(info)["openRules"], [dict(lesson=1, check=1, objectiveId="target")])

    def test_literal_numeric_answer_needs_a_distinct_parseable_prediction(self):
        info, reply = build()
        info["submittedLesson"]["steps"][0].update(answers=["4"])
        info["history"][-1]["checks"][0]["attempts"] = ["4"]
        repair = reply["feedback"]["answerReviews"][0]["repair"]
        for wrong in ("x = 4", "4.00", "8/2", "4", "1/0", "four"):
            repair["prediction"] = wrong
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                validate_findings(info, reply["feedback"])
        repair["prediction"] = "3"
        validate_findings(info, reply["feedback"])

    def test_mixed_numeric_and_unit_aliases_cannot_disguise_the_same_prediction(self):
        info, reply = build()
        task = info["submittedLesson"]["steps"][0]
        task.update(answers=["4 seconds", "4", "4 s"])
        info["history"][-1]["checks"][0]["attempts"] = ["4 seconds"]
        repair = reply["feedback"]["answerReviews"][0]["repair"]
        for value in ("4.0", "8/2", "x = 4"):
            repair["prediction"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_findings(info, reply["feedback"])
        repair["prediction"] = "3"
        validate_findings(info, reply["feedback"])
        self.assertEqual(task["answers"], ["4 seconds", "4", "4 s"])

    def test_changed_code_or_updated_evidence_can_differentiate_identical_prompts(self):
        info, reply = build()
        original, current = [entry["checks"][0] for entry in info["history"]]
        original["prompt"] = "What does this print?"
        current["prompt"] = " WHAT does this print! "
        self.assertEqual(feedback_guide(info)["contrast"], [])
        for key, a, b in [("code", "print('south')", "print('east')"),
                          ("caseUpdate", dict(evidence="wind south"), dict(evidence="wind east"))]:
            original[key], current[key] = a, b
            info["feedbackGuide"] = feedback_guide(info)
            self.assertEqual(info["feedbackGuide"]["contrast"], [1])
            validate_findings(info, reply["feedback"])
            del original[key], current[key]

    def test_open_work_repair_must_be_bound_to_the_task_and_visible_before_criteria(self):
        info, reply = build()
        task = info["submittedLesson"]["steps"][0]
        task.update(kind="practice", prompt="Draw a return route and explain the direction.")
        current = info["history"][-1]["checks"][0]
        current.update(kind="practice", attempts=[], prompt=task["prompt"], status="reported",
                       beforeCriteria="East reverses my westward walk.")
        info["answerReviewTargets"] = [dict(check=1, methodAvailable=True, source="beforeCriteria")]
        info["feedbackGuide"] = feedback_guide(info)
        row = reply["feedback"]["answerReviews"][0]
        with self.assertRaisesRegex(ValueError, "task requirement"):
            validate_findings(info, reply["feedback"])
        row["basis"] = "Draw a return route"
        row["repair"]["prediction"] = "Draw a southbound arrow."
        validate_findings(info, reply["feedback"])
        self.assertFalse(choose_feedback(info, reply["feedback"])["verified"])
        row["repair"]["prediction"] = current["beforeCriteria"]
        with self.assertRaisesRegex(ValueError, "conflicting action"):
            validate_findings(info, reply["feedback"])


if __name__ == "__main__":
    unittest.main()
