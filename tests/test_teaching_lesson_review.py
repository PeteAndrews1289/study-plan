"""Whole-lesson review uses fictional drafts and the actual workbook revision path."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tutor_evaluation import ROOT, kit, read, structural_stub


TUTOR = "Unlisted assistant"
READER = "Independent reader"
LESSON = {"evidence", "instruction", "accuracy", "feedback", "transfer", "fit"}
REPLAN = {"evidence", "accuracy", "decision"}


class TeachingLessonReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kit.configure(ROOT)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.run_dir = Path(temp.name) / "run"
        self.desk = Path(temp.name) / "blind"
        self.ballot = self.desk / "ratings.json"

    def score(self, **kwargs):
        return kit.score(ROOT, self.run_dir, TUTOR, rubric="teaching", **kwargs)

    def cli(self, *args):
        argv = ["evaluate_tutor.py", "score", str(self.run_dir), "--assistant", TUTOR,
                "--rubric", "teaching", *map(str, args)]
        with patch.object(sys, "argv", argv), patch.object(sys, "path", sys.path[:]), redirect_stdout(StringIO()) as out:
            kit.main()
        return json.loads(out.getvalue())

    def review(self, report):
        bundle = read(self.desk / "review.json")
        self.assertNotIn(TUTOR, str(bundle))
        by_id = {item["id"]: item for item in bundle["items"]}
        ballots = read(self.ballot)
        self.assertEqual(set(by_id), set(ballots))
        for key, item in by_id.items():
            self.assertEqual(set(item), {"title", "id", "criteria", "material"})
            self.assertEqual(ballots[key], dict(dict.fromkeys(item["criteria"]), note=""))
            self.assertNotIn("flags", item["material"])
            self.assertNotIn("expectedAction", item["material"])
            ballots[key] = dict(dict.fromkeys(item["criteria"], "pass"), note="Fixture for tally checks.")
        items = {name: by_id[row["id"]] for name, row in report["cases"].items() if row["structure"] == "accepted"}
        return items, ballots

    def test_cli_original_shows_selected_branch_and_scores_completed_ballots(self):
        kit.export(ROOT, self.run_dir, "original")
        drafts = read(ROOT / "tests/fixtures/first_drafts.json")
        for name, draft in drafts.items():
            (self.run_dir / "first" / f"{name}.json").write_bytes(kit.encode(draft))
        result = self.cli("--review-out", self.desk)
        self.assertEqual(result["rubric"], "teaching")
        self.assertEqual(result["summary"]["awaitingRating"], 15)
        self.assertEqual(result["summary"]["teachingPasses"], 0)
        items, ballots = self.review(result)
        for name, draft in drafts.items():
            item = items[name]
            self.assertEqual(set(item["criteria"]), LESSON)
            view = item["material"]
            self.assertEqual(view["response"], draft)
            self.assertEqual(view["selectedOpening"], draft["next"][draft["mode"]])
            self.assertEqual(view["deliveredLesson"]["steps"], draft["next"]["steps"])
            self.assertTrue(view["deliveredLesson"]["revised"])
            self.assertEqual(view["evidence"], read(self.run_dir / "requests" / f"{name}.json")["evidence"])
        self.assertIn("corrected the total", items["Cleo"]["material"]["gradingGuidance"])
        ballots[items["Cleo"]["id"]].update(evidence="fail", note="The learner did not report that method.")
        self.ballot.write_bytes(kit.encode(ballots))
        final = self.cli("--ratings", self.ballot, "--reviewer", READER)
        self.assertEqual(final["reviewer"], READER)
        self.assertEqual(final["summary"]["failedCriteria"], {"evidence": 1})
        self.assertEqual(final["summary"]["teachingPasses"], 14)
        self.assertEqual(final["cases"]["Cleo"]["outcome"], "fail")

    def test_extended_shows_kept_tasks_protected_recall_and_schedule_only_replan(self):
        kit.export(ROOT, self.run_dir, "extended")
        for name, course, progress, *_ in kit.scenarios(ROOT, "extended"):
            draft = structural_stub(kit.prepare(course, progress)[1])
            (self.run_dir / "first" / f"{name}.json").write_bytes(kit.encode(draft))
        items, ballots = self.review(self.score(review_out=self.desk))
        for name, item in items.items():
            self.assertEqual(set(item["criteria"]), REPLAN if name == "Remy" else LESSON)
        quinn = items["Quinn"]["material"]
        self.assertEqual(quinn["response"]["next"]["steps"][0]["kind"], "keep")
        self.assertTrue(quinn["evidence"]["nextLesson"]["steps"][0]["ungraded"])
        retained = quinn["deliveredLesson"]["steps"][0]
        self.assertEqual((retained["kind"], retained["answers"], retained["claimIds"]), ("answer", ["2"], ["limit"]))
        sai = items["Sai"]["material"]
        self.assertIn("pier shots", sai["selectedOpening"])
        self.assertEqual(sai["protectedRecall"]["prompt"], sai["selectedOpening"])
        self.assertNotIn("protectedRecall", sai["evidence"])
        self.assertTrue("answers" in sai["protectedRecall"] or "correct" in sai["protectedRecall"])
        self.assertNotEqual(sai["selectedOpening"], sai["response"]["next"]["review"])
        self.assertIn("teaching", sai["deliveredLesson"]["steps"][0])
        remy = items["Remy"]["material"]
        self.assertIsNone(remy["selectedOpening"])
        self.assertIsNone(remy["deliveredLesson"])
        self.assertNotIn("next", remy["response"])
        self.assertIn("replan", remy["evidence"])
        self.assertEqual(remy["evidence"]["availableNextMinutes"], 2)
        self.assertEqual(remy["evidence"]["schedule"]["shortfall"], 3)
        ballots[items["Remy"]["id"]].update(decision="fail", note="No question about deferring optional work.")
        self.ballot.write_bytes(kit.encode(ballots))
        final = self.score(ratings=self.ballot, reviewer=READER)
        self.assertEqual(final["summary"]["rated"], 5)
        self.assertEqual(final["summary"]["failedCriteria"], {"decision": 1})
        self.assertEqual(final["cases"]["Remy"]["outcome"], "fail")

    def test_rejected_missing_and_incomplete_work_never_passes(self):
        kit.export(ROOT, self.run_dir, "extended")
        _, course, progress, *_ = next(r for r in kit.scenarios(ROOT, "extended") if r[0] == "Remy")
        draft = structural_stub(kit.prepare(course, progress)[1])
        path = self.run_dir / "first/Remy.json"
        path.write_bytes(kit.encode(draft))
        (self.run_dir / "first/Pavi.json").write_bytes(b'{"private":"bad response"}')
        result = self.score(review_out=self.desk)
        self.assertNotIn("bad response", str(result))
        self.assertEqual(result["summary"]["outcomes"],
                         {"planned": 5, "pass": 0, "fail": 0, "unrated": 1, "invalid": 1, "missing": 3})
        items, ballots = self.review(result)
        self.assertEqual(set(items), {"Remy"})
        key = items["Remy"]["id"]
        row = ballots[key]
        with self.assertRaisesRegex(ValueError, "independent"):
            self.score(ratings=self.ballot, reviewer=TUTOR.upper())
        for bad in ({}, dict(ballots, extra=row), {key: dict(row, fit="pass")}, {key: dict(row, decision=None)},
                    {key: dict(row, note="  ")}, {key: dict(row, accuracy=True)}):
            with self.subTest(ballot=bad), self.assertRaises(ValueError):
                self.ballot.write_bytes(kit.encode(bad))
                self.score(ratings=self.ballot, reviewer=READER)
        self.ballot.write_bytes(kit.encode(ballots))
        path.write_bytes(kit.encode(draft) + b" ")
        with self.assertRaisesRegex(ValueError, "exact ratings"):
            self.score(ratings=self.ballot, reviewer=READER)


if __name__ == "__main__":
    unittest.main()
