"""Exercise the matched multi-subject evaluation without a provider or network."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import reliability_trial as trial


class ReliabilityTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = trial.histories()

    def test_requests_are_repeatable_and_do_not_send_the_grading_guide(self):
        self.assertEqual(len(self.rows), 44)
        seen = set()
        for group in trial.BATCHES:
            text = trial.export(group, self.rows)
            self.assertEqual(text, trial.export(group, self.rows))
            packets = json.loads(text.split("\n\n")[-2])
            self.assertEqual([p["id"] for p in packets], list(group))
            for p in packets:
                name, evidence = p["id"], p["evidence"]
                self.assertNotIn(name, seen)
                seen.add(name)
                self.assertNotIn(self.rows[name][-1], text)
                self.assertNotIn("basis", evidence)
                self.assertEqual("next" in p["shape"], "nextLesson" in evidence)
                self.assertIn("answerReviews", p["shape"]["feedback"])
                for task in evidence["submittedLesson"]["steps"]:
                    self.assertFalse(set(task) & {"answers", "correct", "success", "feedback", "rubric"})
        self.assertEqual(seen, set(self.rows))

    def test_same_submission_different_preferences_and_actual_openings(self):
        from feedback_cases import draft
        results = {}
        for name, pref in (("Vale", "auto"), ("Reed", "direct"), ("Fenn", "brief")):
            c, p, goal, _ = self.rows[name]
            _, info, _ = trial.ev.prepare(c, p)
            self.assertEqual(info["feedbackGuide"]["preference"], pref)
            self.assertEqual(bool(info["feedbackGuide"]["question"]), pref == "auto")
            result = trial.replay(name, self.rows, draft("question"))
            self.assertEqual(result["action"], goal)
            self.assertEqual(result["restored"], pref != "auto")
            record = trial.review_record(name, self.rows, result)
            self.assertEqual(record["outcome"]["opening"], result["opening"])
            self.assertNotIn("review", record["outcome"]["lesson"])
            self.assertNotIn("advance", record["outcome"]["lesson"])
            self.assertIn("review", result["lesson"])
            self.assertEqual(record["criterion"], self.rows[name][-1])
            results[name] = result["opening"]
        self.assertNotEqual(results["Vale"], results["Reed"])
        self.assertEqual(results["Reed"], results["Fenn"])

    def test_learner_does_not_get_cross_case_keys_or_malformed_work(self):
        with self.assertRaises(ValueError):
            json.loads('{"Vale":{},"Vale":{}}', object_pairs_hook=trial.unique)
        with self.assertRaises(ValueError):
            trial.replay("Beau", self.rows, {})
        from feedback_cases import draft
        with self.assertRaises(ValueError):
            trial.replay("Luca", self.rows, draft("question"))


if __name__ == "__main__":
    unittest.main()
