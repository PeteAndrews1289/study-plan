"""Reject identical new checks without guessing whether two exercises mean the same thing."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/study-plan/scripts"))
from feedback_cases import draft, sample
from learner_cases import attempt
from test_adaptive_feedback import cold_return, review
from tutor_review import require_fresh_checks


class QuestionGuardTests(unittest.TestCase):
    def ordinary(self):
        course, progress = sample("move-on")
        del progress["paths"][0]["log"][1]["attempts"][1]["confidence"]
        body = draft("move-on")
        del body["adaptation"]
        return course, progress, body

    def test_reject_copies_of_older_and_latest_checked_tasks_even_with_new_titles(self):
        for index in (0, 1):
            with self.subTest(lesson=index):
                course, progress, body = self.ordinary()
                previous = course["paths"][0]["lessons"][index]["steps"][0]
                task = body["next"]["steps"][0]
                task.update(prompt="  " + previous["prompt"] + " ", answers=previous["answers"])
                with self.assertRaisesRegex(ValueError, "fresh check") as exc:
                    review(course, progress, body)
                self.assertNotIn(previous["prompt"], str(exc.exception))

    def test_the_selected_opening_cannot_also_be_the_assessment(self):
        course, progress, body = self.ordinary()
        task = body["next"]["steps"][0]
        body["next"]["advance"] = task["prompt"]
        with self.assertRaisesRegex(ValueError, "fresh check"):
            review(course, progress, body)
        body["next"]["review"], body["next"]["advance"] = body["next"]["advance"], body["next"]["review"]
        saved, state = review(course, progress, body)
        self.assertEqual(saved["paths"][0]["lessons"][1]["tutor"]["mode"], "advance")
        self.assertEqual(state["paths"], progress["paths"])

    def test_reject_recycling_an_answered_return_without_reading_unseen_bank_items(self):
        course, progress = cold_return(attempt("east", "west"))
        body = draft("challenge")
        del body["adaptation"]
        check = course["objectives"][0]["recallChecks"][0]
        body["next"]["steps"][0].update(prompt=check["prompt"], answers=check["answers"])
        with self.assertRaisesRegex(ValueError, "fresh recallChecks"):
            review(course, progress, body)

    def test_two_new_checks_cannot_reuse_the_same_decision(self):
        course, progress, body = self.ordinary()
        steps = body["next"]["steps"]
        steps[0]["minutes"] = 2
        steps.insert(1, dict(steps[0], title="Again", minutes=1))
        with self.assertRaisesRegex(ValueError, "fresh check"):
            review(course, progress, body)

    def test_keep_an_existing_scheduled_task_even_if_it_is_a_deliberate_repeat(self):
        course, progress, body = self.ordinary()
        lessons = course["paths"][0]["lessons"]
        task = dict(lessons[0]["steps"][0], skill="Navigation")
        lessons[2]["steps"][0] = task
        body["next"]["steps"][0] = dict(task, title="Repeat the planned check")
        review(course, progress, body)
        body["next"]["advance"] = task["prompt"]
        with self.assertRaisesRegex(ValueError, "fresh check"):
            review(course, progress, body)

    def check_pair(self, first, new, **options):
        path = dict(lessons=[dict(steps=[first])])
        state = dict(log=[{}])
        row = dict(number=1, checks=[dict(checked=True, solution=False)])
        info = dict(history=[row], nextLesson=dict(steps=[]), **options)
        lesson = dict(steps=[new], review="Reserved fallback")
        require_fresh_checks(info, path, state, lesson, "review")

    def test_reordering_options_is_not_a_new_task_but_new_options_are(self):
        item = dict(kind="choice", prompt="¿Cuál llegó primero?", choices=["Luz", "Paz"])
        with self.assertRaisesRegex(ValueError, "fresh check"):
            self.check_pair(item, dict(item, choices=list(reversed(item["choices"]))))
        self.check_pair(item, dict(item, choices=["Paz", "Sol"]))

    def test_preserve_code_indentation_case_and_changed_case_evidence(self):
        item = dict(kind="answer", prompt="輸出是什麼？", code="if ready:\n    show()\nwait()")
        self.check_pair(item, dict(item, code="if ready:\n    show()\n    wait()"))
        self.check_pair(item, dict(item, code="if READY:\n    show()\nwait()"))
        update = dict(prompt="What changes?", evidence="The gate closes at noon.")
        item = dict(kind="practice", prompt="Pick a route.", caseUpdate=update)
        self.check_pair(item, dict(item, caseUpdate=dict(update, evidence="The gate opens at noon.")))
        with self.assertRaisesRegex(ValueError, "fresh check"):
            self.check_pair(item, dict(item, title="Another trail"))

    def test_intentional_retrieval_rehearsal_and_unused_fallback_are_exempt(self):
        item = dict(kind="answer", prompt="State the convention.")
        self.check_pair(item, dict(item, learning=dict(purpose="recall", uses=["terms"])))
        speaking = dict(kind="practice", prompt="Introduce your project.")
        self.check_pair(speaking, dict(speaking, rehearsal=dict(seconds=60)))
        self.check_pair(item, dict(item, prompt="Reserved fallback"), openingRecall=dict(check=1))
