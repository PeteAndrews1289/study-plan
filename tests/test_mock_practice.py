"""Timed checks stay private until completed and preserve one attempt per question."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate
from learner_cases import attempt, cases
from review_protocol import instructions, request
from revise_workbook import read_saved, report, revise
from tutor_review import evidence, revised_page
from tutor_server import _render


class MockPracticeTests(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, *_ = next(cases())
        path = self.course["paths"][0]
        self.unit = path["lessons"][1]
        self.unit["mock"] = dict(kind="interview", brief="Answer as the event organizer.", followUps=[2])
        self.unit["steps"][0]["minutes"] = 1
        self.unit["steps"][1:1] = [
            dict(kind="choice", objectiveId="target", minutes=1, title="Clarify", label="Select",
                 prompt="How many groups are needed?", choices=["Three", "Six"],
                 feedback=["Count again.", "Correct."], correct=1),
            dict(kind="practice", objectiveId="target", minutes=1, title="Defend", label="Explain",
                 prompt="Why did you round up?", criteria=["I described the shortfall."], hint="Use a pair.")]
        path["groups"][0]["sessions"][1][4] = "Private prompt repeated in the timetable"
        self.log = self.progress["paths"][0]["log"]

    def page(self):
        return _render(self.course, self.progress)

    def start(self):
        self.log[1] = dict(step=1, unlocked=1, notes="", self="", actual=None, finished=None,
                           started="2026-01-02T10:00:00Z", attempts=[attempt(ok=False) for _ in range(5)])
        return self.log[1]

    def begin(self):
        record = self.start()
        record["mock"] = dict(timed=True, startedAt=1000, submittedAt=None, reviewed=False)
        record.update(step=3, unlocked=3)
        return record

    def submit(self, *, finished=True, blanks=False):
        entry = self.begin()
        entry["mock"].update(submittedAt=100000, reviewed=finished)
        if not blanks:
            entry["attempts"][1:4] = [attempt(" 12 "), attempt(0, ok=False),
                                      attempt(ok=finished, response="One more group.", criteria=[False])]
        if finished:
            entry.update(step=4, unlocked=4, finished="2026-01-02T10:05:00Z",
                         notes="Always check units.", self="review")
        return entry

    def assert_invalid(self):
        with self.assertRaises(ValueError):
            read_saved(self.page())

    def test_course_requires_ordinary_unassisted_questions_and_valid_followups(self):
        for kind in ("exam", "interview"):
            self.unit["mock"]["kind"] = kind
            validate(self.course)
        original = deepcopy(self.unit)
        for bad in (None, [], {}, dict(kind="exam", brief=""), dict(kind="quiz", brief="Try"),
                    dict(self.unit["mock"], extra="unexpected"),
                    *(dict(self.unit["mock"], followUps=x) for x in ([1], [4], [True], [2, 2], [3, 2], "2"))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.unit["mock"] = bad
                validate(self.course)
        for field in ("flex", "diagnostic"):
            self.unit.update(original)
            self.unit[field] = {}
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(self.course)
            del self.unit[field]
        steps = original["steps"]
        for replacement in ([dict(steps[0], minutes=3), steps[-1]],
                            [dict(kind="trace", minutes=1, label="Trace", title="See", prompt="Read",
                                  lines=[["a", "b", "c"]]), *steps[1:]]):
            self.unit["steps"] = replacement
            with self.assertRaises(ValueError):
                validate(self.course)

    def test_no_future_mock_questions_or_keys_in_reports_or_tutor_drafts(self):
        info = evidence(*read_saved(self.page()))
        self.assertNotIn("nextLesson", info)
        self.assertNotIn("next", request(info)["responseSchema"]["properties"])
        self.assertEqual(info["nextMock"], "interview")
        for packet in (info, report(self.course, self.progress)):
            raw = json.dumps(packet)
            for secret in ("How many groups", "I described the shortfall", "Private prompt repeated"):
                self.assertNotIn(secret, raw)
        self.assertIn("nextMock", instructions(info))
        self.log[0]["nextMinutes"] = 3
        self.assertIn("replan", evidence(*read_saved(self.page())))

    def test_first_lesson_exam_can_feed_an_ordinary_lesson_without_opening_offset(self):
        unit = self.unit
        entry = self.submit()
        unit["mock"] = dict(kind="exam", brief="Check the quantities.")
        for key in ("review", "advance", "openingMinutes"):
            del unit[key]
        entry["attempts"].pop(0)
        entry.update(step=3, unlocked=3)
        _, ordinary, _, *_ = next(cases())
        path = self.course["paths"][0]
        path["lessons"] = [unit, ordinary["paths"][0]["lessons"][1]]
        self.log[:] = [entry, None]
        info = evidence(*read_saved(self.page()))
        self.assertEqual(info["history"][0]["mock"]["followUps"], [])
        self.assertEqual(info["history"][0]["mock"]["correct"], 1)
        self.assertEqual(info["availableNextMinutes"], 5)
        self.assertEqual(info["nextLesson"], path["lessons"][1])
        self.assertIn("next", request(info)["responseSchema"]["properties"])
        reply = dict(number=1, basis=info["basis"], mode="review",
                     feedback=dict(observed="First case", focus="Units", plan="Keep units", verify="Estimate",
                                   answerReviews=[
                                       dict(check=1, result="valid", method="unseen", basis="",
                                            explanation="The new total is 12 grams."),
                                       dict(check=2, result="ambiguous", method="unseen", basis="",
                                            explanation="The question omitted the size of a group."),
                                       dict(check=3, result="unclear", method="incomplete", basis="",
                                            explanation="What would be left out without the extra group?")]),
                     skills=[dict(objectiveId="target", status="unknown", evidence="Needed a reason", probe="Why?")],
                     next=dict(lesson=deepcopy(unit), summary=["New mock", "Change", "Defend"]))
        with self.assertRaisesRegex(ValueError, "mock"):
            revised_page(self.page(), reply)
        reply["next"]["lesson"] = info["nextLesson"]
        updated, state = read_saved(revised_page(self.page(), reply))
        self.assertEqual(updated["paths"][0]["lessons"][0]["steps"], unit["steps"])
        self.assertEqual(state["paths"][0]["log"][0], entry)

    def test_started_answers_and_pending_debrief_are_private(self):
        for phase in ("brief", "answer", "debrief", "reflection"):
            if phase == "brief":
                self.start()
            elif phase == "answer":
                entry = self.begin()
                entry["attempts"][1]["input"] = "typed in private"
                entry["attempts"][2]["selection"] = 1
                entry["attempts"][3]["response"] = "draft explanation"
            else:
                entry = self.submit(finished=False)
                if phase == "reflection":
                    entry["mock"]["reviewed"] = entry["attempts"][3]["ok"] = True
                    entry.update(step=4, unlocked=4)
            with self.subTest(phase=phase):
                course, progress = read_saved(self.page())
                for packet in (report(course, progress), evidence(course, progress)):
                    raw = json.dumps(packet)
                    for secret in ("draft explanation", "How many groups", "I described the shortfall",
                                   "typed in private", "One more group.", "Private prompt repeated"):
                        self.assertNotIn(secret, raw)
                self.assertEqual(evidence(course, progress)["number"], 1)

    def test_report_separates_prepared_checks_and_self_assessments(self):
        entry = self.submit()
        info = evidence(*read_saved(self.page()))
        latest = info["history"][-1]
        self.assertEqual(latest["mock"], dict(kind="interview", timed=True, plannedSeconds=180,
                                              elapsedSeconds=99, questions=3, answered=3, unanswered=0,
                                              correct=1, graded=2, selfAssessed=1, followUps=[2]))
        self.assertEqual([i["status"] for i in latest["checks"]], ["independent", "unknown", "reported"])
        self.assertEqual(latest["checks"][2]["self_assessed"], [["I described the shortfall.", False]])
        self.assertEqual(latest["checks"][1]["attempts"], ["Three"])
        self.assertEqual([t["source"] for t in info["answerReviewTargets"]],
                         ["attempts[0]", "attempts[0]", "response"])
        self.assertIn("elapsedSeconds", instructions(info))
        entry["mock"].update(timed=False, submittedAt=501000)
        self.assertEqual(evidence(*read_saved(self.page()))["history"][-1]["mock"]["elapsedSeconds"], 500)

    def test_unanswered_items_never_count_as_failures_or_credit(self):
        entry = self.submit(blanks=True)
        entry["attempts"][1]["input"] = "  "
        entry["mock"]["submittedAt"] = 181000
        info = evidence(*read_saved(self.page()))
        row = info["history"][-1]
        self.assertEqual(row["mock"]["unanswered"], 3)
        self.assertNotIn("answerReviewTargets", info)
        self.assertEqual(row["mock"]["graded"], 0)
        self.assertEqual(row["mock"]["selfAssessed"], 0)
        for item in row["checks"]:
            self.assertTrue(item["unanswered"])
            self.assertIsNone(item["checked"])
            self.assertEqual(item["status"], "unknown")
            self.assertNotIn("self_assessed", item)
        self.assertEqual(info["knowledgeMap"]["nodes"][0]["lesson"], 1)

    def test_malformed_clocks_phases_or_lesson_types_fail_closed(self):
        for change in (dict(timed=1), dict(startedAt=True), dict(startedAt=0), dict(startedAt=2**53),
                       dict(submittedAt=999), dict(submittedAt=2**53, timed=False),
                       dict(submittedAt=181001), dict(reviewed=1), dict(reviewed=True), dict(fake=True)):
            with self.subTest(change=change):
                self.begin()["mock"].update(change)
                self.assert_invalid()
        self.log[0]["mock"] = self.begin()["mock"]
        self.assert_invalid()
        del self.log[0]["mock"]
        self.begin()["unlocked"] = 4
        self.assert_invalid()
        self.start()["attempts"][1]["input"] = "draft"
        self.assert_invalid()
        self.submit()["mock"]["reviewed"] = False
        self.assert_invalid()
        del self.submit()["mock"]
        self.assert_invalid()

    def test_no_premature_grade_retry_or_forged_result(self):
        for pos, change in ((1, dict(tries=["12"])), (2, dict(selection=True)), (2, dict(selection=2)),
                            (2, dict(ok=True)), (1, dict(shown=True)), (1, dict(hint=True)),
                            (3, dict(criteria=[False])), (3, dict(response=5)),
                            (3, dict(beforeCriteria="draft")), (1, dict(message="revealed")),
                            (2, dict(input=False)), (3, dict(selection=0))):
            with self.subTest(phase="draft", change=change):
                self.begin()["attempts"][pos].update(change)
                self.assert_invalid()
        for pos, change in ((1, dict(input="other")), (1, dict(tries=["12", " 12 "])),
                            (2, dict(tries=[False])), (2, dict(ok=True)), (3, dict(criteria=[1])),
                            (3, dict(ok=False)), (3, dict(response="  ")),
                            (3, dict(beforeCriteria="switched response"))):
            with self.subTest(phase="complete", change=change):
                self.submit()["attempts"][pos].update(change)
                self.assert_invalid()

    def test_feedback_only_keeps_the_next_attempt_private_and_unchanged(self):
        info = evidence(*read_saved(self.page()))
        reply = dict(number=1, basis=info["basis"], mode="review",
                     feedback=dict(observed="First case", focus="Units", plan="Keep units", verify="Estimate"),
                     skills=[dict(objectiveId="target", status="unknown", evidence="Worked", probe="Why?")])
        revised, _ = read_saved(revised_page(self.page(), reply))
        self.assertEqual(revised["paths"][0]["lessons"][1], self.unit)
        reply["next"] = dict(lesson=self.unit, summary=["Mock", "Change", "Result"])
        with self.assertRaises(ValueError):
            revised_page(self.page(), reply)
        with self.assertRaises(ValueError):
            revise(self.page(), dict(number=2, lesson=self.unit))
        original = deepcopy(self.unit)
        del self.unit["mock"]
        with self.assertRaises(ValueError):
            revise(self.page(), dict(number=2, lesson=original))


if __name__ == "__main__":
    unittest.main()
