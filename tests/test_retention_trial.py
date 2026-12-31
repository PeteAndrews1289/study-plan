"""Network-free checks for the matched return evaluation and both replay branches."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import retention_trial as rt


class RetentionTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = rt.histories()

    def test_separate_requests_keep_the_grading_guide_local(self):
        scheduled = [name for group in rt.BATCHES for name in group]
        self.assertCountEqual(scheduled, self.rows.keys())
        self.assertEqual(len(scheduled), 12)
        for group in rt.BATCHES:
            with self.subTest(group=group):
                self.assertEqual(len(group), 4)
                self.assertEqual(len({self.rows[n][0]["title"] for n in group}), 4)
                prompt = rt.trial.export(group, self.rows)
                self.assertEqual(prompt, rt.trial.export(group, self.rows))
                self.assertIn("feedbackGuide.recallRetry", prompt)
                self.assertIn("The learner can see the title, activity", prompt)
                self.assertIn("say explicitly whether it was unaided", prompt)
                self.assertIn("A hint was used", prompt)
                self.assertIn("remove the deciding evidence", prompt)
                self.assertIn("two short cases", prompt)
                self.assertIn("unstated condition", prompt)
                self.assertIn("Never promise it confirms recall", prompt)
                self.assertIn("actual conclusion or value", prompt)
                self.assertIn("retry appears automatically", prompt)
                self.assertIn("ordinary comma spacing", prompt)
                for _, _, _, criterion in self.rows.values():
                    self.assertNotIn(criterion, prompt)

    def test_only_the_return_varies_and_the_expected_action_changes(self):
        for pair in rt.PAIRS:
            controls = []
            for n in pair:
                c, p, action, _ = deepcopy(self.rows[n])
                _, info, _ = rt.trial.ev.prepare(c, p)
                guide = info["feedbackGuide"]
                item = info["learningMeasurement"]["items"][0]
                with self.subTest(name=n):
                    self.assertEqual(item["latest"]["outcome"], "independent")
                    self.assertEqual(item["delayed"]["gapDays"], 2 if n == "Kim" else 8)
                    self.assertEqual(bool(guide["challenge"]), action == "challenge")
                    self.assertEqual(bool(guide.get("recallRetry")), action == "explain")
                    self.assertEqual(item["action"], "transfer" if action == "challenge"
                                     else "verify" if n in ("Fox", "Kim", "Jo") else "retry")
                c.pop("id")
                p.pop("id")
                c["objectives"][0]["recallChecks"][0].pop("reviewFocus", None)
                entry = p["paths"][0]["log"][1]
                for key in ("started", "finished"):
                    entry.pop(key)
                entry["attempts"].pop(0)
                controls.append((c, p))
            self.assertEqual(*controls)

    def test_same_optimistic_reply_selects_different_openings(self):
        from feedback_cases import draft
        reply = draft("challenge")
        del reply["adaptation"]
        for n, mode in (("Ash", "review"), ("Gil", "advance")):
            with self.subTest(name=n):
                result = rt.trial.replay(n, self.rows, reply)
                self.assertEqual(result["action"], self.rows[n][2])
                self.assertEqual(result["proposedMode"], reply["mode"])
                self.assertEqual(result["preview"]["activity"], reply["next"]["activity"])
                self.assertEqual(result["opening"], reply["next"][mode])
                self.assertEqual(result["tutor"]["skills"][0]["probe"], result["opening"])
                self.assertEqual(result["tutor"]["feedbackMove"]["verified"], mode == "advance")
