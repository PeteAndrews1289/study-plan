"""Exercise delayed recall through the same file exchange available to any assistant."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import attempt, cases, written
from review_exchange import exchange
from review_protocol import decode_response, request
from refresh_sources import inspect
from revise_workbook import read_saved, report
import test_source_review
import test_teaching_review
from tutor_review import evidence, revised_page
from tutor_server import _render


class RecallTutorTests(unittest.TestCase):
    def setUp(self):
        name, self.course, self.progress, _, _ = next(c for c in cases() if c[0] == "Cleo")
        self.path = self.course["paths"][0]
        self.state = self.progress["paths"][0]
        self.first, self.second = self.path["lessons"]
        self.probe = dict(written("Muffins", "Three muffins use 24 g of oats. How many grams for nine?",
                                  "72", "Count groups of three.", "Three batches need 72 g of oats."),
                          label="Check", minutes=1)
        self.course["objectives"][0]["recallChecks"] = [self.probe]
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        self.draft.pop("adaptation")
        self.draft["next"]["review"] = "Recall a scaling example. How would you decide what to do first?"

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.page()))

    def test_due_recall_reserves_the_opening_before_confidence_without_spoilers(self):
        info = self.info()
        self.assertEqual(info.get("openingRecall"), dict(objectiveId="target", check=1, minutes=1))
        self.assertNotIn("adaptation", info)
        packet = request(info)
        self.assertEqual(packet["responseSchema"]["properties"]["mode"]["enum"], ["review"])
        self.assertNotIn("openingRecall", packet["responseSchema"]["properties"])
        for private in [self.probe["prompt"], self.probe["success"], self.probe["hint"], '"72"']:
            self.assertNotIn(private, json.dumps(packet))
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(dict(self.draft, mode="advance")))
        reply = decode_response(info, json.dumps(self.draft))
        with self.assertRaises(ValueError):
            revised_page(self.page(), dict(reply, mode="advance"))

    def test_file_exchange_preserves_bank_and_course_budget(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            book = Path(temp) / "course.private.html"
            packet = Path(temp) / "request.private.json"
            reply = Path(temp) / "response.private.json"
            book.write_text(self.page(), encoding="utf-8")
            exchange(book, packet)
            exported = json.loads(packet.read_text(encoding="utf-8"))
            self.assertIn("openingRecall", exported["evidence"])
            draft = dict(self.draft, requestId=exported["requestId"])
            reply.write_text(json.dumps(draft), encoding="utf-8")
            exchange(book, packet, reply)
            course, progress = read_saved(book.read_text(encoding="utf-8"))
        self.assertEqual(progress["paths"], self.progress["paths"])
        self.assertEqual(course["objectives"], self.course["objectives"])
        updated = course["paths"][0]["lessons"][1]
        self.assertEqual(updated["openingMinutes"] + sum(s["minutes"] for s in updated["steps"]), 5)
        self.assertEqual(updated["review"], self.draft["next"]["review"])
        self.assertNotIn("openingRecall", evidence(course, progress))

    def test_other_requirements_cannot_be_crowded_out(self):
        self.probe["minutes"] = self.second["openingMinutes"] = 2
        self.second["steps"][0]["minutes"] = 2
        info = self.info()
        self.assertIn("openingRecall", info)
        with self.assertRaisesRegex(ValueError, "recall"):
            revised_page(self.page(), decode_response(info, json.dumps(self.draft)))
        self.state["log"][0]["nextMinutes"] = 3
        short = self.info()
        self.assertEqual(short["availableNextMinutes"], 3)
        self.assertNotIn("openingRecall", short)
        self.assertIn("adaptation", short)
        self.state["log"][0]["actual"] = self.course["limit"]
        blocked = self.info()
        self.assertNotIn("openingRecall", blocked)
        self.assertIn("replan", blocked)

    def test_correction_and_prerequisite_precede_recall(self):
        self.assertIn("openingRecall", self.info())
        self.state["personalization"] = dict(version=1, clearedThrough=0, decisions=[
            dict(lesson=1, check=1, status="corrected", text="Show each group.", targetLesson=2)])
        corrected = self.info()
        self.assertNotIn("openingRecall", corrected)
        self.assertIn("openingCorrection", corrected)
        del self.state["personalization"]
        self.course["objectives"].append(dict(id="batch", label="Count batches", area="Recipes",
                                              criterion="Count equal groups."))
        self.course["objectives"][0]["prerequisites"] = ["batch"]
        gap = self.info()
        self.assertIn("openingGap", gap)
        self.assertNotIn("openingRecall", gap)

    def test_source_conflict_withholds_the_key_while_an_unrelated_skill_returns(self):
        speech = test_source_review.SourceReviewTests()
        speech.setUp()
        speech.entry.update(started="2026-01-01T09:00:00Z", finished="2026-01-01T09:07:00Z")
        delayed = dict(kind="practice", title="Pause", label="Rehearse", minutes=1,
                       prompt="Introduce two people, one at a time.", hint="Listen for silence.",
                       criteria=["I left a pause between speakers."])
        speech.course["objectives"][2]["recallChecks"] = [delayed]
        info = speech.info()
        self.assertEqual(info["openingRecall"]["objectiveId"], "delivery")
        self.assertNotIn(delayed["prompt"], json.dumps(inspect(speech.page())))
        payload = json.dumps(request(info))
        for private in ("Two!", delayed["prompt"], delayed["hint"], delayed["criteria"][0]):
            self.assertNotIn(private, payload)
        read_saved(revised_page(speech.page(), speech.reply()))
        speech.course["objectives"][0]["recallChecks"] = [self.probe]
        with self.assertRaises(ValueError):
            speech.info()

    def test_recall_can_share_a_lesson_with_a_protected_teaching_step(self):
        case = test_teaching_review.TeachingReviewTests()
        case.setUp()
        case.course["objectives"][0]["recallChecks"] = [self.probe]
        info = case.info()
        self.assertEqual(info["openingRecall"]["minutes"], 1)
        self.assertEqual(info["teachingPlan"]["method"], "visual")
        self.assertNotIn("adaptation", info)
        for secret in (self.probe["prompt"], case.protected["prompt"], "Future diagram."):
            self.assertNotIn(secret, json.dumps(request(info)))
        case.draft.pop("adaptation")
        course, _ = case.apply(case.reply())
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0], case.protected)
        case.entry["nextMinutes"] = 4
        shortened = case.info()
        self.assertIn("replan", shortened)
        self.assertNotIn("openingRecall", shortened)

    def test_completed_recall_is_eligible_but_skipped_or_superseded_work_is_not(self):
        self.course["objectives"].append(dict(id="batch", label="Count batches", area="Recipes",
                                              criterion="Count equal groups."))
        self.second["steps"][0]["objectiveId"] = "batch"
        log = self.state["log"]
        log[1] = dict(deepcopy(log[0]), started="2026-01-10T09:00:00Z", finished="2026-01-10T09:05:00Z",
                      recallOpening=dict(objectiveId="target", check=1), step=2, unlocked=2, actual=5,
                      attempts=[attempt("72"), attempt("8", "12"), attempt(ok=False)])
        info = self.info()
        self.assertIn("recallCheck", info["history"][1])
        self.assertNotIn("review", info["submittedLesson"])
        self.assertNotIn("advance", info["submittedLesson"])
        self.assertNotIn(self.probe["success"], json.dumps(request(info)))
        feedback = dict(mode="review", feedback=self.draft["feedback"],
                        skills=[dict(self.draft["skills"][0], status="independent")])
        revised_page(self.page(), decode_response(info, json.dumps(feedback)))
        for attempt_data in [attempt("72", rating="unsure"), attempt("72", rating="guessing"),
                             attempt("72", hint=True, hint_after=0), attempt("57", "72")]:
            log[1]["attempts"][0] = attempt_data
            with self.assertRaisesRegex(ValueError, "latest check"):
                revised_page(self.page(), decode_response(self.info(), json.dumps(feedback)))
        log[1]["attempts"][0] = attempt(ok=False, skipped=True)
        skipped = self.info()
        self.assertNotIn("recallCheck", skipped["history"][1])
        self.assertEqual(skipped["history"][1]["skippedRecallCheck"], "target")
        with self.assertRaisesRegex(ValueError, "latest check"):
            revised_page(self.page(), decode_response(skipped, json.dumps(feedback)))
        log[1]["attempts"][0] = attempt("72")
        self.second["steps"][0]["objectiveId"] = "target"
        with self.assertRaisesRegex(ValueError, "latest check"):
            revised_page(self.page(), decode_response(self.info(), json.dumps(feedback)))

    def test_in_progress_recall_stays_private_and_cannot_be_replaced(self):
        log = self.state["log"]
        log[1] = dict(deepcopy(log[0]), started="2026-01-10T09:00:00Z", finished=None,
                      recallOpening=dict(objectiveId="target", check=1), step=0, unlocked=0, actual=None,
                      attempts=[attempt(ok=False), attempt(ok=False), attempt(ok=False)])
        info = self.info()
        self.assertEqual([entry["number"] for entry in info["history"]], [1])
        self.assertNotIn(self.probe["prompt"], json.dumps(request(info)))
        self.assertNotIn("nextLesson", info)
        self.assertNotIn("openingRecall", info)

    def test_only_a_change_in_due_state_invalidates_the_draft(self):
        def at(day):
            instant = f"2026-01-{day:02d}T10:00:00Z"
            with patch("tutor_review.report", lambda c, p: report(c, p, now=instant)):
                return self.info()

        self.assertIn("spacedReview", self.info())
        early = at(1)
        self.assertNotIn("openingRecall", early)
        due = at(10)
        self.assertIn("openingRecall", due)
        self.assertNotEqual(early["basis"], due["basis"])
        self.assertEqual(due["basis"], at(11)["basis"])
        with self.assertRaisesRegex(ValueError, "changed since inspection"):
            revised_page(self.page(), dict(basis=early["basis"]))


if __name__ == "__main__":
    unittest.main()
