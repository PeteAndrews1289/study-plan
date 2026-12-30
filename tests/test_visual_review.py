"""An external tutor can add a visual to a trace without changing the review contract."""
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
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render


class VisualReviewTest(unittest.TestCase):
    def setUp(self):
        name, course, self.progress, _, _ = next(cases())
        self.page = _render(course, self.progress)
        self.info = evidence(*read_saved(self.page))
        drafts = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))
        self.draft = drafts[name]
        self.visual = dict(
            version=1, title="Flour for a tray of rolls",
            description="Each block adds ten grams of flour for one roll.",
            controls=[dict(name="rolls", label="Rolls", min=1, max=6, step=1, value=2, unit="")],
            values=[dict(name="flour", expr="10 * rolls")],
            layers=[dict(shape="rect", coords=["15 + i * 50", "60", "40", "60"], color="ink",
                         fill="teal", width=2, count="rolls", when="1", text="")],
            readouts=[dict(label="Flour", expr="flour", unit="g", digits=0)])
        self.trace = dict(
            kind="trace", label="Explore", title="Packing the tray", skill="Scale one ingredient",
            minutes=1, prompt="Predict the flour needed for four rolls. Change the batch and explain.",
            lines=[["Start with two", "Each roll needs 10 g.", "Two blocks mean 20 g."],
                   ["Double the batch", "The amount per roll stays fixed.", "Four blocks mean 40 g."]],
            visual=self.visual)
        self.draft["next"]["steps"][0] = self.trace

    def test_plain_and_visual_traces_share_an_adaptive_request(self):
        packet = request(self.info)
        variants = packet["responseSchema"]["properties"]["next"]["properties"]["steps"]["items"]["anyOf"]
        traces = [v for v in variants if v["properties"]["kind"]["enum"] == ["trace"]]
        extensions = ("visual", "documents", "reveal", "coach", "topic")
        for linked in (True, False):
            self.assertCountEqual([tuple(key for key in extensions if key in v["required"]) for v in traces
                                   if ("teaches" in v["required"]) == linked],
                                  [(), ("visual",), ("documents",), ("reveal",), ("reveal", "coach")] +
                                  [("reveal", "topic")] * (2 if self.info.get("objectives") else 1))
        self.assertIn("Omit visual", packet["instructions"])
        self.assertIn("stage", packet["instructions"])
        self.assertNotIn("Visual version", request({})["instructions"])
        del self.trace["visual"]
        reply = decode_response(self.info, json.dumps(self.draft))
        self.assertEqual(reply["next"]["lesson"]["steps"][0], self.trace)

    def test_a_portable_reviewer_can_link_a_new_visual_to_a_changed_decision(self):
        self.trace["teaches"] = ["batch-size"]
        self.draft["next"]["steps"][1]["learning"] = dict(uses=["batch-size"], purpose="apply")
        reply = decode_response(self.info, json.dumps(self.draft))
        course, progress = read_saved(revised_page(self.page, reply))
        steps = course["paths"][0]["lessons"][1]["steps"]
        self.assertEqual(steps[0]["teaches"], steps[1]["learning"]["uses"])
        self.assertEqual(progress["paths"], self.progress["paths"])
        reply["next"]["lesson"]["steps"][1]["learning"]["uses"] = ["unknown"]
        with self.assertRaisesRegex(ValueError, "earlier teaching"):
            revised_page(self.page, reply)

    def test_upfront_reading_can_precede_a_hidden_case_in_a_portable_review(self):
        del self.trace["visual"]
        self.trace.update(reveal="on-request", coach=dict(reading=dict(
            title="One portion", text="Divide the total by the number of equal portions.",
            example="Three buns need 12 g of butter. Each needs 4 g.")))
        output = revised_page(self.page, decode_response(self.info, json.dumps(self.draft)))
        course, saved = read_saved(output)
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0], self.trace)
        self.assertEqual(saved["paths"], self.progress["paths"])

    def test_portable_topic_needs_distinct_sections_and_an_example(self):
        del self.trace["visual"]
        self.trace.update(reveal="on-request", topic=dict(
            title="Portions", sections=[dict(title="Total", text="Start with the full batch."),
                                      dict(title="Unit", text="Divide by the number of equal parts.")],
            example=dict(title="One serving", text="A 50 g batch of five gives 10 g each.")))
        output = revised_page(self.page, decode_response(self.info, json.dumps(self.draft)))
        course, saved = read_saved(output)
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0], self.trace)
        self.assertEqual(saved["paths"], self.progress["paths"])
        from build_workbook import validate_step
        for update in (dict(sections=[]), dict(example=None), dict(objectives=["missing"]),
                       dict(example=self.trace["topic"]["sections"][0])):
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_step(dict(self.trace, topic=dict(self.trace["topic"], **update)))

    def test_portable_documents_survive_a_real_review_without_changing_old_evidence(self):
        del self.trace["visual"]
        self.trace["documents"] = [
            dict(art="ledger", title="The order book", caption="Order for two rolls",
                 question="What unit belongs in the margin?", mark="two rolls"),
            dict(art="ticket", title="The second order", caption="Bakery ticket",
                 question="What changes when the order doubles?", mark=""),
        ]
        output = revised_page(self.page, decode_response(self.info, json.dumps(self.draft)))
        course, saved = read_saved(output)
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0], self.trace)
        self.assertEqual(saved["paths"], self.progress["paths"])
        self.assertIn('<template id="document-ledger">', output)
        self.assertNotIn('<template id="document-envelope">', output)
        del self.trace["documents"]
        self.trace["reveal"] = "on-request"
        reply = decode_response(self.info, json.dumps(self.draft))
        self.assertEqual(reply["next"]["lesson"]["steps"][0], self.trace)
        self.assertNotIn('<template id="document-ledger">', revised_page(self.page, reply))

    def test_only_short_text_and_builtin_objects_can_be_used_as_records(self):
        from build_workbook import validate_step
        del self.trace["visual"]
        tag = dict(art="ticket", title="Second order", caption="A ticket", question="How many?", mark="")
        invalid = [
            dict(art="../ticket"), dict(mark=None), dict(mark="not recorded"),
            dict(mark="A" * 19, caption="A" * 19), dict(question=" "), dict(title="x" * 73),
            dict(caption="x" * 161), dict(question="x" * 241), dict(svg="<svg/>")
        ]
        for change in invalid:
            with self.subTest(change=change):
                self.trace["documents"] = [tag, dict(tag, **change)]
                with self.assertRaises(ValueError):
                    validate_step(self.trace)
                with self.assertRaises(ValueError):
                    decode_response(self.info, json.dumps(self.draft))
        for line_count in (0, 1, 3):
            with self.subTest(line_count=line_count), self.assertRaises(ValueError):
                validate_step(dict(self.trace, documents=[tag] * line_count))
        self.trace["documents"] = [tag, tag]
        for edit in (dict(kind="answer"), dict(figure="coffee"), dict(visual=self.visual),
                     dict(reveal="on-request"), dict(lines=[["x", "y", "z"]] * 13, documents=[tag] * 13)):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                validate_step(dict(self.trace, **edit))

    def test_exchange_rejects_invalid_state_then_saves_a_valid_visual_in_place(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            book = Path(folder) / "recipe.private.html"
            packet = Path(folder) / "request.private.json"
            reply = Path(folder) / "reply.private.json"
            book.write_text(self.page, encoding="utf-8")
            original = book.read_bytes()
            exchange(book, packet)
            self.draft["requestId"] = json.loads(packet.read_text(encoding="utf-8"))["requestId"]
            # Valid at the default slider position but undefined at the far end.
            bad = deepcopy(self.draft)
            bad["next"]["steps"][0]["visual"]["readouts"][0]["expr"] = "10 / (6 - rolls)"
            reply.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                exchange(book, packet, reply)
            self.assertEqual(book.read_bytes(), original)
            reply.write_text(json.dumps(self.draft), encoding="utf-8")
            exchange(book, packet, reply)
            course, saved = read_saved(book.read_text(encoding="utf-8"))
            steps = course["paths"][0]["lessons"][1]["steps"]
            self.assertEqual(steps, self.draft["next"]["steps"])
            self.assertEqual(saved["paths"], self.progress["paths"])

    def test_only_closed_visual_data_can_enter_a_trace(self):
        for edit in (dict(version=True), dict(version=2), dict(onload="run()"),
                     dict(values=[dict(name="flour", expr="window.open()")]),
                     dict(layers=[dict(self.visual["layers"][0], href="external")]),
                     dict(readouts=[dict(self.visual["readouts"][0], digits=False)])):
            self.trace["visual"] = dict(self.visual, **edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                decode_response(self.info, json.dumps(self.draft))
        # Authored courses can use defaults. The strict provider variant requires explicit keys.
        self.trace["visual"] = deepcopy(self.visual)
        del self.trace["visual"]["layers"][0]["count"]
        with self.assertRaisesRegex(ValueError, "schema"):
            decode_response(self.info, json.dumps(self.draft))

    def test_visual_cannot_bind_sources_grade_itself_or_modify_a_kept_step(self):
        info = dict(self.info, claims=[dict(id="recipe")])
        reply = decode_response(info, json.dumps(self.draft))
        self.assertEqual(reply["next"]["lesson"]["steps"][0]["claimIds"], [])
        for step in (dict(self.trace, claimIds=["recipe"]), dict(self.trace, objectiveId="target"),
                     dict(kind="keep", stepNumber=1, minutes=1, visual=self.visual),
                     dict(self.draft["next"]["steps"][1], visual=self.visual)):
            self.draft["next"]["steps"][0] = step
            with self.subTest(kind=step["kind"]), self.assertRaisesRegex(ValueError, "schema"):
                decode_response(info, json.dumps(self.draft))

    def test_visual_cannot_displace_a_required_assessment_or_exceed_the_budget(self):
        self.trace["minutes"] = 2
        with self.assertRaisesRegex(ValueError, "minutes"):
            revised_page(self.page, decode_response(self.info, json.dumps(self.draft)))
        self.trace["minutes"] = 1 + self.draft["next"]["steps"].pop(1)["minutes"]
        with self.assertRaisesRegex(ValueError, "objectiveId"):
            revised_page(self.page, decode_response(self.info, json.dumps(self.draft)))

    def test_provider_also_obeys_the_workbook_limit_across_visuals(self):
        self.draft["next"]["steps"] = [
            dict(self.trace, visual=dict(self.visual, title=f"Tray {n}")) for n in range(65)]
        with self.assertRaisesRegex(ValueError, "64"):
            decode_response(self.info, json.dumps(self.draft))


if __name__ == "__main__":
    unittest.main()
