"""Portable tutors can send a graph, timeline or scenario in a new lesson."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))

from learner_cases import cases
from review_exchange import exchange
from review_protocol import decode_response, request
from tutor_review import evidence, read_saved
from tutor_server import _render


def examples():
    common = dict(version=2, title="Pack the orders",
                  description="Compare how many rolls fit in orders of different sizes.")
    graph = dict(**common, type="graph", x=dict(label="Bags", unit="", points=["1", "2", "4"]),
                 y=dict(label="Rolls", unit="", digits=0),
                 series=[dict(label="Small", expr="2*x"), dict(label="Large", values=["3", "6", "12"])])
    timeline = dict(**common, type="timeline", unit="minutes", events=[
        dict(at=0, label="Noon", title="Open", detail="Two small bags hold four rolls."),
        dict(at=5, label="12:05", title="Restock", detail="Doubling the bags gives eight rolls.")])
    scenario = dict(**common, type="scenario", assumption="Each bag is full.",
                    factors=[dict(label="Size", options=["Small", "Large"])],
                    metrics=[dict(label="Rolls", unit="")], outcomes=[
                        dict(at=[0], mechanism="Each bag holds two.", effect="Two bags hold four.", values=["4"]),
                        dict(at=[1], mechanism="Each bag holds three.", effect="Two bags hold six.", values=["6"])])
    return graph, timeline, scenario


class FormatReviews(unittest.TestCase):
    def setUp(self):
        name, course, self.progress, _, _ = next(cases())
        self.page = _render(course, self.progress)
        self.info = evidence(*read_saved(self.page))
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        self.trace = dict(kind="trace", minutes=1, title="Prepare the rolls", label="Explore",
                          prompt="Predict what happens if you double the number of full bags.",
                          skill="Scale a batch", lines=[["Compare two small bags with four.",
                                                        "Each bag holds two rolls.", "The total doubles."]])
        self.draft["next"]["steps"][0] = self.trace

    def test_round_trip_in_a_private_workbook(self):
        for spec in examples():
            with self.subTest(kind=spec["type"]), tempfile.TemporaryDirectory() as folder, \
                    redirect_stdout(StringIO()):
                self.trace["visual"] = spec
                book = Path(folder) / "book.private.html"
                packet = Path(folder) / "request.private.json"
                reply = Path(folder) / "reply.private.json"
                book.write_text(self.page, encoding="utf-8")
                exchange(book, packet)
                issued = json.loads(packet.read_text(encoding="utf-8"))
                self.assertIn(spec["type"], issued["instructions"])
                raw = dict(self.draft, requestId=issued["requestId"])
                before = book.read_bytes()
                invalid = deepcopy(raw)
                invalid["next"]["steps"][0]["visual"]["score"] = "independent"
                reply.write_text(json.dumps(invalid), encoding="utf-8")
                with self.assertRaises(ValueError):
                    exchange(book, packet, reply)
                self.assertEqual(book.read_bytes(), before)
                reply.write_text(json.dumps(raw), encoding="utf-8")
                exchange(book, packet, reply)
                course, saved = read_saved(book.read_text(encoding="utf-8"))
                self.assertEqual(course["paths"][0]["lessons"][1]["steps"], self.draft["next"]["steps"])
                self.assertEqual(saved["paths"], self.progress["paths"])

    def test_qualitative_scenario_and_ordinal_timeline_use_the_same_contract(self):
        _, timeline, scenario = examples()
        timeline["unit"] = ""
        scenario["metrics"] = []
        for item in scenario["outcomes"]:
            item["values"] = []
        for spec in (timeline, scenario):
            self.trace["visual"] = spec
            draft = decode_response(self.info, json.dumps(self.draft))
            self.assertEqual(draft["next"]["lesson"]["steps"][0]["visual"], spec)
        self.assertNotIn("Visual version 2", request({})["instructions"])

    def test_strict_schema_rejects_mixed_variants_and_missing_or_extra_fields(self):
        graph, timeline, scenario = examples()
        no_unit = deepcopy(timeline)
        del no_unit["unit"]
        for spec in (no_unit, dict(timeline, type="graph"), dict(graph, version=1),
                     dict(graph, x=dict(graph["x"], points=[1, 2, 4])),
                     dict(graph, series=[dict(label="A", expr="x", values=["1", "2", "4"])]),
                     dict(timeline, events=[dict(timeline["events"][0], at=False)]),
                     dict(scenario, outcomes=[dict(scenario["outcomes"][0], score=1)]),
                     dict(scenario, factors=[dict(scenario["factors"][0], onclick="run()")])):
            self.trace["visual"] = spec
            with self.subTest(spec=spec), self.assertRaisesRegex(ValueError, "schema"):
                decode_response(self.info, json.dumps(self.draft))

    def test_local_validation_checks_reachable_states_after_schema_matching(self):
        graph, timeline, scenario = examples()
        graph["series"][0]["expr"] = "4/(4-x)"
        timeline["events"].reverse()
        scenario["outcomes"].pop()
        for spec in (graph, timeline, scenario):
            self.trace["visual"] = spec
            with self.subTest(kind=spec["type"]), self.assertRaises(ValueError) as caught:
                decode_response(self.info, json.dumps(self.draft))
            self.assertNotIn("schema", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
