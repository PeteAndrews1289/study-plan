"""Independent checks on the pinned atlas, projections and portable examples."""
import json
import math
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
DEMOS = ROOT / "examples/visuals"
sys.path[:0] = [str(SKILL / "scripts"), str(ROOT / "tools")]

import atlas
import build_atlas
from build_visual_preview import sampler
from build_workbook import render
from review_protocol import _matches, _visual_schema
from visual_engine import compile_visual


def course():
    return json.loads((DEMOS / "atlas.json").read_text(encoding="utf8"))


def example(index):
    return course()["paths"][index]["lessons"][0]["steps"][0]["visual"]


class Geography(unittest.TestCase):
    def test_every_stable_identifier_matches_a_printable_atlas_record(self):
        names, rings = atlas._data()
        self.assertEqual(len(rings), 1422)
        rows = [row for group in names.values() for row in group]
        self.assertEqual(len(rows), 7342)
        for row in rows:
            self.assertTrue(row["name"].isprintable() and row["country"].isprintable())
            self.assertEqual(atlas._resolve(row), row)
            self.assertTrue(-90 <= row["lat"] <= 90 and -180 <= row["lon"] <= 180)
        self.assertEqual({r["country"] for r in atlas.lookup("Granada")}, {"Spain", "Nicaragua"})
        self.assertEqual(atlas.lookup("Wanaka")[0]["country"], "New Zealand")

    def test_exact_area_lookup_and_duplicate_protection(self):
        self.assertEqual(atlas.lookup("  lOndon ", "CANADA")[0]["id"], "1159131487")
        self.assertEqual(atlas.lookup("Bogotá"), atlas.lookup("Bogota"))
        self.assertAlmostEqual(atlas.lookup("Bogotá")[0]["lat"], 4.598369)
        self.assertEqual(len(atlas.lookup("Springfield", "United States of America")), 5)
        pair = example(0)["places"][:2]
        for bad in [dict(name="Par"), dict(name="Paris", country="Spain"), dict(id="1"),
                    dict(lat=0), dict(id=True), dict(detail=""), dict(detail="X"*361),
                    dict(country=""), dict(name="Brussels", country="Belgium")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compile_visual(dict(example(0), places=[dict(pair[0], **bad), pair[1]]), 1)
        for places in [[], pair[:1], pair*7, "Paris"]:
            with self.assertRaises(ValueError):
                compile_visual(dict(example(0), places=places), 1)

    def test_missing_or_edited_atlas_and_changed_source_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            with patch.object(atlas, "ATLAS", path / "atlas.json"):
                atlas._data.cache_clear()
                with self.assertRaisesRegex(ValueError, "Missing map data"):
                    compile_visual(example(0), 1)
                atlas.ATLAS.write_bytes(b'{"places":{},"land":[]}')
                with self.assertRaisesRegex(ValueError, "does not match"):
                    compile_visual(example(0), 1)
            (path / build_atlas.PLACES).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                build_atlas.build(path)

    def test_geography_is_independent_of_the_subject_or_note(self):
        spec = example(1)
        result = compile_visual(spec, 3)
        spec.update(title="Four publishers", description="A fictional publishing game.")
        for p in spec["places"]:
            p["detail"] = "Choose a printer."
        self.assertEqual(compile_visual(spec, 1), result)
        self.assertRegex(result["land"], r"^M[-0-9MZ, ]+Z$")
        self.assertNotIn("publisher", json.dumps(result))
        self.assertLess(len(json.dumps(result)), 150000)

    def test_pacific_wrap_distance_symmetry_and_hemispheres(self):
        spec = example(2)
        result = compile_visual(spec, 3)
        suva, apia, auckland = result["frames"]
        self.assertLess(suva["x"], apia["x"])
        self.assertLess(apia["y"], suva["y"])
        self.assertLess(suva["y"], auckland["y"])
        self.assertGreater(suva["lon"], 170)
        self.assertLess(apia["lon"], -170)
        self.assertLess(abs(abs(result["view"]["lon"]) - 180), 5)
        self.assertEqual(suva["km"], [0, 1150, 2112])
        self.assertEqual(apia["km"][0], suva["km"][1])
        self.assertEqual(compile_visual(example(0), 3)["frames"][4]["km"], [831,1064,532,447,0])

    def test_varied_global_views_and_independent_cartesian_distances(self):
        def xyz(point):
            phi, lam = map(math.radians, (point["lat"], point["lon"]))
            return math.cos(phi)*math.cos(lam), math.cos(phi)*math.sin(lam), math.sin(phi)

        rng = random.Random(51)
        rows = [row for group in atlas._data()[0].values() for row in group]
        for n in range(2, 13):
            for _ in range(25):
                points = rng.sample(rows, n)
                view = atlas._view(points)
                for point in points:
                    self.assertLessEqual(abs(atlas._delta(point["lon"]-view["lon"])*view["sx"]), 395)
                    self.assertLessEqual(abs((point["lat"]-view["lat"])*view["sy"]), 181)
                a, b = points[:2]
                arc = math.acos(sum(u*v for u, v in zip(xyz(a), xyz(b))))
                self.assertEqual(atlas._distance(a, b), round(6371*arc))
        self.assertEqual(atlas._distance(dict(lat=0, lon=0), dict(lat=0, lon=180)), 20015)

    def test_workbook_gallery_and_skill_example_reproduce(self):
        data = course()
        self.assertEqual((DEMOS / "atlas.html").read_text(encoding="utf8"), render(data))
        self.assertEqual((DEMOS / "maps.html").read_text(encoding="utf8"), sampler(data, explorers=True))
        guide = (SKILL / "references/maps.md").read_text(encoding="utf8")
        sample = json.loads(guide.split("```json")[1].split("```")[0])
        for spec in [sample, example(0), example(1), example(2)]:
            self.assertTrue(_matches(spec, _visual_schema()))
            self.assertEqual(len(compile_visual(spec, 3)["frames"]), len(spec["places"]))


if __name__ == "__main__":
    unittest.main()
