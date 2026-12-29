"""Historical performance changes a future opening, never completed work."""
from copy import deepcopy
import json
import unittest

import test_recall
from build_workbook import validate
from learner_cases import attempt
from review_protocol import request
from tutor_review import evidence


class RetentionPlanningTests(unittest.TestCase):
    def setUp(self):
        self.case = test_recall.RecallTests()
        self.case.setUp()
        self.bank = self.case.bank

    def test_long_success_changes_the_next_problem_in_the_existing_minute(self):
        case = self.case
        case.record(1, 8, attempt("20"))
        self.assertIsNone(case.view(11)["next"])
        expected = dict(objectiveId="scale", check=4)
        self.assertEqual(case.view(12)["next"], expected)
        info = evidence(*case.saved())
        self.assertEqual(info["openingRecall"], dict(expected, minutes=1))
        exported = request(info)
        self.assertEqual(exported["evidence"]["retention"]["items"][0]["action"], "transfer")
        for future in self.bank[1:]:
            self.assertNotIn(future["prompt"], json.dumps(exported))
        # A longer variation cannot displace the planned exercise.
        self.bank[3]["minutes"] = 2
        self.assertEqual(case.view(12)["next"]["check"], 2)
        case.log[1]["actual"] = 7
        self.assertIsNone(case.view(12)["next"])

    def test_fresh_foundation_after_a_delayed_miss_even_if_main_exercise_passed(self):
        case = self.case
        # Move the foundation prompt behind a different, equally short question.
        self.bank[1], self.bank[2] = self.bank[2], self.bank[1]
        case.record(1, 8, attempt("12", "20"))
        self.assertEqual(case.view(9)["next"]["check"], 3)
        case.record(2, 9, attempt("18"), check=3)
        result = case.info(11)
        self.assertEqual(result["retention"]["items"][0]["action"], "verify")
        self.assertEqual(result["spacedReview"]["next"]["check"], 2)
        self.assertEqual(case.log[2]["recallOpening"]["check"], 3)

    def test_overdue_skill_with_a_recall_miss_precedes_an_untested_return(self):
        case = self.case
        other = dict(id="describe", label="Describe the rate", criterion="State a rate.",
                     area="Explanation", recallChecks=[dict(self.bank[0], prompt="For one, how many?")])
        case.course["objectives"].append(other)
        # Lesson one also checks a second objective. It is due sooner.
        unit = case.path["lessons"][0]
        main = unit["steps"][0]
        extra = dict(main, objectiveId="describe", prompt="Give the rate in words.", minutes=1)
        del extra["teaching"]
        unit["steps"].insert(1, extra)
        main["minutes"] -= 1
        entry = case.log[0]
        entry["attempts"].insert(1, attempt("49"))
        entry.update(step=2, unlocked=2)
        case.record(1, 8, attempt("12", "20"))
        self.assertEqual(case.view(9)["next"]["objectiveId"], "scale")
        # No fresh, short check for this skill. Do not waste the other opening.
        for task in self.bank[1:]:
            task["minutes"] = 2
        self.assertEqual(case.view(9)["next"]["objectiveId"], "describe")

    def test_unknown_focus_is_rejected_and_untagged_books_keep_their_order(self):
        case = self.case
        for task in self.bank:
            task.pop("reviewFocus", None)
        case.record(1, 8, attempt("20"))
        frozen = deepcopy(case.log)
        self.assertEqual(case.view(12)["next"]["check"], 2)
        self.assertEqual(case.log, frozen)
        for invalid in ("mastered", True, {}, None):
            self.bank[1]["reviewFocus"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate(case.course)

    def test_no_bank_or_no_evidence_cannot_create_a_long_term_score(self):
        self.case.log[0] = None
        self.assertEqual(self.case.info()["retention"]["items"], [])
        del self.case.goal["recallChecks"]
        self.assertNotIn("retention", self.case.info())


if __name__ == "__main__":
    unittest.main()
