"""Delayed recall is a fresh, time-bounded opening in the learner's own path."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate
from learner_cases import attempt
from revise_workbook import read_saved, report
from tutor_server import _render


def stamp(day):
    return f"2026-01-{day:02d}T12:00:00.000Z"


class RecallTests(unittest.TestCase):
    def setUp(self):
        self.course = json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8"))
        self.path = self.course["paths"][0]
        self.goal = self.course["objectives"][0]
        self.bank = self.goal["recallChecks"]
        self.log = [None] * 7
        self.state = dict(week=0, log=self.log)
        self.progress = dict(id=self.course["id"], version=1, format=2, revision=1,
                             active=0, current=0, page="result", paths=[self.state])
        self.record(0, 1)

    def record(self, index, day, opening=None, check=1):
        task = self.path["lessons"][index]["steps"][0]
        main = attempt(task["answers"][0], teaching=dict(seen=[], done=True))
        attempts = [main, attempt(ok=False)]
        if index:
            attempts.insert(0, opening or attempt(ok=False))
        step = len(attempts) - 1
        entry = dict(started=stamp(day), finished=stamp(day), actual=None, notes="", self="ready",
                     step=step, unlocked=step, attempts=attempts)
        if opening:
            entry["recallOpening"] = dict(objectiveId="scale", check=check)
        self.log[index] = entry
        return entry

    def saved(self):
        return read_saved(_render(self.course, self.progress))

    def info(self, day=11):
        return report(*self.saved(), now=stamp(day))

    def view(self, day=11):
        return self.info(day)["spacedReview"]

    def test_no_answer_keys_in_report_and_legacy_courses_unchanged(self):
        data = report(*self.saved())
        self.assertNotIn("recallChecks", data["objectives"][0])
        self.assertNotIn(self.bank[0]["prompt"], json.dumps(data))
        self.assertNotIn(self.bank[1]["success"], json.dumps(data))
        del self.goal["recallChecks"]
        self.assertNotIn("spacedReview", report(*self.saved()))

    def test_real_elapsed_time_and_zero_logged_minutes(self):
        self.log[0]["actual"] = 0
        self.assertIsNone(self.view(2)["next"])
        self.assertEqual(self.view(3)["next"], dict(objectiveId="scale", check=1))
        self.log[0]["finished"] = "2026-01-01T07:00:00-05:00"
        self.assertEqual(self.view(2)["items"][0]["dueAt"], stamp(3))
        self.log[0]["finished"] = "invalid"
        self.assertFalse(self.view()["items"])

    def test_help_or_low_confidence_gets_an_earlier_check(self):
        for extra in [dict(hint=True), dict(confidence="unsure"), dict(confidence="guessing"),
                      dict(tries=["4", "49"]), dict(shown=True, tries=[])]:
            with self.subTest(extra=extra):
                self.record(0, 1)["attempts"][0].update(extra)
                self.assertEqual(self.view(2)["items"][0]["intervalDays"], 1)
                self.assertEqual(self.view(2)["next"]["check"], 1)

    def test_growth_requires_a_delayed_first_attempt_and_a_lapse_resets(self):
        self.record(1, 3, attempt("20"))
        self.assertEqual(self.view(6)["items"][0]["dueAt"], stamp(7))
        self.assertIsNone(self.view(6)["next"])
        self.assertEqual(self.view(7)["next"]["check"], 2)
        self.record(2, 7, attempt("1", "18"), check=2)
        item = self.view(8)["items"][0]
        self.assertEqual((item["status"], item["intervalDays"]), ("supported", 1))
        self.assertEqual(self.view(8)["next"]["check"], 3)
        info = self.info()
        self.assertEqual(info["history"][2]["recallCheck"]["attempts"], ["1", "18"])
        self.assertEqual(info["knowledgeMap"]["nodes"][0]["status"], "independent")
        self.assertNotIn(self.bank[2]["prompt"], json.dumps(info))

    def test_practice_remains_reported_even_when_all_criteria_are_checked(self):
        self.bank[:] = [self.bank[-1], self.bank[1]]
        result = attempt(response="My demonstration", criteria=[True] * 3)
        self.record(1, 3, result)
        self.assertEqual(self.view()["items"][0]["status"], "reported")
        self.assertEqual(self.info()["history"][1]["recallCheck"]["status"], "reported")
        result["criteria"][0] = False
        self.assertEqual(self.view()["items"][0]["intervalDays"], 1)
        self.assertEqual(self.view()["items"][0]["status"], "revisit")

    def test_skip_consumes_prompt_without_credit_or_losing_original_due_date(self):
        prior = self.view()
        self.record(1, 4, attempt(ok=False, skipped=True))
        after = self.info()
        item = after["spacedReview"]["items"][0]
        self.assertEqual(item["dueAt"], prior["items"][0]["dueAt"])
        self.assertEqual(item["lesson"], 1)
        self.assertEqual(after["spacedReview"]["next"]["check"], 2)
        self.assertNotIn("recallCheck", after["history"][1])
        self.assertNotIn(self.bank[0]["prompt"], json.dumps(after))
        self.bank[:] = self.bank[:1]
        self.assertEqual(self.view()["reason"], "exhausted")
        self.assertIsNone(self.view()["next"])

    def test_a_skip_does_not_prompt_again_in_the_same_study_window(self):
        self.record(1, 4, attempt(ok=False, skipped=True))
        self.assertIsNone(self.view(4)["next"])
        self.assertEqual(self.view(5)["next"]["check"], 2)
        self.record(2, 4, attempt("18"), check=2)
        with self.assertRaises(ValueError):
            self.saved()

    def test_completion_before_the_opening_cannot_award_recall(self):
        self.record(1, 4, attempt("20")).update(finished=stamp(3))
        with self.assertRaises(ValueError):
            self.saved()

    def test_no_cross_path_credit_or_bank_use(self):
        self.record(1, 4, attempt("20"))
        other = deepcopy(self.path)
        other["id"] = "alternative"
        self.course["paths"].append(other)
        self.progress["paths"].append(dict(week=0, log=[None] * 7))
        self.progress["active"] = 1
        self.assertEqual(self.view()["items"], [])
        self.assertEqual(self.info()["history"], [])
        self.progress["active"] = 0
        self.assertEqual(self.view()["next"]["check"], 2)

    def test_do_not_borrow_minutes_from_later_work(self):
        self.bank[0]["minutes"] = 2
        self.assertEqual(self.view()["next"]["check"], 2)
        for task in self.bank:
            task["minutes"] = 2
        self.assertIsNone(self.view()["next"])
        self.bank[0]["minutes"] = 1
        self.log[0]["actual"] = 6
        self.assertIsNone(self.view()["next"])
        self.course["limit"] = 50
        self.state["schedule"] = dict(version=1, fromLesson=1, slots=[0, 0, 1, 1, 1, 1, 1],
                                      windows=[dict(label="Weekend", minutes=11),
                                               dict(label="After rehearsal", minutes=30)])
        self.assertEqual(self.view()["reason"], "budget")
        self.assertIsNone(self.view()["next"])
        self.state["schedule"]["windows"][0]["minutes"] = 12
        self.assertEqual(self.view()["next"]["check"], 1)

    def test_no_replacement_for_a_started_lesson_or_pending_correction(self):
        entry = self.record(1, 3)
        entry.update(finished=None, step=0, unlocked=0, attempts=[attempt(ok=False) for _ in range(3)])
        self.assertIsNone(self.view()["next"])
        self.log[1] = None
        self.state["personalization"] = dict(version=1, clearedThrough=0, decisions=[
            dict(lesson=1, check=1, status="dismissed", targetLesson=2)])
        self.assertIsNone(self.view()["next"])
        self.assertIn("openingCorrection", self.info())

    def test_a_fresh_question_cannot_reuse_a_check_or_be_source_dependent(self):
        original = deepcopy(self.bank[0])
        for invalid in [[], None, [original, original], [dict(original, claimIds=[])],
                        [dict(original, readings=[])], [dict(original, minutes=0)],
                        [dict(original, prompt=self.path["lessons"][0]["steps"][0]["prompt"])]]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.goal["recallChecks"] = invalid
                validate(self.course)

    def test_invalid_early_duplicate_and_conflicting_openings_are_rejected(self):
        entry = self.record(1, 3, attempt("20"))
        self.saved()
        for invalid in [None, dict(check=True, objectiveId="scale"), dict(check=0, objectiveId="scale"),
                        dict(check=6, objectiveId="scale"), dict(check=1, objectiveId="bad")]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                entry["recallOpening"] = invalid
                self.saved()
        for extra in [dict(started=stamp(2)), dict(neutralOpening=True),
                      dict(attempts=[attempt("99")] + entry["attempts"][1:])]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.record(1, 3, attempt("20")).update(extra)
                self.saved()
        self.record(1, 3, attempt("20"))
        self.record(2, 8, attempt("20"))
        with self.assertRaises(ValueError):
            self.saved()

    def test_mass_practice_cannot_inflate_recall_or_trigger_an_immediate_retest(self):
        self.record(1, 2)
        self.assertEqual(self.view(2)["items"][0]["intervalDays"], 2)
        self.record(2, 3)
        self.assertFalse(self.view(3)["next"])
        self.assertEqual(self.view(4)["next"]["check"], 1)


if __name__ == "__main__":
    unittest.main()
