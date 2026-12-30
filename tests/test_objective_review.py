"""Exercise both workbook handoffs with a fictional two-symbol reading task."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from revise_workbook import read_saved, report, revise
from tutor_invoke import generate, instructions, schema
from tutor_review import evidence, revised_page
from tutor_server import _render


class ObjectiveReviewTest(unittest.TestCase):
    def setUp(self):
        # The same label in two areas must never merge a written and a spoken check.
        objectives = [dict(id=key, label="Recall the word", area=area, criterion=criterion)
                      for key, area, criterion in [
                          ("read", "Reading", "Pick the word that matches the symbol."),
                          ("say", "Speech", "Say the word without looking at the card."),
                          ("write", "Writing", "Write the symbol from memory.")]]
        choice = dict(kind="choice", objectiveId="read", title="Look at the card", minutes=2,
                      label="Match", prompt="Which symbol means rain?", choices=["O", "X"],
                      feedback=["Yes", "Try again"], correct=0)
        oral = dict(kind="practice", objectiveId="say", title="Say the word", minutes=2,
                    label="Speak", prompt="Say the word for O.", hint="Think of weather.",
                    criteria=["I said rain."])
        reflect = dict(kind="reflect", title="Explain", minutes=1, prompt="Why?",
                       rubric="Name a memory cue.", label="Reflect")
        probe = dict(kind="answer", objectiveId="read", title="First look", minutes=1,
                     label="Try", prompt="What does O mean?", answers=["rain"],
                     hint="Think of weather.", success="Yes", retry="Try again")
        diagnostic = dict(probes=[probe], guidedReason="Review the card.",
                          practice=dict(reason="Try a different card.", steps=[
                              dict(choice, title="New card", choices=["O", "Y"]), oral, reflect]),
                          challenge=dict(reason="Switch the order.", steps=[
                              dict(choice, title="Reversed", choices=["X", "O"], correct=1),
                              oral, reflect]))
        self.first = dict(steps=[choice, oral, reflect], diagnostic=diagnostic)
        self.second = dict(steps=deepcopy(self.first["steps"]), openingMinutes=1,
                           review="Try again.", advance="Recall.", readings=["guide"])
        slots = [["Day " + n, 6, 6, "Read", "Try", "Recognize"] for n in "12"]
        path = dict(name="Cards", detail="Two symbols", goal="Read and speak", omit="Grammar",
                    groups=[dict(title="Week", label="One", sessions=slots)],
                    lessons=[self.first, self.second])
        self.course = dict(id="rain", title="Rain", request="Read", question="Ready?",
                           rhythm="Daily", limit=12, facts=["Fictional"], paths=[path],
                           objectives=objectives, sources=[dict(id="guide", title="Guide",
                           issuer="Teacher", section="Rain", url="https://example.org", scope="Cards")])
        self.probe = dict(input="rain", confidence=None, hint=False, criteria=None, result="correct")
        self.entry = dict(step=2, unlocked=2, finished="today", notes="A drop.", self="ready",
                          actual=6, diagnostic=dict(route="challenge", attempts=[self.probe]),
                          attempts=[dict(tries=[], criteria=[], hint=False, shown=False, ok=True)
                                    for _ in range(3)])
        self.entry["attempts"][0].update(tries=[1])
        self.entry["attempts"][1].update(criteria=[True], response="I said rain.")
        self.progress = dict(id="rain", format=2, version=1, revision=1, active=0,
                             current=0, page="result", paths=[dict(week=0, log=[self.entry, None])])

    def page(self):
        return _render(self.course, self.progress)

    def reply(self):
        info = evidence(*read_saved(self.page()))
        observations = [dict(objectiveId=key, status=status, evidence="Card.", probe="Try a new card.")
                        for key, status in [("read", "independent"), ("say", "reported")]]
        return dict(number=1, basis=info["basis"], mode="advance", skills=observations,
                    feedback=dict(observed="You picked O.", focus="Recall.", plan="Try.", verify="Say."),
                    next=dict(lesson=deepcopy(self.second), summary=["Read", "Try", "Recognize"]))

    def test_both_reports_use_the_actual_exercise_and_show_unassessed_objectives(self):
        page = self.page()
        info = evidence(*read_saved(page))
        submitted = info["submittedLesson"]
        self.assertEqual(submitted["steps"], self.first["diagnostic"]["challenge"]["steps"])
        self.assertNotIn("diagnostic", submitted)
        for data in (report(*read_saved(page)), info):
            self.assertEqual(data["objectives"], self.course["objectives"])
            record, = data["history"]
            self.assertEqual(record["diagnostic"]["route"], "challenge")
            probe, = record["diagnostic"]["probes"]
            self.assertEqual((probe["response"], probe["status"]), ("rain", "independent"))
            written, oral = record["checks"]
            self.assertEqual(written["task"], "Reversed")
            self.assertEqual(written["attempts"], ["O"])
            self.assertEqual(written["objectiveId"], "read")
            self.assertEqual(oral["status"], "reported")

    def test_changed_probe_invalidates_review_even_if_the_route_is_unchanged(self):
        reply = self.reply()
        self.probe["confidence"] = "confident"
        with self.assertRaisesRegex(ValueError, "changed"):
            revised_page(self.page(), reply)

    def test_optional_followup_keeps_the_selected_answer_without_grading_a_skip(self):
        diagnostic = self.first["diagnostic"]
        diagnostic["probes"].append(dict(self.first["steps"][0], minutes=1))
        for branch in (self.first, diagnostic["practice"], diagnostic["challenge"]):
            branch["steps"][0]["minutes"] -= 1
        second = dict(self.probe, input="1", confidence="confident", result="incorrect")
        self.entry["diagnostic"].update(attempts=[self.probe, second], route="practice")
        probes = report(*read_saved(self.page()))["history"][0]["diagnostic"]["probes"]
        self.assertEqual([item["response"] for item in probes], ["rain", "X"])
        second.update(result="skip")
        self.entry["diagnostic"]["route"] = "guided"
        decision = report(*read_saved(self.page()))["history"][0]["diagnostic"]
        self.assertEqual(decision["reason"], diagnostic["guidedReason"])
        self.assertNotIn("response", decision["probes"][1])
        self.assertEqual(decision["probes"][1]["status"], "unknown")

    def test_guess_hint_and_shown_solution_never_prove_independence(self):
        self.entry["diagnostic"]["route"] = "practice"
        self.entry["attempts"][0].update(tries=[1], shown=True)
        for confidence, hint, expected in [("guessing", False, "unknown"), (None, True, "supported")]:
            self.probe.update(confidence=confidence, hint=hint)
            record, = evidence(*read_saved(self.page()))["history"]
            probe, = record["diagnostic"]["probes"]
            self.assertEqual(probe["status"], expected)
            self.assertEqual(probe["confidence"], confidence)
            self.assertEqual(probe["hint"], hint)
            with self.assertRaises(ValueError):
                revised_page(self.page(), self.reply())

    def test_practical_probe_is_a_learner_report(self):
        task = dict(self.first["steps"][1], minutes=1)
        self.first["diagnostic"].update(probes=[task])
        self.entry["diagnostic"]["route"] = "practice"
        self.probe.update(input="I said rain.", result="met", criteria=[True])
        probe, = report(*read_saved(self.page()))["history"][0]["diagnostic"]["probes"]
        self.assertEqual(probe["status"], "reported")
        self.assertEqual(probe["response"], "I said rain.")
        self.assertEqual(probe["self_assessed"], [["I said rain.", True]])

    def test_opening_success_cannot_hide_a_supported_finish(self):
        self.entry["attempts"][0].update(tries=[0, 1])
        reply = self.reply()
        with self.assertRaisesRegex(ValueError, "latest check"):
            revised_page(self.page(), reply)
        reply["skills"][0]["status"] = "supported"
        revised_page(self.page(), reply)

    def test_correct_flag_alone_is_not_evidence_for_the_selected_task(self):
        self.entry["attempts"][0].update(tries=[0], ok=True)
        with self.assertRaisesRegex(ValueError, "latest check"):
            revised_page(self.page(), self.reply())

    def test_pending_check_has_no_lesson_evidence_or_review(self):
        self.probe.update(input="ra", result=None)
        self.entry.update(step=0, unlocked=0, finished="", actual=None)
        self.entry["diagnostic"]["route"] = None
        for attempt in self.entry["attempts"]:
            attempt.update(ok=False, tries=[], criteria=[], response="")
        info = evidence(*read_saved(self.page()))
        self.assertEqual(report(*read_saved(self.page()))["history"][0]["checks"], [])
        self.assertEqual(info["history"], [])
        self.assertNotIn("submittedLesson", info)
        self.assertNotIn("nextLesson", info)

    def test_inconsistent_saved_route_is_refused(self):
        self.entry["diagnostic"]["route"] = "guided"
        with self.assertRaisesRegex(ValueError, "route"):
            read_saved(self.page())

    def test_active_route_and_id_based_tutor_history_survive_replacement(self):
        reply = self.reply()
        reply["next"]["lesson"]["steps"][0].update(skill="New wording", title="Retitled")
        updated = revised_page(self.page(), reply)
        course, progress = read_saved(updated)
        self.assertEqual(progress["paths"], self.progress["paths"])
        info = evidence(course, progress)
        self.assertEqual([item["objectiveId"] for item in info["skills"]], ["read", "say"])
        self.assertTrue(all(item["skill"] == "Recall the word" for item in info["skills"]))
        self.assertEqual(info["nextLesson"]["steps"][0]["objectiveId"], "read")

    def test_reject_invented_duplicate_or_unsupported_observations(self):
        for key, status in [("absent", "unknown"), ("read", "independent"),
                            ("say", "independent"), ("write", "independent")]:
            reply = self.reply()
            reply["skills"][1].update(objectiveId=key, status=status)
            with self.subTest(key=key), self.assertRaises(ValueError):
                revised_page(self.page(), reply)

    def test_handoffs_preserve_required_checks_readings_and_diagnostic_boundaries(self):
        for field, value in [("objectiveId", "missing"), ("objectiveId", "read"),
                             ("readings", []), ("diagnostic", self.first["diagnostic"])]:
            reply = self.reply()
            replacement = reply["next"]["lesson"]
            target = replacement["steps"][1] if field == "objectiveId" else replacement
            target[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                revised_page(self.page(), reply)
            with self.subTest(field=field), self.assertRaises(ValueError):
                revise(self.page(), dict(number=2, lesson=replacement))

    def test_written_recognition_cannot_replace_a_spoken_check_with_the_same_id(self):
        reply = self.reply()
        replacement = reply["next"]["lesson"]
        replacement["steps"][1] = dict(replacement["steps"][0], objectiveId="say")
        with self.assertRaisesRegex(ValueError, "evidence type"):
            revised_page(self.page(), reply)
        with self.assertRaisesRegex(ValueError, "evidence type"):
            revise(self.page(), dict(number=2, lesson=replacement))

    def test_offline_revision_cannot_remove_unstarted_diagnostic(self):
        self.progress["paths"][0]["log"][0] = None
        replacement = deepcopy(self.first)
        del replacement["diagnostic"]
        replacement["steps"][0]["minutes"] += 1
        with self.assertRaisesRegex(ValueError, "diagnostic"):
            revise(self.page(), dict(number=1, lesson=replacement))

    def test_enough_time_for_one_check_cannot_displace_a_second_objective(self):
        self.entry["nextMinutes"] = 3
        info = evidence(*read_saved(self.page()))
        self.assertIn("replan", info)
        self.assertNotIn("nextLesson", info)
        reply = self.reply()
        del reply["next"]
        revised_page(self.page(), reply)

    def test_button_schema_and_normalization_retain_known_ids(self):
        info = evidence(*read_saved(self.page()))
        fields = schema(True, info["objectives"])["properties"]
        skill = fields["skills"]["items"]
        self.assertIn("objectiveId", skill["required"])
        self.assertEqual(skill["properties"]["objectiveId"]["enum"], ["read", "say", "write"])
        steps = fields["next"]["properties"]["steps"]["items"]["anyOf"]
        for step in steps:
            kind, = step["properties"]["kind"]["enum"]
            self.assertEqual("objectiveId" in step["required"], kind in ("choice", "answer", "practice"))
        reply = self.reply()
        # The local helper owns the revision, lesson number and reading assignments.
        reply = {k: reply[k] for k in ("mode", "skills", "feedback")}
        draft = reply["next"] = dict(deepcopy(self.second), title="Name it", activity="Compare", check="Say it")
        del draft["readings"]
        for step in draft["steps"]:
            step["skill"] = step["title"]

        def stub(command, **kwargs):
            shape = Path(command[command.index("--output-schema") + 1])
            self.assertEqual(json.loads(shape.read_text(encoding="utf-8"))["properties"], fields)
            output = Path(command[command.index("--output-last-message") + 1])
            output.write_text(json.dumps(reply), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        with patch("tutor_invoke.subprocess.run", side_effect=stub):
            course, _ = read_saved(revised_page(self.page(), generate("stub", info)))
        self.assertEqual(course["paths"][0]["lessons"][1]["readings"], ["guide"])
        self.assertIn("objectiveId", instructions(info))


if __name__ == "__main__":
    unittest.main()
