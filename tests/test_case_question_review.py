"""Solve the first case on its own merits and pressure-test the update separately."""
import json
import unittest

from test_question_review import SKILL, draft, reviews
from build_workbook import validate, validate_step
from diagnostics import validate_answer_fields
from question_review import findings, items, verify, worksheet


def scene():
    course = draft()
    course["paths"][0]["lessons"][0]["steps"][1] = dict(
        kind="practice", label="Call", minutes=2, title="A late cue", objectiveId="cast",
        code="Otter enters. Cat enters. Otter exits. Bell!",
        prompt="Who is alone at the bell? Give the cue that settles it.",
        hint="Mark the exits on a draft.",
        caseUpdate=dict(title="A correction", evidence="Otter returned just after the bell.",
                        prompt="Who gets the light now? Which timing matters?"),
        criteria=["I lit Cat after Otter left.", "I ignored Otter’s late return."])
    return course


class CaseQuestions(unittest.TestCase):
    def test_guide_example_works_without_a_subject_plugin_or_objectives(self):
        guide = (SKILL / "references/workbook.md").read_text(encoding="utf-8")
        section = guide.split("## Reveal new evidence", 1)[1].split("\n## ", 1)[0]
        step = json.loads(section.split("```json", 1)[1].split("```", 1)[0])
        validate_step(step)

    def test_separate_blind_first_read_and_changed_record(self):
        course = scene()
        validate(course)
        validate_answer_fields(course)
        step = course["paths"][0]["lessons"][0]["steps"][1]
        sheet = worksheet(course)
        initial, follow = [r for r in sheet["items"] if r["kind"] in ("practice", "caseUpdate")]
        self.assertEqual(follow["id"], initial["id"] + ".caseUpdate")
        self.assertEqual(follow["view"], dict(step["caseUpdate"], original=step["prompt"], code=step["code"]))
        for value in step["caseUpdate"].values():
            self.assertNotIn(value, str(initial))
        for key in [step["hint"], *step["criteria"]]:
            self.assertNotIn(key, str(sheet))

    def test_verifying_the_update_requires_different_evidence_and_response(self):
        course = scene()
        sheet = reviews(course)
        row = next(r for r in sheet["items"] if r["kind"] == "caseUpdate")
        row.update(response="Keep Cat. Otter returned too late.", reason="The bell was earlier.")
        counter = row["counterfactual"]
        counter["evidence"] = "Otter returned before the bell."
        for response in ("", "  " + row["response"]):
            counter["response"] = response
            with self.assertRaisesRegex(ValueError, "different evidence"):
                verify(course, sheet)
        counter["response"] = "Both. Otter had already returned."
        self.assertEqual(verify(course, sheet), ("fresh", None))
        counter["evidence"] = row["view"]["evidence"]
        with self.assertRaisesRegex(ValueError, "different evidence"):
            verify(course, sheet)
        sheet["items"].remove(row)
        with self.assertRaisesRegex(ValueError, "every item"):
            verify(course, sheet)

    def test_revealing_evidence_in_a_hint_warns_without_repeating_it(self):
        course = scene()
        step = course["paths"][0]["lessons"][0]["steps"][1]
        self.assertFalse(findings(items(course)))
        step["hint"] += " " + step["caseUpdate"]["evidence"].upper()
        warning, = findings(items(course))
        self.assertEqual(warning[1], "early-update")
        self.assertNotIn("Otter", str(warning))


if __name__ == "__main__":
    unittest.main()
