"""Exercise the tutor handoff and actual opening with fictional saved work."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from revise_workbook import read_saved
from test_diagnostics import catalog_course
from test_source_check import sample
from tutor_invoke import generate, instructions, schema
from tutor_review import evidence, revised_page
from tutor_server import _render


def attempt(**changes):
    return {"ok": True, "hint": False, "shown": False, "tries": [], "criteria": [], **changes}


class ConfidenceReviewTests(unittest.TestCase):
    def setUp(self):
        self.course = catalog_course()
        path = self.course["paths"][0]
        first = path["lessons"][0]
        del first["diagnostic"]
        first["steps"][0]["minutes"] += 2
        group = path["groups"][0]
        for number, code in enumerate(("D5", "E6"), 2):
            lesson = dict(deepcopy(first), openingMinutes=1, review="Find a shelf.", advance="Sort.")
            lesson["steps"][0].update(minutes=5, prompt="Which shelf holds " + code + "?",
                                     answers=[code[0]], success=code[0] + " is the shelf.")
            path["lessons"].append(lesson)
            group["sessions"].append(["Day " + str(number)] + group["sessions"][0][1:])
            self.course["limit"] += 7
        self.check = attempt(tries=["4", "C"], confidence="confident")
        self.entry = dict(step=1, unlocked=1, finished="today", notes="A letter.", self="ready",
                          actual=7, attempts=[self.check, attempt()])
        self.log = [self.entry, None, None]
        self.progress = dict(format=2, id=self.course["id"], version=1, revision=1,
                             active=0, paths=[dict(week=0, log=self.log)])

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.page()))

    def reply(self):
        info = self.info()
        target = dict(objectiveId="locate", action="contrast")
        lesson = dict(deepcopy(info["nextLesson"]), review="Which part of A3 tells you the shelf?")
        return dict(number=1, basis=info["basis"], mode="review", adaptation=target,
                    feedback=dict(observed="You tried 4 first.", focus="Read the code.",
                                  plan="Compare a digit with a letter.", verify="Explain your choice."),
                    skills=[dict(objectiveId="locate", status="supported", evidence="You retried.",
                                 probe=lesson["review"])],
                    next=dict(lesson=lesson, summary=["Read", "Sort", "Check"]))

    def test_retried_error_changes_real_opening_and_preserves_attempts_and_schedule(self):
        original = self.info()
        self.assertEqual(original["adaptation"]["action"], "contrast")
        response = self.reply()
        course, progress = read_saved(revised_page(self.page(), response))
        path = course["paths"][0]
        first, second, last = path["lessons"]
        self.assertEqual(first["tutor"]["adaptation"], original["adaptation"])
        self.assertEqual(second[first["tutor"]["mode"]], response["skills"][0]["probe"])
        self.assertEqual(progress["paths"][0]["log"], self.log)
        self.assertEqual(path["groups"][0]["sessions"][1][2], 7)
        self.assertEqual(last, self.course["paths"][0]["lessons"][2])
        self.assertNotIn("adaptation", evidence(course, progress))

    def test_changing_only_confidence_invalidates_the_draft_and_changes_practice(self):
        response = self.reply()
        self.check["confidence"] = "unsure"
        self.assertEqual(self.info()["adaptation"]["action"], "fade")
        with self.assertRaisesRegex(ValueError, "changed"):
            revised_page(self.page(), response)

    def test_cannot_ignore_signal_switch_objectives_or_hide_probe_in_unused_opening(self):
        response = self.reply()
        for invalid in [dict(response, mode="advance"), dict(response, adaptation=None),
                        dict(response, adaptation=dict(response["adaptation"], action="observe")),
                        dict(response, skills=[dict(response["skills"][0], objectiveId="explain",
                                                    status="unknown")]),
                        dict(response, skills=[dict(response["skills"][0], probe="Different case.")])]:
            with self.subTest(response=invalid), self.assertRaisesRegex(ValueError, "adaptation|probe"):
                revised_page(self.page(), invalid)
        del response["adaptation"]
        with self.assertRaisesRegex(ValueError, "adaptation"):
            revised_page(self.page(), response)

    def test_cannot_recycle_openings_questions_or_copy_an_answer(self):
        for text in ["  FIND a   shelf. ", "Sort.", "Which shelf holds C4?", "C", "C is the shelf."]:
            reply = self.reply()
            reply["next"]["lesson"]["review"] = reply["skills"][0]["probe"] = text
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "fresh"):
                revised_page(self.page(), reply)

    def test_real_success_twice_respects_a_request_to_slow_down_or_repeat(self):
        self.check["tries"] = ["C"]
        recent = self.log[1] = dict(self.entry, step=2, unlocked=2,
                                    attempts=[attempt(), dict(self.check, tries=["D"]), attempt()])
        info = self.info()
        self.assertEqual(info["adaptation"]["action"], "stretch")
        self.assertEqual(info["adaptation"]["mode"], "advance")
        response = self.reply()
        response.update(number=2, mode="advance")
        response["adaptation"]["action"] = "stretch"
        prompt = "Invent a pair of codes on shelf F and defend your choices."
        response["skills"][0].update(status="independent", probe=prompt)
        response["next"]["lesson"]["advance"] = prompt
        updated, _ = read_saved(revised_page(self.page(), response))
        self.assertEqual(updated["paths"][0]["lessons"][2]["advance"], prompt)
        recent["pace"] = "slower"
        self.assertNotIn("adaptation", self.info())
        recent.update(pace="same", self="review")
        self.assertNotIn("adaptation", self.info())
        self.assertEqual(self.info()["requiredMode"], "review")

    def test_learner_request_to_try_again_overrides_advance_even_after_an_unaided_answer(self):
        self.check.update(tries=["C"], confidence=None)
        self.entry["self"] = "review"
        info = self.info()
        self.assertNotIn("adaptation", info)
        self.assertEqual(info["requiredMode"], "review")
        self.assertIn("another try", instructions(info))
        reply = self.reply()
        del reply["adaptation"]
        reply["feedback"]["observed"] = "You chose C on your first try."
        reply["skills"][0].update(status="independent", evidence="You chose C unaided.")
        with self.assertRaisesRegex(ValueError, "another try"):
            revised_page(self.page(), dict(reply, mode="advance"))
        revised_page(self.page(), reply)

    def test_request_for_smaller_steps_is_binding_without_a_confidence_signal(self):
        del self.check["confidence"]
        self.entry["pace"] = "slower"
        info = self.info()
        self.assertNotIn("adaptation", info)
        self.assertEqual(info["requiredMode"], "review")
        self.assertIn("smaller steps", instructions(info))
        fields = schema(True, info["objectives"], required_mode=info["requiredMode"])["properties"]
        self.assertEqual(fields["mode"]["enum"], ["review"])
        self.assertNotIn("adaptation", fields)
        reply = self.reply()
        del reply["adaptation"]
        with self.assertRaisesRegex(ValueError, "slow down"):
            revised_page(self.page(), dict(reply, mode="advance"))
        revised_page(self.page(), reply)

    def test_no_rating_no_available_time_or_started_next_gets_no_forced_probe(self):
        del self.check["confidence"]
        self.assertNotIn("adaptation", self.info())
        with self.assertRaisesRegex(ValueError, "No confidence"):
            revised_page(self.page(), self.reply())
        self.check["confidence"] = "confident"
        self.entry["actual"] = 13
        self.assertIn("replan", self.info())
        self.assertNotIn("adaptation", self.info())
        self.entry["actual"] = 7
        self.log[1] = dict(self.entry, finished=None, step=0, unlocked=0, actual=None,
                           attempts=[attempt(ok=False) for _ in range(3)])
        self.assertNotIn("adaptation", self.info())

    def speech_course(self):
        self.course = sample()
        self.progress["id"] = self.course["id"]
        self.course["limit"] = 9
        path = self.course["paths"][0]
        first = path["lessons"][0]
        path["lessons"].append(dict(deepcopy(first), openingMinutes=1, review="Try.", advance="Go."))
        path["groups"][0]["sessions"].append(["Next", 5, 5, "Tell", "Speak", "Explain"])
        self.log.pop()
        return first

    def test_later_withheld_check_does_not_send_an_older_signal_to_the_tutor(self):
        first = self.speech_course()
        timing, _, reflection = first["steps"]
        first["steps"] = [dict(timing, minutes=2, claimIds=[], title="Practice timing",
                               prompt="How many seconds is half a minute?"), timing, reflection]
        self.entry.update(actual=4, step=2, unlocked=2,
                          attempts=[attempt(tries=["60", "30"], confidence="confident"),
                                    attempt(ungraded=True), attempt()])
        info = self.info()
        self.assertEqual(len(info["confidenceHistory"]), 1)
        self.assertTrue(info["history"][0]["checks"][-1]["ungraded"])
        self.assertNotIn("adaptation", info)

    def test_rated_speech_keeps_self_report_and_locked_question_separate(self):
        self.speech_course()
        self.entry.update(actual=4, step=2, unlocked=2,
                          attempts=[attempt(ungraded=True), attempt(criteria=[True], confidence="confident"),
                                    attempt()])
        info = self.info()
        self.assertEqual(info["adaptation"]["action"], "observe")
        prompt = "Describe a change of plan aloud and record the words you used."
        reply = self.reply()
        reply["adaptation"].update(objectiveId="speak", action="observe")
        reply["skills"][0].update(objectiveId="speak", probe=prompt, status="reported")
        lesson = reply["next"]["lesson"]
        lesson["review"] = prompt
        lesson["steps"][0] = dict(kind="keep", stepNumber=1, minutes=1)
        updated, _ = read_saved(revised_page(self.page(), reply))
        first, second = updated["paths"][0]["lessons"]
        self.assertEqual(second["steps"][0], first["steps"][0])
        self.assertEqual(first["tutor"]["skills"][0]["status"], "reported")
        self.assertEqual(second["review"], prompt)

    def test_button_constrains_response_and_passes_probe_to_same_validator(self):
        info = self.info()
        self.assertIn("adaptation.mode", instructions(info))
        self.assertNotIn("adaptation", schema(True, info["objectives"])["properties"])
        reply = self.reply()
        draft = dict(reply["next"]["lesson"], title="Read", activity="Sort", check="Check")
        for step in draft["steps"]:
            step["skill"] = step["title"]
        model = {k: reply[k] for k in ("skills", "mode", "feedback", "adaptation")}

        def stub(command, **kwargs):
            path = Path(command[command.index("--output-schema") + 1])
            shape = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("adaptation", shape["required"])
            self.assertEqual(shape["properties"]["mode"]["enum"], ["review"])
            fields = shape["properties"]["adaptation"]["properties"]
            self.assertEqual(fields["objectiveId"]["enum"], ["locate"])
            self.assertEqual(fields["action"]["enum"], ["contrast"])
            output = Path(command[command.index("--output-last-message") + 1])
            output.write_text(json.dumps(dict(model, next=draft)), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        with patch("tutor_invoke.subprocess.run", side_effect=stub):
            response = generate("stub", info)
        self.assertEqual(response["adaptation"], reply["adaptation"])
        revised_page(self.page(), response)


if __name__ == "__main__":
    unittest.main()
