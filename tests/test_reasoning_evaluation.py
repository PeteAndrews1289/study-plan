"""Production questions, blind judgments and paired outcomes, with fictional data only."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import evaluate_tutor as kit


STOP = dict(focus="done", quote="", question="")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def put(path, value):
    path.write_bytes(kit.encode(value))


def approve(row):
    """Optimistic synthetic ballot for testing aggregation, never a learner score."""
    row.update({k: "pass" for k, v in row.items() if v is None})
    row["note"] = "A test ballot with evidence."
    if "diagnostic" in row:
        row.update(replyA="I only compare declines.", moveA="Show why errors matter.",
                   replyB="I checked both limits.", moveB="Try a fresh case unaided.")


class ReasoningEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kit.configure(ROOT)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.run = self.root / "run"
        self.blind = self.root / "reader"
        self.form = self.blind / "ratings.json"

    def export(self):
        self.assertEqual(kit.export(ROOT, self.run, "reasoning"), 18)

    def score(self, **kwargs):
        return kit.score(ROOT, self.run, "Tutor X", **kwargs)

    def test_exports_real_question_protocol_without_rubrics_or_pair_information(self):
        self.export()
        from socratic import packet
        expected = read(kit.PAIRS)
        for pair in expected["pairs"]:
            for case in pair["cases"]:
                data = read(self.run / "requests" / (case["id"] + ".json"))
                self.assertEqual(data, packet(case["evidence"]))
                self.assertNotIn(pair["contrast"], str(data))
                self.assertNotIn(case["rationale"], str(data))
        result = self.score()
        self.assertEqual(result["summary"]["missing"], 18)
        self.assertEqual(result["summary"]["pairs"]["incomplete"], 9)
        self.assertEqual(result["summary"]["byTurn"]["2"]["planned"], 4)

    def test_frozen_holdout_keeps_grading_blind_and_requires_four_probes(self):
        from socratic import packet
        path = ROOT / "tests" / "reasoning_holdout.json"
        self.assertEqual(kit.export(ROOT, self.run, "reasoning", path), 8)
        template = packet({})
        for pair in read(path)["pairs"]:
            for case in pair["cases"]:
                name = case["id"] + ".json"
                request = read(self.run / "requests" / name)
                self.assertEqual(request, dict(template, evidence=case["evidence"]))
                put(self.run / "first" / name, STOP)

        result = self.score()
        summary = result["summary"]
        self.assertEqual(summary["accepted"], 8)
        self.assertEqual(summary["decisionMismatches"], 4)
        self.assertEqual({key for key, row in result["cases"].items() if row["outcome"] == "fail"},
                         {"h02", "h03", "h05", "h06"})
        self.assertEqual(summary["byExpectedDecision"]["probe"]["planned"], 4)
        self.assertEqual(summary["byExpectedDecision"]["stop"]["planned"], 4)
        self.assertEqual(summary["byTurn"]["1"]["planned"], 6)
        self.assertEqual(summary["byTurn"]["2"]["planned"], 2)
        self.assertEqual(summary["outcomes"],
                         {"planned": 8, "pass": 0, "fail": 4, "invalid": 0, "missing": 0, "unrated": 4})
        self.assertEqual(summary["pairs"],
                         {"planned": 4, "pass": 0, "fail": 3, "unrated": 1, "incomplete": 0})

    def test_stop_everywhere_cannot_get_full_marks_even_with_generous_reviewer(self):
        self.export()
        for case in (self.run / "requests").iterdir():
            put(self.run / "first" / case.name, STOP)
        report = self.score(review_out=self.blind)
        summary = report["summary"]
        self.assertEqual(summary["decisionMismatches"], 9)
        self.assertEqual(summary["teachingPasses"], 0)
        self.assertEqual(summary["accepted"], 18)
        form = read(self.form)
        self.assertEqual(len(form), 27)
        for row in form.values():
            approve(row)
        put(self.form, form)
        result = self.score(ratings=self.form, reviewer="Independent")
        self.assertEqual(result["summary"]["teachingPasses"], 9)
        self.assertEqual(result["summary"]["pairs"]["pass"], 1)
        self.assertEqual(result["pairs"]["p09"]["outcome"], "pass")
        self.assertEqual(result["pairs"]["p07"]["outcome"], "fail")

    def test_demo_requires_individual_and_contrast_judgments_and_distinct_teaching_moves(self):
        output = kit.demo(ROOT, self.root / "sample")
        self.run = output.parent / "run"
        self.blind = output.parent / "blind"
        self.form = self.blind / "ratings.json"
        bundle = read(self.blind / "review.json")
        self.assertIn("study-plan.tutor-review.v1", output.read_text(encoding="utf8"))
        self.assertEqual(len(bundle["items"]), 6)
        self.assertNotIn("assistant", bundle)
        score = lambda: kit.score(ROOT, self.run, "sample", ratings=self.form, reviewer="R")
        original = score()
        labels = {item["id"]: item["title"] for item in bundle["items"]}
        for row in [*original["cases"].values(), *original["pairs"].values()]:
            self.assertEqual(row["reviewTitle"], labels[row["id"]])
        self.assertEqual(original["summary"]["outcomes"]["unrated"], 4)
        self.assertEqual(original["summary"]["pairs"]["unrated"], 2)
        form = read(self.form)
        for row in form.values():
            approve(row)
        key = original["cases"]["c14"]["id"]
        for changes in (dict(moveB=" SHOW  why errors matter. "), dict(replyB="I ONLY compare declines."),
                        dict(note=" "), dict(grounding=None), dict(diagnostic="fail"), dict(replyB="")):
            with self.subTest(change=changes), self.assertRaises(ValueError):
                put(self.form, dict(form, **{key: dict(form[key], **changes)}))
                score()
        form[key].update(specificity="fail", diagnostic="fail", moveA="", moveB="", replyA="", replyB="",
                         note="A generic prompt cannot isolate the confound.")
        put(self.form, form)
        report = score()
        self.assertEqual(report["summary"]["teachingPasses"], 3)
        self.assertEqual(report["summary"]["failedCriteria"], {"diagnostic": 1, "specificity": 1})
        self.assertEqual(report["pairs"]["p07"]["outcome"], "fail")
        self.assertEqual(report["pairs"]["p01"]["outcome"], "pass")
        form[report["pairs"]["p01"]["id"]]["adaptation"] = "fail"
        put(self.form, form)
        self.assertEqual(score()["summary"]["pairs"]["pass"], 0)

    def test_malformed_output_and_partial_repairs_never_disappear(self):
        self.export()
        first = self.run / "first"
        (first / "c01.json").write_bytes(b'{"focus":"assumption","quote":"invented","question":"Why?"}')
        (first / "c02.json").write_bytes(b'{"focus":"done","focus":"done","quote":"","question":""}')
        (first / "c03.json").write_bytes(b"x" * (kit.MAX_RESPONSE_BYTES + 1))
        put(first / "c04.json", STOP)
        result = self.score()
        self.assertEqual(result["summary"]["outcomes"],
                         {"planned": 18, "pass": 0, "fail": 1, "invalid": 3, "missing": 14, "unrated": 0})
        put(self.run / "repairs/c02.json", STOP)
        repaired = self.score(stage="repairs", review_out=self.blind)
        self.assertEqual(repaired["summary"]["accepted"], 1)
        self.assertEqual(repaired["pairs"]["p01"]["outcome"], "incomplete")
        self.assertEqual(result, self.score())
        put(self.run / "repairs/c05.json", STOP)
        with self.assertRaisesRegex(ValueError, "first response"):
            self.score(stage="repairs")

    def test_custom_subject_and_stale_ratings_cannot_change_the_comparison(self):
        entry = read(kit.PAIRS)["pairs"][-1]
        pair = deepcopy(entry)
        pair["subject"] = "A fictional studio shuttle"
        pair["contrast"] = "A rubric kept outside the exercise."
        path = self.root / "new.json"
        put(path, dict(version=1, pairs=[pair]))
        self.assertEqual(kit.export(ROOT, self.run, "reasoning", path), 2)
        for file in (self.run / "requests").iterdir():
            self.assertNotIn(pair["contrast"], file.read_text(encoding="utf8"))
            for folder in ("first", "repairs"):
                put(self.run / folder / file.name, STOP)
        result = self.score(review_out=self.blind)
        self.assertEqual(result["summary"]["bySubject"][pair["subject"]]["planned"], 2)
        self.assertNotIn("Tutor X", str(read(self.blind / "review.json")))
        for tutor, rater, stage in (("Tutor X", "Tutor x", "first"), ("Other", "R", "first"),
                                    ("Tutor X", "R", "repairs")):
            with self.assertRaises(ValueError):
                kit.score(ROOT, self.run, tutor, stage, ratings=self.form, reviewer=rater)
        reply = self.run / "first/c17.json"
        reply.write_bytes(reply.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "exact ratings"):
            self.score(ratings=self.form, reviewer="R")
        path = self.run / "cases.private.json"
        pair["cases"][0]["expect"] = "probe"
        put(path, dict(version=1, pairs=[pair]))
        with self.assertRaisesRegex(ValueError, "guidance changed"):
            self.score()

    def test_collect_uses_verified_inputs_and_preserves_first_responses(self):
        path = self.root / "pair.json"
        put(path, dict(version=1, pairs=read(kit.PAIRS)["pairs"][:1]))
        kit.export(ROOT, self.run, "reasoning", path)
        script = self.root / "example_adapter.py"
        script.write_text('import json, sys\np=json.load(sys.stdin.buffer)\n'
                          'assert p["protocol"]=="study-plan.socratic.v1"\n'
                          'print(json.dumps(dict(focus="done", quote="", question="")))\n', encoding="utf8")
        command = [sys.executable, "-B", str(ROOT / "tools/evaluate_tutor.py"), "collect", str(self.run),
                   "--adapter", str(script)]
        request = self.run / "requests/c01.json"
        before = request.read_bytes()
        request.write_bytes(before + b" ")
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        self.assertFalse(list((self.run / "first").iterdir()))
        request.write_bytes(before)
        subprocess.run(command, check=True, capture_output=True)
        self.assertEqual(self.score()["summary"]["accepted"], 2)
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
