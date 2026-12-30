"""The detailed lesson report groups every planned case by its visible course."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_tutor_evaluation import ROOT, kit, read
from test_tutor_scorecard import Document
from tutor_scorecard import render


class LessonSubjects(unittest.TestCase):
    def test_subject_counts_include_rejected_and_absent_replies(self):
        kit.configure(ROOT)
        with TemporaryDirectory() as folder:
            run = Path(folder) / "run"
            kit.export(ROOT, run, "original")
            drafts = read(ROOT / "tests/fixtures/first_drafts.json")
            (run / "first/Ada.json").write_bytes(kit.encode(drafts["Ada"]))
            (run / "first/Ben.json").write_bytes(b"invalid")
            result = kit.score(ROOT, run, "Sample", rubric="teaching")
            for name, row in result["cases"].items():
                packet = read(run / "requests" / f"{name}.json")
                self.assertEqual(row["subject"], packet["evidence"]["course"])
        subjects = result["summary"]["bySubject"]
        self.assertEqual(subjects["Recipe scaling"],
                         {"planned": 4, "pass": 0, "fail": 0, "unrated": 1, "missing": 2, "invalid": 1})
        for field, total in result["summary"]["outcomes"].items():
            self.assertEqual(sum(group[field] for group in subjects.values()), total)
        page = Document(render(result))
        self.assertIn("Cases by subject", page.text)
        self.assertIn("Recipe scaling 4 0 0 1 2 1", page.text)

    def test_escaped_subject_and_legacy_scorecard(self):
        subject = 'Art & <script>unsafe</script>'
        rows = {"One": dict(structure="missing", outcome="missing", subject=subject)}
        result = dict(assistant="Sample", reviewer=None, rubric="teaching", suite="all", round="first",
                      cases=rows, pairs={}, summary=kit.review.summarize(rows, {}))
        page = render(result)
        self.assertNotIn("<script>", page)
        self.assertEqual(page.count("Art &amp; &lt;script&gt;unsafe&lt;/script&gt;"), 2)
        del rows["One"]["subject"]
        del result["summary"]["bySubject"]
        page = render(result)
        self.assertNotIn("Cases by subject", page)
        self.assertIn("0 of 1 planned cases passed", Document(page).text)


if __name__ == "__main__":
    unittest.main()
