"""Exercise the study plan time checker through its command line."""

import subprocess
import sys
import unittest
from pathlib import Path


SCRIPT = (Path(__file__).resolve().parents[1]
          / ".agents/skills/study-plan/scripts/check_time.py")


class CheckTimeTests(unittest.TestCase):
    def run_cli(self, arguments, expected_status=0):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *arguments.split()],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, expected_status, result.stdout + result.stderr)
        return result

    def test_unused_slot_and_slack_with_no_binding_cap(self):
        for cap in ("", " --total 60"):
            with self.subTest(cap=cap):
                result = self.run_cli("--slots 10 15 20 --blocks 3+7 0 5+10" + cap)
                self.assertIn("Slot 2 | 0/15", result.stdout)
                self.assertIn("Total | 25/45", result.stdout)
                self.assertIn("20 usable min unallocated", result.stdout)

    def test_spare_time_elsewhere_cannot_cover_slot_overrun(self):
        result = self.run_cli("--slots 10 40 --blocks 5+8 12 --total 30", 1)
        self.assertIn("Slot 1 exceeds availability by 3 min", result.stderr)
        self.assertNotIn("exceeds usable total", result.stderr)

    def test_revised_remaining_limit_with_unchanged_windows(self):
        plan = "--slots 10 40 --blocks 3+5+2 15+18 --total "
        exact = self.run_cli(plan + "43")
        self.assertIn("Total | 43/43", exact.stdout)
        self.assertIn("50 min in listed slots", exact.stdout)
        reduced = self.run_cli(plan + "38", 1)
        self.assertIn("exceeds usable total by 5 min", reduced.stderr)
        self.assertNotIn("exceeds availability", reduced.stderr)

    def test_zero_remaining_minutes(self):
        self.assertIn("Total | 0/0", self.run_cli("--slots 20 --blocks 0 --total 0").stdout)
        result = self.run_cli("--slots 20 --blocks 1 --total 0", 1)
        self.assertIn("exceeds usable total by 1 min", result.stderr)

    def test_invalid_inputs_are_usage_errors(self):
        for arguments in (
            "--slots 10 20 --blocks 5",
            "--slots 10 --blocks 5 5",
            "--slots -10 --blocks 5",
            "--slots 10 --blocks 2.5",
            "--slots 10 --blocks 3++2",
            "--slots 10 --blocks 0+5",
            "--slots 10 --blocks 5 --total -1",
        ):
            with self.subTest(arguments=arguments):
                self.run_cli(arguments, 2)
