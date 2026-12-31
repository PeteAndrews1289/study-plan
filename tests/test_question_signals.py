"""Cross-subject checks for possible shortcuts, kept separate from grading."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from question_signals import signals


def choice(options, **fields):
    item = dict(kind="choice", prompt="Which matches the sample?", choices=options, correct=0,
                feedback=["Reason %d" % i for i in range(len(options))])
    item.update(fields)
    return item


def codes(item):
    return [code for code, _ in signals(item)]


class QuestionSignals(unittest.TestCase):
    def test_preview_and_hint_can_disclose_a_response_without_repeating_the_entire_hint(self):
        task = dict(kind="answer", prompt="Quelle voie est ouverte ?", answers=["voie centrale"],
                    hint="Comparez les panneaux.", success="Exact.", retry="Vérifiez les panneaux.")
        clue = "Le panneau indique la voie centrale."
        for data in (dict(title=clue), dict(label=clue), dict(hint=clue)):
            notes = signals(dict(task, **data))
            self.assertEqual([code for code, _ in notes], ["answer-copy"])
            self.assertNotIn("centrale", repr(notes))
        self.assertEqual(signals(dict(task, success=clue)), [])
        self.assertEqual(signals(dict(task, answers=["1", "US", "B"], title="Plan B")), [])
        self.assertEqual(signals(dict(task, answers=["determination"], hint="Try redetermination.")), [])

    def test_choice_in_lesson_preview_is_independent_of_key(self):
        item = choice(["The garden gate", "The service lift", "The river path"])
        preview = ("A walk", "Try the garden gate first.")
        notes = signals(item, preview=preview)
        self.assertEqual([code for code, _ in notes], ["option-copy"])
        self.assertEqual(notes, signals(dict(item, correct=2), preview=preview))

    def test_requested_hint_should_add_something_to_automatic_retry(self):
        task = dict(kind="answer", prompt="How many remain?", answers=["3"],
                    retry="Count the unopened boxes.", success="Three are still sealed.",
                    hint="Count the unopened boxes.")
        self.assertEqual(codes(task), ["hint-repeat"])
        task["hint"] = "Compare the original list with the boxes already open."
        self.assertEqual(codes(task), [])

    def test_highly_detailed_outlier_independent_of_key(self):
        item = choice(["A transfer", "A receipt", "A balance that includes the deposit and pending charges."])
        original = deepcopy(item)
        self.assertEqual(codes(item), ["option-length"])
        self.assertEqual(signals(dict(item, correct=2)), signals(item))
        self.assertEqual(item, original)
        for value in item["choices"] + item["feedback"] + [item["prompt"]]:
            self.assertNotIn(value, repr(signals(item)))

    def test_similar_display_in_different_scripts(self):
        self.assertEqual(codes(choice(["café noir", "cafe\u0301 noir"])), ["options-look-alike"])
        self.assertEqual(codes(choice(["白い 車", "白い\u3000車"])), ["options-look-alike"])

    def test_option_copied_from_prompt_or_hint(self):
        item = choice(["Le jardin partagé", "Le sentier privé", "Le jardin public"])
        for key in ("prompt", "hint"):
            with self.subTest(key=key):
                self.assertEqual(codes(dict(item, **{key: "Repérez le jardin partagé."})), ["option-echo"])
        self.assertEqual(codes(dict(item, prompt="Comparez le sentier privé et le jardin public.")), [])

    def test_one_copy_in_a_single_explanation_or_heading_is_enough(self):
        phrase = "Le jardin partagé"
        item = choice([phrase, "Le sentier privé", "Le jardin public"])
        example = dict(title="À pied", text="Entrez par le jardin partagé.")
        for data in (dict(title=phrase), dict(coach=dict(prerequisite=example)),
                     dict(teaching=dict(options=[dict(title="Carte", sections=[example])]))):
            with self.subTest(data=data):
                task = dict(item, **data)
                self.assertEqual(codes(task), ["option-copy"])
                self.assertEqual(signals(task), signals(dict(task, correct=2)))
                self.assertNotIn(phrase, repr(signals(task)))
        # No later comparison, answer-specific explanation or solution included.
        item.update(coach=dict(transfer=dict(comparison=phrase)))
        self.assertEqual(signals(item), [])

    def test_copied_case_detected_for_ungraded_performance_as_well_as_closed_answers(self):
        prompt = "陳列順を変えた理由を示してください。"
        source = dict(kind="trace", prompt="Try it.", lines=[["Example", prompt, "Result"]])
        for kind in ("answer", "practice"):
            task = dict(kind=kind, prompt=prompt, learning=dict(purpose="apply"))
            notes = signals(task, sources=[source])
            self.assertEqual([code for code, _ in notes], ["case-copy"])
            self.assertNotIn(prompt, repr(notes))
            self.assertEqual(signals(dict(task, learning=dict(purpose="practice")), sources=[source]), [])

    def test_specific_feedback_and_useful_hint(self):
        item = choice(["شرق", "غرب", "شمال"], feedback=["اتجاه الشروق", "حاول مرة أخرى", "حاول  مرة أخرى"])
        self.assertEqual(codes(item), ["feedback-shared"])
        item["feedback"][0] = item["choices"][0]
        self.assertEqual(codes(item), ["feedback-shared", "feedback-echo"])
        item = dict(kind="answer", prompt="Find the missing value.", answers=["42"],
                    hint="42", success="42", retry="Check the units.")
        self.assertEqual(codes(item), ["feedback-echo", "hint-echo"])
        self.assertEqual(codes(dict(kind="practice", prompt="Sketch the box.", hint="Sketch the box.")),
                         ["hint-echo"])

    def test_leave_case_indentation_numbers_and_short_labels_alone(self):
        for options in (["Yes", "No"], ["US", "us"], ["x", "X", " x"],
                        ["1", "3", "40000000000000000000000000000000000"],
                        ["A", "B", "Neither"], ["Jo", "Lee", "Both have the same unit cost"],
                        ["x", "x**2", "multiply(x, vector_coordinates[index])"]):
            with self.subTest(options=options):
                self.assertEqual(signals(choice(options)), [])
        self.assertEqual(signals(choice(["a  b", "a b", "a"], code="print(text)")), [])

    def test_bare_prompts_and_unrelated_optional_fields(self):
        for kind in ("trace", "reflect", "answer", "practice", "opening"):
            self.assertEqual(signals(dict(kind=kind, prompt="Décrivez le premier geste.")), [])
        self.assertEqual(signals(dict(kind="trace", prompt="Observe.", answers=1, hint={})), [])


if __name__ == "__main__":
    unittest.main()
