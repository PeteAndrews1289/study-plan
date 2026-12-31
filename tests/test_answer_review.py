"""Separate automated answers, alternative reasoning, source status and saved attempts."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / ".agents/skills/study-plan/scripts"), str(ROOT / "tools")]

from answer_cases import examples, sample
from answer_review import review_targets, validate_findings
from extended_learner_cases import additional_cases
from learner_cases import cases
from review_protocol import decode_response, request
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render
import ollama_reviewer
import test_source_review


def draft():
    rows = [dict(check=i, result=result, method=method, basis=prompt, explanation=explanation)
            for i, ((_, prompt, _, _, _, result, method), explanation) in enumerate(zip(examples(), (
                "Switch and swap both tell the actors to exchange positions.",
                "Three pairs use three times the clay. You kept the rate constant.",
                "The join works both ways. Either color can start.",
                "Two of four is half here. With one relevant passage in four, always choosing half misses a quarter.",
                "The first letter must be uppercase.",
                "The question leaves the count per tray open.",
                "Approval alone leaves the badge condition unmet. Refuse and deny both fit.",
                "The key is wrong. 1980 comes before 1990.")), 1)]
    rows[3]["methodQuote"] = "always gives half relevant results"
    return dict(mode="review", skills=[dict(objectiveId="target", status="unknown",
                                           evidence="The key needs correction.", probe="Which date is earlier?")],
                feedback=dict(observed="You counted pairs.", focus="Choose the denominator.",
                              plan="Try a different retrieval example.", verify="Explain which count belongs on top.",
                              answerReviews=rows))


class AnswerReviewTests(unittest.TestCase):
    def setUp(self):
        self.page = _render(*sample())
        self.info = evidence(*read_saved(self.page))
        self.draft = draft()

    def test_first_submissions_and_finding_history_survive_an_unchanged_progress_roundtrip(self):
        targets = self.info["answerReviewTargets"]
        self.assertEqual(len(targets), 8)
        self.assertEqual([row["firstMatched"] for row in targets],
                         [False, True, False, True, False, False, False, True])
        self.assertFalse(targets[0]["methodAvailable"])
        self.assertTrue(targets[3]["methodAvailable"])
        self.assertIn("answerReviews", request(self.info)["responseSchema"]["properties"]["feedback"]["required"])
        # Even a key match on the last check cannot settle a disputed interpretation.
        self.draft["skills"][0]["status"] = "independent"
        reply = decode_response(self.info, json.dumps(self.draft))
        course, saved = read_saved(revised_page(self.page, reply))
        self.assertEqual(saved["paths"], sample()[1]["paths"])
        updated = evidence(course, saved)
        self.assertNotIn("answerReviewTargets", updated)
        expected = deepcopy(self.draft["feedback"]["answerReviews"])
        del expected[3]["methodQuote"]
        self.assertEqual(updated["history"][0]["review"]["answerReviews"], expected)
        self.assertEqual(updated["history"][0]["review"]["skills"][0]["status"], "unknown")
        self.assertEqual(updated["history"][0]["checks"][0]["attempts"], ["switch places"])
        self.assertEqual(updated["history"][0]["checks"][-1]["status"], "independent")
        rows = course["paths"][0]["lessons"][0]["tutor"]["answerReviews"]
        for bad in (0, True, 2, 99):
            rows[0]["check"] = bad
            with self.assertRaises(ValueError):
                read_saved(_render(course, saved))

    def test_reject_reassigned_findings_unseen_methods_and_invented_requirements(self):
        rows = self.draft["feedback"]["answerReviews"]
        for edit in [dict(check=0), dict(check=True), dict(check=2), dict(method="sound"),
                     dict(result="invalid", basis=""), dict(basis="Use the verb swap"),
                     dict(basis="swap places"), dict(explanation=" "), dict(explanation="a" * 481),
                     dict(ok=True), dict(method="correct")]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                changed = deepcopy(self.draft)
                changed["feedback"]["answerReviews"][0].update(edit)
                decode_response(self.info, json.dumps(changed))
        for changed in (rows[:-1], rows[::-1], [], None):
            with self.assertRaises(ValueError):
                feedback = dict(self.draft["feedback"], answerReviews=changed)
                validate_findings(self.info, feedback)
        del self.draft["feedback"]["answerReviews"]
        with self.assertRaises(ValueError):
            decode_response(self.info, json.dumps(self.draft))

    def test_only_original_work_on_resolved_unblocked_checks(self):
        lesson = dict(steps=[dict(kind="practice", prompt="Demonstrate it.")] * 3)
        checks = [dict(response="After the criteria."), dict(beforeCriteria="Private", ungraded=True),
                  dict(beforeCriteria="First explanation.", response="Changed after comparison.")]
        self.assertEqual(review_targets(lesson, checks), [
            dict(check=3, source="beforeCriteria", methodAvailable=True)])
        _, course, progress, *_ = next(cases())
        a = progress["paths"][0]["log"][0]["attempts"][0]
        a.update(tries=[], shown=True, reasoning="An unsent draft.")
        info = evidence(*read_saved(_render(course, progress)))
        self.assertNotIn("answerReviewTargets", info)
        self.assertNotIn("An unsent draft.", json.dumps(request(info)))

    def test_correct_answer_with_flawed_reasoning_requires_a_fresh_probe(self):
        name, course, state, *_ = next(cases())
        attempt = state["paths"][0]["log"][0]["attempts"][0]
        attempt["reasoning"] = "I always triple the number, however many pancakes I need."
        page = _render(course, state)
        info = evidence(*read_saved(page))
        self.assertTrue(info["answerReviewTargets"][0]["firstMatched"])
        self.assertTrue(info["answerReviewTargets"][0]["methodAvailable"])
        proposal = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf8"))[name]
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(proposal))
        proposal["feedback"]["answerReviews"] = [
            dict(check=1, result="valid", method="flawed", basis="For six",
                 explanation="Tripling works for six. Four is two pairs so the recipe needs twice as much.")]
        with self.assertRaisesRegex(ValueError, "exact phrase"):
            decode_response(info, json.dumps(proposal))
        proposal["feedback"]["answerReviews"][0]["methodQuote"] = "I always triple the number"
        received = decode_response(info, json.dumps(proposal))
        updated, saved = read_saved(revised_page(page, received))
        review = updated["paths"][0]["lessons"][0]["tutor"]
        self.assertEqual(review["skills"][0]["status"], "unknown")
        self.assertEqual(saved["paths"], state["paths"])

    def test_source_filter_keeps_check_numbers_and_withdraws_expired_findings(self):
        fixture = test_source_review.SourceReviewTests()
        fixture.setUp()
        info = evidence(fixture.course, fixture.progress)
        self.assertEqual([row["check"] for row in info["answerReviewTargets"]], [2])
        row = dict(check=2, result="valid", method="unseen", basis="", explanation="The point came first.")
        fixture.first["tutor"] = dict(answerReviews=[row])
        fixture.course["sources"][1]["reviewOn"] = "2001-01-02"
        info = evidence(fixture.course, fixture.progress)
        self.assertNotIn("The point came first.", json.dumps(request(info)))
        self.assertTrue(info["history"][0]["review"]["historical"])

    def test_portable_match_modes_and_legacy_replies(self):
        name, course, progress, *_ = next(cases())
        page = _render(course, progress)
        info = evidence(*read_saved(page))
        original = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf8"))[name]
        for mode in (None, "number", "words", "unordered"):
            proposal = deepcopy(original)
            if mode:
                proposal["next"]["steps"][0]["match"] = mode
            reply = decode_response(info, json.dumps(proposal))
            after, state = read_saved(revised_page(page, reply))
            self.assertEqual(after["paths"][0]["lessons"][1]["steps"][0].get("match"), mode)
            self.assertEqual(state["paths"], progress["paths"])
        proposal["next"]["steps"][0]["match"] = "fuzzy"
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(proposal))

    def test_shared_coach_definitions_fit_the_existing_local_adapter_limit(self):
        _, course, progress, *_ = next(row for row in additional_cases(ROOT) if row[0] == "Sai")
        packet = request(evidence(course, progress))
        materials = dict(evidence=ollama_reviewer.outline(packet["evidence"]),
                         expected_response=ollama_reviewer.shape_for_model(packet)[0])
        self.assertLessEqual(len(json.dumps(materials, ensure_ascii=False, separators=(",", ":")).encode()), 60000)


if __name__ == "__main__":
    unittest.main()
