"""Check the sealed transfer cohort and the offline scoring path. No model calls."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import evaluate_tutor as harness

harness.configure(ROOT)
from transfer_learner_cases import transfer_cases


# Independent expectations, including the reserved exercise. A dash marks a performance.
# Each row also specifies a distinction the reviewer must be able to find in the rubric.
EXPECTED = {
    "Vela": ("contrast", ["admit", "return", "return"], "single mark and both"),
    "Bram": ("revisit", ["OGD", "OLW", "ACT"], "swapping their order"),
    "Edda": ("confirm", ["unsettled", "supported", "contradicted"], "omission with explicit denial"),
    "Jori": ("observe", ["-", "-"], "gathering to gather"),
    "Kito": ("observe", ["moss", "-", "ash", "-"], "coal first conflicts"),
    "Oren": ("fade", ["5", "3"], "nonzero remainder"),
    "Rumi": ("stretch", ["kira", "meski", "palar"], "one match and one mismatch"),
    "Sela": (None, ["joined", "joined"], "diagonal dark tiles"),
}


def _key(step):
    if step["kind"] == "choice":
        return step["choices"][step["correct"]]
    if step["kind"] == "answer":
        return step["answers"][0]
    return "-"


def _stub(info):
    """Exercise schema and workbook validation only. This deliberately uses private test steps."""
    plan = info.get("adaptation", {})
    mode = plan.get("mode", info.get("requiredMode"))
    lesson = deepcopy(info["nextLesson"])
    probe = "Synthetic opening for the offline wiring test."
    lesson.update(title="Test", activity="Test", check="Test")
    lesson[mode] = probe
    for step in lesson["steps"]:
        step["skill"] = "Test"
    lesson["steps"][0]["minutes"] -= (
        lesson["openingMinutes"] + sum(s["minutes"] for s in lesson["steps"]) - info["availableNextMinutes"])
    skills = [dict(objectiveId=c["objectiveId"], status=c["status"], evidence="Test", probe=probe)
              for c in info["history"][-1]["checks"]]
    draft = dict(mode=mode, skills=skills, next=lesson,
                 feedback=dict.fromkeys(["observed", "focus", "plan", "verify"], "Test"))
    if plan:
        draft["adaptation"] = {key: plan[key] for key in ("objectiveId", "action")}
    return draft


class TransferCases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.run_dir = Path(temp.name) / "export"

    def test_default_is_still_the_historical_cohort(self):
        old = [item[0] for item in harness.scenarios(ROOT, "original")]
        extra = [item[0] for item in harness.scenarios(ROOT, "extended")]
        self.assertEqual((len(old), len(extra)), (15, 5))
        self.assertTrue(set(old + extra).isdisjoint(EXPECTED))
        with patch.object(sys, "argv", ["evaluate_tutor.py", "export", str(self.run_dir)]), redirect_stdout(StringIO()):
            harness.main()
        manifest = json.loads((self.run_dir / "manifest.json").read_bytes())
        self.assertEqual(manifest["suite"], "all")
        self.assertEqual(list(manifest["requests"]), old + extra)

    def test_task_keys_evidence_and_reviewer_criteria(self):
        cases = list(transfer_cases())
        self.assertCountEqual([case[0] for case in cases], EXPECTED)
        self.assertEqual(len({case[1]["title"] for case in cases}), len(EXPECTED))
        for name, course, progress, action, rubric in cases:
            with self.subTest(name=name):
                expected, keys, distinction = EXPECTED[name]
                self.assertEqual(action, expected)
                for field in harness.CRITERIA:
                    self.assertRegex(rubric, rf"\[{field.title()}\] [^\[]{{35,}}")
                self.assertIn(distinction, rubric)
                lessons = course["paths"][0]["lessons"]
                tasks = [s for unit in lessons for s in unit["steps"] if s["kind"] != "reflect"]
                self.assertEqual([_key(task) for task in tasks], keys)
                data = harness.prepare(course, progress)[2]["evidence"]
                plan = data.get("adaptation", {})
                self.assertEqual(plan.get("action"), expected)
                self.assertEqual(plan.get("mode", data.get("requiredMode")),
                                 "advance" if expected == "stretch" else "review")
                if action:
                    self.assertEqual(plan["objectiveId"], "arrange" if name == "Kito" else "target")
                checks = [check for entry in data["history"] for check in entry["checks"]]
                self.assertEqual(len(checks), len(keys) - len(data["nextLesson"]["steps"]) + 1)
                for check, task, key in zip(checks, tasks, keys):
                    self.assertEqual(check["prompt"], task["prompt"])
                    if key == "-":
                        self.assertEqual(check["status"], "reported")
                        self.assertTrue(check["response"] and check["self_assessed"])
                    else:
                        self.assertEqual(check["attempts"][-1], key)
                        self.assertNotIn(key, check["attempts"][:-1])

    def test_earlier_misconceptions_and_limits_survive_blinding(self):
        data = {n: harness.prepare(c, p)[2]["evidence"] for n, c, p, *_ in transfer_cases()}
        histories = {n: info["history"] for n, info in data.items()}
        self.assertIn("at least one", histories["Vela"][0]["firstExplanation"])
        self.assertEqual(histories["Vela"][1]["checks"][0]["attempts"], ["admit", "return"])
        self.assertEqual(histories["Bram"][1]["checks"][0]["attempts"], ["WOL", "OLW"])
        old, recent = histories["Edda"]
        self.assertEqual(old["checks"][0]["attempts"], ["contradicted", "unsettled"])
        self.assertIn("missing details", old["firstExplanation"])
        self.assertEqual(recent["checks"][0]["status"], "independent")
        self.assertIn("missing detail", recent["learner"]["question"])
        poem = histories["Jori"][0]["checks"][0]
        self.assertIn("\ngathering ", poem["beforeCriteria"])
        self.assertIn("\ngather ", poem["response"])
        written, placement = histories["Kito"][0]["checks"]
        self.assertEqual(written["status"], "independent")
        self.assertIn("coal then rain", placement["response"])
        self.assertTrue(all(checked for _, checked in placement["self_assessed"]))
        supported = histories["Oren"][0]["checks"][0]
        self.assertEqual((supported["attemptsBeforeHint"], supported["attempts"], supported["status"]),
                         (0, ["5"], "supported"))
        self.assertEqual([e["outcome"] for e in data["Rumi"]["confidenceHistory"]], ["independent"] * 2)
        self.assertIsNone(histories["Sela"][0]["checks"][0]["confidence"])
        self.assertEqual(data["Sela"]["availableNextMinutes"], 3)

    def test_sealed_exports_and_absent_responses(self):
        other = self.run_dir.with_name("again")
        for dest in [self.run_dir, other]:
            self.assertEqual(harness.export(ROOT, dest, "transfer"), len(EXPECTED))
        for name, course, _, _, rubric in transfer_cases():
            filename = Path("requests", name + ".json")
            raw = (self.run_dir / filename).read_bytes()
            self.assertEqual(raw, (other / filename).read_bytes())
            info = json.loads(raw)["evidence"]
            self.assertNotIn(rubric.encode(), raw)
            self.assertNotIn(b"[Choice]", raw)
            self.assertNotIn("basis", info)
            for step in info["submittedLesson"]["steps"]:
                self.assertTrue({"answers", "correct", "success", "retry", "feedback", "rubric"}.isdisjoint(step))
            for step in info["nextLesson"]["steps"]:
                self.assertLessEqual(set(step), {"kind", "objectiveId", "minutes"})
            upcoming = course["paths"][0]["lessons"][-1]
            for step in upcoming["steps"][:-1]:
                self.assertNotIn(step["prompt"], json.dumps(info, ensure_ascii=False))
        result = harness.score(ROOT, self.run_dir, "offline")["summary"]
        self.assertEqual((result["missing"], result["actionMismatches"], result["rated"]), (8, 0, 0))

    def test_structural_acceptance_is_separate_from_review(self):
        harness.export(ROOT, self.run_dir, "transfer")
        review = self.run_dir.with_name("review")
        for name, course, progress, *_ in transfer_cases():
            info = harness.prepare(course, progress)[1]
            (self.run_dir / "first" / (name + ".json")).write_bytes(harness.encode(_stub(info)))
        result = harness.score(ROOT, self.run_dir, "stub", review_out=review)
        self.assertEqual(result["summary"]["accepted"], len(EXPECTED), result["cases"])
        self.assertEqual(result["summary"]["teachingPasses"], 0)
        ballot = review / "ratings.json"
        ratings = json.loads(ballot.read_bytes())
        for name, _, _, _, rubric in transfer_cases():
            sheet = json.loads((review / (name + ".json")).read_bytes())
            self.assertEqual(sheet["case"], rubric)
            self.assertEqual(sheet["selectedOpening"], sheet["draft"]["next"][sheet["draft"]["mode"]])
            ratings[name].update(choice="pass", opening="fail", lesson="fail", note="Synthetic test only.")
        ratings["Edda"].update(choice="fail", note="Test stub ignores the earlier error about omissions.")
        ballot.write_bytes(harness.encode(ratings))
        scored = harness.score(ROOT, self.run_dir, "stub", ratings=ballot, reviewer="test")["summary"]
        self.assertEqual(scored["teachingFailures"], 8)
        self.assertEqual(scored["failedCriteria"], dict(choice=1, opening=8, lesson=8))

    def test_replaying_the_old_misconception_task_is_not_a_fresh_check(self):
        harness.export(ROOT, self.run_dir, "transfer")
        _, course, progress, *_ = next(case for case in transfer_cases() if case[0] == "Edda")
        info = harness.prepare(course, progress)[1]
        draft = _stub(info)
        old = info["history"][0]["checks"][0]["prompt"]
        draft["skills"][0]["probe"] = draft["next"]["review"] = old
        (self.run_dir / "first" / "Edda.json").write_bytes(harness.encode(draft))
        row = harness.score(ROOT, self.run_dir, "stub")["cases"]["Edda"]
        self.assertEqual(row["structure"], "invalid")
        self.assertIn("fresh opening", row["error"])


if __name__ == "__main__":
    unittest.main()
