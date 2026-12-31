"""Offline source checks for reviews and portable lesson revisions."""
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
from tutor_invoke import generate, instructions, normalize, schema
from tutor_review import evidence, revised_page
from tutor_server import _render


class SourceReviewTests(unittest.TestCase):
    def setUp(self):
        # Two fictional handouts disagree. Clarity can still be practiced.
        sources = [dict(id=k, issuer="School", edition="1", title=k, section="Time",
                        url="https://example.org/" + k, scope="Speech",
                        checkedOn="2001-01-01", reviewOn="9999-12-31",
                        authority="controlling") for k in ("notice", "rules")]
        conflict = dict(id="limit", statement="Maximum length", applicability="Speech event",
                        sourceIds=["notice", "rules"], role="requirement", status="conflict",
                        issue="Ask the school whether the two- or three-minute limit applies.")
        reference = dict(id="order", statement="Open with the point.", applicability="Speech",
                         sourceIds=["rules"], role="reference", status="verified")
        timing = dict(kind="answer", minutes=2, claimIds=["limit"], objectiveId="time",
                      title="Timing", label="Timing", prompt="How many minutes?",
                      answers=["2"], retry="Try again.", hint="Use the notice.", success="Two!")
        clarity = dict(kind="choice", minutes=2, claimIds=["order"], objectiveId="clarity",
                       title="Clarity", label="Pick", prompt="What comes first?",
                       choices=["The point", "Examples"], feedback=["Yes", "Try again"], correct=0)
        speech = dict(kind="practice", minutes=2, claimIds=[], objectiveId="delivery",
                      title="Rehearse", label="Try", prompt="Speak a sentence.",
                      hint="Slow down.", criteria=["I paused."])
        reflect = dict(kind="reflect", minutes=1, claimIds=[], title="Revise", label="Revise",
                       prompt="What could improve?", rubric="Identify a pause.")
        self.first = dict(readings=["notice", "rules"], steps=[timing, clarity, speech, reflect])
        self.second = dict(deepcopy(self.first), openingMinutes=1, review="Rehearse.", advance="Apply.")
        sessions = [["Today", 7, 7, "Speak", "Practice", "Explain"],
                    ["Tomorrow", 8, 8, "Speak", "Practice", "Explain"]]
        path = dict(name="Speak", detail="An event", goal="Tell a story", omit="No audience",
                    groups=[dict(label="A", title="Now", sessions=sessions)],
                    lessons=[self.first, self.second])
        self.course = dict(id="event", title="Speak", request="Practice", facts=["Fictional"],
                           question="Ready?", rhythm="Daily", limit=15, paths=[path],
                           sources=sources, claims=[conflict, reference],
                           objectives=[dict(id=k, label=k, area="Oral", criterion=k)
                                       for k in ("time", "clarity", "delivery")])
        attempts = [dict(ok=True, hint=False, shown=False, tries=[], criteria=[]) for _ in range(4)]
        attempts[0].update(tries=["2"])
        attempts[1].update(tries=[0])
        attempts[2].update(criteria=[True])
        self.entry = dict(attempts=attempts, finished="today", actual=None, step=3, unlocked=3,
                          self="ready", notes="I paused.")
        self.progress = dict(format=2, revision=1, version=1, active=0, id="event",
                             paths=[dict(week=0, log=[self.entry, None])])

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.page()))

    def reply(self):
        info = self.info()
        return dict(number=1, basis=info["basis"], mode="review", feedback=dict(
                    observed="Clear.", focus="Pause.", plan="Rehearse.", verify="Speak."),
                    skills=[dict(objectiveId="clarity", evidence="You led with the point.",
                                 status="independent", probe="Give an example.")],
                    next=dict(lesson=deepcopy(self.second), summary=["Speak", "Try", "Explain"]))

    def test_known_conflict_does_not_retire_a_review_of_a_different_skill(self):
        reply = self.reply()
        reply["skills"].append(dict(objectiveId="time", status="unknown",
                                    evidence="The notices conflict.", probe="Confirm the limit."))
        info = evidence(*read_saved(revised_page(self.page(), reply)))
        review = info["history"][0]["review"]
        self.assertNotIn("historical", review)
        self.assertEqual(review["skills"][0]["status"], "independent")
        self.assertTrue(review["skills"][1]["ungraded"])

    def test_conflict_withholds_key_and_preserves_independent_communication(self):
        info = self.info()
        for result in (info, report(*read_saved(self.page()))):
            self.assertEqual(result["claims"], self.course["claims"])
            self.assertEqual(result["sources"], self.course["sources"])
            self.assertEqual(set(result["claimIssues"]), {"limit"})
            time, clarity, delivery = result["history"][0]["checks"]
            self.assertIsNone(time["checked"])
            self.assertTrue(time["ungraded"])
            self.assertEqual(time["attempts"], ["2"])
            self.assertEqual(time["status"], "unknown")
            self.assertEqual(time["claimIssues"], result["claimIssues"])
            self.assertEqual(clarity["status"], "independent")
            self.assertEqual(clarity["claimIds"], ["order"])
            self.assertEqual(delivery["status"], "reported")
        for lesson in ("submittedLesson", "nextLesson"):
            self.assertNotIn("answers", info[lesson]["steps"][0])
            self.assertNotIn("success", info[lesson]["steps"][0])
        self.assertEqual(self.first["steps"][0]["answers"], ["2"])

    def test_no_credit_for_ungraded_work_or_retained_checklist(self):
        self.entry["attempts"][0].update(ungraded=True, ok=False, tries=[], discussion="Ask the school.")
        self.first["steps"][2].update(claimIds=["limit"])
        self.first["steps"][-1].update(claimIds=["limit"])
        info = self.info()
        record = info["history"][0]
        self.assertEqual(record["checks"][0]["discussion"], "Ask the school.")
        self.assertNotIn("self_assessed", record["checks"][2])
        self.assertIsNone(record["self_rating"])
        self.assertNotIn("rubric", info["submittedLesson"]["steps"][-1])
        for obj, status in (("time", "independent"), ("delivery", "reported")):
            reply = self.reply()
            reply["skills"][0].update(objectiveId=obj, status=status)
            with self.assertRaisesRegex(ValueError, "latest check"):
                revised_page(self.page(), reply)

    def test_a_skipped_or_historical_diagnostic_never_grades_a_blocked_claim(self):
        probe = dict(self.first["steps"][0], minutes=1)
        self.first["steps"][0]["minutes"] -= 1
        self.first["diagnostic"] = dict(
            probes=[probe], guidedReason="Review.", practice=dict(reason="Try.", steps=self.first["steps"]),
            challenge=dict(reason="Transfer.", steps=self.first["steps"]))
        for result, route in (("skip", "guided"), ("correct", "challenge")):
            attempt = dict(result=result, input="2", hint=False, confidence=None, criteria=None)
            self.entry.update(diagnostic=dict(attempts=[attempt], route=route))
            item = self.info()["history"][0]["diagnostic"]["probes"][0]
            self.assertEqual(item["status"], "unknown")
            self.assertTrue(item["ungraded"])
            self.assertNotIn("answers", item["task"])
            self.assertNotIn(item["result"], ("correct", "incorrect"))

    def test_expiry_invalidates_draft_and_withholds_current_credit_without_rewriting_history(self):
        reply = self.reply()
        course, progress = read_saved(revised_page(self.page(), reply))
        with patch("source_check._as_of", return_value="9999-12-31"):
            with self.assertRaisesRegex(ValueError, "changed"):
                revised_page(self.page(), reply)
            info = evidence(course, progress)
            self.assertEqual(info["skills"][0]["status"], "unknown")
            self.assertEqual(info["history"][0]["checks"][1]["status"], "unknown")
            self.assertTrue(info["submittedLesson"]["tutor"]["historical"])
            self.assertEqual(info["history"][0]["review"]["skills"][0]["status"], "unknown")
            self.assertEqual(course["paths"][0]["lessons"][0]["tutor"]["skills"][0]["status"],
                             "independent")
            self.assertEqual(progress["paths"], self.progress["paths"])

    def reviewed_delivery(self):
        self.first["steps"][1]["claimIds"] = []
        self.first["steps"][2]["claimIds"] = ["order"]
        self.entry["attempts"][1]["reasoning"] = "I always pick the first one."
        reply = self.reply()
        reply["skills"] = [dict(objectiveId="delivery", status="reported",
                                evidence="I paused.", probe="Again.")]
        reply["feedback"]["answerReviews"] = [
            dict(check=2, result="valid", method="flawed", basis="",
                 explanation="The first one does not always work.", methodQuote="always pick the first one")]
        return read_saved(revised_page(self.page(), reply))

    def test_expired_skill_retires_method_evidence_from_the_same_review(self):
        course, progress = self.reviewed_delivery()

        def clarity(info):
            return next(item for item in info["learningMeasurement"]["items"]
                        if item["objectiveId"] == "clarity")

        self.assertEqual(clarity(evidence(course, progress))["action"], "repair")
        with patch("source_check._as_of", return_value="9999-12-31"):
            expired = evidence(course, progress)
            self.assertTrue(expired["history"][0]["review"]["historical"])
            item = clarity(expired)
            self.assertEqual(item["latest"]["outcome"], "independent")
            self.assertNotIn("method", item["latest"])
            self.assertNotIn("openRules", item)
            self.assertEqual(item["action"], "explain")

    def test_revisions_cannot_reassign_remove_or_change_bound_work(self):
        for edit in (dict(answers=["3"]), dict(claimIds=[]), dict(claimIds=["order"]),
                     dict(objectiveId="clarity"), dict(prompt="This is a new rule."),
                     dict(kind="keep", stepNumber=2)):
            reply = self.reply()
            lesson = reply["next"]["lesson"]
            lesson["steps"][0].update(edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                revised_page(self.page(), reply)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                revise(self.page(), dict(number=2, lesson=lesson))

    def test_reject_claim_edits_and_new_self_contained_task_for_withheld_objective(self):
        for field in ("claims", "sources", "sourceNote", "claimIssues"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                revised_page(self.page(), dict(self.reply(), **{field: []}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                revise(self.page(), dict(number=2, lesson=dict(self.second, **{field: []})))
        reply = self.reply()
        steps = reply["next"]["lesson"]["steps"]
        steps[0]["minutes"] -= 1
        steps.insert(1, dict(steps[0], claimIds=[]))
        with self.assertRaisesRegex(ValueError, "self-contained"):
            revised_page(self.page(), reply)

    def test_kept_work_can_be_retimed_and_independent_work_adapted(self):
        reply = self.reply()
        lesson = reply["next"]["lesson"]
        lesson["steps"][0] = dict(kind="keep", stepNumber=1, minutes=1)
        lesson["steps"][2].update(minutes=3, prompt="Describe your day aloud.")
        for result in (revised_page(self.page(), reply), revise(self.page(), dict(number=2, lesson=lesson))):
            course, progress = read_saved(result)
            self.assertEqual(course["claims"], self.course["claims"])
            self.assertEqual(course["sources"], self.course["sources"])
            tasks = course["paths"][0]["lessons"][1]["steps"]
            self.assertEqual(tasks[0], dict(self.second["steps"][0], minutes=1))
            self.assertEqual(tasks[2]["prompt"], "Describe your day aloud.")
            self.assertEqual(progress["paths"], self.progress["paths"])

    def test_keep_references_reject_injection_and_reordering(self):
        for n in (False, 0, 2, 3, 5):
            reply = self.reply()
            reply["next"]["lesson"]["steps"][0] = dict(kind="keep", stepNumber=n, minutes=2)
            with self.subTest(stepNumber=n), self.assertRaises(ValueError):
                revised_page(self.page(), reply)
        reply = self.reply()
        reply["skills"][0]["claimIds"] = ["limit"]
        with self.assertRaisesRegex(ValueError, "source information"):
            revised_page(self.page(), reply)

    def test_model_draft_cannot_silently_downgrade_a_claim_to_self_contained(self):
        reply = self.reply()
        reply["next"] = dict(self.second, title="Speak", activity="Try", check="Explain")
        with self.assertRaisesRegex(ValueError, "claims"):
            normalize(self.info(), reply)

    def test_time_budget_reserves_every_untouched_source_step(self):
        self.second["steps"][1]["objectiveId"] = "time"
        self.entry["nextMinutes"] = 4
        self.assertIn("replan", self.info())
        self.entry["nextMinutes"] = 5
        self.assertIn("nextLesson", self.info())

    def test_stubbed_button_preserves_source_links_and_suppresses_keys(self):
        info = self.info()
        reply = self.reply()
        draft = dict(reply["next"]["lesson"], title="Speak", activity="Try", check="Explain")
        draft["steps"][:2] = [dict(kind="keep", minutes=2, stepNumber=i) for i in (1, 2)]
        for item in draft["steps"][2:]:
            del item["claimIds"]
            item["skill"] = item["title"]
        del draft["readings"]
        reply = {k: reply[k] for k in ("mode", "skills", "feedback")}
        reply["next"] = draft

        def stub(command, **kwargs):
            self.assertEqual(command[command.index("--web-search") + 1], "disabled")
            self.assertNotIn("Two!", kwargs["input"].decode())
            output = Path(command[command.index("--output-last-message") + 1])
            output.write_text(json.dumps(reply), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        self.assertIn("claimIssues", instructions(info))
        self.assertIn("stepNumber", json.dumps(schema(True, info["objectives"], info["claims"])))
        with patch("tutor_invoke.subprocess.run", side_effect=stub):
            course, _ = read_saved(revised_page(self.page(), generate("stub", info)))
        self.assertEqual(course["paths"][0]["lessons"][1]["readings"], ["notice", "rules"])


if __name__ == "__main__":
    unittest.main()
