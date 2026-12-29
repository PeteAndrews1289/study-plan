"""Check saved predictions, first attempts and cross-lesson decisions."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from confidence import recommend
from revise_workbook import read_saved, report
from tutor_server import _render


class HistoryTests(unittest.TestCase):
    def setUp(self):
        answer = dict(kind="answer", title="Pack a box", label="Count", minutes=1,
                      objectiveId="count", prompt="How many pairs in four?", answers=["2"],
                      hint="Try grouping.", retry="Count again.", success="Two pairs.")
        choice = dict(kind="choice", title="Pick a box", label="Choose", minutes=1,
                      objectiveId="count", prompt="Which holds four?", choices=["1 pair", "2 pairs"],
                      correct=1, feedback=["Too small.", "Fits."])
        practice = dict(kind="practice", title="Explain", label="Say", minutes=1,
                        objectiveId="explain", prompt="Explain aloud.", hint="Name the pairs.",
                        criteria=["I mentioned both pairs."])
        reflect = dict(kind="reflect", title="Recall", label="Write", minutes=1,
                       prompt="What helped?", rubric="Describe what you did.")
        steps = [answer, practice, reflect]
        probe = dict(answer, title="Before you begin")
        opening = dict(probes=[probe], guidedReason="Count.", practice=dict(steps=steps, reason="Try."),
                       challenge=dict(steps=[choice, practice, reflect], reason="Pick."))
        units = [dict(steps=steps, diagnostic=opening),
                 dict(steps=steps, openingMinutes=1, review="Group.", advance="Apply.")]
        slots = [[day, 4, 4, "Pack", "Count", "Describe"] for day in ("Today", "Tomorrow")]
        path = dict(name="Packing", detail="Practice", goal="Count", omit="Shipping",
                    groups=[dict(title="Boxes", label="Try", sessions=slots)], lessons=units)
        self.course = dict(id="boxes", title="Boxes", question="Ready?", request="Learn pairs",
                           limit=8, facts=["Fictional"], rhythm="Daily", paths=[path],
                           objectives=[dict(id=k, label="Pairs", area=k, criterion=k)
                                       for k in ("count", "explain")])
        blank = dict(ok=True, hint=False, shown=False, tries=[], criteria=[])
        self.oral = dict(blank, confidence="confident", criteria=[True])
        self.diagnostic = dict(input="2", hint=False, result="correct", criteria=None,
                               confidence="confident")
        first = dict(step=2, unlocked=2, finished="day one", self="ready", notes="", actual=4,
                     diagnostic=dict(route="challenge", attempts=[self.diagnostic]),
                     attempts=[dict(blank, tries=[1]), self.oral, blank])
        self.answer = dict(blank, confidence="unsure", tries=[" 2 "])
        second = dict(step=3, unlocked=3, finished="day two", self="ready", notes="", actual=4,
                      attempts=[blank, self.answer, dict(blank, criteria=[False]), blank])
        self.log = [first, second]
        self.progress = dict(id="boxes", format=2, version=1, active=0,
                             paths=[dict(week=0, log=self.log)])

    def data(self):
        return report(*read_saved(_render(self.course, self.progress)))

    def test_active_path_selected_route_and_opening_offset(self):
        self.course["paths"].append(deepcopy(self.course["paths"][0]))
        self.progress["paths"].append(deepcopy(self.progress["paths"][0]))
        data = self.data()
        events = data["confidenceHistory"]
        self.assertEqual([(x["lesson"], x["task"], x["confidence"], x["outcome"]) for x in events],
                         [(1, "Before you begin", "confident", "independent"),
                          (1, "Pick a box", None, "independent"),
                          (1, "Explain", "confident", "reported"),
                          (2, "Pack a box", "unsure", "independent"),
                          (2, "Explain", None, "reported")])
        self.assertEqual(data["history"][1]["checks"][0]["confidence"], "unsure")
        self.assertEqual(recommend(events, 2, False)["action"], "confirm")
        self.assertEqual(recommend(events, 1, False)["action"], "observe")

    def test_hint_timing_and_retries_respect_first_prediction(self):
        self.answer.update(confidence="confident")
        for tries, hint, after, shown, expected in [
                (["1", "2"], False, None, False, "miss"),
                (["1", "2"], True, 1, False, "miss"),
                (["1"], True, 1, True, "miss"),
                (["1", "2"], True, 0, False, "supported"),
                (["2"], True, None, False, "supported"),
                ([], False, None, True, "supported")]:
            with self.subTest(tries=tries, hint=hint, after=after):
                self.answer.update(tries=tries, hint=hint, shown=shown)
                self.answer.pop("hintAfter", None)
                if after is not None:
                    self.answer.update(hintAfter=after)
                events = self.data()["confidenceHistory"]
                self.assertEqual(events[-2]["outcome"], expected)
                self.assertEqual(recommend(events, 2, False)["action"],
                                 "contrast" if expected == "miss" else "fade")

    def test_opening_response_is_ungraded_and_cannot_replace_a_check(self):
        original = self.data()
        note = dict(objectiveId="count", prompt="Show a pair.", response="I used buttons.")
        self.log[1]["attempts"][0] = dict(self.log[1]["attempts"][0], warmup=note)
        data = self.data()
        self.assertEqual(data["history"][1]["warmup"], dict(note, ungraded=True))
        self.assertEqual(data["confidenceHistory"], original["confidenceHistory"])
        self.answer["warmup"] = note
        with self.assertRaisesRegex(ValueError, "warm-up"):
            self.data()
        del self.answer["warmup"]
        note["objectiveId"] = "missing"
        with self.assertRaisesRegex(ValueError, "warm-up"):
            self.data()

    def test_declared_guess_records_a_match_without_establishing_independence(self):
        self.answer["confidence"] = "guessing"
        data = self.data()
        self.assertEqual(data["history"][1]["checks"][0]["status"], "unknown")
        self.assertEqual(data["confidenceHistory"][-2]["outcome"], "independent")
        self.assertEqual(recommend(data["confidenceHistory"], 2, False)["action"], "confirm")

    def test_skip_ungraded_missing_and_unfinished_work(self):
        self.diagnostic.update(result="skip")
        self.log[0]["diagnostic"]["route"] = "guided"
        self.log[0]["attempts"][0].update(tries=[], ok=False)
        self.oral.update(ungraded=True)
        self.log[1]["finished"] = None
        self.assertEqual(self.data()["confidenceHistory"], [])

    def test_invalid_rating_placement_and_hint_order_are_rejected(self):
        for index, edit in [(0, dict(confidence="confident")), (3, dict(confidence="unsure")),
                            (1, dict(confidence="certain")), (1, dict(confidence=False)),
                            (1, dict(hintAfter=-1)), (1, dict(hintAfter=2))]:
            attempt = self.log[1]["attempts"][index]
            original = attempt.copy()
            self.log[1]["attempts"][index] = dict(attempt, **edit)
            with self.subTest(index=index, edit=edit), self.assertRaises(ValueError):
                self.data()
            self.log[1]["attempts"][index] = original


def event(lesson, rating, outcome="independent", key="count", diagnostic=False):
    return dict(lesson=lesson, confidence=rating, outcome=outcome, objectiveId=key,
                task="Count", diagnostic=diagnostic)


class RecommendationTests(unittest.TestCase):
    def test_repeated_misses_and_uncertain_successes_change_the_explanation(self):
        for rating, outcome, action in [("confident", "miss", "contrast"),
                                        ("unsure", "independent", "confirm")]:
            current = event(2, rating, outcome)
            single = recommend([current], 2, True)
            repeated = recommend([event(1, rating, outcome), current], 2, True)
            self.assertEqual((single["action"], repeated["action"]), (action, action))
            self.assertNotEqual(single["reason"], repeated["reason"])
            for baseline in [event(1, None, outcome), event(1, rating, outcome, diagnostic=True)]:
                self.assertEqual(recommend([baseline, current], 2, True), single)

    def test_correct_guesses_do_not_establish_or_lose_independence(self):
        for diagnostic in (False, True):
            prior = event(1, "guessing", diagnostic=diagnostic)
            setback = recommend([prior, event(2, "unsure", "miss")], 2, False)
            self.assertEqual(setback["action"], "fade")
        for ratings in [("unsure", "guessing"), ("guessing", "unsure"), ("guessing", "guessing")]:
            history = [event(i, rating) for i, rating in enumerate(ratings, 1)]
            plan = recommend(history, 2, False)
            self.assertEqual(plan["action"], "confirm")
            self.assertNotIn("independently", plan["reason"])

    def test_stretch_requires_separate_lessons_and_permission(self):
        latest = event(2, "confident")
        for prior in [event(1, "confident", diagnostic=True), event(2, "confident"),
                      event(1, "confident", key="explain"), event(1, "confident", "reported"),
                      event(1, "guessing")]:
            self.assertIsNone(recommend([prior, latest], 2, True))
        history = [event(1, "unsure"), latest]
        self.assertIsNone(recommend(history, 2, False))
        choice = recommend(history, 2, True)
        self.assertEqual((choice["action"], choice["mode"]), ("stretch", "advance"))
        self.assertIsNone(recommend(history + [event(2, None)], 2, True))

    def test_revisit_uses_prior_measured_attempt_before_diagnostic(self):
        history = [event(1, "confident", diagnostic=True), event(2, "guessing", "miss")]
        self.assertEqual(recommend(history, 2, False)["action"], "revisit")
        history.insert(1, event(1, "unsure", "supported"))
        self.assertEqual(recommend(history, 2, False)["action"], "fade")
        self.assertIsNone(recommend(history, 3, False))

    def test_misses_outrank_self_checks_and_recency_breaks_ties(self):
        missed = event(1, "confident", "miss")
        spoken = event(1, "confident", "reported", "explain")
        second = event(1, "confident", "miss", "other")
        self.assertEqual(recommend([missed, spoken], 1, False)["action"], "contrast")
        self.assertIsNone(recommend([dict(missed, confidence=None), spoken], 1, False))
        self.assertEqual(recommend([missed, second, missed], 1, False)["objectiveId"], "count")
        self.assertEqual(recommend([missed, second], 1, False)["objectiveId"], "other")


if __name__ == "__main__":
    unittest.main()
