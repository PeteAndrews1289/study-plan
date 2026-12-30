"""Optional illustrations keep the standard trace and scoring contract."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate, validate_step


class LessonFigures(unittest.TestCase):
    def setUp(self):
        self.trace = dict(kind="trace", title="Observe", prompt="Look carefully.",
                          minutes=3, label="Look", lines=[["Action", "Why", "Result"]] * 3)

    def test_cover_art_accepts_only_builtin_names_on_any_subject(self):
        course = json.loads((ROOT / "examples/market.json").read_text(encoding="utf-8"))
        for name in ("art", "code", "language", "math", "interview", "story", "reading", "produce", "postcard"):
            with self.subTest(name=name):
                validate(dict(course, subject="unfamiliar", illustration=name))
        for bad in ("<svg/>", "https://example.org/logo.svg", "other", None, [], {}):
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "illustration"):
                validate(dict(course, illustration=bad))

    def test_plain_and_illustrated_traces(self):
        validate_step(self.trace)
        for figure in ("coffee", "mug-rim", "text-times-number"):
            validate_step(dict(self.trace, figure=figure))

    def test_no_external_figure_or_figure_on_a_quiz(self):
        for value in ("https://example.org/lesson.svg", "other", None, [], {}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "figure"):
                validate_step(dict(self.trace, figure=value))
        with self.assertRaisesRegex(ValueError, "figure"):
            validate_step(dict(self.trace, kind="choice", choices=["A", "B"], correct=0,
                               feedback=["Yes", "No"], figure="mug-rim"))

    def test_guide_and_drawing_sequence_stay_in_sync(self):
        for size in (1, 2, 4):
            rows = [self.trace["lines"][0]] * size
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, "three drawing stages"):
                validate_step(dict(self.trace, lines=rows, figure="mug-rim"))


if __name__ == "__main__":
    unittest.main()
