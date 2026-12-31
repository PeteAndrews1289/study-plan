"""Prepared keys must grade identically offline and when reading saved evidence."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render, validate_step
from diagnostics import matches_answer, validate_answer_fields, validate_diagnostic
from test_diagnostics import catalog_course, probe, record


def answer(keys, **fields):
    return dict(kind="answer", label="Check", minutes=1, title="A short answer", prompt="Give the result.",
                hint="Look again.", success="Yes.", retry="Try again.", answers=keys, **fields)


def examples():
    """The same values and near misses exercise both implementations."""
    groups = [
        (answer(["Go", "start"]), [" Go ", "start"], ["go", "Go.", "START"]),
        (answer(["f(x + y)"], spacing="expression"), ["f ( x+y )"], ["F(x+y)", "f(x-y)"]),
        (dict(kind="choice", correct=1), ["1"], ["01", " 1 ", "1.0"]),
        (answer(["swap places", "switch places"], match="words"),
         [" SWAP\u2002\u2005places ", "Switch\tPlaces"], ["swap", "swap places.", "do not swap places"]),
        (answer(["café"], match="words"), ["cafe\u0301", "CAFé"], ["cafe", "CAFÉ", "café!"]),
        (answer(["a b"], match="words"), ["a\ufeffb"], ["a\u0085b", "a\u200bb"]),
        (answer(["blue, blue, gold", "navy, navy, gold"], match="unordered"),
         ["gold, blue,blue", "navy, gold,navy"],
         ["gold,blue", "gold,gold,blue", "blue, Blue, gold", "blue,,blue,gold", "blue,blue,gold,"]),
        (answer(["étoile, lune"], match="unordered"), ["lune, e\u0301toile"], ["lune, etoile"]),
        # Historical attempts and keys keep the grammar in use when they were saved.
        (answer(["-2"], match="number"), ["-2", "-4 / 2", "4/-2"], ["−2", "−2%", "−2e0", "–2"]),
        (answer(["-2"]), ["-2"], ["−2"]),
        (answer(["-2"], match="words"), ["-2"], ["−2"]),
        (answer(["-2, x"], match="unordered"), ["x, -2"], ["x, −2"]),
        (answer(["(-2)"], spacing="expression"), ["( -2 )"], ["( −2 )"]),
        (answer(["1/2", "-2"], match="number"),
         [".5", "+0.500", "2\u00a0/\t4", "-2/-4", "4/-2", "-2.0", "-00002"],
         ["1/0", "0/0", "2//4", "1/2 + 0", "0.5g", "50%", "5e-1", "0,5", "1 / 2.0",
          "1 2/24", "-2.", "١/٢", ".50000000000000000001", "0" * 128 + ".5"]),
        (answer(["0"], match="number"), ["-0", "0/-2", "-.0", "0" * 128], ["", "0/0", "-.", "1/1000000"]),
        (answer(["9007199254740993"], match="number"),
         ["18014398509481986/2"], ["9007199254740992", "9007199254740993.01"]),
    ]
    for task, yes, no in groups:
        for value in yes:
            yield task, value, True
        for value in no:
            yield task, value, False


class AnswerMatchingTests(unittest.TestCase):
    def test_python_matches_and_near_misses(self):
        for task, value, expected in examples():
            with self.subTest(task=task, value=value):
                self.assertIs(matches_answer(task, value), expected)

    @unittest.skipUnless(shutil.which("node"), "Node runs the embedded workbook matcher")
    def test_embedded_matcher_and_retry_feedback(self):
        html = render(catalog_course())
        source = html[html.index("function normalizeAnswer("):html.index("function checkMinutes(")]
        task = answer(["1/2"], match="number", errors=[["1/4", "Quarter."], ["1/0", "Zero divisor."],
                                                      ["-1/2", "Check the sign."]])
        values = ["0.25", "1/0", "0/0", "1 / 3", "−0.5"]
        tests = list(examples())
        script = source + """
const [cases,task,values]=JSON.parse(require("fs").readFileSync(0,"utf8"));
console.log(JSON.stringify([cases.map(([t,v])=>matchesAnswer(t,v)),
  values.map(v=>answerError(task,submittedAnswer(task,v)))]));
"""
        run = subprocess.run([shutil.which("node"), "-e", script],
                             input=json.dumps([tests, task, values]), text=True, capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        results, feedback = json.loads(run.stdout)
        self.assertEqual(len(results), len(tests))
        for (task, value, expected), result in zip(tests, results):
            with self.subTest(task=task, value=value):
                self.assertIs(result, expected)
        self.assertEqual(feedback, ["Quarter.", "Zero divisor.", "Try again.", "Try again.", "Check the sign."])

    @unittest.skipUnless(shutil.which("node"), "Node runs the embedded workbook matcher")
    def test_only_new_well_formed_numeric_submissions_convert_math_minus(self):
        html = render(catalog_course())
        source = html[html.index("function normalizeAnswer("):html.index("function checkMinutes(")]
        numeric = answer(["-1/2"], match="number")
        unchanged = ["−1/−0", "− 0.5", "−−.5", "+−.5", "0−.5", "–.5", "−.5 g", "−" + "0" * 126 + ".5"]
        cases = [(numeric, v, v.replace("−", "-")) for v in ("−.5", "−2 / 4", "1 / −2", "−1/−2", "−2")]
        cases.extend((numeric, v, v) for v in unchanged)
        cases.extend((t, v, v) for t, v, _ in examples() if t.get("match") != "number")
        cases.append((dict(numeric, errors=[["−.5", "Use ASCII."]]), "−.5", "−.5"))
        script = source + """
const cases=JSON.parse(require("fs").readFileSync(0,"utf8"));
console.log(JSON.stringify(cases.map(([t,v])=>{
  const submitted=submittedAnswer(t,v);
  return [submitted,matchesAnswer(t,submitted)];
})));
"""
        run = subprocess.run([shutil.which("node"), "-e", script], input=json.dumps(cases), encoding="utf-8",
                             capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), [[s, matches_answer(t, s)] for t, _, s in cases])

    def test_invalid_modes_keys_and_conflicting_feedback(self):
        cases = [
            answer(["a"], match="fuzzy"), answer(["a"], match=None), answer(["a"], match=[]),
            answer(["a"], match="words", spacing="expression"), answer(["x\ny"], match="words"),
            answer(["1/2", "0/0"], match="number"), answer(["1e4"], match="number"),
            answer(["2" * 129], match="number"), answer(["a, ,b"], match="unordered"),
            answer(["a,b"], match="unordered", errors=[["b, a", "Wrong."]]),
            answer(["a b"], match="words", errors=[["A   B", "Wrong."]]),
            answer(["0.5"], match="number", errors=[["2/4", "Wrong."]]),
            answer(["−1/2"], match="number"),
            dict(kind="practice", label="Try", title="Read", prompt="Read.", hint="Read again.",
                 criteria=["Read."], minutes=1, match="words"),
        ]
        for task in cases:
            with self.subTest(task=task), self.assertRaises(ValueError):
                validate_step(task)

    def test_saved_diagnostic_uses_same_rules_and_keeps_raw_text(self):
        course = catalog_course()
        lesson = course["paths"][0]["lessons"][0]
        opening = lesson["diagnostic"]["probes"][0]
        for mode, key, value in [("words", "north", "NORTH"), ("unordered", "C,D", "D, C"),
                                 ("number", "0", "-0/5"), ("number", "-0.5", "-1/2")]:
            opening.update(match=mode, answers=[key])
            render(course)
            validate_answer_fields(course)
            entry = record(None, probe(value))
            validate_diagnostic(lesson, entry)
            self.assertEqual(entry["diagnostic"]["attempts"][0]["input"], value)
            with self.assertRaisesRegex(ValueError, "Inconsistent diagnostic"):
                validate_diagnostic(lesson, record("guided", probe(value, "incorrect")))
        validate_diagnostic(lesson, record("guided", probe("−1/2", "incorrect")))

    def test_new_strict_keys_reject_conflicting_feedback_without_blocking_saved_books(self):
        course = catalog_course()
        opening = course["paths"][0]["lessons"][0]["diagnostic"]["probes"][0]
        opening.update(spacing="expression", answers=["x + y"], errors=[["x+y", "Wrong."]])
        render(course)
        with self.assertRaisesRegex(ValueError, "error example"):
            validate_answer_fields(course)
