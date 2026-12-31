"""Offline checks of prompt isolation, grounding, denominators and the trial CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import reasoning_contrasts_trial as trial


def ballot():
    """Synthetic rows for parser tests only. Explanation quality needs its own review."""
    rows = {}
    for case in trial.CASES:
        method = case["expected"]
        phrase = case["reasoning"] if method in ("incomplete", "flawed") else "-"
        rows[case["id"]] = f"{case['id']}|valid|{method}|{phrase}|Example explanation."
    return rows


class ReasoningContrastTrialTests(unittest.TestCase):
    def test_prompt_contains_the_current_section_and_only_the_ungraded_fields(self):
        prompt = trial.export()
        guide = trial.GUIDE.read_text(encoding="utf-8")
        section = "## Evaluate an answer fairly" + guide.split("## Evaluate an answer fairly")[1].split("\n## ")[0]
        self.assertIn(section, prompt)
        self.assertNotIn("## Choose the feedback move", prompt)
        payload = json.loads(prompt.split("\n\n")[-2])
        self.assertEqual(len(payload), 12)
        self.assertEqual(len({row["id"] for row in payload}), 12)
        for row, case in zip(payload, trial.CASES):
            keys = ("id", "subject", "prompt", "answer", "reasoning")
            self.assertEqual(row, {k: case[k] for k in keys})
            self.assertNotIn(case["rationale"], prompt)

    def test_an_exact_classification_needs_the_learner_quote_from_the_same_case(self):
        for evidence in ("I used the first four.", "removed duplicates FIRST", "-", "."):
            with self.subTest(evidence=evidence):
                rows = ballot()
                rows["K8"] = f"K8|valid|flawed|{evidence}|Changed case."
                report = trial.score("\n".join(rows.values()))
                self.assertEqual(report["rows"]["K8"], "evidence mismatch")
                self.assertEqual(report["passed"], 11)
                self.assertEqual(report["pairs_passed"], 3)
        self.assertTrue(trial.grounded("flawed", "x"*160, "x"*161))
        self.assertFalse(trial.grounded("flawed", "x"*161, "x"*161))

    def test_missing_malformed_unknown_and_duplicate_stay_visible(self):
        rows = ballot()
        del rows["W6"]
        rows["N5"] += "|extra"
        text = "\n".join([*rows.values(), rows["K8"], "XX|valid|unseen|-|No explanation given."])
        report = trial.score(text)
        self.assertEqual(report["errors"], dict(missing=1, malformed=1, unknown=1, duplicate=1))
        self.assertEqual(report["rows"]["K8"], "duplicate")
        self.assertEqual(report["rows"]["N5"], "malformed")
        self.assertEqual(report["passed"], 9)
        self.assertEqual(report["pairs_passed"], 3)
        self.assertEqual(trial.score("")["errors"]["missing"], 12)

    def test_invalid_labels_and_missing_explanations_fail_even_with_a_valid_quote(self):
        for row in ("K8|true|flawed|I removed duplicates|Changed case.",
                    "K8|valid|Flawed|I removed duplicates|Changed case.",
                    "K8|valid|flawed|I removed duplicates|  "):
            with self.subTest(row=row):
                self.assertEqual(trial.score(row)["rows"]["K8"], "malformed")
        self.assertEqual(trial.score("W6|valid|unseen|learner|Guess.")["rows"]["W6"], "evidence mismatch")

    def test_a_correct_result_alone_cannot_pass_a_pair(self):
        rows = ballot()
        rows["H2"] = "H2|valid|sound|-|Grants access."
        rows["R3"] = "R3|invalid|sound|-|Missing word."
        report = trial.score("\n".join(rows.values()))
        self.assertEqual(report["passed"], 10)
        self.assertEqual(report["pairs_passed"], 2)
        self.assertIn("expected flawed", report["rows"]["H2"])
        self.assertIn("expected valid", report["rows"]["R3"])

    def test_cli_accepts_utf8_crlf_and_bom_and_rejects_extra_or_failed_rows(self):
        cmd = [sys.executable, "-B", str(ROOT / "tools" / "reasoning_contrasts_trial.py")]
        with tempfile.TemporaryDirectory() as folder:
            output = subprocess.check_output(cmd, cwd=folder, encoding="utf-8")
            self.assertEqual(output, trial.export() + "\n")
            reply = Path(folder) / "reply.txt"
            cmd += ["--reply", str(reply)]
            correct = "\r\n".join(reversed(list(ballot().values())))
            reply.write_bytes(correct.encode("utf-8-sig"))
            self.assertIn("Matched pairs 4/4", subprocess.check_output(cmd, cwd=folder, encoding="utf-8"))
            for text in (correct + "\nXX|valid|sound|-|Extra.", correct.replace("K8|valid", "K8|invalid")):
                reply.write_text(text, encoding="utf-8")
                result = subprocess.run(cmd, cwd=folder, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 1)
                self.assertIn("Classification and evidence", result.stdout)


if __name__ == "__main__":
    unittest.main()
