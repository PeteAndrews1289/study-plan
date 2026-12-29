"""Observed gaps and first attempts are distinct from scheduled review dates."""
from copy import deepcopy
import json
import unittest

import test_diagnostics
import test_knowledge_map
import test_recall
from learner_cases import attempt
from revise_workbook import read_saved, report
from test_recall import stamp
from tutor_server import _render


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.book = test_recall.RecallTests()
        self.book.setUp()

    def item(self):
        info = self.book.info()
        self.assertIn("retention", info)
        return info["retention"]["items"][0]

    def test_first_attempt_and_latest_same_skill_practice_have_different_roles(self):
        self.book.log[0]["attempts"][0].update(tries=["31", "49"])
        self.book.record(1, 6)
        self.book.record(2, 10, attempt("20"))
        item = self.item()
        self.assertEqual(item["baseline"], dict(lesson=1, at=stamp(1), kind="answer", outcome="miss"))
        self.assertEqual(item["checks"], [dict(lesson=3, at=stamp(10), kind="answer", outcome="independent",
                                               gapDays=4, fromLesson=2)])
        self.assertEqual(item["longestDays"], 4)
        self.assertEqual(item["afterWeek"], dict(independent=0, attempted=0))
        self.assertEqual(item["action"], "verify")

    def test_completed_weeks_and_months_use_elapsed_time_before_the_question(self):
        self.book.log[0]["finished"] = "2026-01-01T07:00:00-05:00"
        entry = self.book.record(1, 8, attempt("20"))
        for started, days, week, month in [
            ("2026-01-08T11:59:59.999Z", 6, 0, 0),
            ("2026-01-08T12:00:00.000Z", 7, 1, 0),
            ("2026-01-31T12:59:59.999+01:00", 29, 1, 0),
            ("2026-01-31T13:00:00+01:00", 30, 1, 1),
        ]:
            with self.subTest(started=started):
                entry.update(started=started, finished="2026-02-02T00:00:00Z")
                item = self.item()
                self.assertEqual(item["longestDays"], days)
                self.assertEqual(item["baseline"]["at"], stamp(1))
                self.assertEqual(item["afterWeek"], dict(independent=week, attempted=week))
                self.assertEqual(item["afterMonth"], dict(independent=month, attempted=month))
                self.assertEqual(item["action"], "transfer" if week else "verify")

    def test_lapse_recovery_and_later_practice_do_not_rewrite_the_record(self):
        self.book.record(1, 8, attempt("20"))
        self.book.record(2, 17, attempt("private wrong answer", "18", hint_after=1), check=2)
        item = self.item()
        self.assertEqual(item["longestDays"], 7)
        self.assertEqual(item["afterWeek"], dict(independent=1, attempted=2))
        self.assertEqual(item["action"], "rebuild")
        self.assertNotIn("private wrong answer", json.dumps(item))
        self.assertNotIn(self.book.bank[2]["prompt"], json.dumps(item))
        self.book.record(3, 25, attempt(1), check=3)
        later = self.item()
        self.assertEqual(later["checks"][:2], item["checks"])
        self.assertEqual(later["checks"][2]["kind"], "choice")
        self.assertEqual(later["longestDays"], 8)
        self.assertEqual(later["afterWeek"], dict(independent=2, attempted=3))
        self.assertEqual(later["action"], "transfer")

    def test_first_try_evidence_excludes_early_help_and_uncertain_success(self):
        for work, outcome, action, attempts in [
            (attempt("20", rating="unsure"), "uncertain", "verify", 0),
            (attempt("20", rating="guessing"), "uncertain", "verify", 0),
            (attempt("20", hint_after=0), "supported", "rebuild", 0),
            (attempt("8", "20", hint=True), "supported", "rebuild", 0),
            (attempt(shown=True), "supported", "rebuild", 0),
            (attempt("9", shown=True), "miss", "rebuild", 1),
            (attempt("7", "20"), "miss", "rebuild", 1),
            (attempt(ok=False, skipped=True), "skipped", "wait", 0),
        ]:
            with self.subTest(outcome=outcome, work=work):
                self.book.record(1, 11, work)
                item = self.item()
                self.assertEqual(item["checks"][0]["outcome"], outcome)
                self.assertEqual(item["afterWeek"], dict(independent=0, attempted=attempts))
                self.assertIsNone(item["longestDays"])
                self.assertEqual(item["action"], action)

    def test_self_reports_have_an_action_but_no_independent_score(self):
        self.book.bank[:] = [self.book.bank[-1]]
        for flags, outcome, action in [([True] * 3, "reported", "observe"),
                                       ([True, False, True], "revisit", "rebuild")]:
            with self.subTest(flags=flags):
                self.book.record(1, 10, attempt(criteria=flags, response="I did it"))
                item = self.item()
                self.assertEqual(item["checks"][0]["outcome"], outcome)
                self.assertEqual(item["afterWeek"]["attempted"], 0)
                self.assertIsNone(item["longestDays"])
                self.assertEqual(item["action"], action)

    def test_missing_intervening_time_cannot_inflate_a_gap(self):
        self.book.record(1, 6)["finished"] = "Monday"
        self.book.record(2, 10, attempt("20"))
        item = self.item()
        self.assertIsNone(item["checks"][0]["gapDays"])
        self.assertEqual(item["checks"][0]["fromLesson"], 2)
        self.assertIsNone(item["longestDays"])
        self.assertEqual(item["action"], "wait")

    def test_only_recorded_practice_of_the_same_objective_resets_the_clock(self):
        self.book.course["objectives"].append(dict(id="unrelated", area="Music", label="Set tempo",
                                                   criterion="Match a given beat."))
        self.book.path["lessons"][1]["steps"][0]["objectiveId"] = "unrelated"
        ordinary = self.book.record(1, 8)
        self.book.record(2, 11, attempt("20"))
        self.assertEqual(self.item()["longestDays"], 10)
        ordinary["attempts"][0]["warmup"] = dict(objectiveId="scale", prompt="Recall a ratio.", response="")
        item = self.item()
        self.assertEqual(item["longestDays"], 3)
        self.assertEqual(item["checks"][0]["fromLesson"], 2)
        self.assertEqual(item["baseline"]["lesson"], 1)

    def test_skipped_check_and_ordinary_practice_neither_erase_nor_extend_success(self):
        self.book.record(1, 8, attempt("20"))
        self.book.record(2, 16, attempt(ok=False, skipped=True), check=2)
        self.assertEqual(self.item()["action"], "transfer")
        self.book.record(3, 19, attempt(1), check=3)
        item = self.item()
        self.assertEqual([c["gapDays"] for c in item["checks"]], [7, 8, 3])
        self.assertEqual(item["longestDays"], 7)
        self.assertEqual(item["afterWeek"], dict(independent=1, attempted=1))

    def test_first_submitted_diagnostic_precedes_practice_but_a_skip_does_not(self):
        course = test_diagnostics.catalog_course()
        task = dict(course["paths"][0]["lessons"][0]["steps"][0], prompt="Which shelf holds E5?",
                    answers=["E"], success="Shelf E.", minutes=1)
        del task["objectiveId"]
        course["objectives"][0]["recallChecks"] = [task]
        entry = dict(started=stamp(1), finished=stamp(1), step=1, unlocked=1,
                     actual=None, self="ready", notes="", attempts=[attempt("C"), attempt(ok=False)])
        progress = dict(id=course["id"], format=2, version=1, active=0,
                        paths=[dict(week=0, log=[entry])])
        for answer, result, expected in [("4", "incorrect", "miss"), ("", "skip", "independent")]:
            entry["diagnostic"] = dict(route="guided", attempts=[test_diagnostics.probe(answer, result)])
            info = report(*read_saved(_render(course, progress)))
            self.assertEqual(info["retention"]["items"][0]["baseline"]["outcome"], expected)

    def test_a_prerequisite_check_can_establish_a_baseline_without_a_later_lesson(self):
        case = test_knowledge_map.KnowledgeMapTests()
        case.setUp()
        case.base["recallChecks"] = [dict(self.book.bank[0])]
        case.path["lessons"][0]["steps"][0]["objectiveId"] = "target"
        case.start(attempt("25", rating="unsure")).update(started=stamp(7), finished=stamp(7))
        item = case.report()["retention"]["items"][0]
        self.assertEqual(item["objectiveId"], "base")
        self.assertEqual(item["baseline"], dict(lesson=2, at=stamp(7), kind="answer", outcome="uncertain"))
        self.assertEqual(item["checks"], [])

    def test_open_lesson_and_other_paths_supply_no_delayed_results(self):
        entry = self.book.record(1, 10, attempt("20"))
        entry.update(finished=None, step=0, unlocked=0,
                     attempts=[attempt("20"), attempt(ok=False), attempt(ok=False)])
        item = self.item()
        self.assertEqual(item["checks"], [])
        self.assertEqual(item["action"], "wait")
        other = deepcopy(self.book.path)
        other["id"] = "second"
        self.book.course["paths"].append(other)
        self.book.progress["paths"].append(dict(week=0, log=[None] * 7))
        self.book.progress["active"] = 1
        self.assertEqual(self.book.info()["retention"]["items"], [])


if __name__ == "__main__":
    unittest.main()
