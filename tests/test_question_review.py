"""A structurally valid question can still have a bad key or a giveaway."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import validate
from diagnostics import validate_answer_fields, validate_lesson_answers
from question_review import findings, items, teaching_gaps, verify, worksheet
from test_diagnostics import catalog_course
from test_source_check import sample
from tutor_server import initialize


def draft():
    return json.loads((SKILL / "references/starter.json").read_text(encoding="utf-8"))


def reviews(course):
    result = worksheet(course)
    result["reviewer"] = "fresh"
    for row in result["items"]:
        row.update(response="Name the cast left on stage.", decision="keep", reason="Follows the cues.")
        if row["kind"] == "choice":
            row.update(response="Finch", optionReasons=["Exited last.", "Remains.", "Exited first."])
        if row["kind"] == "answer":
            row["response"] = "Ox"
    return result


class QuestionReview(unittest.TestCase):
    def test_question_only_opening_suggests_a_reading_except_in_a_mock(self):
        course = draft()
        lesson = course["paths"][0]["lessons"][0]
        _, check, reflect = lesson["steps"]
        lesson["steps"] = [deepcopy(check) for _ in range(3)] + [reflect]
        self.assertEqual([item[1] for item in teaching_gaps(course)], ["teach-first"])
        lesson["mock"] = dict(kind="exam", brief="Try without help.")
        self.assertEqual(list(teaching_gaps(course)), [])
        del lesson["mock"]
        lesson["steps"][0]["coach"] = dict(reading=dict(title="Cast", text="List names.", example="Owl arrives."))
        self.assertEqual(list(teaching_gaps(course)), [])

    def test_echoing_a_different_choice_does_not_hide_the_same_feedback(self):
        step = draft()["paths"][0]["lessons"][0]["steps"][1]
        step["feedback"] = [f"You chose “{name}”. Read again." for name in step["choices"]]
        self.assertIn("feedback-template", [code for _, code, _ in findings([("one", step)])])

    def test_review_covers_coaching_without_revealing_comparison_keys(self):
        course = draft()
        step = course["paths"][0]["lessons"][0]["steps"][1]
        step["coach"] = dict(reading=dict(title="Names", text="List the cast.", example="Owl returns."),
                             rephrase="Who remains?", probe=dict(prompt="Who left?", comparison="hidden one"),
                             transfer=dict(prompt="Who would a return add?", comparison="hidden two"))
        review = worksheet(course)
        self.assertEqual([r["kind"] for r in review["items"] if ".coach." in r["id"]],
                         ["rephrase", "probe", "transfer"])
        self.assertIn("Owl returns.", json.dumps(review))
        self.assertNotIn("hidden", json.dumps(review))
        self.assertEqual(verify(course, reviews(course)), ("fresh", None))
        for bad in (dict(commitFirst=False), dict(unknown=True), dict(rephrase=step["prompt"]),
                    dict(prerequisite=dict(title="Missing example")), dict(probe=dict(prompt="x")),
                    dict(reading=dict(title=" ", text="One", example="Two"))):
            step["coach"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(course)

    def test_coach_cannot_open_on_a_diagnostic_or_expired_source(self):
        course = catalog_course()
        probe = course["paths"][0]["lessons"][0]["diagnostic"]["probes"][0]
        probe["coach"] = dict(rephrase="Try a new wording.")
        with self.assertRaisesRegex(ValueError, "diagnostic"):
            validate(course)
        course = sample()
        step = next(s for _, s in items(course) if s["kind"] == "answer")
        step["coach"] = dict(rephrase="Does the old limit apply?",
                             prerequisite=dict(title="Old rule", text="Expired content."))
        sheet = worksheet(course)
        self.assertNotIn("Expired content.", json.dumps(sheet))
        row = next(r for r in sheet["items"] if r["kind"] == "rephrase")
        self.assertTrue(row["view"]["discussionOnly"])

    def test_conflicting_sources_never_force_agreement_with_a_blocked_key(self):
        course = sample()
        review = reviews(course)
        question = next(r for r in review["items"] if r["kind"] == "answer")
        self.assertTrue(question["view"]["discussionOnly"])
        question.update(response="Confirm the limit.", reason="The announcements disagree.")
        with self.assertRaisesRegex(ValueError, "ungraded"):
            verify(course, review)
        question["decision"] = "ungraded"
        self.assertEqual(verify(course, review), ("fresh", None))
        course["claims"][0]["status"] = "verified"
        course["claims"][0].pop("issue")
        with self.assertRaisesRegex(ValueError, "outdated"):
            verify(course, review)

    def test_invisible_characters_cannot_stand_in_for_distinct_options_or_a_hint(self):
        course = draft()
        one, two = course["paths"][0]["lessons"]
        one["steps"][1]["choices"][0] = "Finch\u200b"
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            validate_answer_fields(course)
        one["steps"][1]["choices"][0] = "finch"
        two["steps"][0]["hint"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "visible hint"):
            validate_answer_fields(course)

    def test_unopened_branches_and_delayed_items_are_reviewed(self):
        course = catalog_course()
        path = course["paths"][0]
        goal = course["objectives"][0]
        task = path["lessons"][0]["diagnostic"]["probes"][1]
        extra = {k: v for k, v in task.items() if k != "objectiveId"}
        goal["quickCheck"] = dict(extra, prompt="Find the first index.")
        goal["recallChecks"] = [dict(extra, prompt="Name the next index.")]
        path["followUp"] = dict(afterDays=2, task=dict(task, prompt="Identify the missing code."))
        course["limit"] += 1
        validate(course)
        located = dict(items(course))
        for suffix in ("diagnostic.practice.steps[0]", "diagnostic.challenge.steps[1]",
                       "diagnostic.probes[1]", "steps[0]", "quickCheck", "recallChecks[0]", "followUp.task"):
            self.assertTrue(any(loc.endswith("." + suffix) for loc in located), suffix)
        for loc, item in located.items():
            with self.subTest(location=loc):
                if item["kind"] == "choice":
                    before = item["choices"]
                    item["choices"] = ["café", "cafe\u0301"]
                    with self.assertRaises(ValueError):
                        validate_answer_fields(course)
                    item["choices"] = before

    def test_document_prompts_without_hidden_notes_and_spoken_tasks(self):
        def example(name):
            return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        archive = example("archive")
        task = archive["paths"][0]["lessons"][0]["steps"][0]
        task["lines"][0][1] = "WITHHELD"
        form = worksheet(archive)
        doc = next(row for row in form["items"] if row["kind"] == "document")
        self.assertEqual(doc["view"]["observation"], task["lines"][0][0])
        self.assertEqual(doc["view"]["prompt"], task["documents"][0]["question"])
        self.assertNotIn("WITHHELD", repr(form))
        task["documents"][0]["question"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "documents"):
            validate_answer_fields(archive)
        self.assertTrue(any(t["kind"] == "spoken" for _, t in items(example("visuals/rehearsal"))))
        interview = example("mock-interview")
        self.assertIn(interview["paths"][0]["lessons"][0]["mock"]["brief"],
                      worksheet(interview)["context"].values())

    def test_wrong_key_is_not_proved_by_an_in_range_index(self):
        course = draft()
        task = course["paths"][0]["lessons"][0]["steps"][1]
        task.update(prompt="In Python 3, what does round(2.5) return?", choices=["2", "3", "2.5"],
                    correct=1, feedback=["Even neighbor.", "Round up.", "Left unchanged."])
        validate(course)
        validate_answer_fields(course)
        expected = str(round(2.5))
        packet = reviews(course)
        choice = next(r for r in packet["items"] if r["kind"] == "choice")
        choice.update(response=expected, optionReasons=task["feedback"])
        with self.assertRaisesRegex(ValueError, "disagrees"):
            verify(course, packet)
        task["correct"] = 0
        with self.assertRaisesRegex(ValueError, "outdated"):
            verify(course, packet)
        packet = reviews(course)
        choice = next(r for r in packet["items"] if r["kind"] == "choice")
        choice.update(response=expected, optionReasons=task["feedback"])
        self.assertEqual(verify(course, packet), ("fresh", None))

    def test_unresolved_or_superficial_review_blocks_connected_creation(self):
        course = draft()
        packet = reviews(course)
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder).resolve()
            source = folder / "input.json"
            source.write_text(json.dumps(course), encoding="utf-8")
            review = folder / "qa.private.json"
            output = folder / "work.private.html"
            for defect in (dict(decision="revise"), dict(reason=" \u200b"),
                           dict(optionReasons=["OK"] * 3), dict(optionReasons=["Missing others"]),
                           dict(response="Hare"), dict(id="wrong")):
                bad = deepcopy(packet)
                next(r for r in bad["items"] if r["kind"] == "choice").update(defect)
                review.write_text(json.dumps(bad), encoding="utf-8")
                with self.subTest(defect=defect), self.assertRaises(ValueError):
                    initialize(output, source, question_review=review)
                self.assertFalse(output.exists())
            review.write_text(json.dumps(packet), encoding="utf-8")
            initialize(output, source, question_review=review)
            before = output.read_bytes()
            self.assertNotIn(b"Exited last.", before)
            initialize(output)
            self.assertEqual(output.read_bytes(), before)

    def test_varied_key_positions_can_still_reward_a_shortcut(self):
        course = draft()
        steps = course["paths"][0]["lessons"][0]["steps"]
        steps[1:2] = [dict(steps[1], correct=i, prompt=f"Case {i}") for i in (0, 2, 1)]
        form = reviews(course)
        choices = [row for row in form["items"] if row["kind"] == "choice"]
        picks = {}
        for row, key in zip(choices, ["Doe", "Hare", "Finch"]):
            row["response"] = picks[row["id"]] = key
        with self.assertRaisesRegex(ValueError, "shortcut"):
            verify(course, form)
        form["shortcut"].update(rule="Choose the most guarded response.", picks=picks,
                                finding="Every case rewards hedging. Rework a case.")
        with self.assertRaisesRegex(ValueError, "shortcut worked"):
            verify(course, form)
        form["shortcut"]["justification"] = "These prompts explicitly test recognizing hedges."
        self.assertEqual(verify(course, form)[1], (3, 3, 3))
        picks[choices[0]["id"]] = ""
        self.assertEqual(verify(course, form)[1], (2, 2, 3))
        picks[choices[0]["id"]] = "Finch"
        self.assertEqual(verify(course, form)[1], (2, 3, 3))
        picks.pop(choices[1]["id"])
        with self.assertRaisesRegex(ValueError, "full choice set"):
            verify(course, form)

    def test_repeated_prompt_and_position_are_advisory(self):
        course = draft()
        steps = course["paths"][0]["lessons"][0]["steps"]
        steps[1:2] = [steps[1]] * 4
        codes = {code for _, code, _ in findings(items(course))}
        self.assertTrue({"repeat", "position"} <= codes)
        validate_answer_fields(course)

    def test_live_prompts_and_replacements_leave_legacy_history_alone(self):
        old = draft()["paths"][0]["lessons"][1]
        old["steps"][0]["prompt"] = "\u200b"
        revised = deepcopy(old)
        revised["review"] = "Name the last puppet to leave."
        validate_lesson_answers(revised, 2, previous=old)
        revised["advance"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "advance"):
            validate_lesson_answers(revised, 2, previous=old)
        for tutor in ({"verify": "\u200b"}, {"skills": [dict(probe="\u200b")]}):
            with self.assertRaisesRegex(ValueError, "tutor"):
                validate_lesson_answers(dict(steps=[], tutor=tutor), 1)


if __name__ == "__main__":
    unittest.main()
