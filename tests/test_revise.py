"""Exercises the saved-copy handoff with invented, local-only study data."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from revise_workbook import read_saved, report, revise


class SavedProgressTest(unittest.TestCase):
    def setUp(self):
        book = ROOT / "examples/drawing.html"
        self.empty = book.read_text(encoding="utf-8")
        self.course = json.loads(book.with_suffix(".json").read_text(encoding="utf-8"))
        history = dict(step=3, unlocked=3, actual=17, started="2026-06-01", finished="2026-06-01",
                       notes="Check the top curve </script> on the second view.", self="review",
                       attempts=[dict(criteria=[], tries=[], hint=False, shown=False, ok=False,
                                      selection=-1, lines=1, input="", message="") for _ in range(4)])
        history["attempts"][0].update(tries=[0, 1], ok=True, selection=1)
        history["attempts"][2].update(criteria=[True, True, False], ok=True, hint=True)
        self.progress = dict(id=self.course["id"], version=self.course.get("version", 1),
                             format=2, active=0, current=0, page="result", revision=0,
                             paths=[dict(week=0, log=[history, None, None])])
        payload = json.dumps(self.progress).replace("<", "\\u003c")
        marker = '<script id="progress" type="application/json">'
        self.saved = self.empty.replace(marker+"null", marker+payload)
        self.change = dict(number=2, lesson=self.course["paths"][0]["lessons"][1])
        self.change["lesson"]["review"] = "Try two light curves through four dots."

    def test_review_is_honest_about_evidence(self):
        result = report(*read_saved(self.saved))
        self.assertEqual([item["number"] for item in result["upcoming"]], [2, 3])
        item = result["history"][0]
        self.assertEqual(item["actual"], 17)
        self.assertEqual(len(item["checks"][0]["attempts"]), 2)
        self.assertTrue(item["checks"][1]["hint"])
        self.assertEqual([met for _, met in item["checks"][1]["self_assessed"]], [True, True, False])

    def test_revision_keeps_work_and_rebuilds_the_page(self):
        page = revise(self.saved + "<p>extra markup</p>", self.change)
        course, progress = read_saved(page)
        self.assertEqual(self.progress["paths"], progress["paths"])
        self.assertNotIn("<p>extra markup</p>", page)
        self.assertEqual(course["version"], progress["version"])
        self.assertEqual(course["paths"][0]["lessons"][1]["review"], self.change["lesson"]["review"])

    def test_reject_rewriting_work_or_exceeding_time(self):
        with self.assertRaisesRegex(ValueError, "already started"):
            revise(self.saved, dict(self.change, number=1))
        self.change["lesson"]["openingMinutes"] += 1
        with self.assertRaisesRegex(ValueError, "minutes"):
            revise(self.saved, self.change)

    def test_browser_only_state_cannot_be_inferred(self):
        with self.assertRaisesRegex(ValueError, "Save a copy"):
            read_saved(self.empty)


if __name__ == "__main__":
    unittest.main()
