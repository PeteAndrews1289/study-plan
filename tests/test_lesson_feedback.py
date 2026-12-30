"""Private comments about instruction must not become learning evidence."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import attempt, cases
from review_exchange import exchange
from review_protocol import request
from revise_workbook import read_saved, report, validate_lesson_feedback
from test_diagnostics import catalog_course, probe
from test_teaching import spec
from tutor_review import evidence
from tutor_server import _render


def flag(issue="unclear", note="", share=False):
    return dict(issue=issue, note=note, share=share)


class LessonFeedbackTests(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, *_ = next(item for item in cases() if item[0] == "Eli")
        self.log = self.progress["paths"][0]["log"]
        self.first, self.second = self.log[0]["attempts"], self.log[1]["attempts"]
        self.units = self.course["paths"][0]["lessons"]

    def read(self):
        return read_saved(_render(self.course, self.progress))

    def test_validate_exact_fields_and_browser_length(self):
        for issue in ("unclear", "missing", "giveaway", "disputed", "pace-fast", "pace-slow"):
            validate_lesson_feedback(flag(issue))
        validate_lesson_feedback(flag(note="📝" * 200))
        for bad in (None, [], {}, flag([]), flag("other"), flag(share=1), flag(share="true"),
                    flag(note=1), flag(note="x" * 401), flag(note="📝" * 200 + "x"), flag(note="\ud800"),
                    dict(flag(), extra=True), dict(issue="missing", note="")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "lesson feedback"):
                validate_lesson_feedback(bad)
        self.first[0]["lessonFeedback"] = flag(share="false")
        with self.assertRaisesRegex(ValueError, "lesson feedback"):
            self.read()

    def test_private_text_survives_a_backup_but_cannot_change_the_review_or_map(self):
        original = report(*self.read())
        before = evidence(*self.read())
        self.second[1]["lessonFeedback"] = flag("giveaway", "do not send </script>")
        self.first[1]["lessonFeedback"] = flag("pace-slow", "private summary")
        course, progress = self.read()
        self.assertEqual(progress, self.progress)
        self.assertEqual(report(course, progress), original)
        after = evidence(course, progress)
        self.assertNotEqual(before["basis"], after["basis"])
        self.assertEqual(request(before), request(after))

    def test_opt_in_sends_visible_context_and_step_offset_without_changing_scores(self):
        before = report(*self.read())
        self.first[1]["lessonFeedback"] = flag("unclear", "What counts as a comparison?", True)
        self.second[1]["lessonFeedback"] = flag("disputed", "I can defend both.", True)
        info = evidence(*self.read())
        submitted = request(info)
        self.assertIn("lessonFeedback", submitted["instructions"])
        self.assertNotIn("I can defend both.", submitted["instructions"])
        first, second = submitted["evidence"]["history"]
        self.assertEqual(first["lessonFeedback"][0]["stepNumber"], 2)
        task = self.units[1]["steps"][0]
        self.assertEqual(second["lessonFeedback"], [
            dict(stepNumber=2, title=task["title"], prompt=task["prompt"], choices=task["choices"],
                 issue="disputed", note="I can defend both.")])
        changed = report(*self.read())
        for row in changed["history"]:
            del row["lessonFeedback"]
        self.assertEqual(changed, before)
        self.second[1]["lessonFeedback"]["share"] = False
        updated = evidence(*self.read())
        self.assertNotEqual(updated["basis"], info["basis"])
        self.assertNotIn("I can defend both.", json.dumps(request(updated)))

    def test_request_file_contains_only_explicitly_shared_finished_steps(self):
        self.first[0]["lessonFeedback"] = flag("missing", "define the calendar", True)
        self.first[1]["lessonFeedback"] = flag("unclear", "my private note")
        self.log[1]["finished"] = None
        self.second[1]["lessonFeedback"] = flag("pace-fast", "unfinished comment", True)
        with tempfile.TemporaryDirectory() as work:
            book = Path(work) / "book.private.html"
            packet = Path(work) / "review.private.json"
            book.write_text(_render(self.course, self.progress), encoding="utf-8")
            exchange(book, packet)
            data = packet.read_text(encoding="utf-8")
            self.assertIn("define the calendar", data)
            self.assertNotIn("my private note", data)
            self.assertNotIn("unfinished comment", data)

    def test_reject_opening_locked_and_mock_steps(self):
        self.second[0]["lessonFeedback"] = flag()
        with self.assertRaisesRegex(ValueError, "unlocked authored step"):
            self.read()
        del self.second[0]["lessonFeedback"]
        self.log[1].update(step=1, unlocked=1, finished=None)
        self.second[2]["lessonFeedback"] = flag()
        with self.assertRaisesRegex(ValueError, "unlocked authored step"):
            self.read()
        unit = self.units[1]
        unit["mock"] = dict(kind="exam", brief="Compare the dates.")
        unit["steps"][0]["minutes"] = 2
        unit["steps"].insert(1, dict(unit["steps"][0], title="Check the copy", minutes=1))
        self.log[1]["attempts"] = [attempt(ok=False) for _ in range(4)]
        self.read()
        self.log[1]["attempts"][1]["lessonFeedback"] = flag()
        with self.assertRaisesRegex(ValueError, "unlocked authored step"):
            self.read()

    def test_only_the_selected_diagnostic_route_can_take_comments(self):
        self.course = catalog_course()
        self.progress.update(id=self.course["id"], current=0)
        self.log[:] = [dict(self.log[0], finished=None, step=0, unlocked=0,
                            attempts=[attempt(ok=False, lessonFeedback=flag("missing", "help", True)),
                                      attempt(ok=False)], diagnostic=dict(route=None, attempts=[]))]
        with self.assertRaisesRegex(ValueError, "unlocked authored step"):
            self.read()
        self.log[0]["diagnostic"] = dict(route="practice", attempts=[probe(hint=True)])
        row = report(*self.read())["history"][0]
        self.assertEqual(row["lessonFeedback"][0]["title"], "Sort codes")
        self.log[0]["diagnostic"]["attempts"][0]["lessonFeedback"] = flag()
        with self.assertRaisesRegex(ValueError, "Invalid diagnostic attempt"):
            self.read()

    def test_hide_unseen_choices_and_withheld_sources(self):
        self.units[0]["steps"][0]["coach"] = dict(commitFirst=True)
        self.log[0].update(step=0, unlocked=0, finished=None)
        self.log[1] = None
        self.first[0] = attempt(ok=False, lessonFeedback=flag(share=True))

        def visible():
            return report(*self.read())["history"][0]["lessonFeedback"][0]

        self.assertNotIn("choices", visible())
        self.first[0]["coach"] = dict(options=True)
        self.assertIn("choices", visible())
        self.first[0]["ungraded"] = True
        self.assertNotIn("choices", visible())

    def test_unfinished_explanation_does_not_attach_the_hidden_question(self):
        check = self.units[0]["steps"][0]
        check["teaching"] = spec()
        self.log[0].update(step=0, unlocked=0, finished=None)
        self.log[1] = None
        self.first[0] = attempt(ok=False, teaching=dict(seen=["worked"], done=False),
                                lessonFeedback=flag("missing", "A link between the steps", True))
        feedback = report(*self.read())["history"][0]["lessonFeedback"]
        self.assertEqual(feedback, [dict(stepNumber=1, title=check["label"], issue="missing",
                                         note="A link between the steps")])

    def test_readings_and_practical_steps_do_not_require_a_graded_attempt(self):
        unit = self.units[0]
        check = unit["steps"][0]
        reading = dict(kind="trace", label="Read", title="Read a date", minutes=1,
                       prompt="Find the month.", lines=[["June", "Sixth month", "6"]])
        practice = dict(kind="practice", label="Show", title="Sort two records", minutes=1,
                        objectiveId="target", prompt="Explain the order.", hint="Look at the year.",
                        criteria=["I used the year."])
        unit["steps"][:1] = [reading, dict(check, minutes=1), practice]
        self.log[0].update(step=3, unlocked=3)
        self.first.insert(0, attempt(lessonFeedback=flag("missing", "Show the date format", True)))
        self.first.insert(2, attempt(criteria=[True], lessonFeedback=flag("pace-fast", "", True)))
        record = request(evidence(*self.read()))["evidence"]["history"][0]
        self.assertEqual([row["stepNumber"] for row in record["lessonFeedback"]], [1, 3])
        self.assertEqual(len(record["checks"]), 2)
