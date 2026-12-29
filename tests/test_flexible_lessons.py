"""End-to-end checks for optional activities and tutor handoffs."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate
from learner_cases import attempt
from review_protocol import instructions
from revise_workbook import read_saved, report, revise
from tutor_review import evidence, revised_page
from tutor_server import _render


def flex(*numbers):
    return dict(steps=list(numbers), activity="Draw the handle from a live reference.",
                tradeoff="You lose the second walkthrough.")


class FlexibleLessonsTest(unittest.TestCase):
    def setUp(self):
        self.course = json.loads((ROOT / "examples/drawing.json").read_text(encoding="utf-8"))
        self.path = self.course["paths"][0]
        self.units = self.path["lessons"]
        self.units[1]["flex"] = flex(2)  # a 3-minute trace
        first = dict(started="2026-01-01", finished="2026-01-01", step=3, unlocked=3,
                     attempts=[attempt(ok=False) for _ in range(4)], actual=23, notes="", self="ready")
        self.state = dict(week=0, log=[first, None, None], scope=dict(version=1, deferred=[2]),
                          schedule=dict(version=1, fromLesson=2, slots=[0, 0], deadline="2027-05-12",
                                        windows=[dict(label="Friday", minutes=37, date="2027-05-12")]))
        self.progress = dict(id=self.course["id"], version=1, format=2, revision=0,
                             active=0, current=0, page="result", paths=[self.state])

    def page(self):
        return _render(self.course, self.progress)

    def test_only_authorized_nonessential_steps_can_be_deferred(self):
        validate(self.course)
        for item in (flex(), flex(0), flex(True), flex(2, 2), flex(4), flex(1), flex(3),
                     flex(10), dict(flex(2), tradeoff=""), dict(flex(2), unexpected=True)):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.units[1]["flex"] = item
                validate(self.course)
        self.units[1]["flex"] = flex(2)
        self.units[-1]["flex"] = flex(1)
        with self.assertRaisesRegex(ValueError, "final"):
            validate(self.course)

    def test_diagnostic_and_assigned_sources_stay_intact(self):
        ratios = json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8"))
        lesson = ratios["paths"][0]["lessons"][1]
        lesson["flex"] = flex(1)
        with self.assertRaises(ValueError):
            validate(ratios)
        pluto = json.loads((ROOT / "examples/pluto.json").read_text(encoding="utf-8"))
        lesson = pluto["paths"][0]["lessons"][0]
        self.assertTrue(lesson["steps"][0]["claimIds"])
        lesson["flex"] = flex(1)
        with self.assertRaises(ValueError):
            validate(pluto)

    def test_tutor_gets_shortened_content_and_preserves_approved_time(self):
        page = self.page()
        info = evidence(*read_saved(page))
        self.assertEqual(info["availableNextMinutes"], 17)
        self.assertEqual(info["upcoming"][0]["session"][4], flex(2)["activity"])
        self.assertEqual(info["restructuring"]["deferred"][0]["minutesSaved"], 3)
        self.assertIn("restructuring", instructions(info))
        self.assertNotIn("flex", info["nextLesson"])
        self.assertEqual(len(info["nextLesson"]["steps"]), 3)
        reply = dict(number=1, basis=info["basis"], mode="advance",
                     feedback=dict(observed="Sketch", focus="Rim", plan="A cup", verify="Smooth?"),
                     next=dict(lesson=info["nextLesson"], summary=["Sketch", "Draw a handle", "Round?"]))
        reply["next"]["minutes"] = 20
        with self.assertRaisesRegex(ValueError, "window"):
            revised_page(page, reply)
        reply["next"]["minutes"] = 17
        course, progress = read_saved(revised_page(page, reply))
        after = report(course, progress)
        self.assertEqual(after["restructuring"], info["restructuring"])
        self.assertEqual(after["schedule"]["needed"], 37)
        self.assertEqual(course["paths"][0]["lessons"][-1], self.units[-1])
        self.assertEqual(progress["paths"][0]["log"], self.state["log"])

    def test_updated_scope_invalidates_draft_even_if_calendar_is_unchanged(self):
        del self.state["schedule"]
        a = evidence(*read_saved(self.page()))
        del self.state["scope"]
        b = evidence(*read_saved(self.page()))
        self.assertNotEqual(a["basis"], b["basis"])

    def test_shortened_history_credits_only_attempted_steps_and_freezes_selection(self):
        self.state["log"][1] = dict(started="2026-01-02", finished="2026-01-02", step=3, unlocked=3,
                                    shortened=True, attempts=[attempt(ok=False) for _ in range(4)],
                                    actual=None, notes="", self="ready")
        original = deepcopy(self.progress)
        info = evidence(*read_saved(self.page()))
        self.assertEqual(info["minutesRemaining"], 20)
        self.assertEqual(info["history"][-1]["session"][2], 17)
        self.assertEqual(len(info["submittedLesson"]["steps"]), 3)
        self.assertEqual(self.progress, original)
        del self.state["scope"]
        with self.assertRaises(ValueError):
            read_saved(self.page())

    def test_restoring_dates_preserves_reserved_minutes(self):
        self.state["log"][1] = dict(started="2026-01-02", finished=None, step=0, unlocked=0,
                                    shortened=True, attempts=[attempt(ok=False) for _ in range(4)],
                                    actual=None, notes="", self="")
        for scheduled in (True, False):
            if not scheduled:
                del self.state["schedule"]
            self.assertEqual(evidence(*read_saved(self.page()))["minutesRemaining"], 20)

    def test_repeat_offline_revision_keeps_local_tradeoff(self):
        page = self.page()
        for _ in range(2):
            info = evidence(*read_saved(page))
            self.assertEqual(info["restructuring"]["deferred"][0]["minutesSaved"], 3)
            page = revise(page, dict(number=2, lesson=info["nextLesson"]))
        self.assertEqual(report(*read_saved(page))["schedule"]["needed"], 37)

    def test_offline_revision_cannot_invalidate_a_booking(self):
        with self.assertRaises(ValueError):
            revise(self.page(), dict(number=2, lesson=self.units[1]))


if __name__ == "__main__":
    unittest.main()
