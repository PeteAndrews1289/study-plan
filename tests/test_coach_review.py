"""Cross-subject teaching, evidence boundaries and the portable tutor response."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))

from learner_cases import ARCHIVES, STORIES, attempt, cases, learner, telling
from review_protocol import decode_response, request
from tutor_review import evidence, read_saved, require_fresh_opening, revised_page
from tutor_server import _render


def archive_help():
    return dict(
        reading=dict(title="Start with the year", text="Compare the largest unit first.",
                     example="August 1980 came before April 1981 because 1980 came first."),
        prerequisite=dict(title="Calendar order", text="January begins the year. December ends it."),
        rephrase="Which postcard predates the other?",
        probe=dict(prompt="Which date component could settle this without the days?",
                   comparison="The two years differ. Month and day cannot reverse their order."),
        transfer=dict(prompt="Which came first, July 1905 or April 1905? Why?",
                      comparison="The years tie and April comes before July."),
        commitFirst=True)


class CoachReviewTests(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, _, _ = learner(
            "Rowan", ARCHIVES, [(attempt(1, rating="confident"), "I checked the year.")], None, "")
        self.task = self.course["paths"][0]["lessons"][0]["steps"][0]
        self.task["coach"] = archive_help()
        self.record = self.progress["paths"][0]["log"][0]
        self.work = self.record["attempts"][0]
        self.work["coach"] = dict(options=True, commit="December", commitConfidence="unsure",
                                 skippedReading=True, transfer="April, the years tie.", comparedTransfer=True)
        self.work["activeSeconds"] = 23

    def info(self):
        return evidence(*read_saved(_render(self.course, self.progress)))

    def test_selection_initial_thought_and_transfer_are_separate(self):
        packet = request(self.info())
        info = packet["evidence"]
        check, = info["history"][0]["checks"]
        self.assertEqual(check["status"], "independent")
        self.assertEqual(check["attempts"], ["20 December 1918"])
        self.assertEqual(check["confidence"], "confident")
        self.assertEqual((check["activeSeconds"], check["stepMinutes"]), (23, 3))
        coach = check["coach"]
        self.assertTrue(coach["ungraded"])
        self.assertTrue(coach["skippedReading"])
        self.assertEqual(coach["beforeOptions"], dict(response="December", confidence="unsure"))
        self.assertEqual(coach["transfer"]["beforeComparison"], "April, the years tie.")
        self.assertEqual(info["confidenceHistory"][0]["outcome"], "independent")
        self.assertEqual(len(info["confidenceHistory"]), 1)
        self.assertIn("beforeOptions", packet["instructions"])
        self.assertIn("activeSeconds", packet["instructions"])
        self.assertNotIn(archive_help()["probe"]["comparison"], json.dumps(packet))
        self.assertNotIn(archive_help()["reading"]["example"], json.dumps(packet))

    def test_support_changes_the_next_move_but_a_rephrase_alone_does_not(self):
        self.work["coach"].update(rephrased=True)
        self.assertEqual(self.info()["history"][0]["checks"][0]["status"], "independent")
        self.work.update(hint=True, hintAfter=0)
        self.work["coach"].update(read=True, borrowed=True)
        info = self.info()
        check = info["history"][0]["checks"][0]
        self.assertEqual(check["coach"]["readingOpened"], "Start with the year")
        self.assertEqual(check["coach"]["prerequisiteOpened"], "Calendar order")
        self.assertEqual(check["status"], "supported")
        self.assertEqual(info["adaptation"]["action"], "fade")
        self.assertEqual(info["confidenceHistory"][0]["outcome"], "supported")

    def test_probe_cannot_erase_a_miss_or_be_recycled_as_a_fresh_opening(self):
        self.work["tries"] = [0, 1]
        self.work["coach"].update(probe="I used the day number.", comparedProbe=True)
        info = self.info()
        self.assertEqual(info["confidenceHistory"][0]["outcome"], "miss")
        check = info["history"][0]["checks"][0]
        self.assertEqual(check["status"], "supported")
        self.assertEqual(check["coach"]["probe"]["beforeComparison"], "I used the day number.")
        for key in ("probe", "transfer"):
            for text in archive_help()[key].values():
                with self.assertRaisesRegex(ValueError, "fresh opening"):
                    require_fresh_opening(info, info["nextLesson"], text)

    def test_drafts_skips_and_withdrawn_work_do_not_disclose_private_writing(self):
        self.work["coach"] = dict(commit="PRIVATE FIRST DRAFT", transfer="PRIVATE SECOND DRAFT")
        self.assertNotIn("PRIVATE", json.dumps(request(self.info())))
        self.work["coach"] = dict(options=True, commit="", comparedTransfer=True)
        coach = self.info()["history"][0]["checks"][0]["coach"]
        self.assertNotIn("beforeOptions", coach)
        self.assertNotIn("beforeComparison", coach["transfer"])
        self.work.update(ungraded=True, coach=dict(options=True, commit="WITHDRAWN"))
        info = self.info()
        self.assertNotIn("WITHDRAWN", json.dumps(info))
        self.assertNotIn("activeSeconds", info["history"][0]["checks"][0])
        self.assertNotIn("coach", info["submittedLesson"]["steps"][0])

    def test_invalid_attempts_are_rejected_before_the_reviewer_runs(self):
        for patch in (dict(coach=dict(borrowed=True)), dict(coach=dict(probe="There was no miss")),
                      dict(coach=dict(read=1)), dict(coach=dict(commitConfidence="yes")),
                      dict(coach=dict(commit="x" * 2001)), dict(coach=dict(ungraded=False)),
                      dict(activeSeconds=2), dict(activeSeconds=True), dict(activeSeconds=3601),
                      dict(activeSeconds=3.5), dict(ok=False), dict(shown=True)):
            previous = deepcopy(self.work)
            self.work.update(patch)
            with self.subTest(fields=patch.keys()), self.assertRaises(ValueError):
                self.info()
            self.work.clear()
            self.work.update(previous)
        self.record["attempts"][1]["coach"] = {}
        with self.assertRaises(ValueError):
            self.info()

    def test_free_performance_self_assessment_stays_reported(self):
        reply = telling("I called my sister when the train left.", "confident", True)
        reply.update(activeSeconds=72, coach=dict(transfer="I changed my plan.", comparedTransfer=True))
        _, self.course, self.progress, _, _ = learner("Fin", STORIES, [(reply, "I named a choice.")], None, "")
        self.course["paths"][0]["lessons"][0]["steps"][0]["coach"] = dict(
            transfer=dict(prompt="How would your choice change if the phone broke?",
                          comparison="The decision should respond to the loss of phone access."))
        check = self.info()["history"][0]["checks"][0]
        self.assertEqual(check["status"], "reported")
        self.assertTrue(check["coach"]["ungraded"])

    def test_portable_coached_variants_normalize_nulls_and_preserve_completed_work(self):
        _, course, progress, _, _ = next(iter(cases()))
        page = _render(course, progress)
        info = evidence(*read_saved(page))
        source = (ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8")
        draft = json.loads(source)["Ada"]
        first = draft["next"]["steps"][0]
        first["coach"] = dict(
            reading=dict(title="Equal portions", text="Scale every portion by the same factor.",
                         example="Three servings take 9 g. One takes 3 g. Six take 18 g."),
            prerequisite=None, probe=None, transfer=None, rephrase=None)
        reply = decode_response(info, json.dumps(draft))
        updated, saved = read_saved(revised_page(page, reply))
        changed = updated["paths"][0]["lessons"][1]["steps"][0]
        self.assertEqual(changed["coach"], {"reading": first["coach"]["reading"]})
        self.assertEqual(saved["paths"], progress["paths"])
        first["coach"]["commitFirst"] = True
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(draft))
        for key in ("answers", "retry", "hint", "success"):
            del first[key]
        first.update(kind="choice", choices=["12 g", "24 g", "96 g"], correct=1,
                     feedback=["That quarters the tray.", "That halves the tray.", "That doubles the tray."])
        reply = decode_response(info, json.dumps(draft))
        self.assertIs(reply["next"]["lesson"]["steps"][0]["coach"]["commitFirst"], True)
        first["coach"]["commitFirst"] = 1
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(draft))
        first["coach"].update(commitFirst=None, reading=None)
        with self.assertRaises(ValueError):
            decode_response(info, json.dumps(draft))


if __name__ == "__main__":
    unittest.main()
