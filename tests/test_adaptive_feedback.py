"""Replay one learner four ways, then change the evidence and the available time."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))

from adaptive_feedback import choose_feedback, feedback_guide, pending_objectives
from feedback_cases import EXAMPLES, draft, reviewed, sample
from learner_cases import cases
from review_protocol import decode_response, request
from revise_workbook import read_saved
from tutor_review import evidence, revised_page
from tutor_server import _render


def review(course, progress, body):
    page = _render(course, progress)
    info = evidence(*read_saved(page))
    return read_saved(revised_page(page, decode_response(info, json.dumps(body))))


def decision(info, body):
    info["feedbackGuide"] = feedback_guide(info)
    return choose_feedback(info, body["feedback"])


class AdaptiveFeedbackTests(unittest.TestCase):
    def test_same_confident_answer_changes_the_actual_opening_without_changing_work_or_time(self):
        for action in EXAMPLES:
            with self.subTest(action=action):
                course, original = sample(action)
                info = evidence(course, original)
                self.assertEqual(info["adaptation"]["action"], "stretch")
                changed, progress = read_saved(reviewed(action))
                self.assertEqual(progress["paths"][0]["log"], original["paths"][0]["log"])
                path = changed["paths"][0]
                self.assertEqual([s[2] for s in path["groups"][0]["sessions"]], [4, 5, 5])
                tutor = path["lessons"][1]["tutor"]
                self.assertEqual(tutor["feedbackMove"]["action"], action)
                self.assertEqual(tutor["feedbackMove"]["verified"], action == "challenge")
                self.assertEqual(tutor["mode"], "advance" if action == "challenge" else "review")
                self.assertEqual("adaptation" in tutor, action == "challenge")
                self.assertEqual(tutor["skills"][0]["probe"], path["lessons"][2][tutor["mode"]])
                if action in ("question", "explain"):
                    self.assertEqual(tutor["skills"][0]["status"], "unknown")
                self.assertNotIn("methodQuote", tutor["answerReviews"][0])
                report = evidence(changed, progress)
                self.assertEqual(report["history"][-1]["review"]["feedbackMove"], tutor["feedbackMove"])
                self.assertNotIn("feedbackGuide", report)

    def test_preference_or_learner_question_blocks_extra_tasks_even_for_plain_older_replies(self):
        for override, expected in [({"feedbackPreference": "direct"}, "explain"),
                                   ({"feedbackPreference": "brief"}, "move-on"),
                                   ({"question": "Can I try a different route?"}, "move-on")]:
            for action in ("challenge", "move-on"):
                c, p = sample(action)
                p["paths"][0]["log"][1].update(override)
                body = draft(action)
                if action == "move-on":
                    del body["feedback"]["answerReviews"]
                saved, _ = review(c, p, body)
                tutor = saved["paths"][0]["lessons"][1]["tutor"]
                self.assertEqual(tutor["feedbackMove"]["action"], expected)
                self.assertNotIn("adaptation", tutor)

    def test_question_requires_one_safe_exact_quote_and_no_duplicate_in_feedback(self):
        for text in ("What next?", "Why west of camp? And why now?", "west of camp is enough.",
                     "Open https://example.org for west of camp?", "Why WEST of camp?"):
            body = draft("question")
            body["next"]["review"] = text
            with self.subTest(text=text), self.assertRaises(ValueError):
                review(*sample("question"), body)
        body = draft("question")
        body["feedback"]["verify"] = body["next"]["review"]
        with self.assertRaisesRegex(ValueError, "warm-up only"):
            review(*sample("question"), body)
        body = draft("question")
        body["feedback"]["answerReviews"][0]["methodQuote"] = "I chose east."
        with self.assertRaisesRegex(ValueError, "exact phrase"):
            review(*sample("question"), body)

    def test_local_punctuation_and_first_reasoning_only(self):
        c, p = sample("question")
        p["paths"][0]["log"][1]["attempts"][1]["reasoning"] = "門は西です"
        body = draft("question")
        body["feedback"]["answerReviews"][0]["methodQuote"] = "門は西"
        body["next"]["review"] = "「門は西」と書きました。帰りの向きはどう決めましたか？"
        changed, _ = review(c, p, body)
        self.assertEqual(changed["paths"][0]["lessons"][1]["tutor"]["feedbackMove"]["action"], "question")
        del body["feedback"]["answerReviews"][0]["methodQuote"]
        changed, _ = review(c, p, body)
        self.assertEqual(changed["paths"][0]["lessons"][1]["tutor"]["feedbackMove"]["action"], "explain")

    def test_no_probe_or_challenge_when_opening_is_reserved_or_absent(self):
        for action in ("question", "challenge"):
            for reason in ("openingCorrection", "openingGap", "openingRecall", "replan", "nextMock",
                           "teachingPlan", "requiredMode", "no-slot", "mock", "slower", "review"):
                i = evidence(*sample(action))
                r = i["history"][-1]
                if reason == "no-slot":
                    del i["nextLesson"]
                elif reason == "mock":
                    r["mock"] = {}
                elif reason == "slower":
                    r["learner"]["pace"] = "slower"
                elif reason == "review":
                    r["self_rating"] = "review"
                else:
                    i[reason] = {}
                with self.subTest(action=action, reason=reason):
                    self.assertNotIn(decision(i, draft(action))["action"], ("question", "challenge"))

    def test_assistance_ends_optional_dialogue_without_reteaching_a_sound_repair(self):
        for flag in (dict(hint=True), dict(solution=True), dict(attempts=["north", "east"]),
                     dict(dialogue=[{"response": "My return reverses the outbound trip."}]),
                     dict(coach={"probe": {"prompt": "Why?"}})):
            for action in ("challenge", "question"):
                i = evidence(*sample(action))
                i["history"][-1]["checks"][0].update(flag)
                move = decision(i, draft(action))
                self.assertEqual(move["action"], "explain" if action == "question" else "move-on")
                self.assertFalse(move["verified"])

    def test_no_challenge_for_rewording_same_result_or_unreviewed_work(self):
        for flag in ("same-prompt", "same-answer", "other-goal", "guessing", "unsure", "withdrawn",
                     "no-review", "incomplete", "historical", "no-reason"):
            i = evidence(*sample("challenge"))
            earlier, latest = i["history"]
            prior, now = earlier["checks"][0], latest["checks"][0]
            if flag == "same-prompt":
                prior["prompt"] = "  " + now["prompt"].upper()
            elif flag == "same-answer":
                prior["attempts"] = [" East "]
            elif flag == "other-goal":
                prior["objectiveId"] = "different"
            elif flag in ("guessing", "unsure"):
                now["confidence"] = flag
            elif flag == "withdrawn":
                prior["ungraded"] = True
            elif flag == "no-review":
                del earlier["review"]
            elif flag == "incomplete":
                earlier["review"]["answerReviews"][0]["method"] = flag
            elif flag == "historical":
                earlier["review"]["historical"] = True
            else:
                del prior["beforeFeedback"]
            with self.subTest(flag=flag):
                self.assertEqual(decision(i, draft("challenge"))["action"], "move-on")

    def test_a_bare_success_does_not_clear_a_flaw_but_a_contrasting_sound_repair_does(self):
        for action in ("move-on", "challenge"):
            c, p = sample(action)
            c["paths"][0]["lessons"][0]["tutor"]["answerReviews"][0]["method"] = "flawed"
            i = evidence(c, p)
            self.assertEqual(i["feedbackGuide"]["recheck"], [1])
            body = draft(action)
            self.assertEqual(pending_objectives(i, body["feedback"]), {"target"} if action == "move-on" else set())
            saved, _ = review(c, p, body)
            tutor = saved["paths"][0]["lessons"][1]["tutor"]
            if action == "move-on":
                self.assertEqual(tutor["feedbackMove"]["reason"], "recheck")
                self.assertEqual(tutor["skills"][0]["status"], "unknown")
                del body["feedback"]["answerReviews"]
                self.assertEqual(decision(i, body)["reason"], "recheck")
            else:
                self.assertEqual(tutor["feedbackMove"]["reason"], "demonstrated")

    def test_equivalent_values_do_not_rule_out_the_same_shortcut(self):
        c, p = sample("challenge")
        for i, (prompt, answer) in enumerate([("One out of two?", "0.5"), ("Two out of four?", "1/2")]):
            step = c["paths"][0]["lessons"][i]["steps"][0]
            step.update(prompt=prompt, answers=["1/2"], match="number")
            attempt = p["paths"][0]["log"][i]["attempts"][i]
            attempt.update(tries=[answer], input=answer, reasoning="Divide the part by the total.")
        i = evidence(*read_saved(_render(c, p)))
        self.assertFalse(i["feedbackGuide"]["challenge"])
        c["paths"][0]["lessons"][0]["tutor"]["answerReviews"][0]["method"] = "flawed"
        i = evidence(*read_saved(_render(c, p)))
        self.assertEqual(i["feedbackGuide"]["contrast"], [])
        self.assertEqual(choose_feedback(i, draft("challenge")["feedback"])["reason"], "recheck")

    def test_prior_help_on_same_goal_today_blocks_challenge_after_a_success(self):
        i = evidence(*sample("challenge"))
        del i["adaptation"]
        checks = i["history"][-1]["checks"]
        checks.insert(0, dict(checks[0], hint=True, status="supported"))
        i["submittedLesson"]["steps"].insert(0, deepcopy(i["submittedLesson"]["steps"][0]))
        i["answerReviewTargets"].append(dict(i["answerReviewTargets"][0], check=2))
        guide = feedback_guide(i)
        self.assertEqual(guide["latest"], [2])
        self.assertFalse(guide["challenge"])

    def test_new_requests_require_findings_even_when_the_learner_only_gave_an_answer(self):
        i = evidence(*sample("move-on"))
        shape = request(i)["responseSchema"]["properties"]["feedback"]
        self.assertIn("answerReviews", shape["required"])
        self.assertNotIn("methodQuote", shape["properties"]["answerReviews"]["items"]["properties"])

    def test_one_slip_gets_a_correction_and_a_key_dispute_is_about_the_item(self):
        i = evidence(*sample("challenge"))
        body = draft("challenge")
        row = body["feedback"]["answerReviews"][0]
        row["result"] = "invalid"
        self.assertEqual(decision(i, body)["reason"], "item")
        i["answerReviewTargets"][0]["firstMatched"] = False
        self.assertEqual(decision(i, body)["reason"], "slip")
        row["result"] = "valid"
        self.assertEqual(decision(i, body)["reason"], "item")
        row["result"] = "unclear"
        self.assertEqual(decision(i, body)["reason"], "unclear")

    def test_a_different_objectives_gap_beats_optional_challenge_or_question(self):
        i = evidence(*sample("challenge"))
        body = draft("challenge")
        checks = i["history"][-1]["checks"]
        checks.append(dict(checks[0], objectiveId="other"))
        i["submittedLesson"]["steps"].insert(1, dict(i["submittedLesson"]["steps"][0], objectiveId="other"))
        i["answerReviewTargets"].append(dict(i["answerReviewTargets"][0], check=2))
        rows = body["feedback"]["answerReviews"]
        rows.append(dict(rows[0], check=2, method="flawed"))
        self.assertEqual(decision(i, body)["check"], 2)
        self.assertEqual(decision(i, body)["action"], "explain")
        checks[1]["ungraded"] = True
        rows.pop()
        i["answerReviewTargets"].pop()
        self.assertFalse(decision(i, body)["verified"])
        self.assertFalse(i["feedbackGuide"]["challenge"])

    def test_open_practice_uses_locked_writing_and_never_certifies_unheard_performance(self):
        _, course, progress, *_ = next(t for t in cases() if t[0] == "Nia")
        i = evidence(course, progress)
        body = draft("challenge")
        self.assertEqual(i["answerReviewTargets"][0]["source"], "beforeCriteria")
        self.assertEqual(decision(i, body)["reason"], "unverified")
        body["feedback"]["answerReviews"][0].update(method="incomplete", methodQuote="missed the train")
        self.assertEqual(decision(i, body)["action"], "question")
        self.assertIn("Choose the feedback move", request(i)["instructions"])

    def test_invalid_saved_state_and_host_selected_move_are_rejected(self):
        c, p = read_saved(reviewed("challenge"))
        for changes in (dict(action="guess"), dict(check=True), dict(check=2), dict(verified=False),
                        dict(objectiveId="elsewhere"), dict(verified=1), dict(reason="missing-link")):
            bad = deepcopy(c)
            bad["paths"][0]["lessons"][1]["tutor"]["feedbackMove"].update(changes)
            with self.assertRaises(ValueError):
                read_saved(_render(bad, p))
        c, p = sample("challenge")
        body = draft("challenge")
        body["feedback"]["feedbackMove"] = {"action": "challenge"}
        with self.assertRaises(ValueError):
            review(c, p, body)
        p["paths"][0]["log"][1]["feedbackPreference"] = "challenge"
        with self.assertRaisesRegex(ValueError, "direct or brief"):
            read_saved(_render(c, p))


if __name__ == "__main__":
    unittest.main()
