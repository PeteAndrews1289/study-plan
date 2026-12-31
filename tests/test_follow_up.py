"""A delayed comparison cannot create lessons, extend time or grant invented credit."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate
from learner_cases import attempt, cases
from review_protocol import normalize, request
from revise_workbook import read_saved, report
from scheduling import preview_schedule, study_budget
from source_check import audit, claim_issues
from test_source_check import confirmed
from tutor_review import evidence, revised_page
from tutor_server import _render, save

DUE = "2026-01-08T09:04:00.000Z"
LATE = "2026-01-10T09:04:00.000Z"


def follow_up_example(kind="answer", finished=True):
    """A compact course with one completed lesson and a private return prompt."""
    name = {"answer": "Ben", "choice": "Eli", "practice": "Nia"}[kind]
    _, course, progress, _, _ = next(row for row in cases() if row[0] == name)
    path, state = course["paths"][0], progress["paths"][0]
    question = deepcopy(path["lessons"][-1]["steps"][0])
    question["minutes"] = 5
    if kind == "answer":
        question.update(title="Share a batch", prompt="Six tarts need 96 g of cocoa. How many grams for nine?",
                        answers=["144"], hint="Find the amount in one tart.", retry="Scale from six to nine.",
                        success="Nine tarts need 144 g.")
    if kind == "choice":
        question.update(prompt="Which invoice arrived first?")
    if finished:
        path["lessons"] = path["lessons"][:1]
        path["groups"][0]["sessions"] = path["groups"][0]["sessions"][:1]
        state["log"] = state["log"][:1]
        progress.update(current=0, page="history")
    else:
        question.update(prompt="Two bags use 16 g. How much for three?", answers=["24"])
    path["followUp"] = dict(afterDays=7, task=question)
    course["limit"] = sum(row[2] for row in path["groups"][0]["sessions"]) + question["minutes"]
    return course, progress


def linked_example():
    course = confirmed()
    _, progress = follow_up_example()
    path = course["paths"][0]
    progress["id"] = course["id"]
    record = progress["paths"][0]["log"][0]
    record.update(started="2026-03-10T09:00:00Z", finished="2026-03-10T09:04:00Z",
                  attempts=[attempt("30"), attempt(response="A broken wheel.", criteria=[True], compared=True,
                                                    beforeCriteria="A broken wheel."), attempt(ok=False, shown=True)],
                  step=2, unlocked=2)
    question = dict(path["lessons"][0]["steps"][0], prompt="What is the speaking limit for the event?")
    path["followUp"] = dict(afterDays=7, task=question)
    course["limit"] += 1
    return course, progress


def submitted(response="144", assistance="alone", **fields):
    data = dict(version=1, openedAt=DUE, submittedAt=DUE, response=response, hint=False, assistance=assistance)
    data.update(fields)
    return data


class FollowUpTests(unittest.TestCase):
    def setUp(self):
        self.course, self.progress = follow_up_example()
        self.path, self.state = self.course["paths"][0], self.progress["paths"][0]
        self.spec = self.path["followUp"]
        self.task = self.spec["task"]

    def page(self):
        return _render(self.course, self.progress)

    def info(self, now=DUE):
        return report(*read_saved(self.page()), now=now)["followUp"]

    def test_budget_freshness_and_terminal_comparison_required(self):
        validate(self.course)
        for settings in [dict(afterDays=True), dict(afterDays=0), dict(afterDays=366),
                         dict(deadline="June"), dict(unplanned=True),
                         dict(task=dict(self.task, minutes=6)), dict(task=dict(self.task, minutes=False)),
                         dict(task=dict(self.task, prompt=self.path["lessons"][0]["steps"][0]["prompt"])),
                         dict(task=dict(self.task, objectiveId="another")), dict(task=dict(self.task, claimIds=[]))]:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                self.path["followUp"] = dict(self.spec, **settings)
                validate(self.course)
        self.path["followUp"] = self.spec
        self.path["groups"][0]["sessions"][0][4] = self.task["prompt"]
        with self.assertRaisesRegex(ValueError, "fresh follow-up"):
            validate(self.course)
        self.path["groups"][0]["sessions"][0][4] = "Scale a recipe"
        self.path["maxWindowMinutes"] = 4
        with self.assertRaisesRegex(ValueError, "one study window"):
            validate(self.course)
        del self.path["maxWindowMinutes"]
        self.course["objectives"][0]["recallChecks"] = [{k: v for k, v in self.task.items() if k != "objectiveId"}]
        with self.assertRaisesRegex(ValueError, "fresh follow-up"):
            validate(self.course)

    def test_reserved_time_keeps_the_follow_up_out_of_lesson_slots_and_review(self):
        course, progress = follow_up_example(finished=False)
        path, state = course["paths"][0], progress["paths"][0]
        info = evidence(*read_saved(_render(course, progress)))
        self.assertEqual(info["minutesRemaining"], 5)
        self.assertEqual(info["availableNextMinutes"], 5)
        self.assertEqual(info["followUp"]["status"], "planned")
        self.assertNotIn(path["followUp"]["task"]["prompt"], json.dumps(request(info)))
        state["log"][0]["actual"] += 1
        plan = preview_schedule(path, state, course["limit"], [dict(label="New date", minutes=10)])
        self.assertEqual((plan["slots"], plan["reserved"], plan["shortfall"]), ([0], 5, 1))
        self.assertFalse(plan["feasible"])
        info = evidence(*read_saved(_render(course, progress)))
        self.assertEqual(info["availableNextMinutes"], 4)

    def test_exact_boundary_and_one_answer_use_measured_gap(self):
        old = deepcopy(self.state["log"])
        early = self.info("2026-01-08T09:03:59.999Z")
        self.assertEqual((early["status"], early["dueAt"]), ("waiting", DUE))
        self.assertEqual(self.info()["status"], "ready")
        self.assertTrue(self.info(LATE)["late"])
        for value, assistance, outcome, action in [
            ("144", "alone", "independent", "transfer"), ("143", "alone", "miss", "rebuild"),
            ("144", "helped", "supported", "rebuild"), ("144", "unsure", "uncertain", "verify")
        ]:
            with self.subTest(assistance=assistance, response=value):
                self.state["followUp"] = submitted(value, assistance, openedAt=LATE, submittedAt=LATE)
                result = self.info(LATE)
                self.assertEqual((result["status"], result["baseline"], result["gapDays"], result["late"]),
                                 ("complete", "supported", 9, True))
                self.assertEqual((result["outcome"], result["action"]), (outcome, action))
                self.assertEqual(self.state["log"], old)
                self.assertEqual(study_budget(self.path, self.state, 9),
                                 dict(used=9, needed=0, reserved=0, shortfall=0, remaining=0))

    def test_learning_checks_use_the_actual_final_return_interval(self):
        self.spec["afterDays"] = 3
        for day, action in [(4, "verify"), (8, "transfer")]:
            with self.subTest(day=day):
                when = f"2026-01-{day:02d}T09:04:00.000Z"
                self.state["followUp"] = submitted(openedAt=when, submittedAt=when)
                summary = report(*read_saved(self.page()), now=when)
                self.assertEqual(summary["followUp"]["action"], action)
                self.assertEqual(summary["learningMeasurement"]["items"][0]["action"], action)

    def test_performance_is_never_graded_and_choice_is_scored_locally(self):
        for kind in ("practice", "choice"):
            course, progress = follow_up_example(kind)
            task = course["paths"][0]["followUp"]["task"]
            answer = "I told the story." if kind == "practice" else str(task["correct"])
            progress["paths"][0]["followUp"] = submitted(answer)
            view = report(*read_saved(_render(course, progress)), now=DUE)["followUp"]
            self.assertEqual(view["outcome"], "reported" if kind == "practice" else "independent")
            self.assertEqual(view["action"], "observe" if kind == "practice" else "transfer")

    def test_expired_source_blocks_a_previous_score_and_audit_locates_it(self):
        course, progress = linked_example()
        trial = "2026-03-17T09:04:00.000Z"
        progress["paths"][0]["followUp"] = submitted("30", openedAt=trial, submittedAt=trial)
        for day in ("2026-03-17", "2026-04-01"):
            with patch("revise_workbook.claim_issues", return_value=claim_issues(course, day)):
                result = report(*read_saved(_render(course, progress)), now=trial)["followUp"]
                if day == "2026-03-17":
                    self.assertEqual(result["outcome"], "independent")
                else:
                    self.assertEqual(result["reason"], "source")
                    self.assertNotIn("outcome", result)
                    self.assertEqual(audit(course, day)["affectedSteps"][-1]["group"], "followUp")
        course["paths"][0]["followUp"]["task"]["claimIds"] = []
        with self.assertRaisesRegex(ValueError, "same claims"):
            validate(course)

    def test_declined_missed_time_and_schedule_have_distinct_states(self):
        self.state["followUp"] = dict(version=1, declinedAt=DUE)
        self.assertEqual(self.info()["status"], "declined")
        self.state["followUp"] = dict(version=1, missedAt=LATE)
        self.assertEqual(self.info(LATE)["status"], "missed")
        del self.state["followUp"]
        self.spec["deadline"] = "2026-01-08"
        self.assertEqual(self.info()["status"], "ready")
        self.assertEqual(self.info(LATE)["status"], "missed")
        self.state["schedule"] = dict(version=1, fromLesson=1, slots=[0], deadline="2026-01-06",
                                       windows=[dict(label="First", minutes=4, date="2026-01-01")])
        self.assertEqual(self.info()["reason"], "deadline")
        del self.state["schedule"]
        self.state["log"][0]["actual"] = 5
        self.assertEqual(self.info()["reason"], "time")
        self.state["log"][0].update(actual=4, finished="unknown")
        self.assertEqual(self.info()["reason"], "clock")

    def test_no_early_retimed_or_fabricated_result(self):
        for record in [submitted("", "alone"), submitted(hint=True), submitted(assistance="maybe"),
                       submitted(score=1), submitted(openedAt="2026-01-08T09:03:59.999Z"),
                       submitted(openedAt=LATE), submitted(version=True), submitted(response="x" * 2049),
                       submitted(openedAt="2026-01-08"), dict(version=1, missedAt="2026-01-05T09:04:00.000Z")]:
            self.state["followUp"] = record
            with self.subTest(record=record), self.assertRaises(ValueError):
                read_saved(self.page())
        self.state["followUp"] = submitted()
        self.spec["deadline"] = "2026-01-07"
        with self.assertRaisesRegex(ValueError, "deadline"):
            read_saved(self.page())
        del self.path["followUp"]
        with self.assertRaisesRegex(ValueError, "original question"):
            read_saved(self.page())

    def test_connected_save_cannot_clear_a_hint_or_replace_a_final_response(self):
        with tempfile.TemporaryDirectory() as folder:
            book = Path(folder) / "example.private.html"
            self.state["followUp"] = dict(version=1, openedAt=DUE, hint=True, response="")
            book.write_text(self.page(), encoding="utf-8")
            original = book.read_bytes()
            self.state["followUp"] = submitted()
            self.progress["revision"] = 2
            packet = dict(version=1, revision=1, progress=self.progress)
            with self.assertRaisesRegex(ValueError, "help used"):
                save(book, packet)
            self.assertEqual(book.read_bytes(), original)
            self.state["followUp"].update(hint=True, assistance="helped")
            save(book, packet)
            original = book.read_bytes()
            packet["revision"] += 1
            self.progress["revision"] += 1
            self.state["followUp"]["response"] = "143"
            with self.assertRaisesRegex(ValueError, "saved follow-up"):
                save(book, packet)
            self.assertEqual(book.read_bytes(), original)

    def test_tutor_only_receives_summary_and_old_feedback_is_stale(self):
        old = evidence(*read_saved(self.page()))
        self.state["followUp"] = dict(version=1, openedAt=DUE, hint=False, response="private draft")
        changed = evidence(*read_saved(self.page()))
        self.assertNotEqual(old["basis"], changed["basis"])
        self.assertNotIn("private draft", json.dumps(request(changed)))
        self.state["followUp"] = submitted("private answer")
        latest = evidence(*read_saved(self.page()))
        data = json.dumps(request(latest))
        self.assertNotIn("private answer", data)
        self.assertNotIn(self.task["prompt"], data)
        self.assertNotIn(self.task["success"], data)
        self.assertNotIn("nextLesson", latest)
        self.assertNotEqual(latest["basis"], changed["basis"])
        with self.assertRaisesRegex(ValueError, "changed"):
            revised_page(self.page(), dict(basis=old["basis"]))
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))["Ben"]
        before = deepcopy(self.progress["paths"])
        _, after = read_saved(revised_page(self.page(), normalize(latest, draft)))
        self.assertEqual(after["paths"], before)


if __name__ == "__main__":
    unittest.main()
