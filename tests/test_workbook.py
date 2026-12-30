"""Check the published workbooks and cross-subject course schema."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render, validate

PYTHON = ROOT / "examples/python-with-ai.json"
DRAWING = ROOT / "examples/drawing.json"


class WorkbookTests(unittest.TestCase):
    def setUp(self):
        self.course = json.loads(DRAWING.read_text(encoding="utf-8"))
        self.path = self.course["paths"][0]
        self.lessons = self.path["lessons"]
        self.steps = {s["kind"]: s for s in self.lessons[0]["steps"]}

    def test_reproducible_courses_and_time(self):
        for source, count, duration in [(PYTHON, 15, 30), (DRAWING, 3, 20),
                                        (ROOT / "examples/spanish.json", 2, 12),
                                        (ROOT / "examples/market.json", 2, 20),
                                        (ROOT / "examples/storytelling.json", 1, 12),
                                        (ROOT / "examples/pluto.json", 2, 12),
                                        (ROOT / "examples/ang-cyber-board.json", 6, 20)]:
            with self.subTest(course=source.stem):
                course = json.loads(source.read_text(encoding="utf-8"))
                expected = source.with_suffix(".html").read_text(encoding="utf-8")
                self.assertEqual(render(course), expected)
                path = course["paths"][0]
                slots = [row[2] for group in path["groups"] for row in group["sessions"]]
                self.assertEqual(slots, [duration] * count)
                for lesson in path["lessons"]:
                    total = sum(step["minutes"] for step in lesson["steps"])
                    total += sum(step["minutes"] for step in lesson.get("diagnostic", {}).get("probes", []))
                    self.assertEqual(total + lesson.get("openingMinutes", 0), duration)

    def test_teaching_fits_the_seven_planned_sessions(self):
        source = ROOT / "examples/ratios.json"
        course = json.loads(source.read_text(encoding="utf-8"))
        self.assertEqual(render(course), source.with_suffix(".html").read_text(encoding="utf-8"))
        lessons = course["paths"][0]["lessons"]
        times = [sum(s["minutes"] for s in lesson["steps"]) + lesson.get("openingMinutes", 0)
                 for lesson in lessons]
        self.assertEqual(times, [5] + [6] * 6)
        self.assertEqual(sum(times), course["limit"])
        for unit in lessons:
            task = unit["steps"][0]
            self.assertEqual(task["teaching"]["minutes"], 2)
            self.assertEqual(task["minutes"], 4)

    def test_teaching_requires_distinct_options_and_a_separate_check(self):
        course = json.loads((ROOT / "examples/ratios.json").read_text(encoding="utf-8"))
        for defect in ("level", "minutes", "single", "method", "duplicate", "same content",
                       "leak", "extra field", "source", "duplicate step", "second check"):
            with self.subTest(defect=defect):
                sample = deepcopy(course)
                steps = sample["paths"][0]["lessons"][0]["steps"]
                task = steps[0]
                spec = task["teaching"]
                first, second = spec["options"]
                if defect == "level":
                    spec["level"] = "Two Words"
                elif defect == "minutes":
                    spec["minutes"] = task["minutes"]
                elif defect == "single":
                    spec["options"].pop()
                elif defect == "method":
                    first["method"] = "guessed"
                elif defect == "duplicate":
                    second["method"] = first["method"]
                elif defect == "same content":
                    second.update(first, method="visual")
                elif defect == "leak":
                    second["title"] = task["prompt"].upper()
                elif defect == "extra field":
                    second["score"] = 1
                elif defect == "source":
                    task["claimIds"] = ["source"]
                else:
                    steps.insert(0, deepcopy(task))
                    if defect == "second check":
                        del steps[0]["teaching"]
                        steps[0]["minutes"] = 1
                        task["minutes"] -= 1
                with self.assertRaisesRegex(ValueError, "teaching|approach|independent check|stable id|transfer question|objective check"):
                    validate(sample)

    def test_mixed_course_maps_references_to_every_lesson(self):
        course = json.loads((ROOT / "examples/ang-cyber-board.json").read_text(encoding="utf8"))
        self.assertIn("practice", course["sourceNote"])
        sources = {s["id"] for s in course["sources"]}
        assigned = [set(lesson["readings"]) for lesson in course["paths"][0]["lessons"]]
        self.assertTrue(all(assigned))
        self.assertEqual(set.union(*assigned), sources)
        self.assertTrue({"guard", "standards", "response"} <= assigned[-1])

    def test_reject_invalid_totals(self):
        self.course["limit"] -= 1
        with self.assertRaises(ValueError):
            validate(self.course)
        self.course["limit"] += 1
        for i, lesson in enumerate(self.lessons, 1):
            with self.subTest(number=i):
                lesson["steps"][0]["minutes"] += 1
                with self.assertRaisesRegex(ValueError, f"Lesson {i}"):
                    validate(self.course)
                lesson["steps"][0]["minutes"] -= 1

    def test_reject_overflowing_slot(self):
        self.path["groups"][0]["sessions"][-1][1] = 10
        with self.assertRaises(ValueError):
            validate(self.course)

    def test_one_lesson_per_session(self):
        self.lessons.pop()
        with self.assertRaisesRegex(ValueError, "Expected 3 lessons"):
            validate(self.course)

    def test_require_both_adaptive_starts_and_include_minutes_once(self):
        second = self.lessons[1]
        for field in ("review", "advance", "openingMinutes"):
            with self.subTest(field=field):
                original = second.pop(field)
                with self.assertRaisesRegex(ValueError, "Lesson 2"):
                    validate(self.course)
                second[field] = original
        second["openingMinutes"] *= 2
        with self.assertRaises(ValueError):
            validate(self.course)

    def test_assessment_can_be_performance_only(self):
        task, reflection = self.steps["practice"], self.steps["reflect"]
        # This standalone assessment omits the worked demonstration and its link.
        task.pop("learning")
        task["skill"] = "Rim proportions"
        task["minutes"] = 20 - reflection["minutes"]
        self.lessons[0]["steps"] = [task, reflection]
        validate(self.course)
        task["criteria"] = []
        with self.assertRaisesRegex(ValueError, "criteria"):
            validate(self.course)

    def test_reflection_alone_cannot_replace_assessment(self):
        self.lessons[0]["steps"] = [dict(self.lessons[0]["steps"][-1], minutes=20)]
        with self.assertRaisesRegex(ValueError, "before reflection"):
            validate(self.course)

    def test_only_well_formed_ids_and_distinct_path_keys(self):
        validate(dict(self.course, version=2))
        for value in (False, "2", 2.5):
            with self.subTest(version=value), self.assertRaises(ValueError):
                validate(dict(self.course, version=value))
        for bad_id in ("", "new course", "Course", "a--b", "abc-", 10):
            with self.subTest(id=bad_id), self.assertRaises(ValueError):
                validate(dict(self.course, id=bad_id))
        second = deepcopy(self.path)
        self.course["paths"].append(second)
        validate(self.course)
        second["id"] = "0"
        with self.assertRaisesRegex(ValueError, "Duplicate path id"):
            validate(self.course)

    def test_reject_malformed_step_data(self):
        for kind, key, bad in (("choice", "correct", True), ("choice", "feedback", "ABC"),
                               ("trace", "lines", ["abc"]), ("practice", "criteria", [""]),
                               ("reflect", "rubric", None)):
            with self.subTest(key=key):
                original = self.steps[kind][key]
                self.steps[kind][key] = bad
                with self.assertRaises(ValueError):
                    validate(self.course)
                self.steps[kind][key] = original

    def test_downloadable_source_needs_run_instructions(self):
        self.lessons[0]["source"] = "print(2 + 2)"
        with self.assertRaisesRegex(ValueError, "run"):
            validate(self.course)
        self.lessons[0]["run"] = "Open the example in a Python 3 editor."
        validate(self.course)

    def test_reject_missing_answer(self):
        step = self.steps["practice"]
        step["learning"]["purpose"] = "apply"
        step.update(kind="answer", answers=["1"], success="Yes", retry="Try again")
        validate(self.course)
        step["answers"] = []
        with self.assertRaises(ValueError):
            validate(self.course)

    def test_embedded_markup_stays_text(self):
        self.course["title"] = "</script><h1>a literal tag</h1>"
        page = render(self.course)
        encoded = page.split('id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
        self.assertNotIn("<", encoded)
        self.assertEqual(json.loads(encoded), self.course)

    def test_new_build_catches_invalid_answer_fields_but_keeps_older_books_readable(self):
        from build_workbook import render_new
        from revise_workbook import read_saved
        choice = self.steps["choice"]
        choice["choices"][0] = choice["choices"][1] + "  "
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            render_new(self.course)
        from test_upgrade import legacy, export
        data = legacy()
        data["course"]["paths"][0]["lessons"][-1]["steps"][0]["answers"] = ["first\nsecond"]
        self.assertEqual(read_saved(export(data))[0], data["course"])
        with self.assertRaisesRegex(ValueError, "single line"):
            render_new(data["course"])

    def test_only_an_explicit_public_build_shares_the_reproducible_example(self):
        from revise_workbook import read_saved
        from tutor_server import initialize
        script = ROOT / ".agents/skills/study-plan/scripts/build_workbook.py"
        with tempfile.TemporaryDirectory() as folder:
            private = Path(folder) / "study.private.html"
            linked = Path(folder) / "other.private.html"
            public = Path(folder) / "example.html"
            args = [sys.executable, "-B", str(script), str(DRAWING)]
            subprocess.run(args + [str(private)], check=True)
            subprocess.run(args + [str(public), "--public-example"], check=True)
            initialize(linked, DRAWING)
            first = read_saved(private.read_text(encoding="utf-8"))
            second = read_saved(linked.read_text(encoding="utf-8"))
            self.assertEqual(first[0], second[0])
            self.assertTrue(first[1]["copy"] and second[1]["copy"])
            self.assertNotEqual(first[1]["copy"], second[1]["copy"])
            self.assertEqual(public.read_bytes(), DRAWING.with_suffix(".html").read_bytes())

    def test_cli_does_not_replace_existing_workbook(self):
        script = ROOT / ".agents/skills/study-plan/scripts/build_workbook.py"
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "test.html"
            command = [sys.executable, "-B", str(script), str(DRAWING), str(output)]
            subprocess.run(command, check=True)
            output.write_text("existing", encoding="utf-8")
            result = subprocess.run(command, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_text(encoding="utf-8"), "existing")


if __name__ == "__main__":
    unittest.main()
