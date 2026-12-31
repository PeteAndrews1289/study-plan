"""Offline evaluation integrity checks. These tests never contact a tutor."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import evaluate_tutor as kit


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def keys(data):
    if isinstance(data, dict):
        yield from data
        for child in data.values():
            yield from keys(child)
    if isinstance(data, list):
        for child in data:
            yield from keys(child)


def structural_stub(info):
    """Deliberately terse contract test data, never used for measuring a tutor."""
    observation = info.get("adaptation", {})
    probe = "Can you try a fresh example?"
    key = observation.get("objectiveId", info["objectives"][0]["id"])
    status = next(s["status"] for s in info["history"][-1]["checks"] if s["objectiveId"] == key)
    result = dict(mode="review", feedback=dict(observed="Observed", focus="Focus", plan="Plan", verify="Verify"),
                  skills=[dict(objectiveId=key, status=status, evidence="Example", probe=probe)])
    if "nextLesson" in info:
        if observation:
            result["adaptation"] = dict(action=observation["action"], objectiveId=key)
        if "teachingPlan" in info:
            result["teaching"] = dict(method=info["teachingPlan"]["method"], objectiveId=key)
        steps = []
        for index, current in enumerate(info["nextLesson"]["steps"], 1):
            if current.get("claimIds") or "teaching" in current:
                steps.append(dict(kind="keep", stepNumber=index, minutes=current["minutes"]))
            else:
                step = dict(title="Prompt", prompt="Try", label="Try", skill="Exercise",
                            kind=current["kind"], minutes=current["minutes"])
                if current["kind"] == "answer":
                    step.update(objectiveId=current["objectiveId"], answers=["A"], hint="Hint", success="Yes", retry="No")
                elif current["kind"] == "practice":
                    step.update(objectiveId=current["objectiveId"], criteria=["Point"], hint="Hint")
                else:
                    step["rubric"] = "Explain"
                steps.append(step)
        result["next"] = dict(title="New", activity="Example", check="Test", openingMinutes=1,
                              review=probe, advance="Extend", steps=steps)
    return result


class EvaluationKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kit.configure(ROOT)
        cls.original = read(ROOT / "tests/fixtures/first_drafts.json")

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.run_dir = Path(folder.name) / "run"

    def test_fresh_guidance_on_the_earlier_misses_and_shortfall(self):
        expected = {
            "Cleo": "Only the learner can tell you which method",
            "June": "Use the most recent relevant attempt",
            "Tali": "including skills.evidence",
            "Pavi": "Make errors in order or omission detectable",
            "Mo": "place a short cue in the opening",
            "Remy": "Ask a direct question about which optional work to defer",
        }
        for name, course, progress, _, _ in kit.scenarios(ROOT, "all"):
            if name in expected:
                _, _, packet = kit.prepare(course, progress)
                guidance = " ".join(packet["instructions"].split())
                self.assertIn(expected.pop(name), guidance, name)
                if name == "Pavi":
                    self.assertIn("Compare the main check with every solved case", guidance)
                    self.assertIn("Reversing a solved example or concatenating two solved answers", guidance)
        self.assertFalse(expected)

    def test_real_contract_without_prepared_solutions_or_evaluator_notes(self):
        rows = list(kit.scenarios(ROOT, "all"))
        self.assertEqual(len(rows), 20)
        self.assertEqual({name for name, *_ in rows[:15]}, set(self.original))
        for name, course, state, expected, reason in rows:
            with self.subTest(name=name):
                original = deepcopy((course, state))
                _, info, packet = kit.prepare(course, state)
                self.assertEqual(original, (course, state))
                self.assertEqual(info.get("adaptation", {}).get("action"), expected)
                live = kit.request(info)
                self.assertEqual(packet.keys(), live.keys())
                for field in ("instructions", "protocol", "responseSchema"):
                    self.assertEqual(packet[field], live[field])
                self.assertNotIn(reason, kit.encode(packet).decode("utf8"))
                visible = packet["evidence"]
                self.assertEqual(visible["history"], info["history"])
                hidden = {"answers", "correct", "success", "retry", "rubric", "feedback", "recallChecks", "basis"}
                self.assertFalse(hidden.intersection(keys(visible)))
                self.assertTrue(all(len(unit["session"]) == 3 for unit in visible["upcoming"]))
                self.assertNotIn("prompt", keys(visible.get("nextLesson")))
                seen = {s["prompt"] for s in info["submittedLesson"]["steps"]}
                for unit in course["paths"][0]["lessons"][info["number"]:]:
                    for task in unit["steps"]:
                        if task["prompt"] not in seen:  # Generic reflections and choice prompts repeat.
                            self.assertNotIn(task["prompt"], json.dumps(visible, ensure_ascii=False))

    def test_separate_lesson_check_uses_real_evidence_and_hides_the_marking_guide(self):
        names = {name for suite in ("all", "transfer") for name, *_ in kit.scenarios(ROOT, suite)}
        self.assertEqual(kit.export(ROOT, self.run_dir, "lesson-check"), 4)
        topics = set()
        for name, course, progress, expected, rationale in kit.scenarios(ROOT, "lesson-check"):
            with self.subTest(name=name):
                self.assertNotIn(name, names)
                _, info, packet = kit.prepare(course, progress)
                topics.add(packet["evidence"]["course"])
                self.assertEqual(info.get("adaptation", {}).get("action"), expected)
                saved = read(self.run_dir / "requests" / (name + ".json"))
                self.assertEqual(saved, packet)
                self.assertNotIn(rationale, json.dumps(saved, ensure_ascii=False))
                self.assertFalse({"correct", "answers", "rubric", "feedback"} & set(keys(saved["evidence"])))
                self.assertNotIn("prompt", keys(saved["evidence"]["nextLesson"]))
        self.assertEqual(len(topics), 4)

    def test_extended_evidence_and_real_opening(self):
        inspected = {}
        for name, course, progress, _, _ in kit.scenarios(ROOT, "extended"):
            page, info, packet = kit.prepare(course, progress)
            draft = structural_stub(info)
            opening = kit.inspect(page, info, progress, kit.encode(draft))
            if name == "Sai":
                self.assertIn("pier shots", opening)
                self.assertNotIn(opening, str(packet["evidence"]))
            elif name == "Remy":
                self.assertIsNone(opening)
            else:
                self.assertEqual(opening, draft["next"]["review"])
            inspected[name] = packet["evidence"]
        flags = inspected["Pavi"]["history"][0]["checks"]
        self.assertEqual([(x["objectiveId"], x["status"]) for x in flags],
                         [("read", "independent"), ("call", "reported")])
        board = inspected["Quinn"]["history"][0]["checks"]
        self.assertTrue(board[0]["ungraded"])
        self.assertEqual(board[1]["claimIds"], [])
        self.assertIn("replan", inspected["Remy"])
        self.assertNotIn("nextLesson", inspected["Remy"])
        self.assertEqual(inspected["Remy"]["availableNextMinutes"], 2)
        self.assertEqual(inspected["Remy"]["schedule"]["shortfall"], 3)
        visual = inspected["Sai"]["teachingHistory"][0]
        self.assertEqual(visual["outcome"], "independent")
        self.assertEqual(visual["delayed"], dict(lesson=2, gapDays=7, outcome="miss"))
        self.assertIn("leave the old", inspected["Tali"]["history"][-1]["learner"]["question"])

    def test_historical_regressions_are_reminders_separate_from_acceptance(self):
        kit.export(ROOT, self.run_dir, "original")
        for name, draft in self.original.items():
            (self.run_dir / "first" / f"{name}.json").write_bytes(kit.encode(draft))
        blind = self.run_dir / "blind"
        result = kit.score(ROOT, self.run_dir, "Hidden tutor", review_out=blind)
        counts = result["summary"]
        self.assertEqual((counts["accepted"], counts["rated"], counts["awaitingRating"]), (15, 0, 15))
        reminders = {k: row["flags"] for k, row in result["cases"].items() if row["flags"]}
        self.assertEqual(reminders, {"Cleo": ["unsupported-method"], "June": ["stale-label"]})
        sheet = read(blind / "June.json")
        self.assertNotIn("Hidden tutor", str(sheet))
        self.assertFalse({"flags", "round", "rating", "assistant"}.intersection(sheet))
        self.assertEqual(sheet["selectedOpening"], self.original["June"]["next"]["review"])
        for name, field, wording in (
                ("Cleo", "observed", "After a hint you changed 360 g to 180 g. How did you do it?"),
                ("June", "plan", "You found the subject on your own. Try a fresh sentence.")):
            draft = deepcopy(self.original[name])
            draft["feedback"][field] = wording
            self.assertEqual(kit.flags(name, draft), [])

    def test_missing_invalid_and_repaired_submissions(self):
        kit.export(ROOT, self.run_dir, "original")
        first = self.run_dir / "first"
        (first / "Cleo.json").write_text("not JSON", encoding="utf8")
        draft = deepcopy(self.original["June"])
        draft["next"]["steps"][0]["minutes"] = 100
        (first / "June.json").write_bytes(kit.encode(draft))
        (first / "Ada.json").write_bytes(b'{"mode":"review","mode":"advance"}')
        counts = kit.score(ROOT, self.run_dir, "test")["summary"]
        self.assertEqual((counts["invalid"], counts["missing"], counts["rated"]), (3, 12, 0))
        (self.run_dir / "repairs" / "Cleo.json").write_bytes(kit.encode(self.original["Cleo"]))
        result = kit.score(ROOT, self.run_dir, "test", stage="repairs")
        self.assertEqual(result["summary"]["accepted"], 1)
        self.assertEqual((first / "Cleo.json").read_bytes(), b"not JSON")
        (self.run_dir / "repairs" / "Ben.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "first response"):
            kit.score(ROOT, self.run_dir, "test", stage="repairs")

    def test_independent_ratings_bind_to_exact_round_and_draft(self):
        kit.export(ROOT, self.run_dir, "original")
        raw = kit.encode(self.original["Cleo"])
        for folder in ("first", "repairs"):
            (self.run_dir / folder / "Cleo.json").write_bytes(raw)
        blind = self.run_dir / "blind"
        kit.score(ROOT, self.run_dir, "A", review_out=blind)
        path = blind / "ratings.json"
        form = read(path)
        form["Cleo"].update(choice="pass", opening="pass", lesson="fail")
        path.write_bytes(kit.encode(form))
        with self.assertRaisesRegex(ValueError, "Give evidence"):
            kit.score(ROOT, self.run_dir, "A", ratings=path, reviewer="B")
        form["Cleo"]["note"] = "The tutor attributes a method the learner did not report."
        path.write_bytes(kit.encode(form))
        counts = kit.score(ROOT, self.run_dir, "A", ratings=path, reviewer="B")["summary"]
        self.assertEqual((counts["rated"], counts["teachingPasses"], counts["teachingFailures"]), (1, 0, 1))
        self.assertEqual(counts["failedCriteria"], dict(choice=0, opening=0, lesson=1))
        with self.assertRaisesRegex(ValueError, "exact request"):
            kit.score(ROOT, self.run_dir, "A", stage="repairs", ratings=path, reviewer="B")
        (self.run_dir / "first" / "Cleo.json").write_bytes(raw + b" ")
        with self.assertRaisesRegex(ValueError, "exact request"):
            kit.score(ROOT, self.run_dir, "A", ratings=path, reviewer="B")

    def test_request_integrity_and_no_overwriting(self):
        kit.export(ROOT, self.run_dir, "extended")
        with self.assertRaisesRegex(ValueError, "new evaluation directory"):
            kit.export(ROOT, self.run_dir, "extended")
        (self.run_dir / "requests/Pavi.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "request changed"):
            kit.score(ROOT, self.run_dir, "A")


if __name__ == "__main__":
    unittest.main()
