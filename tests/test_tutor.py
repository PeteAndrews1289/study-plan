"""Review invented drawing work in a temporary learner workbook."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from tutor_review import apply, evidence, read_book
from tutor_server import initialize, save
from revise_workbook import read_saved


class TutorReviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "sketch.private.html"
        source = ROOT / "examples/drawing.json"
        initialize(self.book, source)
        self.course = json.loads(source.read_text(encoding="utf-8"))
        self.lessons = self.course["paths"][0]["lessons"]
        self.state = dict(week=0, log=[self.entry(0), None, None],
                          profile=dict(project="Paint my tea set", preferences="Short demos"))
        first = self.state["log"][0]
        first.update(actual=17, work="Two sketches", question="How do I smooth the ends?",
                     pace="slower", notes="The flatter oval has a point at the right.")
        first["attempts"][0].update(tries=[0, 1], ok=True, selection=1)
        first["attempts"][2].update(criteria=[True, True, False], ok=True, hint=True)
        self.progress = dict(id=self.course["id"], version=1, revision=0, format=2,
                             copy=read_saved(self.book.read_text(encoding="utf-8"))[1]["copy"],
                             active=0, current=0, page="result", paths=[self.state])
        self.save()

    def entry(self, index, finished=True):
        size = len(self.lessons[index]["steps"]) + int(index > 0)
        step = size - 1 if finished else 0
        return dict(started="2026-06-01", finished="2026-06-01" if finished else "",
                    actual=None, notes="", self="review", step=step, unlocked=step,
                    attempts=[dict(tries=[], criteria=[], hint=False, shown=False, ok=False,
                                   lines=1, selection=-1, input="", message="") for _ in range(size)])

    def save(self):
        revision = self.progress["revision"]
        self.progress["revision"] += 1
        save(self.book, dict(version=1, revision=revision, progress=self.progress))

    def read(self):
        return read_book(self.book.read_text(encoding="utf-8"))

    def response(self):
        report = evidence(*self.read())
        return dict(basis=report["basis"], number=report["number"], mode="review",
                    feedback=dict(observed="You reported a pointed end.", focus="Round the turn.",
                                  plan="Work on the rim of a teacup.", verify="Try a new angle."))

    def revision(self):
        lesson = deepcopy(self.lessons[1])
        lesson["review"] = "Sketch two light ovals using a teacup from your set."
        lesson["steps"][2]["prompt"] = "Draw the cup from above. Compare both ends of the rim."
        summary = ["Round the rim", "Sketch a teacup", "Are both ends smooth?"]
        return dict(self.response(), next=dict(lesson=lesson, summary=summary))

    def test_tutor_cannot_install_identical_choices_with_different_credit(self):
        reply = self.revision()
        first = reply["next"]["lesson"]["steps"][0]
        first["choices"][0] = first["choices"][1]
        before = self.book.read_bytes()
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            apply(self.book, reply)
        self.assertEqual(self.book.read_bytes(), before)

    def test_report_separates_practice_evidence_and_learner_requests(self):
        report = evidence(*self.read())
        self.assertEqual(report["profile"], self.state["profile"])
        self.assertEqual(report["number"], 1)
        self.assertEqual(report["submittedLesson"], self.lessons[0])
        self.assertEqual(report["nextLesson"], self.lessons[1])
        self.assertEqual(report["minutesRemaining"], self.course["limit"] - 17)
        entry, = report["history"]
        self.assertEqual(entry["learner"], dict(work="Two sketches", pace="slower",
                                                question="How do I smooth the ends?"))
        self.assertEqual(entry["reflection"], self.state["log"][0]["notes"])
        choice, sketch = entry["checks"]
        self.assertEqual(choice["attempts"], self.lessons[0]["steps"][0]["choices"][:2])
        self.assertTrue(sketch["hint"])
        self.assertEqual([flag for _, flag in sketch["self_assessed"]], [True, True, False])

    def test_same_book_preserves_work_and_updates_one_lesson_and_plan(self):
        reply = self.revision()
        self.progress["page"] = "history"
        self.save()  # Navigation alone should not invalidate feedback.
        apply(self.book, reply)
        course, progress = self.read()
        self.assertEqual(progress["paths"], self.progress["paths"])
        self.assertEqual(progress["revision"], self.progress["revision"] + 1)
        self.assertEqual(progress["version"], course["version"])
        self.assertEqual(progress["page"], "result")
        path = course["paths"][0]
        feedback = dict(reply["feedback"], mode="review", adapted=True)
        self.assertEqual(path["lessons"][0], dict(self.lessons[0], tutor=feedback))
        self.assertEqual(path["lessons"][1], dict(reply["next"]["lesson"], revised=True))
        self.assertEqual(path["lessons"][2], self.lessons[2])
        self.assertEqual(path["groups"][0]["sessions"][1][3:], reply["next"]["summary"])
        self.assertEqual(evidence(course, progress)["history"][0]["review"], feedback)
        with self.assertRaisesRegex(ValueError, "already reviewed"):
            apply(self.book, self.revision())

    def test_latest_skill_evidence_does_not_erase_the_previous_review(self):
        item = dict(skill="Rim shape", status="reported", evidence="One end appears pointed.",
                    probe="Try a second angle.")
        first = self.revision()
        first["skills"] = [item]
        apply(self.book, first)
        course, self.progress = self.read()
        self.state = self.progress["paths"][0]
        self.state["log"][1:] = [self.entry(1), self.entry(2)]
        self.progress.update(page="result", current=2)
        version = self.progress["version"]
        self.progress["revision"] += 1
        save(self.book, dict(version=version, revision=self.progress["revision"]-1,
                             progress=self.progress))
        latest = dict(item, status="independent", evidence="The new study shows a smooth oval.")
        reply = dict(self.response(), skills=[latest])
        apply(self.book, reply)
        report = evidence(*self.read())
        self.assertEqual(report["skills"], [dict(latest, lesson=3)])
        self.assertEqual(report["history"][0]["review"]["skills"], [item])

    def test_impossible_lesson_and_unsupported_skill_label(self):
        invalid = self.revision()
        invalid["skills"] = [dict(skill="Sketching", status="expert", evidence="One mug.", probe="Retry.")]
        with self.assertRaisesRegex(ValueError, "status"):
            apply(self.book, invalid)
        self.state["log"][0]["actual"] = 38
        self.save()
        self.assertNotIn("nextLesson", evidence(*self.read()))

    def test_changed_profile_or_work_requires_a_fresh_review(self):
        for target, field in [(self.state["profile"], "project"), (self.state["log"][0], "work")]:
            with self.subTest(field=field):
                reply = self.revision()
                target[field] = "An updated drawing of my teapot"
                self.save()
                before = self.book.read_bytes()
                with self.assertRaisesRegex(ValueError, "changed"):
                    apply(self.book, reply)
                self.assertEqual(before, self.book.read_bytes())

    def test_incomplete_review_pregrading_and_over_budget_fail_without_edits(self):
        pregraded = self.revision()
        pregraded["next"]["lesson"]["tutor"] = pregraded["feedback"]
        too_long = self.revision()
        too_long["next"]["lesson"]["openingMinutes"] += 1
        invalid_feedback = self.revision()
        invalid_feedback["feedback"]["focus"] = " "
        before = self.book.read_bytes()
        for reply in (self.response(), pregraded, too_long, invalid_feedback):
            with self.assertRaises(ValueError):
                apply(self.book, reply)
            self.assertEqual(before, self.book.read_bytes())

    def test_started_lesson_only_allows_feedback_on_finished_work(self):
        self.state["log"][1] = self.entry(1, finished=False)
        self.progress.update(page="lesson", current=1)
        self.save()
        self.assertNotIn("nextLesson", evidence(*self.read()))
        with self.assertRaises(ValueError):
            apply(self.book, self.revision())
        apply(self.book, self.response())
        course, progress = self.read()
        self.assertEqual(progress["paths"], self.progress["paths"])
        self.assertEqual((progress["page"], progress["current"]), ("lesson", 1))
        lessons = course["paths"][0]["lessons"]
        self.assertFalse(lessons[0]["tutor"]["adapted"])
        self.assertEqual(lessons[1:], self.lessons[1:])

    def test_requested_window_resizes_only_the_next_lesson(self):
        self.state["log"][0]["nextMinutes"] = 15
        self.save()
        info = evidence(*self.read())
        self.assertEqual(info["availableNextMinutes"], 15)
        change = self.revision()
        with self.assertRaisesRegex(ValueError, "duration"):
            apply(self.book, change)
        change["next"]["minutes"] = 15
        change["next"]["lesson"]["steps"][2]["minutes"] -= 5
        apply(self.book, change)
        updated = evidence(*self.read())
        self.assertEqual(updated["upcoming"][0]["session"][2], 15)
        self.assertEqual(updated["upcoming"][1]["session"][2], 20)

    def test_overrun_shortens_next_session_and_preserves_the_last_one(self):
        self.state["log"][0]["actual"] = 23
        self.save()
        self.assertEqual(evidence(*self.read())["availableNextMinutes"], 17)
        reply = self.revision()
        with self.assertRaises(ValueError):
            apply(self.book, reply)
        reply["next"]["minutes"] = 17
        reply["next"]["lesson"]["steps"][2]["minutes"] -= 3
        apply(self.book, reply)
        path = self.read()[0]["paths"][0]
        self.assertEqual([row[2] for row in path["groups"][0]["sessions"]], [20, 17, 20])
        self.assertEqual(path["lessons"][2], self.lessons[2])

    def test_no_time_left_allows_feedback_without_inventing_more_time(self):
        self.state["log"][0]["actual"] = 60
        self.save()
        report = evidence(*self.read())
        self.assertEqual(report["availableNextMinutes"], 0)
        self.assertNotIn("nextLesson", report)
        self.assertIn("replan", report)
        apply(self.book, self.response())
        path = self.read()[0]["paths"][0]
        self.assertFalse(path["lessons"][0]["tutor"]["adapted"])
        self.assertEqual(path["lessons"][1:], self.lessons[1:])

    def test_final_feedback_keeps_the_course_length_and_counts_unlogged_time(self):
        self.state["log"][1:] = [self.entry(1), self.entry(2)]
        self.progress.update(current=2)
        self.save()
        report = evidence(*self.read())
        self.assertEqual(report["number"], 3)
        self.assertEqual(report["minutesRemaining"], 3)
        self.assertNotIn("nextLesson", report)
        apply(self.book, self.response())
        lessons = self.read()[0]["paths"][0]["lessons"]
        self.assertEqual(len(lessons), 3)
        self.assertFalse(lessons[2]["tutor"]["adapted"])


if __name__ == "__main__":
    unittest.main()
