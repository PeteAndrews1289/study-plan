"""An evolving case preserves what the learner could have known at each turn."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate, validate_step
from learner_cases import attempt, cases
from recall import _status
from review_protocol import decode_response, request
from revise_workbook import check_evidence, read_saved, report
import test_source_review
from tutor_review import evidence, minimum_minutes, revised_page
from tutor_server import _render, save


UPDATE = dict(title="A call from the station",
              evidence="The replacement train arrives in five minutes.",
              prompt="What would your character do now, and which fact affects that decision?")


class CaseUpdate(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, *_ = next(row for row in cases() if row[0] == "Nia")
        self.path = self.course["paths"][0]
        self.first, self.second = self.path["lessons"]
        self.step = self.first["steps"][0]
        self.step["caseUpdate"] = dict(UPDATE)
        self.record = self.progress["paths"][0]["log"][0]
        self.answer = self.record["attempts"][0]
        self.answer.update(initialDecision="Walk to the theatre.", decisionLocked=True,
                           beforeCriteria="Take the train. It runs again.", response="Take the train now.")

    def read(self):
        return read_saved(_render(self.course, self.progress))

    def test_data_only_distinct_records_and_two_decisions_within_the_budget(self):
        validate(self.course)
        for update in (None, [], {}, dict(UPDATE, html="yes"), dict(UPDATE, title="1\n2"),
                       dict(UPDATE, title="a"*101), dict(UPDATE, prompt=self.step["prompt"].upper()),
                       dict(UPDATE, evidence="\u200b"), dict(UPDATE, evidence="a"*2001),
                       dict(UPDATE, evidence=UPDATE["prompt"])):
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_step(dict(self.step, caseUpdate=update), {"target"})
        for fields in (dict(minutes=1), dict(criteria=["one"]), dict(criteria=["one", "ONE "]),
                       dict(kind="answer", answers=["x"], success="Good", retry="Try again"),
                       dict(rehearsal=dict(textPrompt="Tell it.", seconds=10)),
                       dict(coach=dict(transfer=dict(prompt="Another?", comparison="Try again.")))):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate_step(dict(self.step, **fields), {"target"})

    def test_cases_never_replace_openings_mock_questions_or_delayed_follow_ups(self):
        for key in ("quickCheck", "recallChecks"):
            course = deepcopy(self.course)
            task = dict(self.step, prompt="The bus has left. What happens next?")
            del task["objectiveId"]
            course["objectives"][0][key] = task if key == "quickCheck" else [task]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "caseUpdate"):
                validate(course)
        self.path["followUp"] = dict(afterDays=3, task=dict(self.step, prompt="A lost card. Now what?"))
        with self.assertRaisesRegex(ValueError, "caseUpdate"):
            validate(self.course)
        del self.path["followUp"]
        self.first["mock"] = dict(kind="interview", brief="Tell the story.")
        with self.assertRaisesRegex(ValueError, "caseUpdate"):
            validate(self.course)
        del self.first["mock"]
        self.first["diagnostic"] = dict(probes=[self.step], guidedReason="Try a shorter story.")
        with self.assertRaisesRegex(ValueError, "caseUpdate"):
            validate(self.course)

    def test_drafts_reopen_but_never_reveal_hidden_evidence_or_the_checklist(self):
        self.record.update(finished=None, step=0, unlocked=0)
        self.record["attempts"][0] = attempt(ok=False, initialDecision="draft-" + "📝"*997)
        self.assertEqual(self.read()[1], self.progress)
        visible = json.dumps(report(*self.read()))
        for text in ("draft-", UPDATE["evidence"], self.step["criteria"][0]):
            self.assertNotIn(text, visible)
        self.record["attempts"][0].update(initialDecision="", passReason="Which platform?")
        self.assertNotIn("Which platform?", json.dumps(report(*self.read())))
        self.record["attempts"][0].update(decisionLocked=True, response="second draft")
        self.assertNotIn("second draft", json.dumps(report(*self.read())))
        self.assertNotIn(UPDATE["evidence"], json.dumps(evidence(*self.read())))

    def test_invalid_transitions_and_forged_attempts_are_rejected(self):
        self.record.update(finished=None, step=0, unlocked=0)
        for fields in (dict(decisionLocked=True), dict(decisionLocked=False), dict(response="out of order"),
                       dict(initialDecision="📝"*1001), dict(initialDecision="\ud800"),
                       dict(initialDecision="first", passReason="why"), dict(passReason=" "),
                       dict(passReason="x"*401), dict(compared=True, beforeCriteria=""),
                       dict(initialDecision="", decisionLocked=True, beforeCriteria="wat"),
                       dict(initialDecision="", decisionLocked=True, compared=True),
                       dict(initialDecision="a", decisionLocked=1), dict(criteria=[True]),
                       dict(initialDecision="a", decisionLocked=True, ok=True)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.record["attempts"][0] = attempt(**dict({"ok": False}, **fields))
                self.read()
        self.record["attempts"][0] = attempt(ok=False)
        self.record["attempts"][1].update(initialDecision="other step")
        with self.assertRaises(ValueError):
            self.read()
        self.record["attempts"][1] = attempt(ok=False)
        self.record.update(step=1, unlocked=1)
        with self.assertRaises(ValueError):
            self.read()

    def test_review_separates_decisions_edits_and_an_explained_pass(self):
        self.step["code"] = "Journey time by bike: 20 min"
        for fields in ({}, dict(initialDecision="", passReason="I need the time.")):
            self.answer.update(fields)
            packet = request(evidence(*self.read()))
            check = packet["evidence"]["history"][0]["checks"][0]
            self.assertEqual(check["caseUpdate"], UPDATE)
            self.assertEqual(check["code"], self.step["code"])
            for key in ("initialDecision", "beforeCriteria", "response", *fields):
                self.assertEqual(check[key], self.answer[key])
            self.assertEqual(check["status"], "reported")
            self.assertIn("initialDecision", packet["instructions"])
            self.assertNotIn("I need the time.", packet["instructions"])
        blocked = check_evidence(dict(self.step, claimIds=["station"]), self.answer, {"station": "expired"})
        for field in ("initialDecision", "caseUpdate", "passReason", "response", "beforeCriteria", "self_assessed"):
            self.assertNotIn(field, blocked)
        self.assertEqual(blocked["status"], "unknown")

    def test_expired_source_withholds_case_work_and_hidden_future_reflection(self):
        source = test_source_review.SourceReviewTests()
        source.setUp()
        for lesson in (source.first, source.second):
            lesson["steps"][2].update(caseUpdate=UPDATE, criteria=["First point.", "Second point."],
                                      claimIds=["limit"])
        source.second["steps"][-1]["rubric"] = "Remember the replacement train."
        source.entry["attempts"][2] = self.answer
        info = source.info()
        self.assertNotIn("replacement train", json.dumps(info))
        self.assertNotIn(self.answer["initialDecision"], json.dumps(info))
        self.assertEqual(info["nextLesson"]["steps"][2]["minimumMinutes"], 2)
        self.assertTrue(info["submittedLesson"]["steps"][2]["ungraded"])
        source.entry["attempts"][2] = attempt(ok=False, ungraded=True, initialDecision="Draft")
        self.assertNotIn("Draft", json.dumps(source.info()))

    def test_ungraded_work_in_an_unmapped_course_keeps_an_unseen_case_local(self):
        self.record["attempts"][0] = attempt(ok=False, ungraded=True, initialDecision="Draft")
        self.step["criteria"] = ["Criteria for the train.", "Criteria for the bike."]
        for coach in ({}, {"coach": dict(rephrase="How will your character get there?")}):
            self.step.update(coach)
            data = json.dumps(evidence(*self.read()))
            for private in ("Draft", UPDATE["evidence"], self.step["criteria"][0]):
                self.assertNotIn(private, data)

    def test_passing_the_first_stage_leaves_a_fresh_demonstration_pending(self):
        step = dict(self.step, learning=dict(purpose="apply", uses=["narration"]))
        complete = check_evidence(step, self.answer, {})
        self.assertEqual(complete["learning"]["nextAction"], "inspect-work")
        for change in (dict(initialDecision=""), dict(beforeCriteria="")):
            partial = check_evidence(step, dict(self.answer, **change), {})
            self.assertEqual(partial["learning"]["nextAction"], "observe")

    def test_a_missing_decision_cannot_earn_the_full_self_check_interval(self):
        rated = dict(self.answer, confidence=None, hint=False, criteria=[True] * len(self.step["criteria"]))
        self.assertEqual(_status(self.step, rated), "reported")
        for key in ("initialDecision", "beforeCriteria"):
            self.assertEqual(_status(self.step, dict(rated, **{key: ""})), "revisit")

    def test_connected_saves_preserve_revealed_decision_pass_and_precomparison_answer(self):
        with tempfile.TemporaryDirectory() as temp:
            book = Path(temp) / "lesson.private.html"
            self.record.update(finished=None, step=0, unlocked=0)
            self.answer.update(initialDecision="", passReason="I need the date.")
            book.write_text(_render(self.course, self.progress), encoding="utf8")
            progress = deepcopy(self.progress)
            progress.update(revision=2)
            entry = progress["paths"][0]["log"][0]
            for changes in (dict(initialDecision="new"), dict(passReason="changed"),
                            dict(beforeCriteria="new"), dict(compared=False)):
                entry["attempts"][0] = dict(self.answer, **changes)
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    save(book, dict(version=1, revision=1, progress=progress))
            entry["attempts"][0] = attempt(ok=False)
            with self.assertRaises(ValueError):
                save(book, dict(version=1, revision=1, progress=progress))
            entry["attempts"][0] = dict(self.answer, response="A later revision.", criteria=[None, True])
            save(book, dict(version=1, revision=1, progress=progress))
            self.assertEqual(read_saved(book.read_text(encoding="utf8"))[1], progress)

    def test_portable_tutor_can_author_a_case_without_seeing_the_future_record(self):
        step = self.second["steps"][0]
        step["caseUpdate"] = dict(UPDATE, evidence="A sealed note says the party was postponed.")
        step["criteria"] = ["Unseen first point.", "Unseen second point."]
        info = evidence(*self.read())
        self.assertNotIn("A sealed note", json.dumps(info))
        self.assertNotIn("Unseen first", json.dumps(info))
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf8"))["Nia"]
        task = draft["next"]["steps"][0]
        task["caseUpdate"] = dict(UPDATE, evidence="A neighbour has a spare cake.")
        result = revised_page(_render(self.course, self.progress), decode_response(info, json.dumps(draft)))
        course, saved = read_saved(result)
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0]["caseUpdate"], task["caseUpdate"])
        self.assertEqual(saved["paths"], self.progress["paths"])
        task["coach"] = dict(reading=None, prerequisite=None, rephrase="What binds the two events?", transfer=None)
        reply = decode_response(info, json.dumps(draft))
        self.assertEqual(reply["next"]["lesson"]["steps"][0]["coach"], {"rephrase": "What binds the two events?"})
        bad_coach = deepcopy(draft)
        bad_coach["next"]["steps"][0]["coach"]["transfer"] = dict(prompt="Another?", comparison="Try again.")
        with self.assertRaisesRegex(ValueError, "schema"):
            decode_response(info, json.dumps(bad_coach))
        for bad in (dict(prompt=""), dict(extra="spoiler"), dict(evidence="a"*2001)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                invalid = deepcopy(draft)
                invalid["next"]["steps"][0]["caseUpdate"].update(bad)
                decode_response(info, json.dumps(invalid))
        self.second["steps"][0]["claimIds"] = ["calendar"]
        self.second["steps"][1]["claimIds"] = []
        self.assertEqual(minimum_minutes(self.second), 4)


if __name__ == "__main__":
    unittest.main()
