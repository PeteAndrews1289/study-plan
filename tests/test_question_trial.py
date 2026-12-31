"""Keep the four unseen subjects separate from prior trials and scoring notes."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import question_trial as qt
import retention_trial


class QuestionTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = qt.histories()

    def test_one_repeatable_batch_of_new_subjects_with_grading_guide_held_back(self):
        group, = qt.BATCHES
        self.assertEqual(len(group), 4)
        self.assertCountEqual(group, self.rows.keys())
        previous = retention_trial.histories()
        subjects = {c["title"] for c, *_ in self.rows.values()}
        self.assertEqual(len(subjects), 4)
        self.assertTrue(subjects.isdisjoint(c["title"] for c, *_ in previous.values()))
        self.assertTrue(set(group).isdisjoint(previous))
        prompt = qt.trial.export(group, self.rows)
        self.assertEqual(prompt, qt.trial.export(group, qt.histories()))
        for c, _, _, criterion in self.rows.values():
            self.assertNotIn(criterion, prompt)
            self.assertIn(c["objectives"][0]["criterion"], prompt)
            unseen = c["paths"][0]["lessons"][2]["steps"][0]
            self.assertNotIn(unseen["prompt"], prompt)
            self.assertNotIn(unseen["success"], prompt)

    def test_first_return_and_later_practice_select_distinct_openings(self):
        expected = {"Suri": "miss", "Tova": "supported", "Nico": "independent", "Orin": "independent"}
        for name, (c, p, move, _) in self.rows.items():
            with self.subTest(name=name):
                _, info, _ = qt.trial.ev.prepare(c, p)
                item = info["learningMeasurement"]["items"][0]
                self.assertEqual(item["first"]["method"], "sound")
                self.assertEqual(item["latest"]["outcome"], "independent")
                self.assertEqual(item["delayed"]["gapDays"], 8)
                self.assertEqual(item["delayed"]["outcome"], expected[name])
                self.assertEqual(info["availableNextMinutes"], 5)
                challenge = expected[name] == "independent"
                self.assertEqual(move, "challenge" if challenge else "explain")
                self.assertEqual(bool(info["feedbackGuide"]["challenge"]), challenge)
                self.assertEqual(bool(info["feedbackGuide"].get("recallRetry")), not challenge)
                opening = info["history"][-1]["recallCheck"]
                self.assertEqual(opening["hint"], name == "Tova")
                if name == "Tova":
                    self.assertEqual(opening["attemptsBeforeHint"], 0)
                if name == "Suri":
                    self.assertEqual(opening["attempts"], ["absent", "unknown"])
