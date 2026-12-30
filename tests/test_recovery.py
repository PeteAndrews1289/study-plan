"""Rebuild prior exports on copies and exercise the real connected save boundary."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_upgrade import ROOT, export, legacy
from revise_workbook import read_saved, report
from tutor_server import initialize, save


def rehearsal():
    source = (ROOT / "tests/fixtures/portable-rehearsal.json").read_text(encoding="utf-8")
    return json.loads(source)


def capture(name):
    if name == "v070-archive":
        data = capture("portable-archive")
        return dict(course=data["course"], progress=data["captures"][0]["progress"])
    return json.loads((ROOT / "tests/fixtures" / (name + ".json")).read_text(encoding="utf-8"))


def backups():
    for name in ("v010-drawing", "v020-market"):
        source = capture(name)
        yield source["origin"], source
    yield "0.3.0", legacy()
    for data in (rehearsal(), capture("portable-archive")):
        for item in data["captures"]:
            yield item["version"], dict(course=data["course"], progress=item["progress"])


def next_write(state):
    revision = state.get("revision", 0)
    return dict(version=state["version"], revision=revision, progress=dict(state, revision=revision + 1))


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book = self.root / "working.private.html"

    def test_history_survives_current_renderer_and_next_save(self):
        for origin, data in backups():
            with self.subTest(origin=origin):
                original = self.root / (origin + ".private.html")
                archived = export(data).encode("utf-8")
                original.write_bytes(archived)
                self.book.write_bytes(original.read_bytes())
                initialize(self.book)
                self.assertEqual(self.book.read_bytes(), archived)
                before = report(data["course"], data["progress"])
                update = next_write(data["progress"])
                save(self.book, update)
                course, state = read_saved(self.book.read_text(encoding="utf-8"))
                self.assertEqual(course, data["course"])
                self.assertEqual(state, update["progress"])
                self.assertEqual(original.read_bytes(), archived)
                self.assertEqual(report(course, state)["history"], before["history"])

    def test_hinted_draft_is_preserved_and_rehearsal_stays_self_reported(self):
        data = rehearsal()
        draft, complete = [record["progress"] for record in data["captures"]]
        self.assertNotEqual(draft["copy"], complete["copy"])
        self.assertEqual([draft["revision"], complete["revision"]], [0, 0])
        first = draft["paths"][0]["log"][0]["attempts"][0]
        self.assertEqual(first["hintAfter"], 0)
        self.assertEqual(first["response"], "Quisiera devolver esta camisa.")
        self.assertIsNone(draft["paths"][0]["log"][0]["finished"])
        checks = report(data["course"], complete)["history"][0]["checks"]
        self.assertEqual([item["status"] for item in checks], ["reported", "reported"])
        self.assertEqual([item["response"] for item in checks], [first["response"], "¿Me puede dar un vale?"])
        self.assertTrue(checks[0]["hint"])

    def test_return_task_stays_pending_then_survives_two_later_exports(self):
        data = capture("portable-archive")
        opened, submitted, resumed = [row["progress"] for row in data["captures"]]
        self.assertEqual(len({p["copy"] for p in (opened, submitted, resumed)}), 3)
        def summary(progress):
            return report(data["course"], progress, now="2026-12-09T08:02:00Z")["followUp"]
        self.assertEqual(summary(opened)["status"], "open")
        self.assertNotIn("outcome", summary(opened))
        self.assertEqual(summary(submitted), summary(resumed))
        self.assertEqual(summary(resumed)["outcome"], "independent")
        self.assertEqual(summary(resumed)["gapDays"], 7)
        self.assertEqual(opened["paths"][0]["log"], resumed["paths"][0]["log"])

    def test_interrupted_save_cleans_staging_and_retry_commits_once(self):
        data = legacy()
        old = export(data).encode("utf-8")
        update = next_write(data["progress"])
        update["progress"] = deepcopy(update["progress"])
        update["progress"]["paths"][0]["log"][1]["attempts"][0]["warmup"]["response"] = "Fictional revision"
        for operation in ("fsync", "replace"):
            with self.subTest(operation=operation):
                self.book.write_bytes(old)
                initialize(self.book)
                names = set(self.root.iterdir())
                with patch("tutor_server.os." + operation, side_effect=OSError("Write interrupted")):
                    with self.assertRaises(OSError):
                        save(self.book, update)
                self.assertEqual(set(self.root.iterdir()), names)
                self.assertEqual(self.book.read_bytes(), old)
                self.assertEqual(save(self.book, update), {"version": 1, "revision": 1})
                written = self.book.read_bytes()
                self.assertEqual(read_saved(written.decode("utf-8"))[1], update["progress"])
                with self.assertRaises(ValueError):
                    save(self.book, update)
                self.assertEqual(self.book.read_bytes(), written)

    def test_loader_rejects_incomplete_duplicate_or_mismatched_data_without_rewriting(self):
        source = legacy()
        progress = source["progress"]
        text = export(source)
        malformed = [text[:-5], text + text, text.replace('"format": 2', '"format": {invalid', 1)]
        for changes in (dict(format=3), dict(id="other-course"), dict(version=2), dict(paths=[]),
                        dict(revision=-1), dict(revision="0")):
            malformed.append(export(dict(source, progress=dict(progress, **changes))))
        for index, item in enumerate(malformed):
            with self.subTest(case=index):
                old = item.encode("utf-8")
                self.book.write_bytes(old)
                with self.assertRaises(ValueError):
                    initialize(self.book, ROOT / "examples/ratios.json")
                self.assertEqual(self.book.read_bytes(), old)

    def test_legacy_missing_revision_defaults_to_zero_and_preserves_additive_metadata(self):
        data = legacy()
        state = data["progress"]
        del state["revision"]
        state["annotation"] = {"caption": "Fictional note", "count": 3}
        self.book.write_bytes(export(data).encode("utf-8"))
        initialize(self.book)
        update = next_write(state)
        self.assertEqual(save(self.book, update)["revision"], 1)
        self.assertEqual(read_saved(self.book.read_text(encoding="utf-8"))[1], update["progress"])


if __name__ == "__main__":
    unittest.main()
