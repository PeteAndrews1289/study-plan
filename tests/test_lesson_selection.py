"""Targeted lesson replays stay distinct from complete cohorts and reasoning pairs."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_tutor_evaluation import ROOT, kit, read
from test_tutor_scorecard import Document
from tutor_scorecard import render


class LessonSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kit.configure(ROOT)
        cls.draft = kit.encode(read(ROOT / "tests/fixtures/first_drafts.json")["Ada"])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.run = self.root / "run"

    def score(self, **kwargs):
        return kit.score(ROOT, self.run, "Tutor", rubric="teaching", **kwargs)

    def test_repeatable_cli_selects_only_requested_ids_in_suite_order(self):
        argv = ["evaluate_tutor.py", "export", str(self.run), "--suite", "all",
                "--only", "Cleo", "--only", "Ada", "--only", "Ben"]
        with patch.object(sys, "argv", argv), patch.object(sys, "path", sys.path[:]), redirect_stdout(StringIO()):
            kit.main()
        manifest = read(self.run / "manifest.json")
        expected = dict(ids=["Ada", "Ben", "Cleo"], fullPlanned=20)
        self.assertEqual(manifest["selection"], expected)
        self.assertEqual(list(manifest["requests"]), expected["ids"])
        self.assertEqual(sorted(p.stem for p in (self.run / "requests").iterdir()), expected["ids"])
        (self.run / "first/Ada.json").write_bytes(self.draft)
        (self.run / "first/Ben.json").write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "--rubric teaching"):
            kit.score(ROOT, self.run, "Tutor")
        result = self.score()
        self.assertEqual(result["selection"], expected)
        self.assertEqual(list(result["cases"]), expected["ids"])
        self.assertEqual(result["summary"]["outcomes"],
                         {"planned": 3, "pass": 0, "fail": 0, "unrated": 1, "missing": 1, "invalid": 1})
        page = Document(render(result))
        self.assertIn("Targeted subset", page.text)
        self.assertIn("3 of 20", page.text)
        self.assertIn("0 of 3 selected cases passed", page.text)
        (self.run / "first/Drew.json").write_bytes(self.draft)
        with self.assertRaisesRegex(ValueError, "filenames"):
            self.score()

    def test_invalid_selections_never_create_an_export(self):
        for only in ([], "Ada", [None], [1], [{}], [""], [" "], ["Ada "], ["Ada", "Ada"],
                     ["Ada", "unknown"], ["../Ada"]):
            with self.subTest(only=only):
                with self.assertRaisesRegex(ValueError, "--only"):
                    kit.export(ROOT, self.run, "original", only=only)
                self.assertFalse(self.run.exists())
        with self.assertRaisesRegex(ValueError, "reasoning"):
            kit.export(ROOT, self.run, "reasoning", only=["c01"])
        self.assertFalse(self.run.exists())

    def test_default_manifest_and_review_ids_unchanged_and_ratings_cannot_cross_scopes(self):
        full = self.root / "full"
        self.assertEqual(kit.export(ROOT, full, "original"), 15)
        packets = kit._packets(ROOT, "original")
        digests = {name: kit.review.digest(raw) for name, raw in packets.items()}
        self.assertEqual((full / "manifest.json").read_bytes(), kit.encode(dict(suite="original", requests=digests)))
        (full / "first/Ada.json").write_bytes(self.draft)
        desk = self.root / "full-review"
        normal = kit.score(ROOT, full, "Tutor", rubric="teaching", review_out=desk)
        self.assertNotIn("selection", normal)
        self.assertNotIn("Targeted subset", render(normal))
        item, = read(desk / "review.json")["items"]
        binding = ["original", "Ada", digests["Ada"], kit.review.digest(self.draft), None]
        original_id, _ = kit.review.ReviewSet("Tutor", "first", None).add(binding, item["material"], kit.review.LESSON)
        self.assertEqual(normal["cases"]["Ada"]["id"], original_id)
        self.assertEqual(kit.export(ROOT, self.run, "original", only=["Ada"]), 1)
        self.assertEqual((self.run / "requests/Ada.json").read_bytes(), packets["Ada"])
        (self.run / "first/Ada.json").write_bytes(self.draft)
        targeted = self.root / "target-review"
        reply = self.score(review_out=targeted)
        self.assertNotEqual(reply["cases"]["Ada"]["id"], original_id)
        self.assertEqual(read(targeted / "review.json")["items"][0]["material"], item["material"])
        with self.assertRaisesRegex(ValueError, "exact ratings"):
            self.score(ratings=desk / "ratings.json", reviewer="Reader")
        ratings = read(targeted / "ratings.json")
        for row in ratings.values():
            row.update(dict.fromkeys(kit.review.LESSON, "pass"), note="Synthetic review.")
        path = targeted / "ratings.json"
        path.write_bytes(kit.encode(ratings))
        graded = self.score(ratings=path, reviewer="Reader")
        self.assertEqual(graded["summary"]["teachingPasses"], 1)
        self.assertEqual(graded["selection"]["fullPlanned"], 15)

    def test_deleting_a_request_and_its_hash_cannot_shrink_either_scope(self):
        for only in (None, ["Ada", "Ben"]):
            run = self.root / ("all" if only is None else "subset")
            kit.export(ROOT, run, "original", only=only)
            manifest = read(run / "manifest.json")
            (run / "requests/Ben.json").unlink()
            del manifest["requests"]["Ben"]
            with self.assertRaises(ValueError):
                kit.verified(ROOT, run, manifest)
            if only:
                manifest["selection"]["ids"].remove("Ben")
                with self.assertRaises(ValueError):
                    kit.verified(ROOT, run, manifest)

    def test_tampering_and_undo_before_collect_or_score(self):
        kit.export(ROOT, self.run, "transfer", only=["Oren", "Vela"])
        path = self.run / "manifest.json"
        original = path.read_bytes()
        manifest = read(path)
        reversed_ids = manifest["selection"]["ids"][::-1]
        for change in (None, {}, "Oren", dict(ids=[], fullPlanned=8),
                       dict(ids=["Oren", "Oren"], fullPlanned=8), dict(ids=reversed_ids, fullPlanned=8),
                       dict(ids=["Oren", "Vela"], fullPlanned=2), dict(ids=["Oren", "Vela"], fullPlanned=8.0)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                kit.verified(ROOT, self.run, dict(manifest, selection=change))
        path.write_bytes(kit.encode(dict(manifest, selectionDigest="changed")))
        with self.assertRaises(ValueError):
            self.score()
        path.write_bytes(original)
        packets = kit._packets(ROOT, "transfer")
        packets["Bram"] += b" "
        with patch.object(kit, "_packets", return_value=packets), self.assertRaises(ValueError):
            kit.verified(ROOT, self.run, manifest)
        saved = self.run / "requests/Vela.json"
        content = saved.read_bytes()
        saved.write_bytes(content + b" ")
        with self.assertRaisesRegex(ValueError, "Vela request changed"):
            self.score()
        saved.write_bytes(content)
        self.assertEqual(self.score()["summary"]["missing"], 2)


if __name__ == "__main__":
    unittest.main()
