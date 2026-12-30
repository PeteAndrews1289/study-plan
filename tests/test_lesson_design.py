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

    def test_named_cover_art_accepts_only_builtin_names_on_any_subject(self):
        course = json.loads((ROOT / "examples/market.json").read_text(encoding="utf-8"))
        for name in ("art", "code", "language", "math", "interview", "story", "reading", "produce", "postcard"):
            with self.subTest(name=name):
                validate(dict(course, subject="unfamiliar", illustration=name))
        for bad in ("<svg/>", "https://example.org/logo.svg", "other", None, [], {}):
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "illustration"):
                validate(dict(course, illustration=bad))

    def test_drawings_use_bounded_paths_and_paper_inks(self):
        path = "M 110 90 Q 220 18 330 90 L 220 150 Z"
        course = json.loads((ROOT / "examples/market.json").read_text(encoding="utf-8"))
        layers = [["gold", path], ["hatch", path, "night", 0.5]]
        drawing = dict(version=1, layers=layers)
        validate(dict(course, subject="weaving", illustration=drawing))
        for bad in (dict(drawing, version=True), dict(drawing, href="/a"), dict(drawing, layers=[]),
                    dict(drawing, coverParts=["missing"]), dict(drawing, coverParts=[{}]),
                    dict(drawing, layers=layers*41)):
            with self.assertRaisesRegex(ValueError, "illustration"):
                validate(dict(course, illustration=bad))
        for layer in ([], {}, [["ink"], path], ["gold", "L 3 2 Z"], ["none", "M 0 0 Z"],
                      ["url(https://example.org)", path], ["ink", path, "url(#x)"],
                      ["ink", path, "paper", True], ["ink", path, "ink", float("nan")],
                      ["gold", path, "hatch"], ["gold", "M 0 0 L 440 155"],
                      ["ink", "M 0 0 H 6"], ["ink", "M 30 10 Q 200 32 200"],
                      ["ink", path + " onload=anything"], ["ink", "M 5 9" + " L 0 5"*400]):
            with self.subTest(layer=str(layer)[:80]), self.assertRaisesRegex(ValueError, "illustration"):
                validate(dict(course, illustration=dict(version=1, layers=[layer])))

    def test_illustrated_reveals_need_a_supported_drawing_and_matching_rows(self):
        course = json.loads((ROOT / ".agents/skills/study-plan/references/starter.json").read_text(encoding="utf-8"))
        trace, choice = course["paths"][0]["lessons"][0]["steps"][:2]
        trace["revealParts"] = [["fox"], ["fox", "cat"], ["cat", "light"]]
        validate(course)
        # Omit the entire optional drawing in a text-only copy.
        art = course.pop("illustration")
        validate(course)
        course["illustration"] = dict(art)
        del course["illustration"]["coverParts"]
        with self.assertRaisesRegex(ValueError, "coverParts"):
            validate(course)
        course["illustration"] = art
        for value in ([["fox"]], [["fox"], ["cat"], ["camel"]], [[], [], ["cat", "cat"]],
                      "cat", [["cat"], [], [["fox"]]]):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "revealParts"):
                trace["revealParts"] = value
                validate(course)
        trace.pop("revealParts")
        choice["revealParts"] = [["fox"]]
        with self.assertRaisesRegex(ValueError, "revealParts"):
            validate(course)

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
