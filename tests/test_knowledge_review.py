"""Exercise the map decision through the portable and local review boundaries."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import attempt, cases, written
from review_exchange import exchange
from review_protocol import decode_response, request
from revise_workbook import revise
import test_source_review
from tutor_invoke import generate
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render


class KnowledgeReviewTests(unittest.TestCase):
    def setUp(self):
        name, self.course, self.progress, _, _ = next(c for c in cases() if c[0] == "Cleo")
        self.path = self.course["paths"][0]
        self.state = self.progress["paths"][0]
        self.first, self.second = self.path["lessons"]
        self.first["steps"][0]["objectiveId"] = "batch"
        self.course["objectives"][0]["prerequisites"] = ["batch"]
        self.probe = dict(written("Muffins", "Three muffins use 24 g of oats. How many grams for nine?",
                                  "72", "Find the number of batches.", "Each batch uses 24 g."),
                          label="Check", minutes=1)
        self.course["objectives"].append(dict(id="batch", area="Scaling", label="Count whole batches",
                                              criterion="Use the correct number of equal batches.",
                                              quickCheck=self.probe))
        self.ids = dict(objectiveId="batch", forObjectiveId="target")
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        self.draft.pop("adaptation")
        self.draft["skills"][0]["objectiveId"] = "batch"
        self.draft["prerequisite"] = self.ids
        self.draft["next"]["review"] = self.probe["prompt"]

    def info(self):
        return evidence(*read_saved(_render(self.course, self.progress)))

    def reply(self):
        return decode_response(self.info(), json.dumps(self.draft))

    def apply(self, reply):
        return read_saved(revised_page(_render(self.course, self.progress), reply))

    def test_prepared_probe_beats_confidence_and_keeps_the_key_local(self):
        info = self.info()
        self.assertNotIn("adaptation", info)
        self.assertEqual(info["openingGap"], dict(self.ids, status="supported", quickCheck=True))
        self.assertEqual(info["openingProbe"], {key: self.probe[key] for key in ("title", "prompt", "minutes")})
        packet = request(info)
        self.assertNotIn(self.probe["success"], json.dumps(packet))
        self.assertNotIn(self.probe["hint"], json.dumps(packet))
        self.assertIn("openingProbe.prompt", packet["instructions"])
        fields = packet["responseSchema"]["properties"]
        self.assertEqual(fields["mode"]["enum"], ["review"])
        self.assertEqual(fields["prerequisite"]["properties"]["objectiveId"]["enum"], ["batch"])
        course, progress = self.apply(self.reply())
        first, second = course["paths"][0]["lessons"]
        self.assertEqual(first["tutor"]["prerequisite"], info["openingGap"])
        self.assertEqual(second["review"], self.probe["prompt"])
        self.assertEqual(progress["paths"], self.progress["paths"])
        self.assertEqual(course["objectives"], self.course["objectives"])
        self.assertNotIn("openingGap", evidence(course, progress))

    def test_missing_wrong_or_unrequested_target_cannot_change_the_opening(self):
        for edit in (dict(mode="advance"), dict(prerequisite=None),
                     dict(prerequisite=dict(self.ids, objectiveId="target")),
                     dict(prerequisite=dict(self.ids, forObjectiveId="batch")),
                     dict(prerequisite=dict(self.ids, status="independent"))):
            with self.subTest(edit=edit):
                with self.assertRaises(ValueError):
                    decode_response(self.info(), json.dumps(dict(self.draft, **edit)))
                with self.assertRaises(ValueError):
                    self.apply(dict(self.reply(), **edit))
        reply = self.reply()
        reply["next"]["lesson"]["review"] = "Something unrelated."
        with self.assertRaisesRegex(ValueError, "prepared prerequisite"):
            self.apply(reply)
        self.state["personalization"] = dict(version=1, clearedThrough=0, decisions=[
            dict(lesson=1, check=1, status="corrected", text="Try drawing the groups.", targetLesson=2)])
        self.assertIn("openingCorrection", self.info())
        self.assertNotIn("openingGap", self.info())
        self.draft["correction"] = dict(lesson=1, check=1)
        self.draft.pop("prerequisite")
        with self.assertRaisesRegex(ValueError, "No prerequisite"):
            self.apply(dict(self.reply(), prerequisite=self.ids))

    def test_file_exchange_and_stubbed_cli_apply_identical_lesson(self):
        info = self.info()
        expected = self.apply(self.reply())

        def cli(command, **kwargs):
            guide, payload = command[-1], kwargs["input"].decode("utf-8")
            if guide == "-":
                guide, block = payload.split("\n\n<stdin>\n")
                payload, trailing = block.split("\n</stdin>\n")
                self.assertFalse(trailing)
            self.assertEqual(guide, request(info)["instructions"])
            self.assertEqual(json.loads(payload)["openingGap"], info["openingGap"])
            output = Path(command[command.index("--output-last-message") + 1])
            output.write_text(json.dumps(self.draft), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        with patch("tutor_invoke.subprocess.run", side_effect=cli):
            self.assertEqual(self.apply(generate("stub", info)), expected)
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            book = Path(temp) / "course.private.html"
            packet = Path(temp) / "request.private.json"
            reply = Path(temp) / "response.private.json"
            book.write_text(_render(self.course, self.progress), encoding="utf-8")
            exchange(book, packet)
            exported = json.loads(packet.read_text(encoding="utf-8"))
            self.assertEqual(exported["evidence"]["openingGap"], info["openingGap"])
            draft = dict(self.draft, requestId=exported["requestId"])
            reply.write_text(json.dumps(draft), encoding="utf-8")
            exchange(book, packet, reply)
            self.assertEqual(read_saved(book.read_text(encoding="utf-8")), expected)

    def test_short_window_reserves_every_check_and_switches_to_fresh_ungraded_probe(self):
        self.second.update(openingMinutes=2)
        self.second["steps"][0]["minutes"] = 2
        self.probe["minutes"] = 2
        with self.assertRaisesRegex(ValueError, "prepared prerequisite"):
            self.apply(self.reply())  # One minute is too short for the two-minute check.
        self.state["log"][0]["nextMinutes"] = 3
        info = self.info()
        self.assertFalse(info["openingGap"]["quickCheck"])
        self.assertNotIn("openingProbe", info)
        self.assertEqual(info["availableNextMinutes"], 3)
        draft = self.draft["next"]
        draft["steps"].pop(0)
        draft["steps"][0]["minutes"] = 1
        draft["review"] = self.second["review"]
        with self.assertRaisesRegex(ValueError, "fresh opening"):
            self.apply(self.reply())
        draft["review"] = "If a pan holds five rolls, how many full pans hold twenty rolls?"
        course, _ = self.apply(self.reply())
        first, second = course["paths"][0]["lessons"]
        self.assertFalse(first["tutor"]["prerequisite"]["quickCheck"])
        self.assertEqual(second["review"], draft["review"])
        self.assertEqual(course["paths"][0]["groups"][0]["sessions"][1][2], 3)
        self.state["log"][0]["actual"] = self.course["limit"]
        self.assertIn("replan", self.info())
        self.assertNotIn("openingGap", self.info())

    def test_planned_check_cannot_earn_credit_and_later_evidence_wins(self):
        self.draft["skills"][0]["status"] = "independent"
        with self.assertRaisesRegex(ValueError, "latest check"):
            self.apply(self.reply())
        self.draft["skills"][0]["status"] = "supported"
        gap = self.info()["openingGap"]
        self.course, self.progress = self.apply(self.reply())
        log = self.progress["paths"][0]["log"]
        entry = log[1] = dict(deepcopy(log[0]), mapOpening=gap, step=3, unlocked=3, actual=5,
                              attempts=[attempt("72"), attempt("28"), attempt("8", "12"), attempt(ok=False)])
        info = self.info()
        self.assertNotIn("openingGap", info)
        self.assertNotIn("review", info["submittedLesson"])
        self.assertEqual(info["history"][1]["mapCheck"]["status"], "independent")
        self.assertEqual(len(info["history"][1]["checks"]), 2)
        feedback = dict(mode="review", feedback=self.draft["feedback"],
                        skills=[dict(self.draft["skills"][0], status="independent")])
        self.apply(decode_response(info, json.dumps(feedback)))
        entry["attempts"][0] = attempt(ok=False, skipped=True)
        skipped = self.info()
        self.assertNotIn("mapCheck", skipped["history"][1])
        self.assertEqual(skipped["history"][1]["skippedMapCheck"], "batch")
        with self.assertRaisesRegex(ValueError, "latest check"):
            self.apply(decode_response(skipped, json.dumps(feedback)))
        # Even an earlier successful quick check cannot overrule a later supported attempt.
        entry["attempts"][0] = attempt("72")
        self.course["paths"][0]["lessons"][1]["steps"][1]["objectiveId"] = "batch"
        self.assertEqual(entry["mapOpening"], gap)
        with self.assertRaisesRegex(ValueError, "latest check"):
            self.apply(decode_response(self.info(), json.dumps(feedback)))

    def test_review_preserves_first_occurrence_of_each_scheduled_objective(self):
        self.course["objectives"].append(dict(id="check", area="Scaling", label="Verify", criterion="Check."))
        extra = dict(deepcopy(self.second["steps"][0]), objectiveId="check", minutes=1)
        self.second["steps"][0]["minutes"] -= 1
        self.second["steps"].insert(1, extra)
        self.draft["next"]["steps"][0]["objectiveId"] = "check"
        with self.assertRaisesRegex(ValueError, "original order"):
            self.apply(self.reply())

    def test_saved_copy_revision_cannot_change_the_map_tie_breaker(self):
        self.course["objectives"].append(dict(id="check", area="Scaling", label="Verify", criterion="Check."))
        extra = dict(deepcopy(self.second["steps"][0]), objectiveId="check", minutes=1)
        self.second["steps"][0]["minutes"] -= 1
        self.second["steps"].insert(1, extra)
        page = _render(self.course, self.progress)
        changed = deepcopy(self.second)
        changed["steps"][:2] = reversed(changed["steps"][:2])
        with self.assertRaisesRegex(ValueError, "original order"):
            revise(page, dict(number=2, lesson=changed))

    def test_unresolved_source_cannot_supply_a_prerequisite(self):
        sample = test_source_review.SourceReviewTests()
        sample.setUp()
        sample.course["objectives"][2]["prerequisites"] = ["time"]
        self.assertNotIn("openingGap", sample.info())
        self.assertNotIn("Two!", json.dumps(request(sample.info())))

    def test_fresh_check_cannot_replay_an_earlier_prerequisite_question(self):
        name, course, progress, _, _ = next(c for c in cases() if c[0] == "Hana")
        first = course["paths"][0]["lessons"][0]["steps"][0]
        first["objectiveId"] = "plural"
        progress["paths"][0]["log"][0]["attempts"][0]["confidence"] = "unsure"
        course["objectives"][0]["prerequisites"] = ["plural"]
        course["objectives"].append(dict(id="plural", area="Grammar", label="Plural subject",
                                          criterion="Choose the verb for a plural subject."))
        page = _render(course, progress)
        info = evidence(*read_saved(page))
        self.assertEqual(info["openingGap"]["status"], "uncertain")
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        draft.pop("adaptation")
        draft["prerequisite"] = dict(objectiveId="plural", forObjectiveId="target")
        draft["next"]["review"] = first["prompt"]
        with self.assertRaisesRegex(ValueError, "fresh opening"):
            revised_page(page, decode_response(info, json.dumps(draft)))

    def test_unobserved_storytelling_foundation_gets_a_fresh_check_without_credit(self):
        name, course, progress, _, _ = next(c for c in cases() if c[0] == "Nia")
        course["objectives"][0]["prerequisites"] = ["cause"]
        course["objectives"].append(dict(id="cause", area="Storytelling", label="Tell a cause",
                                          criterion="Name the event that forced a change."))
        page = _render(course, progress)
        info = evidence(*read_saved(page))
        target = dict(objectiveId="cause", forObjectiveId="target")
        self.assertEqual(info["openingGap"], dict(target, status="untested", quickCheck=False))
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        draft.pop("adaptation")
        draft["prerequisite"] = target
        updated, _ = read_saved(revised_page(page, decode_response(info, json.dumps(draft))))
        first, second = updated["paths"][0]["lessons"]
        self.assertEqual(first["tutor"]["skills"][0]["status"], "reported")
        self.assertEqual(second["steps"][0]["kind"], "practice")
        draft["skills"][0].update(objectiveId="cause", status="reported")
        with self.assertRaisesRegex(ValueError, "latest check"):
            revised_page(page, decode_response(info, json.dumps(draft)))


if __name__ == "__main__":
    unittest.main()
