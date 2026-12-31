"""Learners and reviewers see the same evidence, never a manufactured pretest."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import test_recall
from feedback_cases import reviewed
from learner_cases import attempt, cases, telling
from revise_workbook import read_saved, report
from tutor_review import evidence
from tutor_server import _render


def reviewed_recall(method, missed=False):
    book = test_recall.RecallTests()
    book.setUp()
    entry = book.record(1, 6, attempt("0", "20") if missed else attempt("20"))
    if method != "unseen":
        entry["attempts"][1]["reasoning"] = "I multiplied the numbers."
    book.path["lessons"][1]["tutor"] = dict(
        mode="review", adapted=False, observed="You got the total.", focus="Find the rate.",
        plan="Explain the units.", verify="Which quantities belong together?", answerReviews=[
            dict(check=1, result="valid", method=method, basis="", explanation="Explain your calculation.")])
    return book.saved()


def reviewed_story():
    """The tutor can compare the written accounts, but has never heard the speaker."""
    _, course, progress, *_ = next(row for row in cases() if row[0] == "Nia")
    unit = course["paths"][0]["lessons"][0]
    task = unit["steps"][0]
    before = dict(task, minutes=1, measure="before", prompt="Explain how a lost ticket changed a plan.")
    trace = dict(kind="trace", minutes=1, label="Study", title="A detour", prompt="Look for a cause.",
                 lines=[["The bridge was closed.", "What had to change?", "We took the ferry instead."]])
    unit["steps"][:1] = [before, trace, dict(task, minutes=1, measure="after")]
    entry = progress["paths"][0]["log"][0]
    entry["attempts"][:0] = [telling("I lost my ticket.", "confident", False), attempt(ok=False)]
    entry.update(step=3, unlocked=3)
    unit["tutor"] = dict(
        mode="review", adapted=False, observed="You named a surprise.", focus="Explain the decision.",
        plan="Change the setting.", verify="Tell the story aloud.", answerReviews=[
            dict(check=1, result="invalid", method="incomplete", basis="changed a plan",
                 explanation="You left out the decision."),
            dict(check=2, result="valid", method="sound", basis="",
                 explanation="You linked the missed train to borrowing a bike.")])
    return course, progress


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

    def test_successful_opening_does_not_hide_a_later_setback(self):
        entry = self.book.record(1, 6, attempt("20"))
        main = entry["attempts"][1]
        original = deepcopy(main)
        for update, action in [({"tries": ["0"] + original["tries"]}, "retry"),
                               ({"hint": True, "hintAfter": 0}, "retry"),
                               ({"confidence": "unsure"}, "verify")]:
            with self.subTest(update=update):
                entry["attempts"][1] = dict(original, **update)
                item = self.measure()["items"][0]
                self.assertEqual(item["delayed"]["outcome"], "independent")
                self.assertEqual(item["action"], action)

    def test_independent_opening_uses_retention_advice_for_the_evidence_available(self):
        book = self.book
        original = deepcopy(book.bank)
        for focus, days, recall_only, action in [
                (None, 2, False, "verify"), (None, 7, False, "transfer"),
                ("foundation", 6, False, "verify"), ("foundation", 7, False, "transfer"),
                ("recall", 8, True, "verify"), ("recall", 2, False, "transfer"),
                ("transfer", 2, False, "verify"), ("transfer", 3, False, "explain")]:
            with self.subTest(focus=focus, days=days, recall_only=recall_only):
                book.bank[:] = deepcopy(original[:1] if recall_only else original)
                if focus:
                    book.bank[0]["reviewFocus"] = focus
                book.record(1, 1 + days, attempt("20"))
                summary = book.info()
                self.assertEqual(summary["retention"]["items"][0]["action"], action)
                self.assertEqual(summary["learningMeasurement"]["items"][0]["action"], action)

    def test_undated_practice_blocks_reusing_an_earlier_transfer_recommendation(self):
        self.book.record(1, 8, attempt("20"))
        self.book.record(2, 10)["finished"] = "Monday"
        self.book.record(3, 13, attempt("18"), check=2)
        summary = self.book.info()
        self.assertEqual(summary["retention"]["items"][0]["action"], "transfer")
        item = summary["learningMeasurement"]["items"][0]
        self.assertIsNone(item["delayed"]["gapDays"])
        self.assertEqual(item["action"], "verify")

    def test_newer_lesson_takes_precedence_over_old_return_advice(self):
        self.book.record(1, 8, attempt("20"))
        entry = self.book.record(2, 10)
        entry["attempts"][1]["hint"] = True
        summary = self.book.info()
        self.assertEqual(summary["retention"]["items"][0]["action"], "transfer")
        self.assertEqual(summary["learningMeasurement"]["items"][0]["action"], "retry")

    def test_same_day_check_after_a_warmup_does_not_resolve_a_previous_miss(self):
        book = self.book
        book.record(1, 8, attempt("0", "20"))
        book.course["objectives"].append(dict(id="other", area="Music", label="Set tempo",
                                              criterion="Match a given beat."))
        book.path["lessons"][2]["steps"][0]["objectiveId"] = "other"
        book.record(2, 16)["attempts"][0]["warmup"] = dict(objectiveId="scale", prompt="Recall a ratio.", response="")
        book.record(3, 16, attempt("18"), check=2)
        item = book.info(19)["learningMeasurement"]["items"][0]
        self.assertEqual((item["delayed"]["gapDays"], item["action"]), (0, "retry"))
        book.record(3, 19, attempt("18"), check=2)
        self.assertEqual(book.info(19)["learningMeasurement"]["items"][0]["action"], "verify")

    def test_early_success_preserves_reasoning_and_review_priorities(self):
        sound = report(*reviewed_recall("sound"))["learningMeasurement"]["items"][0]
        self.assertEqual(sound["action"], "verify")
        course, progress = reviewed_recall("flawed")
        self.assertEqual(report(course, progress)["learningMeasurement"]["items"][0]["action"], "repair")
        review = course["paths"][0]["lessons"][1]["tutor"]["answerReviews"][0]
        review["result"] = "ambiguous"
        self.assertEqual(report(course, progress)["learningMeasurement"]["items"][0]["action"], "review")
        review["result"] = "valid"
        progress["paths"][0]["log"][1]["attempts"][1]["ungraded"] = True
        item = report(course, progress)["learningMeasurement"]["items"][0]
        self.assertEqual((item["latest"]["outcome"], item["action"]), ("withheld", "review"))
        self.assertNotIn("openRules", item)

    def test_a_cold_success_does_not_supply_missing_reasoning_for_the_next_answer(self):
        for method in ("incomplete", "unseen"):
            for missed in (True, False):
                with self.subTest(method=method, missed=missed):
                    result = report(*reviewed_recall(method, missed))["learningMeasurement"]["items"][0]
                    self.assertEqual(result["latest"]["outcome"], "independent")
                    self.assertEqual(result["latest"]["method"], method)
                    self.assertNotIn("method", result["delayed"])
                    self.assertEqual(result["action"], "retry" if missed else "explain")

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

    def test_performance_comparison_only_covers_reviewed_precriteria_writing(self):
        course, progress = reviewed_story()
        measurement = report(*read_saved(_render(course, progress)))["learningMeasurement"]
        pair = measurement["items"][0]["pairs"][0]
        self.assertTrue(pair["comparable"])
        self.assertEqual(pair["basis"], "reviewed-writing")
        self.assertEqual([pair[k]["reviewResult"] for k in ("before", "after")], ["invalid", "valid"])
        self.assertEqual(pair["after"]["outcome"], "reported")
        self.assertEqual(measurement["items"][0]["action"], "observe")
        self.assertEqual(measurement["coverage"]["measured"], 0)
        self.assertNotIn("borrowed a bike", json.dumps(measurement))

    def test_revisited_help_needs_a_pair_or_an_explicit_teaching_link(self):
        course, progress = reviewed_story()
        after = progress["paths"][0]["log"][0]["attempts"][2]
        after.update(hint=True, hintAfter=0, revisited=True)
        read_saved(_render(course, progress))
        for step in course["paths"][0]["lessons"][0]["steps"]:
            step.pop("measure", None)
        with self.assertRaisesRegex(ValueError, "linked earlier step"):
            read_saved(_render(course, progress))

    def test_unmatched_or_unsupported_performances_have_no_comparison(self):
        for change in ("different criteria", "unreviewed", "after reveal", "hint", "unsure", "disputed"):
            course, progress = reviewed_story()
            unit = course["paths"][0]["lessons"][0]
            response = progress["paths"][0]["log"][0]["attempts"][2]
            if change == "different criteria":
                unit["steps"][2]["criteria"] = ["I gave details.", "I named a decision."]
            elif change == "unreviewed":
                del unit["tutor"]
            elif change == "after reveal":
                response["beforeCriteria"] = " "
            elif change == "hint":
                response.update(hint=True, hintAfter=0)
            elif change == "unsure":
                response["confidence"] = "unsure"
            else:
                unit["tutor"]["answerReviews"][0]["result"] = "ambiguous"
            with self.subTest(change=change):
                report_data = report(*read_saved(_render(course, progress)))["learningMeasurement"]
                pair = report_data["items"][0]["pairs"][0]
                self.assertFalse(pair["comparable"])
                self.assertNotIn("basis", pair)

    def test_missing_clock_does_not_certify_retention(self):
        self.book.record(1, 6)["finished"] = "Monday"
        self.book.record(2, 10, attempt("20"))
        self.assertIsNone(self.measure()["items"][0]["delayed"]["gapDays"])
        self.assertEqual(self.measure()["items"][0]["action"], "verify")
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
