"""Subject-free data contracts for comparing, sequencing and reasoning about choices."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
DEMOS = ROOT / "examples/visuals"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))

from build_visual_preview import sampler
from build_workbook import render, validate_step
from review_protocol import _matches, _visual_schema
from visual_engine import VisualBook, compile_visual


def samples():
    course = json.loads((DEMOS / "relations.json").read_text(encoding="utf8"))
    return [path["lessons"][0]["steps"][0]["visual"] for path in course["paths"]]


class Explorers(unittest.TestCase):
    def setUp(self):
        self.graph, self.timeline, self.scenario = samples()

    def rejects(self, spec):
        with self.subTest(kind=spec.get("type")), self.assertRaises(ValueError):
            compile_visual(spec, 3)

    def test_course_and_gallery_rebuild_and_match_portable_contract(self):
        course = json.loads((DEMOS / "relations.json").read_text(encoding="utf8"))
        before = deepcopy(course)
        self.assertEqual(render(course), (DEMOS / "relations.html").read_text(encoding="utf8"))
        self.assertEqual(sampler(course, explorers=True), (DEMOS / "explore.html").read_text(encoding="utf8"))
        self.assertEqual(course, before)
        guide = (SKILL / "references/explorers.md").read_text(encoding="utf8")
        examples = [json.loads(part.split("```")[0]) for part in guide.split("```json")[1:]]
        self.assertEqual(len(examples), 3)
        for spec in examples + samples():
            with self.subTest(title=spec["title"]):
                self.assertTrue(_matches(spec, _visual_schema()))
                self.assertGreater(len(compile_visual(spec, 3)["frames"]), 1)

    def test_graph_uses_one_ordered_domain_for_calculated_and_measured_values(self):
        frames = compile_visual(self.graph, 3)["frames"]
        self.assertEqual(frames[2], [2, [300, 390]])
        self.assertEqual(frames[4], [4, [600, 600]])
        self.assertEqual(frames[-1], [8, [1200, 1260]])
        self.graph["x"]["points"] = ["-1.5", 0, 0.5, 2]
        self.graph["y"]["digits"] = 3
        self.graph["series"] = [dict(label="A", expr="x/3"), dict(label="B", values=["4","2.75","0","-3.5"])]
        self.assertEqual(compile_visual(self.graph, 1)["frames"],
                         [[-1.5, [-.5, 4]], [0, [0, 2.75]], [.5, [.167, 0]], [2, [.667, -3.5]]])

    def test_bad_samples_and_unsafe_expressions_never_reach_rendering(self):
        for xs in [[], [1], [0, "0.0"], [3, 2], [1, True], [0, "Infinity"], [0, "1e3"],
                   [0, 1000001], [0, float("nan")], [0, "0.00001"], list(range(65))]:
            self.rejects(dict(self.graph, x=dict(self.graph["x"], points=xs),
                              series=[dict(label="A", expr="x")]))
        for expr in ("1/(x-8)", "sqrt(x-1)", "x**2", "stage", "i", "n", "x.__class__", "tan(x*30)",
                     "open('file')", "200000*x", "<script>", "1"*121):
            self.rejects(dict(self.graph, series=[dict(label="S", expr=expr)]))
        for row in (dict(values=[0]), dict(values=["0.5"]*9), dict(values=[0]*9, expr="x"),
                    dict(values=[0]*8+["no"]), dict(expr="x", html=""), {}):
            self.rejects(dict(self.graph, series=[dict(label="S", **row)]))
        duplicate = [dict(label="Sample", expr="x"), dict(label=" Sample ", expr="x+2")]
        self.rejects(dict(self.graph, series=duplicate))

    def test_real_intervals_and_order_only(self):
        frames = compile_visual(self.timeline, 3)["frames"]
        self.assertEqual(frames, [[0, 0], [3, 3], [6, 9], [4, 13], [14, 27]])
        self.timeline["unit"] = ""
        self.assertEqual(compile_visual(self.timeline, 2)["frames"], [[]]*5)
        for at in [True, "20", -5, 10, 1.5, 10**9+1]:
            self.timeline["events"][3]["at"] = at
            self.rejects(self.timeline)
        self.rejects(dict(self.timeline, events=self.timeline["events"][:1]))
        self.rejects(dict(self.timeline, events=self.timeline["events"]*5))

    def test_outcome_order_is_irrelevant_and_baseline_is_explicit(self):
        self.scenario["outcomes"].reverse()
        frames = compile_visual(self.scenario, 1)["frames"]
        self.assertEqual([entry[1:] for entry in frames], [
            [[24, 56], [0, 0]], [[28, 52], [4, -4]], [[30, 48], [6, -8]], [[34, 44], [10, -12]]])
        for state, (index, _, _) in zip([[0,0], [0,1], [1,0], [1,1]], frames):
            self.assertEqual(self.scenario["outcomes"][index]["at"], state)
        self.scenario["metrics"] = []
        for out in self.scenario["outcomes"]:
            out["values"] = []
        self.assertEqual(compile_visual(self.scenario, 1)["frames"][0], [3, [], []])

    def test_incomplete_grids_dead_choices_and_bad_units_rejected(self):
        for edit in [dict(at=[0,0]), dict(at=[1,True]), dict(at=[-1, 1]), dict(at=[1,2]),
                     dict(at=[1]), dict(effect=""), dict(values=["1"]), dict(values=["1","NaN"])]:
            draft = deepcopy(self.scenario)
            draft["outcomes"][-1].update(edit)
            self.rejects(draft)
        self.rejects(dict(self.scenario, outcomes=self.scenario["outcomes"][:-1]))
        self.rejects(dict(self.scenario, assumption="  "))
        self.rejects(dict(self.scenario, metrics=[dict(label="A", unit="1234567890123")]*2))
        for choices in (["A"], ["A", "a"], list("ABCDE")):
            draft = deepcopy(self.scenario)
            draft["factors"][0]["options"] = choices
            self.rejects(draft)
        for out in self.scenario["outcomes"]:
            out.update(effect="Only one change", values=[out["at"][0], 10])
        self.rejects(self.scenario)

    def test_no_subject_keys_grading_bindings_or_scripting(self):
        for spec in samples():
            for patch in (dict(type=[]), dict(version=2.0), dict(subject="exam"), dict(grade=1), dict(url="x"),
                          dict(title="x"*97), dict(description="<a>\n</a>")):
                self.rejects(dict(spec, **patch))
            step = dict(kind="trace", title="Explore", label="Trial", minutes=2, prompt="Predict.",
                        lines=[["A", "B", "C"]], visual=spec)
            validate_step(step)
            for replacement in (dict(kind="reflect", rubric="Explain"), dict(figure="coffee")):
                with self.assertRaises(ValueError):
                    validate_step(dict(step, **replacement))
        tables = VisualBook()
        for spec in samples()*2:
            tables.include(spec, 3)
        self.assertEqual(len(tables.plans), 3)


if __name__ == "__main__":
    unittest.main()
