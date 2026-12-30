"""A rehearsal is a portable, self-assessed practice task with no audio data."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render, validate_step
from learner_cases import cases
from review_protocol import decode_response, request
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render

DEMO = ROOT / "examples/visuals/rehearsal.json"


class Rehearsals(unittest.TestCase):
    def setUp(self):
        self.course = json.loads(DEMO.read_text(encoding="utf8"))
        self.task = self.course["paths"][0]["lessons"][0]["steps"][0]

    def test_every_subject_uses_the_same_optional_exercise(self):
        page = render(self.course)
        self.assertEqual(DEMO.with_suffix(".html").read_text(encoding="utf8"), page)
        self.assertIn("media-src blob:;", page)
        self.assertIn("getUserMedia", page)
        for path in self.course["paths"]:
            for step in path["lessons"][0]["steps"][:-1]:
                del step["rehearsal"]
        page = render(self.course)
        self.assertNotIn("getUserMedia", page)
        self.assertNotIn("media-src", page)

    def test_optional_controls_have_no_payload_or_permission_fields(self):
        spec = self.task["rehearsal"]
        for change in [dict(textPrompt=""), dict(textPrompt="a"*361), dict(audio="x"),
                       dict(autostart=True), dict(recorded=True), dict(score=1), dict(url="external"),
                       dict(seconds=True), dict(seconds=61), dict(seconds=4), dict(seconds=10.5)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_step(dict(self.task, rehearsal=dict(spec, **change)), {"exchange"})
        with self.assertRaises(ValueError):
            validate_step(dict(self.task, kind="answer", answers=["a"], retry="b", success="c"), {"exchange"})

    def test_an_author_can_reuse_the_museum_example_without_changing_the_renderer(self):
        guide = (SKILL / "references/workbook.md").read_text(encoding="utf8")
        section = guide.split("## Offer a spoken rehearsal")[1]
        step = json.loads(section.split("```json")[1].split("```")[0])
        validate_step(step, {"handoff"})
        self.assertIn("rehearsal", step)
        step.update(objectiveId="exchange")
        self.course["paths"][0]["lessons"][0]["steps"][0] = step
        self.assertIn("The next shift", render(self.course))

    def test_review_can_generate_a_compatible_activity_in_a_third_subject(self):
        _, course, progress, _, _ = next(row for row in cases() if row[0] == "Nia")
        page = _render(course, progress)
        info = evidence(*read_saved(page))
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf8"))["Nia"]
        rehearsal = dict(textPrompt="Write the story and mark the sentence that explains the change.", seconds=60)
        draft["next"]["steps"][0]["rehearsal"] = rehearsal
        self.assertIn("Recording is optional", request(info)["instructions"])
        result = revised_page(page, decode_response(info, json.dumps(draft)))
        updated, saved = read_saved(result)
        self.assertEqual(updated["paths"][0]["lessons"][-1]["steps"][0]["rehearsal"], rehearsal)
        self.assertEqual(saved["paths"], progress["paths"])
        self.assertIn("getUserMedia", result)
        for invalid in [dict(seconds=92), dict(textPrompt=""), dict(recording="blob:spoof")]:
            with self.subTest(change=invalid), self.assertRaises(ValueError):
                bad = deepcopy(draft)
                bad["next"]["steps"][0]["rehearsal"].update(invalid)
                decode_response(info, json.dumps(bad))


if __name__ == "__main__":
    unittest.main()
