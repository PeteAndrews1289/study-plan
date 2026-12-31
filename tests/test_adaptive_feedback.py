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
from learner_cases import attempt, cases, telling
from review_protocol import decode_response, request
from revise_workbook import read_saved
from tutor_review import evidence, revised_page
from tutor_server import _render


def review(course, progress, body):
    page = _render(course, progress)
    info = evidence(*read_saved(page))
    return read_saved(revised_page(page, decode_response(info, json.dumps(body))))


def declined_question(preference):
    """A reviewer wrongly sent a personalized follow-up despite the learner's choice."""
    course, progress = sample("question")
    progress["paths"][0]["log"][1]["feedbackPreference"] = preference
    return course, progress, draft("question")


def decision(info, body):
    info["feedbackGuide"] = feedback_guide(info)
    return choose_feedback(info, body["feedback"])


def cold_return(opening, action="challenge", *, day=10, focus="recall"):
    """Independent work after a cold opening tests the same objective twice."""
    course, progress = sample(action)
    task = dict(course["paths"][0]["lessons"][0]["steps"][0], title="Market", minutes=1,
                prompt="Walk east to a market. Which way takes you back? Use a lowercase word.",
                answers=["west"], hint="Reverse the direction.", success="West reverses east.")
    del task["objectiveId"]
    if focus:
        task["reviewFocus"] = focus
    course["objectives"][0]["recallChecks"] = [task]
    entry = progress["paths"][0]["log"][1]
    entry.update(started=f"2026-01-{day:02d}T09:00:00Z", finished=f"2026-01-{day:02d}T09:05:00Z",
                 recallOpening=dict(objectiveId="target", check=1))
    entry["attempts"][0] = opening
    return course, progress


class AdaptiveFeedbackTests(unittest.TestCase):
    def test_practice_success_does_not_erase_a_cold_setback_or_unverified_return(self):
        for opening, day, focus, outcome in (
                (attempt("east", "west"), 10, "recall", "miss"),
                (attempt("west", hint_after=0), 10, "recall", "supported"),
                (attempt("west", rating="unsure"), 10, "recall", "uncertain"),
                (attempt(ok=False, skipped=True), 10, "recall", "skipped"),
                (attempt("west"), 10, "recall", "independent"),
                (attempt("west"), 4, None, "independent")):
            with self.subTest(outcome=outcome, day=day):
                course, progress = cold_return(opening, day=day, focus=focus)
                info = evidence(*read_saved(_render(course, progress)))
                item = info["learningMeasurement"]["items"][0]
                self.assertEqual(item["delayed"]["outcome"], outcome)
                self.assertEqual(item["latest"]["outcome"], "independent")
                self.assertNotIn("adaptation", info)
                self.assertEqual(info["feedbackGuide"]["recallRetry"], [1])
                self.assertFalse(info["feedbackGuide"]["challenge"])
                body = draft("challenge")
                del body["adaptation"]
                saved, state = review(course, progress, body)
                self.assertEqual(state["paths"][0]["log"], progress["paths"][0]["log"])
                _, lesson, following = saved["paths"][0]["lessons"]
                tutor = lesson["tutor"]
                self.assertEqual(tutor["mode"], "review")
                self.assertNotIn("adaptation", tutor)
                self.assertEqual(tutor["feedbackMove"], dict(action="explain", reason="recall",
                                 verified=False, check=1, objectiveId="target"))
                self.assertEqual(tutor["skills"][0]["probe"], following["review"])
                self.assertEqual(tutor["answerReviews"][0]["method"], "sound")

    def test_a_self_reported_performance_needs_observation_even_after_a_sound_answer(self):
        course, progress = cold_return(telling("I turned west to retrace the walk.", "confident", True))
        course["objectives"][0]["recallChecks"][0] = dict(
            kind="practice", label="Walk", title="Market", minutes=1, prompt="Show the return from an eastward walk.",
            hint="Reverse your outward walk.", criteria=["I faced west.", "I explained why west reverses east."])
        info = evidence(*read_saved(_render(course, progress)))
        self.assertEqual(info["learningMeasurement"]["items"][0]["action"], "observe")
        self.assertEqual(decision(info, draft("challenge"))["reason"], "recall")

    def test_legacy_reply_uses_a_fresh_recall_review_even_without_confidence_or_findings(self):
        course, progress = cold_return(attempt("east", "west"), "move-on")
        del course["paths"][0]["lessons"][0]["tutor"]
        del progress["paths"][0]["log"][1]["attempts"][1]["confidence"]
        body = draft("move-on")
        del body["feedback"]["answerReviews"], body["adaptation"]
        for mode in ("review", "advance"):
            body["mode"] = mode
            saved, _ = review(course, progress, body)
            _, lesson, following = saved["paths"][0]["lessons"]
            self.assertEqual(lesson["tutor"]["mode"], "review")
            self.assertEqual(lesson["tutor"]["feedbackMove"]["reason"], "recall")
            self.assertEqual(lesson["tutor"]["skills"][0]["probe"], following["review"])
        body["next"]["review"] = course["objectives"][0]["recallChecks"][0]["prompt"]
        with self.assertRaisesRegex(ValueError, "fresh opening"):
            review(course, progress, body)

    def test_a_clean_delayed_return_with_sound_practice_can_still_earn_transfer(self):
        course, progress = cold_return(attempt("west"), focus=None)
        saved, _ = review(course, progress, draft("challenge"))
        tutor = saved["paths"][0]["lessons"][1]["tutor"]
        self.assertEqual(tutor["mode"], "advance")
        self.assertEqual(tutor["feedbackMove"]["action"], "challenge")
        self.assertTrue(tutor["feedbackMove"]["verified"])

    def test_later_independent_work_can_recover_without_erasing_the_original_miss(self):
        course, progress = cold_return(attempt("east", "west"))
        body = draft("challenge")
        del body["adaptation"]
        course, progress = review(course, progress, body)
        log = progress["paths"][0]["log"]
        log[2] = dict(log[1], started="2026-01-14T09:00:00Z", finished="2026-01-14T09:05:00Z",
                      notes="I chose north.", beforeRubric="I chose north.", attempts=[
                          attempt(ok=False), attempt("north", rating="confident", reasoning="North reverses south."),
                          attempt(ok=False, shown=True)])
        del log[2]["recallOpening"]
        progress["current"] = 2
        del body["next"]
        body["feedback"]["answerReviews"][0]["explanation"] = "North reverses south."
        course, progress = review(course, progress, body)
        item = evidence(course, progress)["learningMeasurement"]["items"][0]
        self.assertEqual(item["delayed"]["outcome"], "miss")
        self.assertEqual(item["action"], "transfer")
        self.assertTrue(course["paths"][0]["lessons"][2]["tutor"]["feedbackMove"]["verified"])

    def test_a_missed_opening_does_not_block_a_different_skill(self):
        course, progress = cold_return(attempt("east", "west"))
        bank = course["objectives"][0].pop("recallChecks")
        course["objectives"].append(dict(id="other", area="Navigation", label="Face the opposite way",
                                         criterion="Identify the opposite heading.", recallChecks=bank))
        steps = course["paths"][0]["lessons"][0]["steps"]
        steps[0]["minutes"] -= 1
        steps.insert(1, dict(steps[0], minutes=1, objectiveId="other", title="About face",
                             prompt="Face south. Turn halfway around. Which way are you facing?", answers=["north"]))
        log = progress["paths"][0]["log"]
        log[0]["attempts"].insert(1, attempt("north"))
        log[0].update(step=2, unlocked=2)
        log[1]["recallOpening"]["objectiveId"] = "other"
        course, progress = review(course, progress, draft("challenge"))
        move = course["paths"][0]["lessons"][1]["tutor"]["feedbackMove"]
        self.assertEqual((move["action"], move["objectiveId"]), ("challenge", "target"))
        self.assertEqual(evidence(course, progress)["learningMeasurement"]["items"][1]["action"], "retry")

    def test_cold_review_keeps_the_requested_style_and_prioritizes_a_flawed_method(self):
        for pref, action, reason in (("direct", "challenge", "requested"), ("brief", "challenge", "recall"),
                                     ("brief", "explain", "reasoning")):
            with self.subTest(pref=pref, action=action):
                course, progress = cold_return(attempt("east", "west"), action)
                progress["paths"][0]["log"][1]["feedbackPreference"] = pref
                body = draft(action)
                del body["adaptation"]
                body["mode"] = "review"
                saved, _ = review(course, progress, body)
                _, lesson, following = saved["paths"][0]["lessons"]
                tutor = lesson["tutor"]
                self.assertEqual(tutor["feedbackMove"]["reason"], reason)
                self.assertEqual(tutor["skills"][0]["probe"], following["review"])
                self.assertFalse(tutor["feedbackMove"]["verified"])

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

    def check_scheduled_fallback(self, course, progress, body):
        scheduled = course["paths"][0]["lessons"][2]
        changed, saved = review(course, progress, body)
        _, previous, upcoming = changed["paths"][0]["lessons"]
        tutor = previous["tutor"]
        self.assertEqual(tutor["feedbackMove"]["action"], "explain")
        self.assertEqual(tutor["mode"], "review")
        self.assertEqual(upcoming["review"], scheduled["review"])
        self.assertEqual(tutor["skills"][0]["probe"], scheduled["review"])
        self.assertNotIn(body["next"]["review"], json.dumps(tutor, ensure_ascii=False))
        self.assertEqual(upcoming["openingMinutes"], scheduled["openingMinutes"])
        self.assertEqual(upcoming["openingMinutes"] + sum(s["minutes"] for s in upcoming["steps"]), 5)
        self.assertEqual(saved["paths"], progress["paths"])

    def test_declined_question_does_not_survive_as_review_opening_or_skill_probe(self):
        for preference in ("brief", "direct"):
            with self.subTest(preference=preference):
                self.check_scheduled_fallback(*declined_question(preference))

    def test_declined_question_cannot_bypass_the_preference_by_omitting_method_quote(self):
        for preference, empty in (("brief", False), ("direct", True)):
            with self.subTest(preference=preference, empty=empty):
                course, progress, body = declined_question(preference)
                row = body["feedback"]["answerReviews"][0]
                if empty:
                    row["methodQuote"] = ""
                else:
                    del row["methodQuote"]
                self.check_scheduled_fallback(course, progress, body)

    def test_declined_question_is_recognized_with_local_punctuation(self):
        for preference, reason, quote, prompt in (
                ("brief", "門は西です", "門は西", "「門は西」と書きました。帰りの向きはどう決めましたか？"),
                ("direct", "البوابة غرب المخيم", "غرب المخيم", "كتبت «غرب المخيم». كيف تختار اتجاه العودة؟")):
            with self.subTest(preference=preference, quote=quote):
                course, progress, body = declined_question(preference)
                progress["paths"][0]["log"][1]["attempts"][1]["reasoning"] = reason
                body["feedback"]["answerReviews"][0]["methodQuote"] = quote
                body["next"]["review"] = prompt
                self.check_scheduled_fallback(course, progress, body)

    def test_declined_question_in_feedback_requires_a_revised_explanation(self):
        for preference in ("brief", "direct"):
            with self.subTest(preference=preference):
                course, progress, body = declined_question(preference)
                body["feedback"]["focus"] = body["next"]["review"]
                body["next"]["review"] = "Draw a route south to a station and trace the way back."
                with self.assertRaises(ValueError):
                    review(course, progress, body)

    def test_declining_a_follow_up_keeps_an_unrelated_practice_question(self):
        practice = "Pat navigates north to the museum. Which way takes them back along that path?"
        for preference, quote in (("brief", "west of camp"), ("direct", "a"), ("brief", "gate")):
            with self.subTest(preference=preference, quote=quote):
                course, progress, body = declined_question(preference)
                # "a" and "gate" inside "navigates" do not quote the learner's reason.
                body["feedback"]["answerReviews"][0]["methodQuote"] = quote
                body["next"]["review"] = practice
                changed, _ = review(course, progress, body)
                _, previous, upcoming = changed["paths"][0]["lessons"]
                self.assertEqual(upcoming["review"], practice)
                self.assertEqual(previous["tutor"]["skills"][0]["probe"], practice)

    def test_replan_allows_a_time_question_but_no_declined_reasoning_probe(self):
        course, progress, body = declined_question("direct")
        progress["paths"][0]["log"][1]["actual"] = course["limit"]
        declined = body.pop("next")["review"]
        body.pop("adaptation")
        body["mode"] = "review"
        scheduling = "When can you set aside five minutes for the last exercise?"
        body["feedback"]["plan"] = scheduling
        self.assertIn("replan", evidence(course, progress))
        changed, _ = review(course, progress, body)
        self.assertEqual(changed["paths"][0]["lessons"][1]["tutor"]["plan"], scheduling)
        for field in ("focus", "plan"):
            with self.subTest(field=field):
                leaked = deepcopy(body)
                leaked["feedback"][field] = declined
                with self.assertRaises(ValueError):
                    review(course, progress, leaked)

    def test_declined_question_cannot_move_to_skill_evidence_or_plan_summary(self):
        for field in ("evidence", "title", "activity", "check"):
            with self.subTest(field=field):
                course, progress, body = declined_question("brief")
                declined = body["next"]["review"]
                body["next"]["review"] = "Draw a route south to a station and trace the way back."
                target = body["skills"][0] if field == "evidence" else body["next"]
                target[field] = declined
                with self.assertRaises(ValueError):
                    review(course, progress, body)

    def test_missing_quote_keeps_an_unrelated_requested_correction(self):
        course, progress, body = declined_question("direct")
        progress["paths"][0]["personalization"] = dict(version=1, clearedThrough=0, decisions=[
            dict(lesson=2, check=1, status="corrected", text="Give a fresh route.", targetLesson=3)])
        body.pop("adaptation")
        body.update(mode="review", correction=dict(lesson=2, check=1))
        del body["feedback"]["answerReviews"][0]["methodQuote"]
        practice = "You walked north to the museum. Which way takes you back?"
        body["next"]["review"] = practice
        self.assertIn("openingCorrection", evidence(course, progress))
        changed, _ = review(course, progress, body)
        _, previous, upcoming = changed["paths"][0]["lessons"]
        self.assertEqual(previous["tutor"]["correction"], body["correction"])
        self.assertEqual(upcoming["review"], practice)

    def test_declined_probe_in_knowledge_map_needs_a_safe_opening_for_that_objective(self):
        practice = "Draw a route south to a station and trace the way back."
        for case in ("matching", "different", "feedback-only"):
            with self.subTest(case=case):
                course, progress, body = declined_question("brief")
                path, state = course["paths"][0], progress["paths"][0]
                # No confidence adaptation binds the skills probe to a particular opening.
                state["log"][1]["attempts"][1].pop("confidence")
                body.pop("adaptation")
                body["mode"] = "review"
                body["skills"][0]["probe"] = body["next"]["review"]
                body["next"]["review"] = practice
                if case == "different":
                    course["objectives"].append(dict(id="other", label="Measure a path", area="Navigation",
                                                     criterion="Find the distance."))
                    body["skills"][0].update(objectiveId="other", status="unknown")
                elif case == "feedback-only":
                    path["lessons"].pop()
                    path["groups"][0]["sessions"].pop()
                    state["log"].pop()
                    body.pop("next")
                page = _render(course, progress)
                info = evidence(*read_saved(page))
                reply = decode_response(info, json.dumps(body))
                if case == "matching":
                    changed, _ = read_saved(revised_page(page, reply))
                    _, previous, upcoming = changed["paths"][0]["lessons"]
                    self.assertEqual(upcoming["review"], practice)
                    self.assertEqual(previous["tutor"]["skills"][0]["probe"], practice)
                else:
                    with self.assertRaises(ValueError):
                        revised_page(page, reply)

    def test_declining_a_follow_up_never_replaces_a_reserved_prerequisite(self):
        import test_knowledge_review

        fixture = test_knowledge_review.KnowledgeReviewTests()
        fixture.setUp()
        entry = fixture.state["log"][0]
        entry["feedbackPreference"] = "brief"
        # The prepared question and learner's explanation share a phrase.
        entry["attempts"][0]["reasoning"] = "I would start with 24 g of oats."
        fixture.draft["feedback"]["answerReviews"] = [
            dict(check=1, result="unclear", method="incomplete", methodQuote="24 g of oats",
                 basis="", explanation="You named an amount but left the number of batches open.")]
        expected = fixture.info()["openingProbe"]
        course, _ = review(fixture.course, fixture.progress, fixture.draft)
        first, next_lesson = course["paths"][0]["lessons"]
        self.assertEqual(first["tutor"]["prerequisite"]["objectiveId"], "batch")
        self.assertEqual(next_lesson["review"], expected["prompt"])
        self.assertGreaterEqual(next_lesson["openingMinutes"], expected["minutes"])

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
            p["paths"][0]["log"][0]["attempts"][0]["reasoning"] = "I always go south to get home."
            c["paths"][0]["lessons"][0]["tutor"]["answerReviews"][0]["method"] = "flawed"
            i = evidence(c, p)
            self.assertEqual(i["feedbackGuide"]["recheck"], [1])
            body = draft(action)
            self.assertEqual(pending_objectives(i, body["feedback"]), {"target"})
            if action == "challenge":
                body["feedback"]["answerReviews"][0].update(
                    methodQuote="reverses my westward walk",
                    repair=dict(lesson=1, check=1, prediction="south"))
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
        # A new task is eligible for comparison. A changed spelling is not a repair.
        self.assertEqual(i["feedbackGuide"]["contrast"], [1])
        self.assertEqual(choose_feedback(i, draft("challenge")["feedback"])["reason"], "recheck")
        reply = draft("challenge")
        reply["feedback"]["answerReviews"][0].update(
            methodQuote="Divide the part", repair=dict(lesson=1, check=1, prediction="0.50"))
        with self.assertRaisesRegex(ValueError, "accepted answer"):
            decode_response(i, json.dumps(reply))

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
