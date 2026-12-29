"""Exercise changes to lesson scope and deadlines without a browser or a tutor."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from scheduling import (effective_path, preview_schedule, schedule_report,
                        scheduled_rows, scope_report, validate_schedule)


def scope(*numbers):
    return dict(version=1, deferred=list(numbers))


class RestructuringTests(unittest.TestCase):
    def setUp(self):
        # Three 20-minute sessions across two groups. Only the first two
        # include optional practice. The third is an independent final check.
        rows = [[day, 25, 20, title, "Full exercise", "Explain your choice"]
                for day, title in zip(("Mon", "Wed", "Fri"), ("Observe", "Compare", "Apply"))]
        units = [
            dict(steps=[dict(minutes=5), dict(minutes=12), dict(minutes=3)],
                 flex=dict(steps=[1], activity="One observation", tradeoff="Lose a second example")),
            dict(openingMinutes=3, steps=[dict(minutes=4), dict(minutes=5), dict(minutes=6), dict(minutes=2)],
                 flex=dict(steps=[1, 3], activity="Compare one pair", tradeoff="Skip two variations")),
            dict(openingMinutes=3, steps=[dict(minutes=14), dict(minutes=3)]),
        ]
        self.path = dict(lessons=units, groups=[dict(sessions=rows[:1]), dict(sessions=rows[1:])])
        self.windows = [dict(label="Today", minutes=0),
                        dict(label="Morning", minutes=10, date="2028-02-29"),
                        dict(label="Evening", minutes=20, date="2028-02-29")]
        self.plan = dict(version=1, fromLesson=2, windows=self.windows, slots=[1, 2], deadline="2028-02-29")
        self.log = [dict(finished=True, actual=30, scheduledFor="Last week"), None, None]
        self.state = dict(log=self.log, scope=scope(2), schedule=self.plan)

    def test_only_selected_steps_change_and_projection_is_reversible(self):
        before = deepcopy((self.path, self.state))
        projected = effective_path(self.path, self.state)
        self.assertEqual(projected["lessons"][0], self.path["lessons"][0])
        self.assertEqual(projected["lessons"][1], dict(openingMinutes=3, steps=[dict(minutes=5), dict(minutes=2)]))
        self.assertEqual(projected["lessons"][2], self.path["lessons"][2])
        self.assertEqual(projected["groups"][1]["sessions"][0],
                         ["Wed", 25, 10, "Compare", "Compare one pair", "Explain your choice"])
        self.assertEqual(scheduled_rows(self.path, self.state)[1],
                         ["Morning", 25, 10, "Compare", "Compare one pair", "Explain your choice"])
        self.assertEqual(scheduled_rows(self.path, self.state)[0][0], "Last week")
        self.assertEqual(scope_report(self.path, self.state), dict(deferred=[
            dict(number=2, minutesSaved=10, tradeoff="Skip two variations")]))
        self.assertEqual((self.path, self.state), before)
        self.assertEqual(effective_path(self.path, dict(scope=scope())), self.path)
        self.assertEqual(effective_path(self.path, {}), self.path)
        self.assertEqual(scope_report(self.path, {}), dict(deferred=[]))

    def test_multiple_choices_work_without_a_deadline_or_saved_schedule(self):
        state = dict(log=[None] * 3, scope=scope(1, 2))
        validate_schedule(self.path, state)
        result = preview_schedule(self.path, state, 45, [dict(label="Together", minutes=45)])
        self.assertTrue(result["feasible"])
        self.assertEqual(result["needed"], 45)
        self.assertEqual([row[2] for row in scheduled_rows(self.path, state)], [15, 10, 20])
        self.assertEqual([item["number"] for item in scope_report(self.path, state)["deferred"]], [1, 2])
        state["scope"] = scope(1)
        self.assertEqual([row[2] for row in scheduled_rows(self.path, state)], [15, 20, 20])
        self.assertFalse(preview_schedule(self.path, state, 45, [dict(label="Together", minutes=45)])["feasible"])

    def test_tutor_replacement_preserves_tradeoff_in_order_without_saving_minutes_twice(self):
        revised = effective_path(self.path, dict(scope=scope(1)))
        revised["lessons"][0]["deferredActivity"] = dict(minutesSaved=5, tradeoff="Lose a second example")
        first = dict(number=1, minutesSaved=5, tradeoff="Lose a second example")
        self.assertEqual(scope_report(revised, {}), dict(deferred=[first]))
        self.assertEqual(scope_report(revised, self.state), dict(deferred=[
            first, dict(number=2, minutesSaved=10, tradeoff="Skip two variations")]))
        self.log[0]["actual"] = None
        report = schedule_report(revised, self.state, 45)
        self.assertEqual((report["used"], report["needed"], report["remaining"]), (15, 30, 30))

    def test_shorter_path_covers_overrun_and_fits_final_check_on_deadline(self):
        before = deepcopy((self.path, self.state))
        full = dict(log=self.log)
        large = preview_schedule(self.path, full, 60, self.windows, deadline=self.plan["deadline"])
        self.assertEqual((large["shortfall"], large["unplaced"], large["feasible"]), (10, 3, False))
        small = preview_schedule(self.path, self.state, 60, self.windows, deadline=self.plan["deadline"])
        self.assertTrue(small["feasible"])
        self.assertEqual(small["slots"], [1, 2])
        validate_schedule(self.path, self.state)
        report = schedule_report(self.path, self.state, 60)
        self.assertEqual(report["deadline"], self.plan["deadline"])
        self.assertEqual((report["used"], report["needed"], report["shortfall"]), (30, 30, 0))
        self.assertEqual(report["windows"][1]["date"], self.plan["deadline"])
        self.assertEqual(report["windows"][1]["needed"], 10)
        self.assertEqual((self.path, self.state), before)
        with self.assertRaisesRegex(ValueError, "exceed"):
            validate_schedule(self.path, dict(self.state, scope=scope()))

    def test_started_variants_stay_fixed_across_replans_and_charge_time_once(self):
        self.log[0].update(shortened=False, actual=27)
        self.log[1] = dict(shortened=True, finished=False, actual=13)
        validate_schedule(self.path, self.state)
        report = schedule_report(self.path, self.state, 60)
        self.assertEqual((report["used"], report["reserved"], report["needed"]), (27, 13, 20))
        self.assertEqual((report["shortfall"], report["windowShortfall"]), (0, 3))
        self.log[1].update(finished=True, actual=None)
        result = preview_schedule(self.path, self.state, 60, [dict(label="Later", minutes=20)])
        self.assertEqual((result["used"], result["reserved"], result["needed"]), (37, 0, 20))
        for invalid in (None, scope(), scope(1, 2)):
            with self.subTest(scope=invalid), self.assertRaises(ValueError):
                state = dict(log=self.log)
                if invalid is not None:
                    state["scope"] = invalid
                validate_schedule(self.path, state)

    def test_invalid_scope_or_started_marker_is_refused_even_without_a_schedule(self):
        empty_log = [None] * 3
        for bad in (None, {}, [], dict(version=True, deferred=[]), dict(version=2, deferred=[1]),
                    dict(scope(1), deadline="2026-01-01"), dict(version=1, deferred="1"),
                    scope(0), scope(-1), scope(4), scope(3), scope(True), scope(1.0),
                    scope([1]), scope(1, 1), scope(2, 1)):
            with self.subTest(scope=bad), self.assertRaises(ValueError):
                validate_schedule(self.path, dict(log=empty_log, scope=bad))
        for marker in (False, None, 1, 0, "yes"):
            with self.subTest(shortened=marker), self.assertRaises(ValueError):
                validate_schedule(self.path, dict(log=[dict(shortened=marker), None, None], scope=scope(1)))
        with self.assertRaises(ValueError):
            validate_schedule(self.path, dict(log=[{}, None, None], scope=scope(1)))
        with self.assertRaises(ValueError):
            validate_schedule(self.path, dict(log=[dict(shortened=True), None, None]))

    def test_inclusive_deadline_and_zero_minutes_allow_partial_dates(self):
        self.windows[0]["date"] = "1000-01-01"
        self.windows[2]["date"] = self.plan["deadline"] = "9999-12-31"
        validate_schedule(self.path, self.state)
        self.windows.insert(2, dict(label="Missed", minutes=0))
        self.plan["slots"] = [1, 3]
        validate_schedule(self.path, self.state)
        self.windows[3]["date"] = "2028-02-28"
        with self.assertRaises(ValueError):
            validate_schedule(self.path, self.state)

    def test_invalid_deadline_or_window_rejected_in_preview_and_saved_schedule(self):
        undated = dict(self.plan)
        del undated["deadline"]
        with self.assertRaises(ValueError):
            validate_schedule(self.path, dict(self.state, schedule=undated))
        for date in ("", "0999-12-31", "2027-02-29", "2028-02-28", "20280229",
                     "2028-02-29T12:00:00Z", "10000-01-01", True, 20280229, None):
            with self.subTest(deadline=date):
                with self.assertRaises(ValueError):
                    validate_schedule(self.path, dict(self.state, schedule=dict(self.plan, deadline=date)))
                with self.assertRaises(ValueError):
                    preview_schedule(self.path, self.state, 60, self.windows, deadline=date)
        for index, date in ((0, "2028-03-01"), (0, "bad"), (1, None), (2, "2028-03-01"),
                            (1, "2027-02-29"), (2, "2028-02-28"), (1, "0999-01-01")):
            windows = deepcopy(self.windows)
            windows[index]["date"] = date
            with self.subTest(window=windows[index]):
                with self.assertRaises(ValueError):
                    validate_schedule(self.path, dict(self.state, schedule=dict(self.plan, windows=windows)))
                with self.assertRaises(ValueError):
                    preview_schedule(self.path, self.state, 60, windows, deadline=self.plan["deadline"])
        del self.windows[1]["date"]
        with self.assertRaises(ValueError):
            validate_schedule(self.path, self.state)
        del self.windows[2]["date"]
        self.plan["deadline"] = None
        with self.assertRaises(ValueError):
            validate_schedule(self.path, self.state)
        del self.plan["deadline"]
        validate_schedule(self.path, self.state)
        self.assertNotIn("deadline", schedule_report(self.path, self.state, 60))


if __name__ == "__main__":
    unittest.main()
