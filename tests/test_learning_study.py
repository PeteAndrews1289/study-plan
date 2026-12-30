"""Synthetic equal-time comparison and publication safeguards. No learner data."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import learning_study as study


class LearningStudyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve() / "private study"
        self.sheet = self.folder / "scoring.private.json"

    def cmd(self, name, *args, error=None):
        out, err = io.StringIO(), io.StringIO()
        argv = [name, str(self.folder)] + list(map(str, args))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            if error:
                with self.assertRaises(SystemExit):
                    study.main(argv)
                self.assertIn(error, err.getvalue())
                self.assertEqual(out.getvalue(), "")
            else:
                study.main(argv)
        return out.getvalue().strip()

    def save(self, path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def demo(self):
        self.cmd("init", "--demo")
        return study.load(self.folder)

    def test_validate_is_read_only_and_pinpoints_a_mistake_without_printing_private_values(self):
        self.demo()
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        self.assertEqual(self.cmd("validate"), "Protocol and session records are valid.")
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, before)
        session = self.folder / "session-000004.private.json"
        person = study.read(session)
        person["sessions"][1]["week"]["practiced"] = "private-sentinel"
        self.save(session, person)
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            study.main(["validate", str(self.folder)])
        self.assertIn(session.name + " · assignment 2 · week", err.getvalue())
        self.assertIn("intervening practice", err.getvalue())
        self.assertNotIn("private-sentinel", err.getvalue())
        self.assertNotIn(str(self.folder), err.getvalue())
        self.assertFalse(self.sheet.exists())

    def test_rehearsal_covers_the_entire_workflow(self):
        self.demo()
        self.cmd("blind", self.sheet)
        sheet = study.read(self.sheet)
        self.assertTrue(sheet["fictional"])
        self.assertEqual(len(sheet["items"]), 14)  # 16 slots, one assisted and one absent.
        for item in sheet["items"]:
            self.assertEqual(set(item), {"code", "prompt", "answer", "points"})
            item["points"] = 1 if "9 km" in item["prompt"] else 2
        self.save(self.sheet, sheet)
        report = json.loads(self.cmd("report", self.sheet, "--scope", "internal"))
        self.assertTrue(report["fictional"])
        self.assertEqual(report["participants"], 4)
        self.assertEqual(report["immediate"]["paired"]["studyMinusPlain"], {"n": 2, "mean": 0.0})
        self.assertEqual(report["week"]["paired"]["plain"], {"n": 2, "mean": 1.5})
        self.assertEqual(report["week"]["weekMinusImmediate"]["plain"]["n"], 1)
        for phase, metric in (("immediate", "assisted"), ("immediate", "overTime"), ("week", "missing")):
            self.assertEqual(sum(report[phase][arm][metric] for arm in study.ARMS), 1)
        self.cmd("report", self.sheet, "--scope", "public", error="Fictional")
        self.cmd("enroll", "--baseline", "new", "--consented", error="rehearsal")
        self.cmd("blind", self.sheet, error="Existing files")
        self.assertEqual(study.read(self.sheet), sheet)

    def test_balanced_task_and_planner_order_in_every_block(self):
        plan = study.protocol(False)
        for block in range(5):
            assignments = [study.order(plan, 4 * block + slot) for slot in range(1, 5)]
            self.assertEqual(len({a[0] for a in assignments}), 4)
            for pair in assignments:
                self.assertEqual({a[0] for a in pair}, set(study.ARMS))
                self.assertEqual({a[1] for a in pair}, set("AB"))

    def test_timer_caps_each_stage_without_limiting_their_combined_minutes(self):
        self.cmd("init")
        path = self.folder / study.PLAN
        plan = dict(study.read(path), model="Example", build="Example",
                    immediateMinutes=2880, checkMinutes=1440, weekMinutes=1440)
        for changes in (dict(immediateMinutes=2881), dict(checkMinutes=1441), dict(weekMinutes=1441)):
            with self.subTest(changes=changes):
                self.save(path, dict(plan, **changes))
                self.cmd("validate", error="1,440")
                self.cmd("enroll", "--consented", "--baseline", "new", error="1,440")
                self.assertEqual(list(self.folder.iterdir()), [path])
        self.save(path, plan)
        self.cmd("validate")
        self.assertEqual(self.cmd("enroll", "--consented", "--baseline", "new"), "session-000001.private.json")

    def test_older_protocol_can_still_be_scored_with_its_original_limits(self):
        # Reconstruct a fictional study from before the per-stage timer check.
        plan, people = self.demo()
        plan["weekMinutes"] = 1441
        self.save(self.folder / study.PLAN, plan)
        for slot, person in people.items():
            person["protocol"] = study.stamp(plan, slot)
            self.save(self.folder / f"session-{slot:06d}.private.json", person)
        before = {p: p.read_bytes() for p in self.folder.iterdir()}
        self.cmd("blind", self.sheet)
        sheet = study.read(self.sheet)
        for item in sheet["items"]:
            item["points"] = 1
        self.save(self.sheet, sheet)
        result = json.loads(self.cmd("report", self.sheet, "--scope", "internal"))
        self.assertEqual(result["week"]["limitMinutes"], 1441)
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_scorer_text_length_excludes_outer_whitespace_and_counts_code_points(self):
        answer = "\x85 \n" + "🌱" * 5000 + "\u2003\t"
        self.assertTrue(study.text(answer))
        for bad in ("\x85\u2003", "🌱" * 5001, "\ud800"):
            with self.subTest(length=len(bad)):
                self.assertFalse(study.text(bad))
        plan, people = self.demo()
        people[1]["sessions"][0]["immediate"]["answer"] = answer
        sheet, _ = study.packet(plan, people, "f" * 32)
        self.assertIn(answer, [row["answer"] for row in sheet["items"]])

    def test_consent_precedes_enrollment_and_public_permission_defaults_off(self):
        self.cmd("init")
        group = ("--baseline", "new")
        self.cmd("enroll", *group, "--consented", error="Complete the model")
        path = self.folder / study.PLAN
        plan = study.read(path)
        plan.update(model="fictional test", build="practice")
        self.save(path, plan)
        self.cmd("enroll", *group, error="--consented")
        self.assertEqual(study.load(self.folder)[1], {})
        filename = self.cmd("enroll", *group, "--consented")
        person = study.read(self.folder / filename)
        self.assertFalse(person["publishAggregate"])
        self.assertEqual(person["sessions"][0]["immediate"], study.blank("immediate"))
        person["consent"] = False
        self.save(self.folder / filename, person)
        self.cmd("blind", self.sheet, error="withdrawn")
        self.assertFalse(self.sheet.exists())

    def test_freeze_assignments_reject_extra_fields_and_invalid_measurements(self):
        plan, people = self.demo()
        path = self.folder / "session-000001.private.json"
        for field, value in (("seconds", True), ("firstAttemptSeconds", 2400), ("hints", -1),
                             ("helped", 0), ("answer", " "), ("participantName", "Nobody")):
            person = copy.deepcopy(people[1])
            person["sessions"][0]["immediate"][field] = value
            self.save(path, person)
            with self.assertRaises(ValueError):
                study.load(self.folder)
        invalid = copy.deepcopy(people[1])
        invalid["sessions"].reverse()
        self.save(path, invalid)
        self.cmd("blind", self.sheet, error="assigned order")
        self.save(path, people[1])
        plan["model"] = "Changed"
        self.save(self.folder / study.PLAN, plan)
        self.cmd("blind", self.sheet, error="Protocol changed")
        plan["tasks"]["A"]["week"] = plan["tasks"]["B"]["week"]
        self.save(self.folder / study.PLAN, plan)
        self.cmd("blind", self.sheet, error="different check")

    def test_scorer_sees_only_rubric_redacted_responses_and_fresh_codes(self):
        plan, people = self.demo()
        first, key = study.packet(plan, people, "1" * 32)
        other, key2 = study.packet(plan, people, "2" * 32)
        self.assertFalse(set(key) & set(key2))
        self.assertEqual(set(first), {"batch", "rubric", "items", "fictional"})
        for private in ("baseline", "planner", "session-", "seed", "firstAttemptSeconds", "Example model"):
            self.assertNotIn(private, json.dumps(first))
        for item in first["items"]:
            item["points"] = 0
        first["items"][0]["points"] = "skip"
        self.assertIsNone(study.scores(plan, people, first)[key[first["items"][0]["code"]]])
        for field, value in (("points", None), ("points", -1), ("points", 3), ("points", False),
                             ("answer", "tampered"), ("prompt", "tampered"), ("code", "invented")):
            bad = copy.deepcopy(first)
            bad["items"][0][field] = value
            with self.assertRaises(ValueError):
                study.scores(plan, people, bad)
        people[1]["sessions"][0]["immediate"]["hints"] += 1
        with self.assertRaisesRegex(ValueError, "Stale"):
            study.scores(plan, people, first)

    def dataset(self, size=12):
        # Simulate the field workflow with entirely made-up observations.
        plan, demo = self.demo()
        plan["fictional"] = False
        people = {slot: copy.deepcopy(demo[1]) for slot in range(1, size + 1)}
        for slot, person in people.items():
            person["baseline"] = "new" if slot % 2 else "some"
            person["publishAggregate"] = True
        ratings = {(slot, arm, phase): int(arm == "plain")
                   for slot in people for arm in study.ARMS for phase in study.PHASES}
        return plan, people, ratings

    def test_match_same_people_and_show_unfavorable_and_missing_scores(self):
        plan, people, ratings = self.dataset()
        people[1]["sessions"][0]["week"].update(gapHours=193)
        people[2]["sessions"][1]["week"].update(practiced=True)
        people[3]["sessions"][0]["week"].update(practiced=None)
        people[4]["sessions"][0]["week"].update(seconds=301)
        people[5]["sessions"][0]["week"].update(answer=None, helped=None)
        people[6]["sessions"][1].update(sameSetup=False)
        ratings[7, "plain", "week"] = None
        people[8]["sessions"][1]["week"] = study.blank("week")
        people[9]["sessions"][1]["week"].update(helped=True)
        for slot, gap in ((10, 144), (11, 192)):
            people[slot]["sessions"][1]["week"].update(gapHours=gap)
        result = study.report(plan, people, ratings, False)
        self.assertEqual(result["week"]["paired"]["studyMinusPlain"], {"n": 3, "mean": -1.0})
        self.assertEqual(result["week"]["plain"]["incomplete"], 1)
        self.assertEqual(result["week"]["plain"]["unscored"], 1)
        self.assertEqual(result["week"]["study_plan"]["missing"], 1)
        self.assertIn("byBaseline", result["immediate"])
        self.assertNotIn("byBaseline", result["week"])

    def test_current_permission_only_no_text_or_small_groups_in_public_draft(self):
        plan, people, ratings = self.dataset()
        people[1]["sessions"][0]["week"] = study.blank("week")
        people[2]["publishAggregate"] = False
        people[2]["sessions"][0]["immediate"].update(seconds=10000)
        result = study.report(plan, people, ratings, True)
        self.assertEqual(result["participants"], 11)
        self.assertEqual(result["immediate"]["paired"]["plain"]["n"], 11)
        self.assertNotIn("plain", result["week"])
        self.assertIsNone(result["week"]["paired"]["studyMinusPlain"]["mean"])
        self.assertNotIn("byBaseline", result["immediate"])
        for private in ("Example model", "$2", "Unit rates", "answer", "seed", "session-", "baseline"):
            self.assertNotIn(private, json.dumps(result))
        for slot in range(1, 9):
            people[slot]["publishAggregate"] = False
        with self.assertRaisesRegex(ValueError, "Too few"):
            study.report(plan, people, ratings, True)

    def test_checkout_and_duplicate_consent_fields_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            study.outside(ROOT / "x.private.json")
        self.demo()
        self.sheet.write_text('{"publishAggregate":false,"publishAggregate":true}', encoding="utf-8")
        self.cmd("report", self.sheet, "--scope", "public", error="Duplicate")

    def test_withdrawals_never_reassign_numbers_or_copy_consent(self):
        self.cmd("init")
        protocol = self.folder / study.PLAN
        plan = study.read(protocol)
        plan.update(model="fictional test", build="practice")
        self.save(protocol, plan)
        args = ("--baseline", "new", "--consented")
        one = self.folder / self.cmd("enroll", *args)
        one.unlink()
        self.assertEqual(self.cmd("enroll", *args), "session-000002.private.json")
        for _ in range(6):
            self.cmd("enroll", *args)
        _, people = study.load(self.folder)
        same = [n for n in people if study.order(plan, n) == study.order(plan, 2) and n != 2]
        self.assertEqual(len(same), 1)
        misplaced = dict(people[2], publishAggregate=True)
        self.save(self.folder / f"session-{same[0]:06d}.private.json", misplaced)
        self.cmd("blind", self.sheet, error="renamed")
        self.assertFalse(self.sheet.exists())

    def test_public_activity_rates_hide_sparse_events_and_complements(self):
        plan, people, ratings = self.dataset(8)
        for active in (1, 7):
            with self.subTest(active=active):
                for slot, person in people.items():
                    for session in person["sessions"]:
                        session["immediate"].update(resumed=slot <= active, hints=int(slot <= active),
                                                    errorsAfterFeedback=int(slot <= active))
                internal = study.report(plan, people, ratings, False)["immediate"]["plain"]
                public = json.dumps(study.report(plan, people, ratings, True))
                for key in ("resumedFraction", "practiceHints", "errorsAfterFeedback"):
                    self.assertNotIn(key, public)
                    self.assertEqual(internal[key], {"n": 8, "mean": round(active / 8, 2)})
        people[1]["consent"] = False
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            study.report(plan, people, ratings, True)

    def test_sparse_binary_score_cannot_be_reconstructed_from_other_means(self):
        plan, people, ratings = self.dataset(12)
        plan["rubric"] = ["One point for a correct answer"]
        ratings[1, "study_plan", "week"] = 1
        result = study.report(plan, people, ratings, True)
        self.assertEqual(result["immediate"]["paired"]["plain"]["mean"], 1)
        for metric in result["week"]["paired"].values():
            self.assertEqual(metric, {"n": 12, "mean": None})
        internal = study.report(plan, people, ratings, False)
        self.assertEqual(internal["week"]["paired"]["study_plan"]["mean"], 0.08)
        for slot in range(2, 6):
            ratings[slot, "study_plan", "week"] = 1
        released = study.report(plan, people, ratings, True)
        self.assertEqual(released["week"]["paired"]["study_plan"]["mean"], 0.42)

    def test_check_minutes_count_started_checks_even_without_a_submission(self):
        plan, people, ratings = self.dataset(5)
        arm = people[1]["sessions"][0]["planner"]
        checks = [p["sessions"][0]["immediate"] for p in people.values()]
        for check in checks:
            check.update(seconds=900, answer=None, helped=None)  # End without check
        result = study.report(plan, people, ratings, False)["immediate"][arm]
        self.assertEqual(result["checkMinutes"], {"n": 0, "mean": None})
        self.assertEqual(result["minutes"], {"n": 5, "mean": 15})
        self.assertEqual(result["incomplete"], 5)
        checks[0].update(seconds=1140, answer="Synthetic", helped=False)
        checks[1].update(seconds=1020)  # Two minutes on the check, no submission
        result = study.report(plan, people, ratings, False)["immediate"][arm]
        self.assertEqual(result["checkMinutes"], {"n": 2, "mean": 3})
        self.assertEqual(result["minutes"], {"n": 5, "mean": 16.2})
        self.assertEqual(result["teachingMinutes"], {"n": 5, "mean": 15})
        self.assertEqual(result["incomplete"], 4)
        public = study.report(plan, people, ratings, True)["immediate"]
        self.assertNotIn(arm, public)
        self.assertNotIn("checkMinutes", json.dumps(public))

    def test_public_draft_has_no_times_to_subtract_or_exclusions_to_combine(self):
        plan, people, ratings = self.dataset(20)
        for timed, checked in ((10, 1), (10, 9), (10, 5), (20, 19)):
            with self.subTest(timed=timed, checked=checked):
                for slot, person in people.items():
                    for session in person["sessions"]:
                        if slot > timed:
                            session.update(immediate=study.blank("immediate"), week=study.blank("week"),
                                           sameSetup=None)
                        else:
                            session["sameSetup"] = True
                            session["immediate"] = dict(
                                seconds=1140 if slot <= checked else 900, teachingSeconds=900,
                                firstAttemptSeconds=120, hints=1, errorsAfterFeedback=0, resumed=False,
                                answer="Synthetic" if slot <= checked else None,
                                helped=False if slot <= checked else None)
                public = study.report(plan, people, ratings, True)
                self.assertEqual(set(public), {"participants", "fictional", "scope", "maxPoints",
                                               "immediate", "week"})
                self.assertEqual(set(public["immediate"]), {"limitMinutes", "checkLimitMinutes", "paired"})
                self.assertEqual(set(public["week"]), {"limitMinutes", "paired"})
                internal = study.report(plan, people, ratings, False)["immediate"]["plain"]
                self.assertEqual(internal["checkMinutes"], {"n": checked, "mean": 4})
                self.assertEqual(internal["teachingMinutes"], {"n": timed, "mean": 15})

    def test_hide_uncommon_score_pairs_including_a_middle_score_or_single_tie(self):
        plan, people, ratings = self.dataset()
        plan["rubric"] = ["One", "Two", "Three"]
        for slot in people:
            ratings[slot, "plain", "week"] = 1
            ratings[slot, "study_plan", "week"] = 1 if slot <= 5 else 2
        ratings[1, "plain", "week"] = 2
        internal = study.report(plan, people, ratings, False)
        self.assertIsNotNone(internal["week"]["paired"]["study_plan"]["mean"])
        result = study.report(plan, people, ratings, True)
        for metric in result["week"]["paired"].values():
            self.assertEqual(metric, {"n": 12, "mean": None})
        for slot in people:
            ratings[slot, "plain", "week"] = int(5 < slot <= 11)
            ratings[slot, "study_plan", "week"] = int(slot <= 5)
        result = study.report(plan, people, ratings, True)
        for metric in result["week"]["paired"].values():
            self.assertIsNone(metric["mean"])

    def test_overlapping_phase_counts_cannot_expose_one_missing_followup(self):
        plan, people, ratings = self.dataset(20)
        for slot in range(1, 11):
            people[slot]["sessions"][0]["immediate"]["helped"] = True
            people[slot]["sessions"][0]["week"] = study.blank("week")
        people[11]["sessions"][0]["week"]["practiced"] = True
        internal = study.report(plan, people, ratings, False)
        self.assertEqual(internal["immediate"]["paired"]["plain"]["n"], 10)
        self.assertEqual(internal["week"]["paired"]["plain"]["n"], 9)
        result = study.report(plan, people, ratings, True)
        for metric in result["week"]["paired"].values():
            self.assertEqual(metric, {"n": None, "mean": None})

    def test_time_saved_on_one_stage_cannot_be_spent_on_the_other(self):
        plan, people, ratings = self.dataset(6)
        first, second = (people[i]["sessions"][0] for i in (1, 2))
        first["immediate"].update(seconds=1120, teachingSeconds=905)
        second["immediate"].update(seconds=1120, teachingSeconds=800)
        result = study.report(plan, people, ratings, False)
        arm = result["immediate"][first["planner"]]
        self.assertEqual((arm["overTime"], arm["teachingOver"], arm["checkOver"]), (0, 1, 1))
        for phase in study.PHASES:
            self.assertEqual(result[phase]["paired"]["studyMinusPlain"]["n"], 4)
        with self.assertRaises(ValueError):
            study.validate_plan(dict(plan, checkMinutes=plan["immediateMinutes"]))
        for invalid in (0, 5, 1120, 1200, True):
            with self.assertRaises(ValueError):
                study.validate_check("immediate", dict(first["immediate"], teachingSeconds=invalid))

    def test_time_boundaries_and_updated_public_permission(self):
        plan, people, ratings = self.dataset(12)
        for slot, person in people.items():
            for session in person["sessions"]:
                session["immediate"].update(seconds=1200)
                session["week"].update(seconds=300, gapHours=144 if slot % 2 else 192)
        before = study.report(plan, people, ratings, True)
        self.assertEqual(before["week"]["paired"]["plain"]["n"], 12)
        people[1]["sessions"][0]["immediate"]["seconds"] += 1
        people[2]["sessions"][0]["week"]["seconds"] += 1
        people[3]["sessions"][0]["week"]["gapHours"] = 143
        people[4]["sessions"][0]["week"]["gapHours"] = 193
        private = study.report(plan, people, ratings, False)
        self.assertEqual(private["immediate"]["paired"]["plain"]["n"], 11)
        self.assertEqual(private["week"]["paired"]["plain"]["n"], 8)
        for slot in (1, 2, 3, 4):
            people[slot]["publishAggregate"] = False
        after = study.report(plan, people, ratings, True)
        self.assertEqual(after["week"]["paired"]["plain"]["n"], 8)
        self.assertEqual(after["participants"], 8)


if __name__ == "__main__":
    unittest.main()
