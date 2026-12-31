"""A measured pair stays intact on every offered route and private until attempted."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import validate, validate_flex, validate_lesson
from learner_cases import cases
from refresh_sources import check_replacement
from review_protocol import request
from revise_workbook import read_saved, revise
from tutor_review import evidence, revised_page
from tutor_server import _render


class MeasurementDesignTests(unittest.TestCase):
    def setUp(self):
        _, self.course, self.progress, *_ = next(cases())
        path = self.course["paths"][0]
        self.unit = path["lessons"][1]
        original, reflection = self.unit["steps"]
        self.before = dict(original, minutes=1, measure="before")
        self.trace = dict(kind="trace", label="Study", title="A smaller batch", minutes=1,
                          prompt="Read each quantity.", lines=[["12 g for 4", "Divide by 4.", "3 g each"]])
        self.after = dict(original, minutes=1, measure="after", prompt="Three rolls need 6 grams. How much for nine?",
                          answers=["18"], hint="Find the amount for one roll.", success="Nine rolls need 9 × 2 g.")
        self.unit["steps"] = [self.before, self.trace, self.after, reflection]
        self.reflection = reflection

    def test_unlinked_and_linked_pairs_fit_the_existing_budget(self):
        validate(self.course)
        self.trace["teaches"] = ["scale"]
        self.after["learning"] = dict(purpose="apply", uses=["scale"])
        validate(self.course)
        self.after["minutes"] += 1
        with self.assertRaisesRegex(ValueError, "minutes"):
            validate(self.course)

    def test_choices_and_performances_can_have_their_own_pairs(self):
        for kind, fields in (("choice", dict(choices=["12 g", "2 g"], feedback=["Yes", "Retry"], correct=0)),
                             ("practice", dict(criteria=["Justify the quantity."], hint="Compare the batches."))):
            steps = self.unit["steps"]
            for index, original in ((0, self.before), (2, self.after)):
                steps[index] = dict(kind=kind, label="Try", minutes=1, title=original["title"],
                                    prompt=original["prompt"], objectiveId="target",
                                    measure=original["measure"], **fields)
            if kind == "choice":
                steps[2]["choices"] = ["18 g", "6 g"]
            with self.subTest(kind=kind):
                validate(self.course)
                if kind == "choice":
                    steps[2].update(choices=["6 g", "12 g"], correct=1)
                    with self.assertRaisesRegex(ValueError, "different correct"):
                        validate(self.course)

    def test_a_correct_answer_cannot_be_copied_even_after_changing_the_stimulus(self):
        self.after.update(prompt=self.before["prompt"], code="A different table.")
        for first, second, mode in ((["twelve", "12"], "12", {}),
                                    (["6/2"], "3", dict(match="number")),
                                    (["A, B"], "B,A", dict(match="unordered")),
                                    (["Large   box"], "large box", dict(match="words")),
                                    (["a + b"], "a+b", dict(spacing="expression"))):
            self.unit["steps"][0] = dict(self.before, answers=first, **mode)
            self.unit["steps"][2] = dict(self.after, answers=[second], **mode)
            with self.subTest(first=first, second=second), self.assertRaisesRegex(ValueError, "different correct"):
                validate(self.course)

    def test_distinct_keys_with_different_match_rules_can_still_accept_the_same_response(self):
        # Both would accept "a,B", even though neither canonical answer matches the other.
        self.before.update(answers=["B,a"], match="unordered")
        self.after.update(answers=["A,b"], match="words")
        with self.assertRaisesRegex(ValueError, "same matching"):
            validate(self.course)

    def test_before_and_after_are_distinct_checks_of_one_kind_and_objective(self):
        self.course["objectives"].append(dict(self.course["objectives"][0], id="unrelated"))
        for change in (dict(measure="before"), dict(measure="later"), dict(measure=None),
                       dict(objectiveId="unrelated"), dict(kind="practice", criteria=["Explain the units."]),
                       dict(prompt="\t" + self.before["prompt"].upper() + "  ", title="Only a new label"),
                       dict(reason="A visible solution."), dict(coach=dict(rephrase="Read the other way."))):
            self.unit["steps"][2] = dict(self.after, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(self.course)
        self.unit["steps"][2] = dict(self.after, prompt=self.before["prompt"], code="Changed givens")
        validate(self.course)
        del self.unit["steps"][2]["measure"]
        with self.assertRaisesRegex(ValueError, "after check"):
            validate(self.course)

    def test_paired_check_cannot_reuse_an_earlier_lesson(self):
        prior = self.course["paths"][0]["lessons"][0]["steps"][0]
        self.after["prompt"] = " " + prior["prompt"].upper() + " "
        with self.assertRaisesRegex(ValueError, "earlier lesson"):
            validate(self.course)

    def test_measured_prompt_cannot_return_later_in_the_route_or_a_later_lesson(self):
        repeated = dict(self.after)
        del repeated["measure"]
        self.unit["steps"].insert(3, repeated)
        with self.assertRaisesRegex(ValueError, "fresh prompt"):
            validate_lesson(self.unit, 2, 6, {"target"})
        self.unit["steps"].pop(3)
        path = self.course["paths"][0]
        path["groups"][0]["sessions"].append(["Later", 3, 3, "Recall", "Try again", "Explain"])
        self.course["limit"] += 3
        path["lessons"].append(dict(self.unit, steps=[repeated, self.reflection]))
        with self.assertRaisesRegex(ValueError, "measured check"):
            validate(self.course)

    def test_hidden_banks_cannot_recycle_measured_prompts_under_cosmetic_edits(self):
        goal = self.course["objectives"][0]
        repeated = dict(self.after, prompt="  " + self.after["prompt"].upper().rstrip("?") + "! ")
        del repeated["measure"], repeated["objectiveId"]
        for field, value in [("quickCheck", repeated), ("recallChecks", [repeated])]:
            goal[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "fresh"):
                validate(self.course)
            del goal[field]
        self.course["limit"] += 1
        self.course["paths"][0]["followUp"] = dict(afterDays=3, task=dict(repeated, objectiveId="target"))
        with self.assertRaisesRegex(ValueError, "fresh"):
            validate(self.course)

    def test_code_can_change_the_decision_through_indentation_alone(self):
        self.before.update(prompt="How many lines are printed?", code="if False:\n    print(1)\nprint(2)", answers=["1"])
        self.after.update(prompt=self.before["prompt"], code="if False:\n    print(1)\n    print(2)", answers=["0"])
        validate(self.course)
        self.after["code"] = self.before["code"] + "\n"
        with self.assertRaisesRegex(ValueError, "fresh prompt"):
            validate(self.course)

    def test_intervening_teaching_and_first_exposure_are_required(self):
        steps = self.unit["steps"]
        for replacement in ([self.trace, self.before, self.after, self.reflection],
                            [self.before, self.after, self.trace, self.reflection],
                            [self.after, self.trace, self.before, self.reflection],
                            [dict(self.before, prompt="Earlier problem"), *steps]):
            self.unit["steps"] = replacement
            with self.assertRaises(ValueError):
                validate_lesson(self.unit, 2, 1 + len(replacement), {"target"})
        previous = dict(self.before, prompt="Earlier problem")
        del previous["measure"]
        self.unit["steps"] = [previous, *steps]
        with self.assertRaisesRegex(ValueError, "before check"):
            validate_lesson(self.unit, 2, 6, {"target"})

    def test_an_unscoped_walkthrough_can_teach_the_rule_before_the_baseline(self):
        earlier = dict(self.trace, prompt="The key rule")
        self.unit["steps"].insert(0, earlier)
        with self.assertRaisesRegex(ValueError, "before check"):
            validate_lesson(self.unit, 2, 6, {"target"})

    def test_scoped_unrelated_reading_can_precede_a_baseline_but_cannot_teach_the_after_check(self):
        topic = dict(objectives=["other"], title="Other skill",
                     sections=[dict(title="Part A", text="Background"), dict(title="Part B", text="Procedure")],
                     example=dict(title="Example", text="The example"))
        earlier = dict(self.trace, prompt="The key rule", topic=topic, teaches=["rule"])
        other = dict(self.before, prompt="A different task", objectiveId="other")
        del other["measure"]
        self.unit["steps"][:0] = [earlier, other]
        validate_lesson(self.unit, 2, 7, {"target", "other"})
        self.trace["teaches"] = ["example"]
        self.after["learning"] = dict(purpose="apply", uses=["rule", "example"])
        with self.assertRaisesRegex(ValueError, "between the before and after"):
            validate_lesson(self.unit, 2, 7, {"target", "other"})

    def test_each_diagnostic_route_and_probe_is_checked(self):
        steps = self.unit["steps"]
        probe = dict(self.before, objectiveId="other", prompt="Which divisor would you use?")
        del probe["measure"]
        diagnostic = dict(probes=[probe], guidedReason="Read together.",
                          practice=dict(reason="Practice", steps=deepcopy(steps)),
                          challenge=dict(reason="Stretch", steps=deepcopy(steps)))
        unit = dict(steps=steps, diagnostic=diagnostic)

        def check():
            validate_lesson(unit, 1, 5, {"other", "target"})

        check()
        probe.update(measure="before")
        with self.assertRaisesRegex(ValueError, "ordinary lesson"):
            check()
        del probe["measure"]
        probe["objectiveId"] = "target"
        with self.assertRaisesRegex(ValueError, "before check"):
            check()
        probe["objectiveId"] = "other"
        del diagnostic["challenge"]["steps"][0]["measure"]
        with self.assertRaisesRegex(ValueError, "challenge route"):
            check()

    def test_no_markers_on_nonlesson_checks(self):
        task = dict(self.before, prompt="A new item")
        goal = self.course["objectives"][0]
        for field, value in (("quickCheck", task), ("recallChecks", [task])):
            goal[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "ordinary lesson"):
                validate(self.course)
            del goal[field]
        path = self.course["paths"][0]
        path["followUp"] = dict(afterDays=5, task=task)
        with self.assertRaisesRegex(ValueError, "ordinary lesson"):
            validate(self.course)
        del path["followUp"]
        self.unit["mock"] = dict(kind="exam", brief="Work alone.")
        with self.assertRaisesRegex(ValueError, "ordinary lesson"):
            validate(self.course)
        del self.unit["mock"]
        self.trace["measure"] = "before"
        with self.assertRaisesRegex(ValueError, "objective-linked"):
            validate(self.course)

    def test_shortened_routes_and_revisions_cannot_silently_drop_pairs(self):
        for positions in ([1], [2], [3]):
            flex = dict(steps=positions, activity="Short practice", tradeoff="Less time")
            with self.subTest(positions=positions), self.assertRaises(ValueError):
                validate_flex(dict(self.unit, flex=flex), False)
        plain = deepcopy(self.unit)
        for step in plain["steps"]:
            step.pop("measure", None)
        with self.assertRaisesRegex(ValueError, "measured pair"):
            revise(_render(self.course, self.progress), dict(number=2, lesson=plain))
        with self.assertRaisesRegex(ValueError, "measured pair"):
            check_replacement(self.course, self.unit, plain)

    def test_connected_tutor_can_review_without_rewriting_or_seeing_the_next_check(self):
        page = _render(self.course, self.progress)
        info = evidence(*read_saved(page))
        self.assertTrue(info["nextMeasurement"])
        self.assertNotIn("nextLesson", info)
        self.assertNotIn("next", request(info)["responseSchema"]["properties"])
        for step in (self.before, self.trace, self.after):
            self.assertNotIn(step["prompt"], json.dumps(info))
        reply = dict(number=1, basis=info["basis"], mode="review",
                     feedback=dict(observed="First case", focus="Units", plan="Keep units", verify="Estimate"),
                     skills=[dict(objectiveId="target", status="unknown", evidence="Worked", probe="Why?")])
        result, _ = read_saved(revised_page(page, reply))
        self.assertEqual(result["paths"][0]["lessons"][1], self.unit)
        reply["next"] = dict(lesson=self.unit, summary=["Extra", "Change", "Result"])
        with self.assertRaises(ValueError):
            revised_page(page, reply)
        self.progress["paths"][0]["log"][0]["nextMinutes"] = 3
        self.assertIn("replan", evidence(self.course, self.progress))
