"""Provider-independent teaching decisions on invented work, without live models."""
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
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from question_review import findings, worksheet
from question_signals import signals
from learner_cases import attempt, cases
from review_exchange import exchange
from review_protocol import decode_response, request
import test_source_review
from tutor_invoke import generate
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render


def options(topic):
    return dict(level="core", minutes=1, options=[
        dict(method="worked", title="Walk through it", explanation="Find the amount for one.",
             example=f"{topic} example. Two rolls use 12 g, so each roll uses 6 g."),
        dict(method="visual", title="Group the portions", explanation="Draw a box per serving.",
             example=f"{topic} diagram. [6 g] [6 g] [6 g] makes 18 g.")])


def keep(number, minutes):
    return dict(kind="keep", stepNumber=number, minutes=minutes)


class TeachingReviewTests(unittest.TestCase):
    def setUp(self):
        name, self.course, self.progress, _, _ = next(row for row in cases() if row[0] == "Cleo")
        self.path = self.course["paths"][0]
        self.state = self.progress["paths"][0]
        self.first, self.next = self.path["lessons"]
        self.first["steps"][0]["teaching"] = options("First")
        self.entry = self.state["log"][0]
        self.entry["attempts"][0]["teaching"] = dict(seen=["worked"], done=True)
        self.protected = self.next["steps"][0]
        self.protected.update(teaching=options("Future"), code="local exercise",
                              hint="Check the total for the original batch.")
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        self.draft["teaching"] = dict(objectiveId="target", method="visual")
        self.draft["feedback"]["plan"] = "You retried with the worked example. Let's try a diagram next."
        self.steps = self.draft["next"]["steps"]
        self.steps[:2] = [keep(1, 3)]

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.page()))

    def reply(self):
        return decode_response(self.info(), json.dumps(self.draft))

    def apply(self, reply):
        return read_saved(revised_page(self.page(), reply))

    def test_use_what_was_tried_without_disclosing_the_protected_question(self):
        info = self.info()
        plan = info["teachingPlan"]
        self.assertEqual(plan["method"], "visual")
        self.assertEqual(plan["stats"][0], dict(method="worked", attempts=1, independent=0))
        self.assertEqual(info["teachingHistory"][0]["outcome"], "miss")
        self.assertEqual(info["adaptation"]["action"], "contrast")
        packet = request(info)
        self.assertIn("teachingHistory", packet["instructions"])
        self.assertIn("teachingPlan.stepNumber", packet["instructions"])
        self.assertIn("First example.", json.dumps(packet))
        for secret in ("Future example.", "Future diagram.", "First diagram.", self.protected["prompt"],
                       self.protected["code"], self.protected["success"], self.protected["hint"]):
            self.assertNotIn(secret, json.dumps(packet))
        props = packet["responseSchema"]["properties"]["teaching"]["properties"]
        self.assertEqual(props["method"]["enum"], ["visual"])
        self.assertEqual(props["objectiveId"]["enum"], ["target"])
        self.assertEqual(self.info(), info)  # Producing a packet never mutates the course.
        original = deepcopy(self.protected)
        updated, progress = self.apply(self.reply())
        first, second = updated["paths"][0]["lessons"]
        self.assertEqual(first["tutor"]["teaching"], self.draft["teaching"])
        self.assertEqual(second["steps"][0], original)
        self.assertEqual(progress["paths"], self.progress["paths"])
        self.assertNotIn("teachingPlan", evidence(updated, progress))

    def test_reply_cannot_replace_the_decision_or_invent_exposure(self):
        reply = self.reply()
        for edit in (None, dict(method="worked", objectiveId="target"),
                     dict(method="visual", objectiveId="other"),
                     dict(self.draft["teaching"], attempts=3)):
            with self.subTest(edit=edit):
                raw, direct = deepcopy(self.draft), deepcopy(reply)
                if edit is None:
                    del raw["teaching"], direct["teaching"]
                else:
                    raw["teaching"] = direct["teaching"] = edit
                with self.assertRaises(ValueError):
                    decode_response(self.info(), json.dumps(raw))
                with self.assertRaisesRegex(ValueError, "teaching method"):
                    self.apply(direct)
        self.state["teachingPreferences"] = {"target": "worked"}
        with self.assertRaisesRegex(ValueError, "changed since inspection"):
            self.apply(reply)
        self.assertEqual(self.info()["teachingPlan"]["reason"], "preference")
        self.draft["teaching"]["method"] = "worked"
        self.apply(self.reply())

    def test_future_debrief_and_openings_cannot_disclose_a_protected_solution(self):
        reflection = self.next["steps"][-1]
        reflection.update(prompt="Why did three loaves use 12 g?", rubric="Verify the 12 g total.")
        self.next.update(review="Compare the total with 12 g.", source="print('12 g')", run="Use Python.")
        info = self.info()
        self.assertEqual(info["nextLesson"]["steps"][-1], dict(kind="reflect", minutes=1))
        self.assertEqual(info["nextLesson"]["openingMinutes"], 1)
        packet = json.dumps(request(info))
        for secret in (reflection["prompt"], reflection["rubric"], self.next["review"], self.next["source"]):
            self.assertNotIn(secret, packet)
        # Local validation still checks the full original even though the model cannot see it.
        reply = self.reply()
        reply["skills"][0]["probe"] = reply["next"]["lesson"]["review"] = self.next["review"]
        with self.assertRaisesRegex(ValueError, "fresh opening"):
            self.apply(reply)

    def test_reviewing_previous_work_hides_an_in_progress_teaching_lesson(self):
        started = self.state["log"][1] = dict(
            step=0, unlocked=0, finished=None, self="", notes="Unfinished notes", actual=None,
            attempts=[attempt(ok=False) for _ in range(1 + len(self.next["steps"]))])
        info = self.info()
        self.assertEqual([item["number"] for item in info["history"]], [1])
        self.assertNotIn("nextLesson", info)
        self.assertNotIn("teachingPlan", info)
        packet = json.dumps(request(info))
        for secret in (self.protected["prompt"], self.protected["title"], started["notes"]):
            self.assertNotIn(secret, packet)
        feedback = {key: self.draft[key] for key in ("mode", "skills", "feedback")}
        reply = decode_response(info, json.dumps(feedback))
        _, progress = self.apply(reply)
        self.assertEqual(progress["paths"][0]["log"][1], started)
        started["notes"] = "A new private note"
        with self.assertRaisesRegex(ValueError, "changed since inspection"):
            self.apply(reply)

    def test_no_hidden_check_can_be_retaught_retimed_or_replaced(self):
        for bad in ([], [keep(1, 2)], [keep(1, 3)] * 2, [self.protected],
                    [keep(2, 3)], [dict(keep(1, 3), teaching=options("Changed"))]):
            with self.subTest(steps=bad):
                reply = self.reply()
                reply["next"]["lesson"]["steps"][:1] = bad
                with self.assertRaisesRegex(ValueError, "teaching|step by number"):
                    self.apply(reply)
        # Free up one minute to fit an extra check ahead of the protected one.
        self.path["groups"][0]["sessions"][1][1:3] = [6, 6]
        self.next["openingMinutes"] = 2
        self.course["limit"] += 1
        reply = self.reply()
        extra = dict(self.protected, minutes=1, prompt="A different question")
        del extra["teaching"]
        reply["next"]["lesson"]["steps"].insert(0, extra)
        with self.assertRaisesRegex(ValueError, "first check"):
            self.apply(reply)

    def test_short_window_keeps_feedback_without_a_partial_experiment(self):
        self.entry["nextMinutes"] = 4  # Needs 1 opening, 3 protected minutes and 1 reflection.
        info = self.info()
        self.assertIn("replan", info)
        self.assertIn("teachingHistory", info)
        self.assertNotIn("teachingPlan", info)
        self.assertNotIn("nextLesson", info)
        feedback = {key: self.draft[key] for key in ("mode", "skills", "feedback")}
        reply = decode_response(info, json.dumps(feedback))
        self.apply(reply)
        with self.assertRaisesRegex(ValueError, "No teaching"):
            self.apply(dict(reply, teaching=self.draft["teaching"]))

    def test_source_requirements_and_the_map_can_coexist_with_an_unscored_rehearsal(self):
        sample = test_source_review.SourceReviewTests()
        sample.setUp()
        sample.course["objectives"][2]["prerequisites"] = ["pause"]
        sample.course["objectives"].append(dict(id="pause", label="Pause", area="Speaking",
                                                 criterion="Leave a pause after a key point."))
        sample.second["steps"][2]["teaching"] = dict(level="core", minutes=1, options=[
            dict(method="visual", title="Mark a pause", explanation="Draw a break between ideas.",
                 example="Train late | Call ahead"),
            dict(method="experiment", title="Vary the pace", explanation="Try with and without a pause.",
                 example="Say 'A delay. I called ahead.' Compare the rhythm.")])
        sample.entry["nextMinutes"] = 5
        self.assertIn("replan", sample.info())
        sample.entry["nextMinutes"] = 6
        info = sample.info()
        self.assertEqual(info["openingGap"]["objectiveId"], "pause")
        self.assertEqual(info["teachingPlan"]["stepNumber"], 3)
        self.assertNotIn("Two!", json.dumps(request(info)))
        reply = sample.reply()
        draft = dict(mode="review", feedback=reply["feedback"], skills=reply["skills"],
                     prerequisite=dict(objectiveId="pause", forObjectiveId="delivery"),
                     teaching=dict(objectiveId="delivery", method="visual"),
                     next=dict(title="Speak", activity="Pause between ideas", check="Explain your choice",
                               openingMinutes=1, review="Where would you pause when listing three items?",
                               advance="Give a new example.", steps=[keep(1, 1), keep(2, 1), keep(3, 2),
                               dict(kind="reflect", title="Compare", skill="Reflection", minutes=1,
                                    label="Explain", prompt="Which pause worked?", rubric="Give one reason.")]))
        result, _ = read_saved(revised_page(sample.page(), decode_response(info, json.dumps(draft))))
        first, second = result["paths"][0]["lessons"]
        self.assertEqual(first["tutor"]["teaching"], draft["teaching"])
        self.assertEqual(first["tutor"]["prerequisite"], info["openingGap"])
        self.assertEqual(second["steps"][2], sample.second["steps"][2])
        for index in (0, 1):
            self.assertEqual(second["steps"][index], dict(sample.second["steps"][index], minutes=1))

    def test_corrections_and_resets_survive_the_teaching_plan(self):
        self.entry["attempts"][0]["teaching"]["feedback"] = "change"
        self.state["personalization"] = dict(version=1, clearedThrough=0, decisions=[
            dict(lesson=1, check=1, status="corrected", targetLesson=2, text="Check the serving size.")])
        info = self.info()
        self.assertIn("openingCorrection", info)
        self.assertEqual(info["teachingHistory"][0]["feedback"], "change")
        self.assertEqual(info["teachingPlan"]["reason"], "change")
        self.draft.pop("adaptation")
        self.draft["correction"] = dict(lesson=1, check=1)
        self.apply(self.reply())
        self.state["personalization"] = dict(version=1, clearedThrough=1, decisions=[])
        info = self.info()
        self.assertEqual(info["teachingHistory"], [])
        self.assertEqual(info["teachingPlan"]["reason"], "start")
        self.assertNotIn("First example.", json.dumps(info))
        self.assertNotIn('"feedback": "change"', json.dumps(info))
        self.assertEqual(info["history"][0]["checks"][0]["attempts"], ["360", "180"])

    def test_file_exchange_and_stubbed_cli_produce_the_same_workbook(self):
        info = self.info()
        expected = self.apply(self.reply())

        def fake_provider(command, **kwargs):
            payload = kwargs["input"].decode("utf-8")
            if command[-1] == "-":
                # Longer guides and host paths can move instructions to stdin.
                guide, payload = payload.split("\n\n<stdin>\n")
                self.assertIn("teachingPlan", guide)
                payload, trailing = payload.split("\n</stdin>\n")
                self.assertFalse(trailing)
            self.assertEqual(json.loads(payload)["teachingPlan"], info["teachingPlan"])
            output = Path(command[command.index("--output-last-message") + 1])
            output.write_text(json.dumps(self.draft), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        with patch("tutor_invoke.subprocess.run", side_effect=fake_provider):
            self.assertEqual(self.apply(generate("stub", info)), expected)
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            book = Path(temp) / "work.private.html"
            packet = Path(temp) / "request.private.json"
            reply = Path(temp) / "reply.private.json"
            book.write_text(self.page(), encoding="utf-8")
            exchange(book, packet)
            exported = json.loads(packet.read_text(encoding="utf-8"))
            self.assertEqual(exported["evidence"]["teachingHistory"], info["teachingHistory"])
            reply.write_text(json.dumps(dict(self.draft, requestId=exported["requestId"])), encoding="utf-8")
            exchange(book, packet, reply)
            self.assertEqual(read_saved(book.read_text(encoding="utf-8")), expected)


def choice():
    return dict(kind="choice",
                prompt="An event desk has two paths. One needs a tablet and the lobby relay. "
                       "The other needs a desk terminal and the lobby relay. "
                       "Each listed part must work. Which single loss disables both?",
                choices=["No single loss", "a tablet", "a desk terminal", "the lobby relay"],
                correct=3, feedback=["Both depend on it.", "The terminal remains.", "The tablet remains.",
                                     "The paths share a dependency."])


def methods():
    return [dict(method="worked", title="Compare requirements",
                 explanation="List both sets of requirements.",
                 example="A needs a desk and power. B needs a radio and power. "
                         "Underline what appears twice. A power failure stops both."),
            dict(method="contrast", title="Test the alternatives",
                 explanation="Compare what still works if each part fails.",
                 example="Two rooms share a printer. A spare in one room lets printing continue.")]


def warnings(task):
    return [code for code, _ in signals(task)]


class TeachingQuestionReviewTests(unittest.TestCase):
    def test_repeated_phrase_can_give_away_a_choice_even_when_others_appear(self):
        task = choice()
        original = deepcopy(task)
        self.assertEqual(warnings(task), ["option-repeat"])
        self.assertEqual(signals(task), signals(dict(task, correct=1)))
        self.assertEqual(task, original)
        for text in task["choices"] + [task["prompt"]]:
            self.assertNotIn(text, repr(signals(task)))

    def test_repeated_text_in_one_preceding_example_is_enough(self):
        task = dict(choice(), prompt="Which resource would interrupt both tasks?",
                    choices=["desk", "radio", "power"], correct=2,
                    feedback=["Only A.", "Only B.", "Both need it."])
        self.assertEqual(warnings(task), [])
        lesson = dict(title="Before starting", text="Consider a pair of tasks.", example=methods()[0]["example"])
        self.assertEqual(warnings(dict(task, coach=dict(reading=lesson))), ["option-repeat"])
        self.assertEqual(warnings(dict(task, teaching=dict(options=methods()))), ["option-repeat"])
        # A later model comparison is not material displayed before the question.
        self.assertEqual(warnings(dict(task, coach=dict(transfer=dict(comparison=lesson["example"])))), [])

    def test_separate_explanations_and_overlapping_or_tied_labels_do_not_count(self):
        task = choice()
        task["prompt"] = ("A tablet uses the lobby relay. A desk terminal uses the lobby relay. "
                          "A tablet has a separate battery. Does losing a desk terminal interrupt both?")
        self.assertNotIn("option-repeat", warnings(task))
        task["prompt"] = "Which resource would affect both?"
        options = methods()
        options[0]["example"] = "A tablet uses the lobby relay."
        options[1]["example"] = "A desk terminal uses the lobby relay."
        self.assertNotIn("option-repeat", warnings(dict(task, teaching=dict(options=options))))
        self.assertNotIn("option-repeat", warnings(dict(task, prompt="A tablet was listed in a tabletops log.")))
        self.assertNotIn("option-repeat", warnings(dict(task, code="x = 1", prompt=choice()["prompt"])))

    def test_unicode_boundaries_and_no_nested_terms(self):
        task = dict(choice(), choices=["el café", "la leche", "el zumo"],
                    prompt="EL CAFE\u0301 lleva la leche. El café acompaña el zumo.")
        self.assertIn("option-repeat", warnings(task))
        task.update(choices=["blue", "blue clay", "red clay"], prompt="Blue clay, red clay and blue pigment.")
        self.assertNotIn("option-repeat", warnings(task))

    def test_blocked_sources_withhold_a_topic_and_its_example(self):
        from test_source_check import sample
        course = sample()
        step = dict(kind="trace", title="Story", prompt="Time the story.", claimIds=["limit"],
                    lines=[["Read the notice.", "Wait for verification.", "Pending."]],
                    topic=dict(title="Limits", sections=[dict(title="Club", text="Pending rule.")],
                               example=dict(title="Last contest", text="OLD_RULE")))
        course["paths"][0]["lessons"][0]["steps"].insert(0, step)
        form = worksheet(course)
        visible = next(r["view"] for r in form["items"] if r["kind"] == "trace")
        self.assertTrue(visible["discussionOnly"])
        self.assertNotIn("OLD_RULE", repr(form))

    def test_topic_examples_only_reach_the_corresponding_exercises(self):
        topic = dict(title="Parts", sections=[], example=dict(title="Power", text=methods()[0]["example"]))
        trace = dict(kind="trace", prompt="Read each condition.", topic=topic)
        task = dict(choice(), prompt="Which resource fails?", choices=["desk", "radio", "power"],
                    objectiveId="dependency", correct=2)
        def flagged(*entries):
            return [place for place, code, _ in findings(entries) if code == "option-repeat"]
        opening = ("day.steps[0]", trace)
        own = ("day.steps[1]", task)
        self.assertEqual(flagged(opening, own), [own[0]])
        extra = ("day.steps[2]", dict(kind="trace", prompt="Draw two paths."))
        last = ("day.steps[3]", task)
        self.assertEqual(flagged(opening, extra, last), [])
        topic["objectives"] = ["dependency"]
        self.assertEqual(flagged(opening, extra, last), [last[0]])
        self.assertEqual(flagged(opening, (own[0], dict(task, objectiveId="other"))), [])
        self.assertEqual(flagged(opening, ("day.diagnostic.practice.steps[0]", task)), [])

    def test_worksheet_covers_all_teaching_text_and_no_internal_fields(self):
        course = json.loads((SKILL / "references/starter.json").read_text(encoding="utf-8"))
        trace, step, _ = course["paths"][0]["lessons"][0]["steps"]
        section = dict(title="A single point", text="Check what remains available.")
        example = dict(title="Press room", text="The copies share a printer.")
        trace["topic"] = dict(title="Dependencies", sections=[section], example=example)
        options = methods()
        options[0]["sections"] = [section]
        options.append(dict(method="visual", title="Workspace", explanation="Compare the lines.",
                            example="One path reaches a shared room.", purpose="Follow a path.",
                            visual={"hidden": "RAW_VISUAL"}))
        step["teaching"] = dict(minutes=1, level="first", options=options)
        step["feedback"][0] = "SECRET_KEY"
        sheet = worksheet(course)
        shown = next(row["view"] for row in sheet["items"] if row["kind"] == "choice")
        available = shown["teaching"]["options"]
        self.assertEqual(available[:2], options[:2])
        self.assertEqual(available[2]["purpose"], options[2]["purpose"])
        self.assertEqual(next(row["view"] for row in sheet["items"] if row["kind"] == "trace")["topic"],
                         trace["topic"])
        self.assertNotIn("RAW_VISUAL", repr(sheet))
        self.assertNotIn("SECRET_KEY", repr(sheet))
        self.assertNotIn("correct", shown)
        self.assertNotIn("hint", shown)


if __name__ == "__main__":
    unittest.main()
