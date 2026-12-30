"""The same numeric grammar serves unrelated lessons and all reachable settings."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render, validate, validate_step
from revise_workbook import read_json_element
from visual_engine import compile_visual

sys.path.insert(0, str(ROOT / "tools"))
from build_visual_preview import sampler


DEMO = ROOT / "examples/visuals/fieldbook.json"


def example():
    return dict(version=1, title="A strip", description="The shaded region gets wider.",
                controls=[dict(name="n", label="Size", min=1, max=3, value=2)],
                layers=[dict(shape="rect", coords=[0, 0, "n*10", 12], fill="teal")],
                readouts=[dict(label="Width", expr="n*10")])


class VisualEngine(unittest.TestCase):
    def test_guide_and_example_workbooks_are_executable_and_deterministic(self):
        guide = (SKILL / "references/visuals.md").read_text(encoding="utf8")
        trace = json.loads(guide.split("```json")[1].split("```")[0])
        validate_step(trace)
        course = json.loads(DEMO.read_text(encoding="utf8"))
        before = deepcopy(course)
        self.assertEqual(sampler(course), DEMO.with_name("index.html").read_text(encoding="utf8"))
        html = render(course)
        self.assertEqual(course, before)
        self.assertEqual(read_json_element(html, "data"), before)
        self.assertEqual(html, DEMO.with_suffix(".html").read_text(encoding="utf8"))
        plans = read_json_element(html, "visuals")
        self.assertEqual([len(v["frames"]) for _, _, v in plans], [183, 48, 20, 18])
        self.assertEqual(plans[0][2]["frames"][25][1], ["2.00"])
        self.assertEqual(plans[2][2]["frames"][5][1], ["3", "3", "9"])
        self.assertEqual(plans[2][2]["frames"][9][1], ["3", "2", "6"])
        for marks, values in plans[-1][2]["frames"]:
            self.assertEqual(values[-1], "452.39")
        # Validation reaches routes the learner may never choose.
        other = course["paths"][-1]["lessons"][0]["diagnostic"]["challenge"]
        other["steps"][0]["visual"]["readouts"][0]["expr"] = "1/(8-r)"
        with self.assertRaisesRegex(ValueError, "division"):
            validate(course)

    def test_unfamiliar_contexts_need_only_data(self):
        # These are independent numerical spot checks, not a study of learning outcomes.
        scenarios = [
            ("Quilting", "Square patches in a grid", "n*n", 9),
            ("Map reading", "Map distance", "n*5", 15),
            ("Packing", "Crates needed", "ceil(20/n)", 7),
            ("Lighting", "Beam height", "60*sin(n*10)", 30),
            ("Baking", "Dough weight", "n*25", 75),
            ("Gardening", "Full beds", "floor(17/n)", 5),
            ("Transit", "Departure minute", "(45+10*n)%60", 15),
            ("Photography", "Scaled print width", "48/n", 16),
            ("Chess", "Empty squares", "64-n", 61),
            ("Ceramics", "Tile side", "sqrt(n*12)", 6),
            ("Time zones", "Local hour", "(23+n)%24", 2),
            ("Surveying", "Elevation difference", "abs(2-n)", 1),
            ("Typography", "Line spacing", "min(16, 12+2*n)", 16),
            ("Zoology", "Beetle legs", "6*n", 18),
            ("Event seating", "Standing guests", "max(0, 30-8*n)", 6),
        ]
        for title, label, formula, expected in scenarios:
            with self.subTest(title=title):
                spec = example()
                spec.update(title=title, values=[dict(name="result", expr=formula)],
                            readouts=[dict(label=label, expr="result")])
                spec["layers"][0]["coords"][2] = "result"
                marks, readings = compile_visual(spec, 1)["frames"][-1]
                self.assertEqual(marks[0][1][2], expected)
                self.assertEqual(readings, [str(expected)])

    def test_repetitions_and_stage_advance_in_control_order(self):
        spec = example()
        spec["controls"].append(dict(name="b", label="Bias", min=-2, max=2, step=2, value=0))
        spec["layers"].append(dict(shape="ellipse", coords=["10+i*40", 50, 3, "n+b+2"],
                                   count="n", when="stage==2"))
        spec["readouts"][0].update(expr="(n+b)/4", digits=2)
        frames = compile_visual(spec, 2)["frames"]
        self.assertEqual(len(frames), 18)
        self.assertEqual(len(frames[8][0]), 1)
        self.assertEqual(frames[9][1], ["-0.25"])
        self.assertEqual(frames[-1][0][-1], [1, [90, 50, 3, 7]])
        self.assertEqual(frames[-1][1], ["1.25"])

    def test_reject_code_unknown_names_and_unbounded_computation(self):
        for expr in ["n.__class__", "__import__('os')", "n[1]", "print(n)", "n**9", "n//2",
                     "n if n else 1", "max(n)", "n<3<4", "unbound", "1e309", "9"*121,
                     "10"*10, "1+1"*40, True, [], None, 1.1]:
            spec = example()
            spec["layers"].append(dict(shape="text", coords=[expr, 5], text="Hello", when="0"))
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                compile_visual(spec, 1)
        for name in ["stage", "i", "max", "n", "1st", "UPPER", "_", "name_is_too_long"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                compile_visual(dict(example(), values=[dict(name=name, expr="1")]), 1)
        with self.assertRaisesRegex(ValueError, "unknown name"):
            compile_visual(dict(example(), values=[dict(name="a", expr="b"), dict(name="b", expr="1")]), 1)

    def test_each_visible_frame_must_be_safe_even_after_first_row(self):
        for formula in ["1/(n-3)", "tan(30*n)", "sqrt(2-n)", "1/(stage-2)", "n%0", "i", "90000*90000"]:
            spec = example()
            spec["readouts"][0]["expr"] = formula
            with self.subTest(formula=formula), self.assertRaises(ValueError):
                compile_visual(spec, 2)
        for layer in [
            dict(shape="rect", coords=[10, 10, "110*n", 5]), dict(shape="line", coords=[0, 1, 2, -1]),
            dict(shape="ellipse", coords=[5, 50, 6, 9]), dict(shape="rect", coords=[0, 0, 1, -5]),
            dict(shape="circle", coords=[40, 170, 11]), dict(shape="polygon", coords=[0, 2, 3, 4]),
            dict(shape="polyline", coords=[0, 2, 3, 4, 5]), dict(shape="text", coords=[1, 2]),
            dict(shape="script", coords=[]), dict(shape="line", coords=[1, 2, 3, 4], color="url(x)"),
            dict(shape="circle", coords=[20, 20, 5], onclick="run()"),
        ]:
            with self.subTest(layer=layer), self.assertRaises(ValueError):
                compile_visual(dict(example(), layers=[layer]), 2)

    def test_another_control_or_stage_cannot_mask_a_dead_slider(self):
        spec = example()
        spec["controls"].append(dict(name="dead", label="No effect", min=0, max=4, value=1))
        spec["readouts"][0]["expr"] = "n+stage"
        with self.assertRaisesRegex(ValueError, "Slider dead"):
            compile_visual(spec, 3)
        spec["controls"].reverse()
        with self.assertRaisesRegex(ValueError, "Slider dead"):
            compile_visual(spec, 3)

    def test_limits_and_malformed_json(self):
        for edits in [dict(min=False), dict(min=0, step=2), dict(value=4), dict(step=0),
                      dict(max=500), dict(name="floor"), dict(unit="x"*13), dict(min=-10001)]:
            spec = example()
            spec["controls"][0].update(edits)
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                compile_visual(spec, 1)
        for count in ("n/2", "65", "-1", "0"):
            spec = example()
            spec["layers"][0]["count"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                compile_visual(spec, 1)
        for field in example():
            with self.subTest(field=field), self.assertRaises(ValueError):
                compile_visual(dict(example(), **{field: None}), 1)
        spec = example()
        spec["layers"] = [dict(spec["layers"][0], count=64)]*3
        with self.assertRaisesRegex(ValueError, "128"):
            compile_visual(spec, 1)
        spec["controls"][0]["max"] = 256
        spec["layers"] = [dict(shape="line", coords=[1, 2, "n", "stage"], count=64)]
        with self.assertRaisesRegex(ValueError, "1 MB"):
            compile_visual(spec, 12)

    def test_trace_only_and_text_is_literal(self):
        step = dict(kind="trace", title="T", prompt="P", minutes=1, label="L",
                    lines=[["A", "B", "C"]], visual=example())
        for edit in [dict(figure="coffee"), dict(kind="practice", criteria=["A"], hint="H"),
                     dict(lines=[]), dict(lines=step["lines"]*13)]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                validate_step(dict(step, **edit))
        course = json.loads(DEMO.read_text(encoding="utf8"))
        course["title"] = "__VISUAL_DATA__"
        literal = "__COURSE_DATA__</script><script>alert(1)</script>"
        course["paths"][0]["lessons"][0]["steps"][0]["visual"]["title"] = literal
        html = render(course)
        self.assertNotIn(literal, html)
        self.assertEqual(read_json_element(html, "visuals")[0][1]["title"], literal)
        self.assertEqual(read_json_element(html, "data"), course)


if __name__ == "__main__":
    unittest.main()
