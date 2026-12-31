"""Learners and reviewers see the same evidence, never a manufactured pretest."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import test_recall
from feedback_cases import reviewed
from learner_cases import attempt
from revise_workbook import read_saved, report
from tutor_review import evidence


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        self.book = test_recall.RecallTests()
        self.book.setUp()

    def measure(self):
        return report(self.book.course, self.book.progress)["learningMeasurement"]

    def pair(self):
        unit = self.book.path["lessons"][0]
        old = unit["steps"][0]
        first = {k: v for k, v in old.items() if k != "teaching"}
        unit["steps"][:1] = [dict(first, measure="before"), dict(kind="trace", minutes=1),
                             dict(first, prompt="A different application", measure="after")]
        entry = self.book.log[0]
        entry["attempts"][:1] = [attempt("0", "49"), attempt(ok=False), attempt("49")]
        return unit, entry

    def test_ordinary_attempts_are_never_relabelled_as_a_pretest(self):
        book = self.book
        book.log[0]["actual"] = 0
        book.record(1, 4)
        partial = book.record(2, 7)
        partial.update(finished=None, actual=99, notes="draft_only")
        partial["attempts"][1]["tries"] = ["draft_only"]
        result = self.measure()
        item = result["items"][0]
        self.assertEqual((item["first"]["lesson"], item["latest"]["lesson"]), (1, 2))
        self.assertEqual(item["pairs"], [])
        self.assertEqual(result["timing"], dict(lessons=2, logged=1, actual=0,
                         planned=book.path["groups"][0]["sessions"][0][2]))
        self.assertNotIn("draft_only", json.dumps(result))
        self.assertNotIn("prompt", json.dumps(result))

    def test_first_answers_keep_their_own_credit_and_help_history(self):
        _, entry = self.pair()
        original = deepcopy(entry)
        pair = self.measure()["items"][0]["pairs"][0]
        self.assertTrue(pair["comparable"])
        self.assertEqual((pair["before"]["outcome"], pair["after"]["outcome"]), ("miss", "independent"))
        self.assertEqual(entry, original)
        for patch, expected in [({"hint": True}, "supported"), ({"confidence": "unsure"}, "uncertain"),
                                ({"ungraded": True}, "withheld")]:
            entry["attempts"][2] = {**original["attempts"][2], **patch}
            pair = self.measure()["items"][0]["pairs"][0]
            self.assertFalse(pair["comparable"])
            self.assertEqual(pair["after"]["outcome"], expected)

    def test_delay_is_elapsed_and_never_replaced_by_main_lesson_success(self):
        b = self.book
        b.record(1, 6)
        b.record(2, 10, attempt("0", "20"))
        result = self.measure()
        self.assertEqual(result["coverage"]["measured"], 1)
        item = result["items"][0]
        self.assertEqual((item["delayed"]["gapDays"], item["delayed"]["outcome"]), (4, "miss"))
        self.assertEqual(item["action"], "retry")
        self.assertEqual(evidence(b.course, b.progress)["learningMeasurement"], result)
        b.log[2]["attempts"][0].update(hint=True, hintAfter=0)
        self.assertEqual(self.measure()["coverage"]["measured"], 0)

    def test_right_answer_is_distinct_from_method_and_respects_a_reset(self):
        for move, method, action in [("explain", "flawed", "repair"), ("challenge", "sound", "transfer"),
                                     ("question", "incomplete", "explain"), ("move-on", "unseen", "explain")]:
            with self.subTest(move=move):
                course, progress = read_saved(reviewed(move))
                def result():
                    rows = evidence(course, progress)["learningMeasurement"]["items"]
                    return next(i for i in rows if i["objectiveId"] == "target")
                item = result()
                self.assertEqual(item["latest"]["outcome"], "independent")
                self.assertEqual(item["latest"]["method"], method)
                self.assertEqual(item["action"], action)
                progress["paths"][0]["personalization"] = dict(version=1, clearedThrough=2, decisions=[])
                self.assertNotIn("method", result()["latest"])

    def test_dispute_and_ineligible_teaching_hold_the_comparison(self):
        unit, entry = self.pair()
        unit["tutor"] = dict(answerReviews=[dict(check=2, result="ambiguous", method="unseen")])
        item = self.measure()["items"][0]
        self.assertEqual((item["latest"]["outcome"], item["action"]), ("disputed", "review"))
        self.assertFalse(item["pairs"][0]["comparable"])
        del unit["tutor"]
        self.book.course["claims"] = []
        entry["attempts"][1]["ungraded"] = True
        with patch("revise_workbook.claim_issues", return_value={}):
            pair = self.measure()["items"][0]["pairs"][0]
            self.assertFalse(pair["comparable"])
            self.assertEqual(pair["context"], "withheld")

    def test_prepared_task_is_an_opportunity_not_a_scored_delay(self):
        b = self.book
        b.bank[:] = [b.bank[-1]]
        b.record(1, 10, attempt(criteria=[True]*3, response="Private performance notes"))
        measurement = self.measure()
        self.assertEqual(measurement["coverage"]["prepared"], 1)
        self.assertEqual(measurement["coverage"]["measured"], 0)
        self.assertEqual(measurement["items"][0]["delayed"]["outcome"], "reported")
        self.assertNotIn("Private performance notes", json.dumps(measurement))

    def test_missing_clock_does_not_certify_retention(self):
        self.book.record(1, 6)["finished"] = "Monday"
        self.book.record(2, 10, attempt("20"))
        self.assertIsNone(self.measure()["items"][0]["delayed"]["gapDays"])
        self.assertEqual(self.measure()["coverage"]["measured"], 0)

    def test_warmup_on_the_same_skill_precedes_a_marked_comparison(self):
        self.pair()
        entry = self.book.log[0]
        unit = self.book.path["lessons"][0]
        second = self.book.record(1, 4, attempt("20"))
        self.book.path["lessons"][1]["steps"] = deepcopy(unit["steps"])
        second["attempts"][1:] = deepcopy(entry["attempts"])
        last = self.measure()["items"][0]["pairs"][-1]
        self.assertEqual((last["comparable"], last["context"]), (False, "warmup"))
