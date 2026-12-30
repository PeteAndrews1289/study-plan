"""The current edition and revision can belong to several distinct exports."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from test_upgrade import ROOT, export, legacy
from learner_cases import cases
from review_protocol import decode_response
from tutor_review import evidence, revised_page
from tutor_server import _render, read_saved, save


class CopyIdentityTests(unittest.TestCase):
    def test_replacing_a_file_while_a_tab_is_open_does_not_merge_equal_revisions(self):
        data = legacy()
        pending = deepcopy(data["progress"])
        pending["revision"] += 1
        pending["paths"][0]["log"][1]["attempts"][0]["warmup"]["response"] = "Old tab"
        replacement = deepcopy(data["progress"])
        replacement["copy"] = "separate-backup"
        replacement["paths"][0]["log"][1]["attempts"][0]["warmup"]["response"] = "Other copy"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "connected.private.html"
            latest = export(dict(data, progress=replacement)).encode("utf-8")
            path.write_bytes(latest)
            request = dict(version=pending["version"], revision=replacement["revision"], progress=pending)
            with self.assertRaises(ValueError):
                save(path, request)
            self.assertEqual(path.read_bytes(), latest)
            request["progress"] = dict(replacement, revision=replacement["revision"] + 1)
            save(path, request)
            self.assertEqual(read_saved(path.read_text(encoding="utf-8"))[1], request["progress"])

    def test_reviewing_a_legacy_file_without_revision_advances_from_zero(self):
        name, course, progress, _, _ = next(cases())
        del progress["revision"]
        book = _render(course, progress)
        replies = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))
        reply = decode_response(evidence(*read_saved(book)), json.dumps(replies[name]))
        revised, saved = read_saved(revised_page(book, reply))
        self.assertEqual(saved["revision"], 1)
        self.assertEqual(saved["paths"], progress["paths"])
        self.assertIn("tutor", revised["paths"][0]["lessons"][0])


if __name__ == "__main__":
    unittest.main()
