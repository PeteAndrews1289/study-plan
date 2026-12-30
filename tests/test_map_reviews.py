"""A tutor supplies place references. Only the workbook can supply the geography."""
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


def bakery_map():
    return dict(version=2, type="map", title="Two bakeries",
                description="Compare orders from two fictional bakeries.",
                places=[dict(name="Paris", country="France", detail="Two rolls need 14 g of oats."),
                        dict(name="Tokyo", country="Japan", detail="Four rolls need 28 g of oats.")])


class MapReviews(unittest.TestCase):
    def setUp(self):
        name, self.course, self.progress, _, _ = next(row for row in cases() if row[0] == "Cleo")
        self.course["facts"].append("Fictional bakeries in Paris, France and Tokyo, Japan.")
        self.page = _render(self.course, self.progress)
        self.info = evidence(*read_saved(self.page))
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf8"))[name]
        self.steps = self.draft["next"]["steps"]
        self.steps[0] = dict(kind="trace", minutes=1, title="Compare orders", label="Explore",
                             skill="Scale one ingredient", prompt="Which bakery needs more oats per roll?",
                             lines=[["Compare Paris and Tokyo.", "The second order doubles the first.",
                                     "Both bakeries use 7 g per roll."]], visual=bakery_map())

    def test_portable_review_rejects_wrong_country_then_applies_a_valid_map(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            book = Path(folder) / "book.private.html"
            packet = Path(folder) / "request.private.json"
            reply = Path(folder) / "reply.private.json"
            book.write_text(self.page, encoding="utf8")
            exchange(book, packet)
            issued = json.loads(packet.read_text(encoding="utf8"))
            self.assertIn("map for locations", issued["instructions"])
            self.assertIn("Natural Earth", json.dumps(issued["responseSchema"]))
            raw = dict(self.draft, requestId=issued["requestId"])
            before = book.read_bytes()
            invalid = deepcopy(raw)
            invalid["next"]["steps"][0]["visual"]["places"][0]["country"] = "Japan"
            reply.write_text(json.dumps(invalid), encoding="utf8")
            with self.assertRaises(ValueError):
                exchange(book, packet, reply)
            self.assertEqual(book.read_bytes(), before)
            reply.write_text(json.dumps(raw), encoding="utf8")
            exchange(book, packet, reply)
            course, saved = read_saved(book.read_text(encoding="utf8"))
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"], self.steps)
        self.assertEqual(saved["paths"], self.progress["paths"])

    def test_schema_accepts_only_named_places_and_optional_string_identifiers(self):
        spec = self.steps[0]["visual"]
        place = spec["places"][0]
        for patch in (dict(lat=49, lon=2), dict(coordinates=[2, 49]), dict(id=123),
                      dict(url="https://example.org/places"), dict(visited=True)):
            spec["places"][0] = dict(place, **patch)
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, "schema"):
                decode_response(self.info, json.dumps(self.draft))
        spec["places"][0] = dict(place, id="123")
        with self.assertRaises(ValueError) as error:
            decode_response(self.info, json.dumps(self.draft))
        self.assertNotIn("schema", str(error.exception))
        spec["places"][0] = place
        for patch in (dict(path="atlas.json"), dict(points=[]), dict(version=1), dict(tiles="remote")):
            self.steps[0]["visual"] = dict(spec, **patch)
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, "schema"):
                decode_response(self.info, json.dumps(self.draft))

    def test_namesakes_require_distinct_matching_atlas_records(self):
        places = self.steps[0]["visual"]["places"]
        for place in places:
            place.update(name="Aurora", country="United States of America")
        with self.assertRaises(ValueError):
            decode_response(self.info, json.dumps(self.draft))
        # The NE_IDs in the bundled dataset distinguish Colorado and Illinois.
        places[0]["id"], places[1]["id"] = "1159123565", "1159133413"
        accepted = decode_response(self.info, json.dumps(self.draft))
        self.assertEqual(accepted["next"]["lesson"]["steps"][0]["visual"]["places"], places)
        for bad_id in (places[0]["id"], "1159151613"):  # Duplicate, then Paris.
            places[1]["id"] = bad_id
            with self.subTest(bad_id=bad_id), self.assertRaises(ValueError):
                decode_response(self.info, json.dumps(self.draft))

    def test_map_comparison_and_protected_refresh_keep_the_question_private(self):
        worked = dict(method="worked", title="Divide first", explanation="Find the amount for one.",
                      example="Two rolls need ten grams, so each takes five grams.")
        visual = dict(method="visual", title="Compare two orders", purpose="Compare equal rates across cities.",
                      explanation="Predict the oats per roll, then select each city.",
                      example="14 g for two rolls and 28 g for four both give 7 g per roll.",
                      visual=bakery_map())
        trial = dict(level="core", minutes=1, options=[worked, visual])
        self.steps[:2] = [dict(self.steps[1], minutes=3, teaching=trial)]
        reply = decode_response(self.info, json.dumps(self.draft))
        new, saved = read_saved(revised_page(self.page, reply))
        self.assertEqual(new["paths"][0]["lessons"][1]["steps"], self.steps)
        self.assertEqual(evidence(new, saved)["teachingHistory"], [])

        # A different course already has a map on its protected next check.
        target = self.course["paths"][0]["lessons"][1]["steps"][0]
        target["teaching"] = trial
        page = _render(self.course, self.progress)
        info = evidence(*read_saved(page))
        self.assertEqual(info["teachingPlan"]["visualTrial"]["format"], "map")
        self.assertEqual(info["teachingPlan"]["method"], "visual")
        packet = json.dumps(request(info))
        for secret in (target["prompt"], target["success"], visual["visual"]["title"], visual["example"]):
            self.assertNotIn(secret, packet)
        self.draft["teaching"] = dict(objectiveId="target", method="visual")
        replacement = dict(visual, visual=dict(bakery_map(), title="Check the order size"))
        self.steps[0] = dict(kind="keep", stepNumber=1, minutes=3, visualOption=replacement)
        updated, saved = read_saved(revised_page(page, decode_response(info, json.dumps(self.draft))))
        expected = dict(target, teaching=dict(trial, options=[worked, replacement]))
        self.assertEqual(updated["paths"][0]["lessons"][1]["steps"][0], expected)
        self.assertEqual(saved["paths"], self.progress["paths"])
        replacement["visual"]["places"][1]["country"] = "France"
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(self.draft))


if __name__ == "__main__":
    unittest.main()
