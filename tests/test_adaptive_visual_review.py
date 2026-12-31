"""Portable tutor revisions can change an explanation without changing a protected check."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))

from learner_cases import cases
from review_exchange import exchange
from review_protocol import decode_response, request
from revise_workbook import read_saved, revise
from tutor_review import evidence, revised_page
from tutor_server import _render


def option(label):
    return dict(method="visual", title=label, explanation="Move the slider to compare equal groups.",
                purpose="See how a batch differs from a single roll.",
                example="Two rolls need ten grams, so each takes five grams.",
                visual=dict(version=2, type="graph", title="Scale the ingredients",
                            description="Each additional roll adds five grams.",
                            x=dict(label="Rolls", unit="", points=["1", "2", "3"]),
                            y=dict(label="Flour", unit="g", digits=0),
                            series=[dict(label="Batch", expr="5*x")]))


def trial():
    worked = dict(method="worked", title="Find the amount for one",
                  explanation="Divide by the number of portions.",
                  example="Two servings need eight grams, so each uses four.")
    return dict(level="core", minutes=1, options=[worked, option("Show the relationship")])


class VisualComparisonReview(unittest.TestCase):
    def setUp(self):
        name, self.course, self.progress, _, _ = next(row for row in cases() if row[0] == "Cleo")
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf8"))[name]
        self.first, self.next = self.course["paths"][0]["lessons"]
        self.target = self.next["steps"][0]
        self.steps = self.draft["next"]["steps"]
        self.steps[:2] = [dict(self.steps[1], minutes=3, teaching=trial())]

    def book(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.book()))

    def prepare_protected(self):
        self.target["teaching"] = trial()
        self.target["teaching"]["options"][0]["example"] = "A private worked example."
        self.target["teaching"]["options"][1]["visual"]["title"] = "A hidden data series."
        self.draft["teaching"] = dict(objectiveId="target", method="visual")
        self.steps[0] = dict(kind="keep", stepNumber=1, minutes=3, visualOption=option("Test a prediction"))

    def reply(self):
        return decode_response(self.info(), json.dumps(self.draft))

    def test_fresh_comparison_enters_through_file_exchange_without_claiming_exposure(self):
        self.steps[0].update(teaches=["scale"], learning=dict(uses=["scale"], purpose="practice"))
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            book = Path(directory) / "test.private.html"
            packet = Path(directory) / "request.private.json"
            reply = Path(directory) / "reply.private.json"
            book.write_text(self.book(), encoding="utf8")
            exchange(book, packet)
            record = json.loads(packet.read_text(encoding="utf8"))
            self.assertIn("trial", record["responseSchema"]["$defs"])
            self.assertNotIn("teachingPlan", record["evidence"])
            reply.write_text(json.dumps(dict(self.draft, requestId=record["requestId"])), encoding="utf8")
            exchange(book, packet, reply)
            updated, state = read_saved(book.read_text(encoding="utf8"))
        first, new = updated["paths"][0]["lessons"]
        self.assertEqual(new["steps"], self.steps)
        self.assertNotIn("teaching", first["tutor"])
        self.assertEqual(state["paths"], self.progress["paths"])
        self.assertEqual(evidence(updated, state)["teachingHistory"], [])

    def test_new_choice_or_answer_can_also_use_a_local_revision(self):
        change = self.reply()["next"]
        step = change["lesson"]["steps"][0]
        for key in ("hint", "answers", "success", "retry"):
            del step[key]
        step.update(kind="choice", choices=["12", "100"], correct=0, feedback=["Exactly.", "Try again."])
        self.steps[0] = deepcopy(step)
        new, _ = read_saved(revised_page(self.book(), self.reply()))
        offline, _ = read_saved(revise(self.book(), dict(change, number=2)))
        for course in (new, offline):
            self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0], step)

    def test_no_comparison_on_an_ineligible_step_or_without_a_fresh_question(self):
        for edit in (dict(claims=[dict(id="rule")]), dict(objectives=[])):
            packet = request(dict(self.info(), **edit))
            self.assertTrue(set(packet["responseSchema"].get("$defs", {})) <=
                            {"caseCoach", "practiceCoach", "choiceCoach", "answerCoach"})
        change = self.reply()["next"]
        for invalid in [dict(kind="practice"), dict(prompt=self.first["steps"][0]["prompt"].upper()),
                        dict(teaching=dict(trial(), options=[option("First"), option("Second")])),
                        dict(teaching=dict(trial(), minutes=3))]:
            proposal = deepcopy(change)
            proposal["lesson"]["steps"][0].update(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                revise(self.book(), dict(proposal, number=2))
        self.steps[0]["teaching"]["options"][1]["visual"]["series"][0]["expr"] = "1/(3-x)"
        with self.assertRaisesRegex(ValueError, "division"):
            self.reply()

    def test_nested_keep_changes_only_the_offered_visual_in_both_revision_paths(self):
        self.prepare_protected()
        info = self.info()
        self.assertEqual(info["teachingPlan"]["method"], "visual")
        self.assertEqual(info["teachingPlan"]["visualTrial"]["format"], "graph")
        packet = json.dumps(request(info))
        for secret in ("A hidden data series.", "A private worked example.", self.target["prompt"],
                       self.target["success"], self.target["teaching"]["options"][1]["purpose"]):
            self.assertNotIn(secret, packet)
        expected = deepcopy(self.target)
        expected["teaching"]["options"][1] = self.steps[0]["visualOption"]
        reply = self.reply()
        for page in (revised_page(self.book(), reply), revise(self.book(), dict(reply["next"], number=2))):
            course, state = read_saved(page)
            self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0], expected)
            self.assertEqual(state["paths"], self.progress["paths"])
        del self.steps[0]["visualOption"]
        unchanged, _ = read_saved(revised_page(self.book(), self.reply()))
        self.assertEqual(unchanged["paths"][0]["lessons"][1]["steps"][0], self.target)

    def test_no_override_of_selected_method_format_minutes_or_question(self):
        self.prepare_protected()
        timeline = dict(version=2, type="timeline", unit="", title="A sequence", description="The order matters.",
                        events=[dict(at=i, label=str(i), title="Part", detail="Step") for i in (1, 2)])
        reply = self.reply()
        for invalid in [dict(minutes=2), dict(stepNumber=2), dict(prompt="Replace the hidden question"),
                        dict(visualOption=dict(option("Wrong"), visual=timeline)),
                        dict(visualOption=dict(option("Leak"), example=self.target["prompt"])),
                        dict(visualOption=dict(option("Fake credit"), independent=1))]:
            proposal = deepcopy(reply)
            proposal["next"]["lesson"]["steps"][0].update(invalid)
            for fn in (lambda: revised_page(self.book(), proposal),
                       lambda: revise(self.book(), dict(proposal["next"], number=2))):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    fn()
        self.progress["paths"][0]["teachingPreferences"] = dict(target="worked")
        self.draft["teaching"]["method"] = "worked"
        with self.assertRaisesRegex(ValueError, "schema"):
            self.reply()
        with self.assertRaisesRegex(ValueError, "selected"):
            revise(self.book(), dict(reply["next"], number=2))


if __name__ == "__main__":
    unittest.main()
