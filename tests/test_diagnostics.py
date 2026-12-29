"""Course and saved-progress contracts for optional lesson-one checks."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate
from diagnostics import diagnostic_route, resolved_steps, validate_diagnostic


def catalog_course():
    # A fictional catalogue keeps the tests independent of a subject or installed demo.
    check = dict(kind="answer", label="Try", title="Find a shelf", minutes=1,
                 prompt="Which shelf holds C4?", answers=["C"], hint="Read the letter.",
                 retry="Check the letter.", success="C is the shelf.", objectiveId="locate")
    followup = dict(kind="choice", label="Try", title="Reverse lookup", minutes=1,
                    prompt="Which code belongs on B?", choices=["C2", "B6"], correct=1,
                    feedback=["Check again.", "Yes."], objectiveId="locate")
    reflection = dict(kind="reflect", label="Recap", title="Recall", minutes=1,
                      prompt="What did you use?", rubric="Mention the shelf letter.")

    def steps(title):
        return [dict(check, title=title, minutes=4), reflection.copy()]

    diagnostic = dict(probes=[check, followup], guidedReason="Decode together.",
                      practice=dict(reason="Try a new code.", steps=steps("Sort codes")),
                      challenge=dict(reason="Explain a mismatch.", steps=steps("Spot errors")))
    lesson = dict(steps=steps("Read a code"), diagnostic=diagnostic)
    group = dict(title="Today", label="Start",
                 sessions=[["Now", 7, 7, "Shelves", "Read a code", "Locate the shelf"]])
    path = dict(name="Catalog", detail="Sort by hand.", goal="Find the right shelf.",
                omit="Reshelving", groups=[group], lessons=[lesson])
    return dict(id="catalog", title="Catalog", question="Where does it go?", rhythm="Once",
                request="Learn the system.", limit=7, paths=[path], facts=["One session"],
                objectives=[
                    dict(id="locate", label="Find a shelf", area="Reading",
                         criterion="Identify a shelf from a code.", readings=["key"]),
                    dict(id="explain", label="Find a shelf", area="Speaking",
                         criterion="Describe the route to a visitor."),
                ],
                sources=[dict(id="key", title="Key", section="Shelf codes", issuer="Fixture",
                              scope="Fictional catalog", url="https://example.org/key")])


def probe(answer="C", result="correct", hint=False, confidence=None, criteria=None):
    return dict(input=answer, result=result, hint=hint, confidence=confidence, criteria=criteria)


def record(route, *attempts):
    return dict(diagnostic=dict(route=route, attempts=list(attempts)))


class CatalogFixture(unittest.TestCase):
    def setUp(self):
        self.course = catalog_course()
        self.path = self.course["paths"][0]
        self.lesson = self.path["lessons"][0]
        self.diag = self.lesson["diagnostic"]

    def practical(self):
        self.diag["probes"] = [dict(kind="practice", label="Try", title="Show your work",
                                    prompt="Sort the cards.", hint="Compare letters.", minutes=2,
                                    objectiveId="locate", criteria=["Read the code", "Sorted cards"])]
        del self.diag["challenge"]
        validate(self.course)


class AuthoringTests(CatalogFixture):
    def test_objectives_allow_repeated_labels_and_untested_goals_without_a_diagnostic(self):
        validate(self.course)
        del self.lesson["diagnostic"]
        self.lesson["steps"][0]["minutes"] += 2
        self.lesson["steps"][0]["title"] = "A new exercise title"
        validate(self.course)

    def test_objective_ids_criteria_and_readings(self):
        first, other = self.course["objectives"]
        for change in [dict(id=other["id"]), dict(id="Two Words"), dict(label=""),
                       dict(criterion=" "), dict(area=None), dict(readings=["unknown"]),
                       dict(readings=["key", "key"])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(self.course, objectives=[dict(first, **change), other]))

    def test_one_known_objective_per_check_only(self):
        for step in (self.lesson["steps"][0], self.diag["probes"][1],
                     self.diag["practice"]["steps"][0], self.diag["challenge"]["steps"][0]):
            previous = step.pop("objectiveId")
            with self.assertRaisesRegex(ValueError, "objectiveId"):
                validate(self.course)
            step["objectiveId"] = "unlisted"
            with self.assertRaisesRegex(ValueError, "objectiveId"):
                validate(self.course)
            step["objectiveId"] = previous
        self.lesson["steps"][-1]["objectiveId"] = "locate"
        with self.assertRaisesRegex(ValueError, "objectiveId"):
            validate(self.course)

    def test_cannot_add_a_diagnostic_or_references_to_an_unmapped_course(self):
        del self.course["objectives"]
        with self.assertRaisesRegex(ValueError, "course objectives"):
            validate(self.course)
        del self.lesson["diagnostic"]
        with self.assertRaisesRegex(ValueError, "objectiveId"):
            validate(self.course)

    def test_tutor_records_must_link_to_distinct_known_objectives(self):
        note = dict(objectiveId="locate", skill="Identify a shelf", status="supported",
                    evidence="You needed a letter cue.", probe="Try without the key.")
        self.lesson["tutor"] = dict(skills=[note])
        validate(self.course)
        for skills in ([], [note, note], [dict(note, objectiveId="not-known")],
                       [dict(note, status="mastered")], [dict(note, probe="")]):
            with self.subTest(skills=skills), self.assertRaises(ValueError):
                self.lesson["tutor"]["skills"] = skills
                validate(self.course)

    def test_first_lesson_only(self):
        self.course["limit"] *= 2
        group = self.path["groups"][0]
        group["sessions"].append(group["sessions"][0])
        self.path["lessons"].append(dict(self.lesson, openingMinutes=1,
                                         review="Recall.", advance="Explain."))
        with self.assertRaisesRegex(ValueError, "Lesson 2"):
            validate(self.course)

    def test_every_route_fits_and_preserves_the_assessed_set_and_step_slots(self):
        for container in (self.lesson, self.diag["practice"], self.diag["challenge"]):
            steps = container["steps"]
            steps[0]["minutes"] -= 1
            with self.assertRaisesRegex(ValueError, "minutes"):
                validate(self.course)
            steps.insert(0, dict(steps[0], minutes=1))
            with self.assertRaisesRegex(ValueError, "step count"):
                validate(self.course)
            steps.pop(0)
            steps[0]["minutes"] += 1
            steps[0]["objectiveId"] = "explain"
            with self.assertRaisesRegex(ValueError, "assessed objectives"):
                validate(self.course)
            steps[0]["objectiveId"] = "locate"

    def test_route_cannot_swap_performance_and_recognition_for_the_same_id(self):
        steps = self.diag["practice"]["steps"]
        steps[0] = dict(kind="practice", label="Try", title="Sort the cards", minutes=4,
                        prompt="Sort by letter.", hint="Read each letter.", objectiveId="locate",
                        criteria=["I checked every shelf."])
        with self.assertRaisesRegex(ValueError, "evidence type"):
            validate(self.course)

    def test_require_meaningful_probes_and_complete_alternatives(self):
        original = self.diag.copy()
        for change in [dict(probes=[]), dict(probes=self.diag["probes"] * 2),
                       dict(probes=[self.lesson["steps"][-1]]), dict(guidedReason=""),
                       dict(practice=None), dict(challenge={})]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.lesson["diagnostic"] = dict(original, **change)
                validate(self.course)
        self.lesson["diagnostic"] = original
        practical = dict(kind="practice", label="Try", title="Sort", prompt="Sort the cards.",
                         hint="Compare letters.", minutes=1, objectiveId="locate", criteria=["Sorted"])
        for pair in ([practical, original["probes"][0]], [original["probes"][0], practical]):
            with self.assertRaisesRegex(ValueError, "only diagnostic probe"):
                self.lesson["diagnostic"] = dict(original, probes=pair)
                validate(self.course)


class RouteTests(CatalogFixture):
    def test_legacy_and_unstarted(self):
        validate_diagnostic(self.lesson, None)
        legacy = {"steps": self.lesson["steps"]}
        validate_diagnostic(legacy, {})
        self.assertIs(resolved_steps(legacy, {}), legacy["steps"])
        with self.assertRaises(ValueError):
            validate_diagnostic(legacy, record("guided", probe("", "skip")))
        with self.assertRaises(ValueError):
            validate_diagnostic(self.lesson, {})

    def test_same_answer_different_support_and_optional_confidence(self):
        for confidence, expected in [(None, "challenge"), ("confident", "challenge"),
                                     ("unsure", "practice"), ("guessing", "practice")]:
            attempts = [probe(confidence=confidence)]
            if expected == "challenge":
                attempts.append(probe("1"))
            with self.subTest(confidence=confidence):
                self.assertEqual(diagnostic_route(self.lesson, attempts), expected)
                entry = record(expected, *attempts)
                validate_diagnostic(self.lesson, entry)
                self.assertIs(resolved_steps(self.lesson, entry), self.diag[expected]["steps"])
        validate_diagnostic(self.lesson, record("practice", probe(hint=True)))
        validate_diagnostic(self.lesson, record("practice", probe(), probe("1", confidence="unsure")))
        validate_diagnostic(self.lesson, record("practice", probe(), probe("0", "incorrect")))

    def test_guided_route_for_no_attempt_or_miss(self):
        for attempts in [[probe("", "skip")], [probe("", "new")], [probe("A", "incorrect")],
                         [probe(), probe("0", "skip")]]:
            entry = record("guided", *attempts)
            validate_diagnostic(self.lesson, entry)
            self.assertIs(resolved_steps(self.lesson, entry), self.lesson["steps"])

    def test_resume_during_either_probe_but_no_prior_lesson_work(self):
        for attempts in ([], [probe("", None)], [probe()], [probe(), probe("0", None)]):
            entry = record(None, *attempts)
            validate_diagnostic(self.lesson, entry)
            for extra in [dict(finished="today"), dict(unlocked=1), dict(attempts=[{"tries": ["C"]}])]:
                with self.assertRaises(ValueError):
                    validate_diagnostic(self.lesson, dict(entry, **extra))

    def test_reject_overstated_results_inconsistent_routes_and_unnecessary_followups(self):
        for state in (record("challenge", probe()), record("guided", probe()),
                      record("guided", probe("", "skip"), probe("1")),
                      record("practice", probe(hint=True), probe("1")),
                      record(None, probe("", None), probe("1")),
                      record("challenge", probe(), probe("1"), probe("1")),
                      record("challenge", probe("A"), probe("1")),
                      record("challenge", probe(), probe("0")),
                      record("practice", probe(), probe("9", "incorrect")),
                      record("practice", probe(), probe("1", hint=True)),
                      record("guided", probe("C", "incorrect")),
                      record("guided", probe(" ", "incorrect")),
                      record("practice", probe(hint=1)), record("practice", probe("", "met")),
                      record(None, probe("", None, confidence="unknown")),
                      record(None, probe("", None, criteria=[]))):
            with self.subTest(state=state), self.assertRaises(ValueError):
                validate_diagnostic(self.lesson, state)

    def test_single_answer_matches_browser_without_coercing_case_or_internal_spaces(self):
        self.diag["probes"] = [dict(self.diag["probes"][0], minutes=2, answers=["A + B"])]
        validate(self.course)
        validate_diagnostic(self.lesson, record("challenge", probe("  A + B  ")))
        validate_diagnostic(self.lesson, record("guided", probe("a + b", "incorrect")))
        validate_diagnostic(self.lesson, record("guided", probe("A+B", "incorrect")))
        self.diag["probes"][0]["spacing"] = "expression"
        validate_diagnostic(self.lesson, record("challenge", probe("A+B")))

    def test_practical_evidence_cannot_unlock_challenge(self):
        self.practical()
        met = probe("I sorted it", "met", criteria=[True, True])
        validate_diagnostic(self.lesson, record("practice", met))
        validate_diagnostic(self.lesson, record("guided", probe("", "retry", criteria=[True, False])))
        validate_diagnostic(self.lesson, record(None, probe("Draft", None, criteria=[False, False])))
        with self.assertRaises(ValueError):
            validate_diagnostic(self.lesson, record("challenge", met))
        for flags in (None, [True], [True, False], [True, 1]):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                validate_diagnostic(self.lesson, record("practice", dict(met, criteria=flags)))


if __name__ == "__main__":
    unittest.main()
