"""Whole-lesson replanning, independent of the subject or tutor provider."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import attempt, cases
from review_protocol import instructions
from revise_workbook import read_saved, report
from scheduling import preview_schedule
from tutor_review import evidence, revised_page
from tutor_server import _render


def windows(*minutes):
    return [dict(label=f"Block {i}", minutes=value) for i, value in enumerate(minutes, 1)]


def schedule(first, times, slots):
    return dict(version=1, fromLesson=first, windows=windows(*times), slots=slots)


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.course = json.loads((ROOT / "examples/drawing.json").read_text(encoding="utf-8"))
        self.path = self.course["paths"][0]
        self.log = [None] * 3  # Three twenty-minute lessons, including the final check.
        self.state = dict(week=0, log=self.log)
        self.progress = dict(id=self.course["id"], version=1, format=2, revision=1,
                             active=0, current=0, page="result", paths=[self.state])

    def record(self, index, actual=None, finished=True, **extra):
        size = len(self.path["lessons"][index]["steps"]) + int(index > 0)
        step = size - 1 if finished else 0
        self.log[index] = dict(started="2026-01-01", finished="2026-01-01" if finished else None,
                               actual=actual, notes="", self="ready", step=step, unlocked=step,
                               attempts=[attempt(ok=False) for _ in range(size)], **extra)

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.page()))

    def test_preview_skips_missed_windows_without_splitting_or_reordering(self):
        options = windows(0, 19, 41, 20)
        before = deepcopy((self.course, self.progress, options))
        result = preview_schedule(self.path, self.state, 60, options)
        self.assertEqual(result, dict(used=0, reserved=0, remaining=60, needed=60,
                                      shortfall=0, slots=[2, 2, 3], unplaced=None, feasible=True))
        self.assertEqual((self.course, self.progress, options), before)
        # Enough total time, but no window can hold the last lesson intact.
        result = preview_schedule(self.path, self.state, 60, windows(41, 19))
        self.assertFalse(result["feasible"])
        self.assertEqual((result["slots"], result["unplaced"], result["shortfall"]), ([0, 0], 3, 0))

    def test_preview_charges_started_lessons_once_and_never_schedules_them(self):
        self.record(0)
        self.record(1, actual=24, finished=False)
        result = preview_schedule(self.path, self.state, 60, windows(20))
        self.assertEqual(result, dict(used=20, reserved=24, remaining=16, needed=20,
                                      shortfall=4, slots=[0], unplaced=None, feasible=False))
        self.record(0, actual=0)
        self.record(1, actual=5, finished=False)
        result = preview_schedule(self.path, self.state, 60, windows(20))
        self.assertEqual((result["used"], result["reserved"], result["remaining"]), (0, 20, 40))
        self.assertTrue(result["feasible"])
        self.record(1, actual=65)
        result = preview_schedule(self.path, self.state, 60, windows(60))
        self.assertEqual((result["remaining"], result["shortfall"]), (0, 25))
        self.record(2, actual=0)
        self.assertFalse(preview_schedule(self.path, self.state, 80, windows(60))["feasible"])

    def test_schedule_changes_no_evidence_or_teaching_decisions_across_subjects(self):
        for name, course, progress, _, _ in cases():
            with self.subTest(learner=name):
                baseline = evidence(course, progress)
                state = progress["paths"][0]
                state["schedule"] = schedule(len(state["log"]), [0, 5], [1])
                after = evidence(*read_saved(_render(course, progress)))
                self.assertEqual(after.pop("schedule")["needed"], 5)
                self.assertNotEqual(after.pop("basis"), baseline.pop("basis"))
                self.assertEqual(after["upcoming"][0]["session"][0], "Block 2")
                after["upcoming"][0]["session"][0] = baseline["upcoming"][0]["session"][0]
                self.assertEqual(after, baseline)

    def test_history_keeps_booked_label_after_another_move_or_removal(self):
        self.record(0, scheduledFor="Yesterday")
        self.record(1, actual=3, finished=False, scheduledFor="Before lunch")
        self.state["schedule"] = schedule(3, [0, 40], [1])
        original = deepcopy((self.course, self.progress))
        result = report(self.course, self.progress)
        self.assertEqual((self.course, self.progress), original)
        self.assertEqual([h["session"][0] for h in result["history"]], ["Yesterday", "Before lunch"])
        self.assertEqual(result["upcoming"][0]["session"][:3], ["Block 2", 20, 20])
        info = self.info()
        self.assertEqual(info["schedule"], result["schedule"])
        self.assertEqual(info["minutesRemaining"], 20)
        self.assertNotIn("nextLesson", info)
        del self.state["schedule"]
        info = self.info()
        self.assertEqual(report(self.course, self.progress)["history"][1]["session"][0], "Before lunch")
        self.assertEqual([row["number"] for row in info["history"]], [1])
        self.assertEqual(info["upcoming"][0]["session"][0], "Fri")
        self.assertNotIn("schedule", info)

    def test_shared_overrun_reserves_final_check_and_limits_actual_review(self):
        self.course["limit"] = 80  # Extra course time cannot cure a shortage in this window.
        self.record(0, actual=23)
        self.state["schedule"] = schedule(1, [17, 60], [1, 1, 1])
        info = self.info()
        plan = info["schedule"]
        self.assertEqual(plan["windows"][1], dict(label="Block 2", minutes=60, used=23,
                                                  reserved=0, remaining=37, needed=40, shortfall=3))
        self.assertEqual((plan["shortfall"], plan["windowShortfall"]), (0, 3))
        self.assertEqual(info["availableNextMinutes"], 17)
        self.assertIn("schedule.windows", instructions(info))
        self.log[0]["nextMinutes"] = 15
        self.assertEqual(self.info()["availableNextMinutes"], 15)
        del self.log[0]["nextMinutes"]
        change = dict(lesson=info["nextLesson"], summary=["Sketch", "Draw the rim", "Round ends?"])
        reply = dict(number=1, basis=info["basis"], mode="advance", next=change,
                     feedback=dict(observed="Sketch", focus="Rim", plan="A cup", verify="Smooth?"))
        with self.assertRaisesRegex(ValueError, "window"):
            revised_page(self.page(), reply)
        change["minutes"] = 17
        change["lesson"]["steps"][2]["minutes"] -= 3
        course, progress = read_saved(revised_page(self.page(), reply))
        self.assertEqual(course["paths"][0]["lessons"][2], self.path["lessons"][2])
        self.assertEqual(progress["paths"][0], self.state)
        self.assertEqual(report(course, progress)["schedule"]["windowShortfall"], 0)

    def test_no_room_for_checks_means_feedback_only_even_with_course_slack(self):
        self.course["limit"] = 90
        self.record(0, actual=43)
        self.state["schedule"] = schedule(1, [40, 20], [0, 0, 1])
        info = self.info()
        self.assertEqual(info["availableNextMinutes"], 0)
        self.assertNotIn("nextLesson", info)
        self.assertIn("replan", info)
        self.assertEqual(info["schedule"]["windows"][0]["shortfall"], 23)

    def test_underway_reserves_time_in_shared_window_without_a_second_charge(self):
        self.record(0, actual=10)
        self.record(1, actual=32, finished=False)
        self.state["schedule"] = schedule(1, [60], [0, 0, 0])
        info = self.info()
        self.assertNotIn("availableNextMinutes", info)
        self.assertEqual(info["minutesRemaining"], 18)
        window, = info["schedule"]["windows"]
        self.assertEqual(window, dict(label="Block 1", minutes=60, used=10, reserved=32,
                                      remaining=18, needed=20, shortfall=2))
        self.assertEqual(info["schedule"]["shortfall"], 2)

    def test_finished_window_overrun_cannot_spend_a_later_windows_time(self):
        self.course["limit"] = 90
        self.record(0, actual=32)
        self.state["schedule"] = schedule(1, [20, 40], [0, 1, 1])
        info = self.info()
        self.assertEqual(info["availableNextMinutes"], 20)
        self.assertEqual(info["schedule"]["windowShortfall"], 12)
        # A review can shorten a lesson. Keep the saved later window even if the
        # revised duration could now fit in an earlier one.
        self.state["schedule"] = schedule(2, [17, 40], [1, 1])
        self.path["lessons"][1]["steps"][2]["minutes"] -= 3
        self.path["groups"][0]["sessions"][1][2] = 17
        self.assertEqual(self.info()["upcoming"][0]["session"][:3], ["Block 2", 20, 17])

    def test_changed_schedule_invalidates_draft_and_other_paths_remain_private(self):
        self.record(0)
        self.state["schedule"] = schedule(2, [40], [0, 0])
        old = self.info()["basis"]
        self.state["schedule"]["windows"][0]["minutes"] += 1
        with self.assertRaisesRegex(ValueError, "changed since inspection"):
            revised_page(self.page(), {"basis": old})
        self.course["paths"].append(deepcopy(self.path))
        other = deepcopy(self.state)
        self.progress["paths"].append(other)
        other["schedule"]["windows"][0]["label"] = "Private window"
        self.assertNotIn("Private window", json.dumps(self.info()))
        other["schedule"]["slots"] = [0]
        with self.assertRaises(ValueError):
            read_saved(self.page())

    def test_invalid_saved_schedules_and_historical_labels(self):
        valid = schedule(1, [40, 20], [0, 0, 1])
        for invalid in [None, dict(valid, version=True), dict(valid, used=0), dict(valid, fromLesson=True),
                        schedule(2, [40], [0, 0]), schedule(1, [59], [0, 0, 0]),
                        *[dict(valid, slots=s) for s in ([0, 0], [0, 0, 2], [-1, 0, 1], [False, 0, 1],
                                                         [0, 1, 0], [0, 0.0, 1])]]:
            with self.subTest(schedule=invalid), self.assertRaises(ValueError):
                self.state["schedule"] = invalid
                read_saved(self.page())
        del self.state["schedule"]
        for label in ("", "  X", "X ", "X\nY", "A\u202eZ", "X\x00", "🌱" * 41, None):
            self.record(0, scheduledFor=label)
            with self.subTest(label=label), self.assertRaises(ValueError):
                read_saved(self.page())
        self.record(0, scheduledFor="🌱" * 40)
        read_saved(self.page())

    def test_explicit_window_limit_protects_replanned_and_imported_schedules(self):
        self.path["maxWindowMinutes"] = 20
        self.assertTrue(preview_schedule(self.path, self.state, 60, windows(0, 20, 20, 20))["feasible"])
        with self.assertRaises(ValueError):
            preview_schedule(self.path, self.state, 60, windows(0, 40, 20))
        self.state["schedule"] = schedule(1, [40, 20], [0, 0, 1])
        with self.assertRaises(ValueError):
            read_saved(self.page())
        del self.state["schedule"]
        for bad in (0, 19, True, 20.5, 1441):
            self.path["maxWindowMinutes"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.page()

    def test_window_and_actual_boundaries(self):
        large = windows(*([1] * 101))
        duplicate = windows(40, 20)
        duplicate[1]["label"] = duplicate[0]["label"]
        for options in [[], large, duplicate, [dict(label=" X", minutes=30)],
                        [dict(label="X", minutes=30, used=1)],
                        *[windows(value) for value in (-1, 1441, 1.5, True, None)]]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                preview_schedule(self.path, self.state, 60, options)
        self.state["schedule"] = schedule(1, [1440], [0, 0, 0])
        for value in (-1, 1441, 1.5, True, "5"):
            self.record(0, actual=value)
            with self.subTest(actual=value), self.assertRaises(ValueError):
                read_saved(self.page())


if __name__ == "__main__":
    unittest.main()
