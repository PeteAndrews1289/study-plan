"""Upgrade a synthetic export captured with the public v0.3.0 ratios workbook."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))

from revise_workbook import read_saved, report
from tutor_server import initialize, save


def legacy():
    # The two JSON payloads are verbatim data from a Chromium export. Keeping
    # these and the autosave revision avoids shipping an obsolete HTML runtime.
    return json.loads((ROOT / "tests/fixtures/v030-ratios.json").read_text(encoding="utf-8"))


def export(data):
    return "\n".join(
        '<script id="{}" type="application/json">{}</script>'.format(
            element, json.dumps(data[key], ensure_ascii=False).replace("<", "\\u003c"))
        for element, key in (("data", "course"), ("progress", "progress"))
    )


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = legacy()
        self.original = Path(temp.name) / "original.private.html"
        self.original.write_bytes(export(self.source).encode("utf-8"))
        self.copy = self.original.with_name("copy.private.html")
        self.copy.write_bytes(self.original.read_bytes())
        self.request = dict(version=1, revision=0, progress=dict(self.source["progress"], revision=1))

    def test_old_backup_round_trip_keeps_corrections_and_first_attempts(self):
        original = self.original.read_bytes()
        initialize(self.copy, ROOT / "examples/ratios.json")
        self.assertEqual(self.copy.read_bytes(), original)
        save(self.copy, self.request)
        rebuilt = self.copy.read_text(encoding="utf-8")
        self.assertIn("<!doctype html>", rebuilt.lower())
        course, state = read_saved(rebuilt)
        self.assertEqual(course, self.source["course"])
        self.assertEqual(state, self.request["progress"])
        self.assertEqual(self.original.read_bytes(), original)
        history = report(course, state)
        self.assertEqual(history["teachingHistory"][0]["outcome"], "miss")
        self.assertEqual(history["learnerProfile"]["observations"][0]["status"], "corrected")
        self.assertEqual(history["learnerProfile"]["observations"][0]["text"], "I used a table of groups.")
        self.assertNotIn("teachingPlan", history)  # The next opening already started.

    def test_invalid_or_stale_update_cannot_overwrite_an_old_copy(self):
        bad = deepcopy(self.request)
        bad["progress"]["paths"][0]["log"][0]["attempts"][0]["hintAfter"] = 10
        original = self.original.read_bytes()
        for request in (bad, dict(self.request, revision=5)):
            with self.assertRaises(ValueError):
                save(self.copy, request)
            self.assertEqual(self.copy.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
