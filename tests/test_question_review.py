"""A structurally valid question can still have a bad key or a giveaway."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import validate
from diagnostics import validate_answer_fields, validate_lesson_answers
from question_review import findings, items, teaching_gaps, transfer_templates, verify, worksheet
from test_diagnostics import catalog_course
from test_source_check import sample
from tutor_server import initialize


def draft():
    return json.loads((SKILL / "references/starter.json").read_text(encoding="utf-8"))


def reviews(course):
    result = worksheet(course)
    result["reviewer"] = "fresh"
    for row in result["items"]:
        row.update(response="Name the cast left on stage.", decision="keep", reason="Follows the cues.")
        if row["kind"] == "choice":
            row.update(response="Finch", optionReasons=["Exited last.", "Remains.", "Exited first."])
        if "answerCheck" in row:
            row["response"] = "Ox"
            packet = row["answerCheck"]
            packet["uniqueBecause"] = "The bell leaves one named puppet on stage."
            if "nearMiss" in packet:
                packet["nearMiss"] = "Bee"
    return result


class QuestionReview(unittest.TestCase):
    def test_inspect_only_the_matching_session_preview_during_build_and_revision(self):
        import contextlib
        import io
        from question_review import check_build
        course = draft()
        path = course["paths"][0]
        lesson = path["lessons"][1]
        lesson["steps"][0]["answers"] = ["orchard pathway"]
        rows = [row for group in path["groups"] for row in group["sessions"]]
        clue = "Follow the orchard pathway."
        rows[0][4] = rows[1][5] = clue

        def warnings(fn):
            with contextlib.redirect_stderr(io.StringIO()) as capture:
                fn()
            return capture.getvalue()

        self.assertNotIn("answer-copy", warnings(lambda: check_build(course)))
        rows[1][4] = clue
        for report in (warnings(lambda: check_build(course)),
                       warnings(lambda: validate_lesson_answers(lesson, 2, preview=rows[1][3:5]))):
            self.assertIn("answer-copy", report)
            self.assertNotIn("orchard", report)

    def test_synonym_must_pass_and_negation_must_fail_before_the_key_is_approved(self):
        course = draft()
        task = course["paths"][0]["lessons"][1]["steps"][0]
        task.update(prompt="In two words, tell the players to exchange positions.", answers=["swap places"])

        def review():
            sheet = reviews(course)
            row = next(row for row in sheet["items"] if "answerCheck" in row)
            row.update(response="swap places", reason="Each player takes the other's place.")
            row["answerCheck"].update(equivalent="switch places", uniqueBecause="", nearMiss="never swap")
            return sheet

        self.assertNotIn("swap places", repr(worksheet(course)))
        with self.assertRaisesRegex(ValueError, "rejects the proposed equivalent"):
            verify(course, review())
        task["answers"].append("switch places")
        self.assertEqual(verify(course, review()), ("fresh", None))
        task["answers"].append("never swap")
        with self.assertRaisesRegex(ValueError, "accepts the proposed near miss"):
            verify(course, review())

    def test_review_uses_numeric_equivalence_for_the_alternative_and_the_near_miss(self):
        course = draft()
        task = course["paths"][0]["lessons"][1]["steps"][0]
        task.update(prompt="What fraction of four seats do two people fill?", answers=["1/2"], match="number")
        sheet = reviews(course)
        row = next(row for row in sheet["items"] if "answerCheck" in row)
        row["response"] = "0.5"
        row["answerCheck"].update(equivalent="2/4", uniqueBecause="", nearMiss="4/2")
        self.assertEqual(verify(course, sheet), ("fresh", None))
        row["answerCheck"]["nearMiss"] = "3/6"
        with self.assertRaisesRegex(ValueError, "accepts the proposed near miss"):
            verify(course, sheet)

    def test_reordering_only_works_when_the_key_permits_it_and_counts_repetitions(self):
        course = draft()
        task = course["paths"][0]["lessons"][1]["steps"][0]
        task.update(prompt="List the three paints in the bag in any order.", answers=["red,red,blue"])
        for ordered in (True, False):
            if not ordered:
                task["match"] = "unordered"
            sheet = reviews(course)
            row = next(row for row in sheet["items"] if "answerCheck" in row)
            row["response"] = "red,red,blue"
            row["answerCheck"].update(equivalent="blue,red,red", uniqueBecause="", nearMiss="blue,red")
            if ordered:
                with self.assertRaisesRegex(ValueError, "rejects the proposed equivalent"):
                    verify(course, sheet)
            else:
                self.assertEqual(verify(course, sheet), ("fresh", None))

    def test_answer_review_requires_distinct_entries_or_a_uniqueness_reason(self):
        course = draft()
        sheet = reviews(course)
        row = next(row for row in sheet["items"] if "answerCheck" in row)
        original = row["answerCheck"]
        for packet in (None, {}, dict(original, equivalent="ox"), dict(original, uniqueBecause=""),
                       dict(original, uniqueBecause="Ox"), dict(original, uniqueBecause="\u200b"),
                       dict(original, nearMiss=""), dict(original, nearMiss="Bee\nAnt"),
                       dict(original, nearMiss="oX"), dict(original, equivalent="  OX ", uniqueBecause=""),
                       dict(original, equivalent="Ox\u200b", uniqueBecause="")):
            with self.subTest(packet=packet), self.assertRaises(ValueError):
                row["answerCheck"] = packet
                verify(course, sheet)
        del row["answerCheck"]
        with self.assertRaisesRegex(ValueError, "fresh worksheet"):
            verify(course, sheet)

    def test_performance_review_accepts_multiple_valid_outcomes_without_a_rule_change(self):
        course = draft()
        trace, task, _ = course["paths"][0]["lessons"][0]["steps"]
        trace["teaches"] = ["entrances"]
        task.update(kind="practice", learning=dict(uses=["entrances"], purpose="perform"),
                    criteria=["The spotlight follows the cast."], hint="Check who stayed.")
        validate(course)
        sheet = reviews(course)
        row = next(row for row in sheet["items"] if "challenge" in row)
        challenge = row["challenge"]
        for route in challenge["taught"]:
            challenge["taught"][route] = "Count arrivals and departures."
        challenge.update(nearMiss="The light follows the last arrival.", alternative="Call the cue aloud.")
        with self.assertRaisesRegex(ValueError, "observable"):
            verify(course, sheet)
        challenge["observable"] = "At the bell only Finch is lit."
        self.assertEqual(verify(course, sheet), ("fresh", None))

    def test_application_checks_a_concrete_near_miss_and_alternative(self):
        course = draft()
        trace, task, _ = course["paths"][0]["lessons"][0]["steps"]
        trace["teaches"] = ["stage-arrivals"]
        task["learning"] = dict(uses=["stage-arrivals"], purpose="apply")
        validate(course)
        sheet = reviews(course)
        self.assertNotIn("stage-arrivals", repr(sheet))
        check = next(row for row in sheet["items"] if "challenge" in row)
        trial = check["challenge"]
        self.assertEqual(check["view"]["purpose"], "apply")
        first = "paths[0].lessons[0].steps[0]"
        self.assertEqual(trial["taught"], {first: ""})
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            verify(course, sheet)
        trial["taught"][first] = "Entering adds a name and leaving takes one away."
        trial.update(nearMiss="Hare", changedFact="The last arrival leaves before the bell.",
                     alternative="Start at the bell and read back to each animal's last cue.")
        self.assertEqual(verify(course, sheet), ("fresh", None))
        for field in ("nearMiss", "changedFact", "alternative"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "near miss"):
                check["challenge"] = dict(trial, **{field: " \u200b"})
                verify(course, sheet)
        for wrong in ("Finch", "Fox"):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "wrong choice"):
                check["challenge"] = dict(trial, nearMiss=wrong)
                verify(course, sheet)
        del check["challenge"]
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            verify(course, sheet)

    def test_reject_a_near_miss_the_checker_would_accept_or_an_identical_performance(self):
        course = draft()
        trace, task, _ = course["paths"][0]["lessons"][0]["steps"]
        trace["teaches"] = ["action"]
        for key in ("choices", "correct", "feedback"):
            del task[key]
        task.update(learning=dict(uses=["action"], purpose="apply"), hint="Watch the last cue.")
        for kind in ("answer", "practice"):
            if kind == "answer":
                task.update(kind=kind, answers=["Finch", "finch"], success="Finch stays.", retry="Trace the exit.")
            else:
                for key in ("answers", "success", "retry"):
                    del task[key]
                task.update(kind=kind, criteria=["I moved the light to Finch."])
            sheet = reviews(course)
            row = next(row for row in sheet["items"] if "challenge" in row)
            row["response"] = "Finch" if kind == "answer" else "I lit Finch."
            if kind == "answer":
                self.assertEqual(set(row["answerCheck"]), {"equivalent", "uniqueBecause"})
            trial = row["challenge"]
            trial["taught"][next(iter(trial["taught"]))] = "Track each animal."
            trial.update(nearMiss="finch" if kind == "answer" else row["response"],
                         changedFact="Last arrival leaves.", alternative="Eliminate the departures first.")
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "near miss"):
                verify(course, sheet)
            trial["nearMiss"] = "Hare"
            self.assertEqual(verify(course, sheet), ("fresh", None))

    def test_practice_reviews_every_independent_explanation_and_the_shortened_route(self):
        course = draft()
        lesson = course["paths"][0]["lessons"][0]
        trace, task, _ = lesson["steps"]
        task.update(teaches=["exits"], learning=dict(uses=["exits"], purpose="practice"),
                    teaching=dict(level="first", minutes=1, options=[
                        dict(method="worked", title="Count", explanation="Track the cast.", example="Fox exits."),
                        dict(method="contrast", title="Check", explanation="Compare exits.", example="Fox stays.")]))
        validate(course)
        sheet = reviews(course)
        check = next(row for row in sheet["items"] if "challenge" in row)
        routes = check["challenge"]["taught"]
        self.assertEqual(list(routes), [check["id"] + f".teaching.options[{i}]" for i in (0, 1)])
        self.assertEqual(set(check["challenge"]), {"taught"})
        routes[next(iter(routes))] = "The list changes on exit."
        with self.assertRaisesRegex(ValueError, "every linked"):
            verify(course, sheet)
        routes[list(routes)[1]] = "The cast differs by whoever left."
        self.assertEqual(verify(course, sheet), ("fresh", None))
        del task["teaching"], task["teaches"]
        trace["teaches"] = ["exits"]
        task["coach"] = dict(prerequisite=dict(title="Cast", text="Remove only the animal that leaves."))
        lesson["flex"] = dict(steps=[1], activity="Try without a model.", tradeoff="No rehearsal.")
        validate(course)
        row = next(row for row in worksheet(course)["items"] if "challenge" in row)
        self.assertIn(row["id"] + ".coach.prerequisite", row["challenge"]["taught"])

    def test_linked_demonstrations_never_cross_diagnostic_routes(self):
        course = catalog_course()
        lesson = course["paths"][0]["lessons"][0]
        for route in (lesson, lesson["diagnostic"]["practice"], lesson["diagnostic"]["challenge"]):
            check = route["steps"][0]
            check.update(minutes=3, learning=dict(uses=["code"], purpose="apply"))
            cue = check["prompt"] if route is lesson else "A9 belongs on A."
            route["steps"].insert(0, dict(kind="trace", title="A code", label="Observe", minutes=1,
                                          prompt="Watch the label.", teaches=["code"],
                                          lines=[[cue, "Read the letter.", "It identifies a shelf."]]))
        validate(course)
        sheet = worksheet(course)
        linked = [r for r in sheet["items"] if "challenge" in r]
        self.assertEqual(len(linked), 3)
        for row in linked:
            self.assertEqual(list(row["challenge"]["taught"]), [row["id"].replace("steps[1]", "steps[0]")])
        copies = [loc for loc, code, _ in findings(items(course)) if code == "case-copy"]
        self.assertEqual(copies, ["paths[0].lessons[0].steps[1]"])

    def test_transfer_advisory_distinguishes_changed_numbers_from_a_new_decision(self):
        course = catalog_course()
        task = dict(course["paths"][0]["lessons"][0]["steps"][0])
        del task["objectiveId"]
        task.update(prompt="Which shelf holds C93?", reviewFocus="transfer")
        course["objectives"][0]["recallChecks"] = [task]
        validate(course)
        notes = list(transfer_templates(course))
        self.assertEqual([code for _, code, _ in notes], ["transfer-template"])
        self.assertNotIn("C93", repr(notes))
        for change in (dict(reviewFocus="recall"), dict(code="print(94)"),
                       dict(prompt="Which label on shelf C is misplaced?")):
            course["objectives"][0]["recallChecks"] = [dict(task, **change)]
            self.assertFalse(list(transfer_templates(course)))

    def test_linked_review_omits_private_material_and_hidden_explanations(self):
        course = draft()
        trace, task, _ = course["paths"][0]["lessons"][0]["steps"]
        trace["teaches"] = ["PRIVATE_ID"]
        trace["lines"][0][1] = "PRIVATE_LINE"
        task.update(learning=dict(uses=["PRIVATE_ID"], purpose="apply"),
                    original="PRIVATE_ORIGINAL", attempts=["PRIVATE_ATTEMPT"],
                    coach=dict(reading=dict(title="Read this", text="Who stayed?",
                                            example="Fox returns.", private="PRIVATE_FIELD"),
                               transfer=dict(prompt="Who would come back?", comparison="PRIVATE_COMPARISON")))
        sheet = worksheet(course)
        self.assertNotIn("PRIVATE", repr(sheet))
        self.assertIn("Fox returns.", repr(sheet))
        for text in task["feedback"]:
            self.assertNotIn(text, repr(sheet))

    def test_question_only_opening_suggests_a_reading_except_in_a_mock(self):
        course = draft()
        lesson = course["paths"][0]["lessons"][0]
        _, check, reflect = lesson["steps"]
        lesson["steps"] = [deepcopy(check) for _ in range(3)] + [reflect]
        self.assertEqual([item[1] for item in teaching_gaps(course)], ["teach-first"])
        lesson["mock"] = dict(kind="exam", brief="Try without help.")
        self.assertEqual(list(teaching_gaps(course)), [])
        del lesson["mock"]
        lesson["steps"][0]["coach"] = dict(reading=dict(title="Cast", text="List names.", example="Owl arrives."))
        self.assertEqual(list(teaching_gaps(course)), [])

    def test_echoing_a_different_choice_does_not_hide_the_same_feedback(self):
        step = draft()["paths"][0]["lessons"][0]["steps"][1]
        step["feedback"] = [f"You chose “{name}”. Read again." for name in step["choices"]]
        self.assertIn("feedback-template", [code for _, code, _ in findings([("one", step)])])

    def test_review_covers_coaching_without_revealing_comparison_keys(self):
        course = draft()
        step = course["paths"][0]["lessons"][0]["steps"][1]
        step["coach"] = dict(reading=dict(title="Names", text="List the cast.", example="Owl returns."),
                             rephrase="Who remains?", probe=dict(prompt="Who left?", comparison="hidden one"),
                             transfer=dict(prompt="Who would a return add?", comparison="hidden two"))
        review = worksheet(course)
        self.assertEqual([r["kind"] for r in review["items"] if ".coach." in r["id"]],
                         ["rephrase", "probe", "transfer"])
        self.assertIn("Owl returns.", json.dumps(review))
        self.assertNotIn("hidden", json.dumps(review))
        self.assertEqual(verify(course, reviews(course)), ("fresh", None))
        for bad in (dict(commitFirst=False), dict(unknown=True), dict(rephrase=step["prompt"]),
                    dict(prerequisite=dict(title="Missing example")), dict(probe=dict(prompt="x")),
                    dict(reading=dict(title=" ", text="One", example="Two"))):
            step["coach"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(course)

    def test_coach_cannot_open_on_a_diagnostic_or_expired_source(self):
        course = catalog_course()
        probe = course["paths"][0]["lessons"][0]["diagnostic"]["probes"][0]
        probe["coach"] = dict(rephrase="Try a new wording.")
        with self.assertRaisesRegex(ValueError, "diagnostic"):
            validate(course)
        course = sample()
        step = next(s for _, s in items(course) if s["kind"] == "answer")
        step["coach"] = dict(rephrase="Does the old limit apply?",
                             prerequisite=dict(title="Old rule", text="Expired content."))
        sheet = worksheet(course)
        self.assertNotIn("Expired content.", json.dumps(sheet))
        row = next(r for r in sheet["items"] if r["kind"] == "rephrase")
        self.assertTrue(row["view"]["discussionOnly"])

    def test_conflicting_sources_never_force_agreement_with_a_blocked_key(self):
        course = sample()
        review = reviews(course)
        question = next(r for r in review["items"] if r["kind"] == "answer")
        self.assertTrue(question["view"]["discussionOnly"])
        self.assertNotIn("answerCheck", question)
        question.update(response="Confirm the limit.", reason="The announcements disagree.")
        with self.assertRaisesRegex(ValueError, "ungraded"):
            verify(course, review)
        question["decision"] = "ungraded"
        self.assertEqual(verify(course, review), ("fresh", None))
        course["claims"][0]["status"] = "verified"
        course["claims"][0].pop("issue")
        with self.assertRaisesRegex(ValueError, "outdated"):
            verify(course, review)

    def test_invisible_characters_cannot_stand_in_for_distinct_options_or_a_hint(self):
        course = draft()
        one, two = course["paths"][0]["lessons"]
        one["steps"][1]["choices"][0] = "Finch\u200b"
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            validate_answer_fields(course)
        one["steps"][1]["choices"][0] = "finch"
        two["steps"][0]["hint"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "visible hint"):
            validate_answer_fields(course)

    def test_unopened_branches_and_delayed_items_are_reviewed(self):
        course = catalog_course()
        path = course["paths"][0]
        goal = course["objectives"][0]
        task = path["lessons"][0]["diagnostic"]["probes"][1]
        extra = {k: v for k, v in task.items() if k != "objectiveId"}
        goal["quickCheck"] = dict(extra, prompt="Find the first index.")
        goal["recallChecks"] = [dict(extra, prompt="Name the next index.")]
        path["followUp"] = dict(afterDays=2, task=dict(task, prompt="Identify the missing code."))
        course["limit"] += 1
        validate(course)
        located = dict(items(course))
        self.assertEqual({r["id"] for r in worksheet(course)["items"] if "answerCheck" in r},
                         {location for location, task in located.items() if task["kind"] == "answer"})
        for suffix in ("diagnostic.practice.steps[0]", "diagnostic.challenge.steps[1]",
                       "diagnostic.probes[1]", "steps[0]", "quickCheck", "recallChecks[0]", "followUp.task"):
            self.assertTrue(any(loc.endswith("." + suffix) for loc in located), suffix)
        for loc, item in located.items():
            with self.subTest(location=loc):
                if item["kind"] == "choice":
                    before = item["choices"]
                    item["choices"] = ["café", "cafe\u0301"]
                    with self.assertRaises(ValueError):
                        validate_answer_fields(course)
                    item["choices"] = before

    def test_document_prompts_without_hidden_notes_and_spoken_tasks(self):
        def example(name):
            return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        archive = example("archive")
        task = archive["paths"][0]["lessons"][0]["steps"][0]
        task["lines"][0][1] = "WITHHELD"
        form = worksheet(archive)
        doc = next(row for row in form["items"] if row["kind"] == "document")
        self.assertEqual(doc["view"]["observation"], task["lines"][0][0])
        self.assertEqual(doc["view"]["prompt"], task["documents"][0]["question"])
        self.assertNotIn("WITHHELD", repr(form))
        task["documents"][0]["question"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "documents"):
            validate_answer_fields(archive)
        self.assertTrue(any(t["kind"] == "spoken" for _, t in items(example("visuals/rehearsal"))))
        interview = example("mock-interview")
        self.assertIn(interview["paths"][0]["lessons"][0]["mock"]["brief"],
                      worksheet(interview)["context"].values())

    def test_wrong_key_is_not_proved_by_an_in_range_index(self):
        course = draft()
        task = course["paths"][0]["lessons"][0]["steps"][1]
        task.update(prompt="In Python 3, what does round(2.5) return?", choices=["2", "3", "2.5"],
                    correct=1, feedback=["Even neighbor.", "Round up.", "Left unchanged."])
        validate(course)
        validate_answer_fields(course)
        expected = str(round(2.5))
        packet = reviews(course)
        choice = next(r for r in packet["items"] if r["kind"] == "choice")
        choice.update(response=expected, optionReasons=task["feedback"])
        with self.assertRaisesRegex(ValueError, "disagrees"):
            verify(course, packet)
        task["correct"] = 0
        with self.assertRaisesRegex(ValueError, "outdated"):
            verify(course, packet)
        packet = reviews(course)
        choice = next(r for r in packet["items"] if r["kind"] == "choice")
        choice.update(response=expected, optionReasons=task["feedback"])
        self.assertEqual(verify(course, packet), ("fresh", None))

    def test_unresolved_or_superficial_review_blocks_connected_creation(self):
        course = draft()
        packet = reviews(course)
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder).resolve()
            source = folder / "input.json"
            source.write_text(json.dumps(course), encoding="utf-8")
            review = folder / "qa.private.json"
            output = folder / "work.private.html"
            for defect in (dict(decision="revise"), dict(reason=" \u200b"),
                           dict(optionReasons=["OK"] * 3), dict(optionReasons=["Missing others"]),
                           dict(response="Hare"), dict(id="wrong")):
                bad = deepcopy(packet)
                next(r for r in bad["items"] if r["kind"] == "choice").update(defect)
                review.write_text(json.dumps(bad), encoding="utf-8")
                with self.subTest(defect=defect), self.assertRaises(ValueError):
                    initialize(output, source, question_review=review)
                self.assertFalse(output.exists())
            review.write_text(json.dumps(packet), encoding="utf-8")
            initialize(output, source, question_review=review)
            before = output.read_bytes()
            self.assertNotIn(b"Exited last.", before)
            initialize(output)
            self.assertEqual(output.read_bytes(), before)

    def test_varied_key_positions_can_still_reward_a_shortcut(self):
        course = draft()
        steps = course["paths"][0]["lessons"][0]["steps"]
        steps[1:2] = [dict(steps[1], correct=i, prompt=f"Case {i}") for i in (0, 2, 1)]
        form = reviews(course)
        choices = [row for row in form["items"] if row["kind"] == "choice"]
        picks = {}
        for row, key in zip(choices, ["Doe", "Hare", "Finch"]):
            row["response"] = picks[row["id"]] = key
        with self.assertRaisesRegex(ValueError, "shortcut"):
            verify(course, form)
        form["shortcut"].update(rule="Choose the most guarded response.", picks=picks,
                                finding="Every case rewards hedging. Rework a case.")
        with self.assertRaisesRegex(ValueError, "shortcut worked"):
            verify(course, form)
        form["shortcut"]["justification"] = "These prompts explicitly test recognizing hedges."
        self.assertEqual(verify(course, form)[1], (3, 3, 3))
        picks[choices[0]["id"]] = ""
        self.assertEqual(verify(course, form)[1], (2, 2, 3))
        picks[choices[0]["id"]] = "Finch"
        self.assertEqual(verify(course, form)[1], (2, 3, 3))
        picks.pop(choices[1]["id"])
        with self.assertRaisesRegex(ValueError, "full choice set"):
            verify(course, form)

    def test_repeated_prompt_and_position_are_advisory(self):
        course = draft()
        steps = course["paths"][0]["lessons"][0]["steps"]
        steps[1:2] = [steps[1]] * 4
        codes = {code for _, code, _ in findings(items(course))}
        self.assertTrue({"repeat", "position"} <= codes)
        validate_answer_fields(course)

    def test_live_prompts_and_replacements_leave_legacy_history_alone(self):
        old = draft()["paths"][0]["lessons"][1]
        old["steps"][0]["prompt"] = "\u200b"
        revised = deepcopy(old)
        revised["review"] = "Name the last puppet to leave."
        validate_lesson_answers(revised, 2, previous=old)
        revised["advance"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "advance"):
            validate_lesson_answers(revised, 2, previous=old)
        for tutor in ({"verify": "\u200b"}, {"skills": [dict(probe="\u200b")]}):
            with self.assertRaisesRegex(ValueError, "tutor"):
                validate_lesson_answers(dict(steps=[], tutor=tutor), 1)


if __name__ == "__main__":
    unittest.main()
