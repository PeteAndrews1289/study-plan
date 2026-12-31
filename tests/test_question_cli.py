"""Exercise the author and standalone question review commands on the paper stage."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
STUDY = ROOT / "study.py"
QUESTIONS = SKILL / "scripts/question_review.py"
BUILD = SKILL / "scripts/build_workbook.py"


class QuestionCommands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name).resolve()
        self.source = self.work / "paper stage.json"
        self.source.write_bytes((SKILL / "references/starter.json").read_bytes())
        self.sheet = self.work / "read first.private.json"

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", *args], cwd=self.work,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        return result.stdout + result.stderr

    def test_blind_worksheet_covers_both_openings_and_all_starter_prompts(self):
        original = self.source.read_bytes()
        course = json.loads(original)
        first, second = course["paths"][0]["lessons"]
        prompts = [course["question"], second["review"], second["advance"]]
        steps = first["steps"] + second["steps"]
        prompts.extend(step["prompt"] for step in steps)
        self.cli(STUDY, "questions", self.source, "--worksheet", self.sheet)
        raw = self.sheet.read_bytes()
        rows = json.loads(raw)["items"]
        self.assertCountEqual([r["view"]["prompt"] for r in rows], prompts)
        self.assertEqual(len({r["id"] for r in rows}), len(prompts))
        for key in ("correct", "answers", "feedback", "rubric", "hint", "retry", "success"):
            self.assertNotIn(f'"{key}":', raw.decode("utf-8"))
        for explanation in first["steps"][1]["feedback"] + [second["steps"][0]["success"]]:
            self.assertNotIn(explanation.encode(), raw)
        choice = next(row for row in rows if row["kind"] == "choice")
        self.assertEqual(choice["view"]["choices"], first["steps"][1]["choices"])
        self.assertEqual(choice["optionReasons"], ["", "", ""])
        answer = next(row for row in rows if row["kind"] == "answer")
        self.assertEqual(answer["answerCheck"], dict(equivalent="", uniqueBecause="", nearMiss=""))
        self.cli(QUESTIONS, self.source, "--worksheet", self.sheet, ok=False)
        self.cli(QUESTIONS, self.source, "--worksheet", "public.json", ok=False)
        self.assertEqual(self.sheet.read_bytes(), raw)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(set(self.work.iterdir()), {self.source, self.sheet})

    def test_checked_builds_require_a_complete_current_review(self):
        self.cli(QUESTIONS, self.source, "--worksheet", self.sheet)
        packet = json.loads(self.sheet.read_bytes())
        builders = ((STUDY, "build", self.source, "--output"), (BUILD, self.source))
        rejected = self.work / "rejected.private.html"
        self.cli(STUDY, "questions", self.source, "--review", self.sheet, ok=False)
        self.cli(*builders[0], rejected, "--question-review", self.sheet, ok=False)
        self.assertFalse(rejected.exists())
        packet["reviewer"] = "human"
        course = json.loads(self.source.read_bytes())
        first, second = course["paths"][0]["lessons"]
        responses = {
            course["question"]: "Which puppet remains when the bell rings?",
            first["steps"][0]["prompt"]: "Fox, then Fox and Cat, then Cat alone.",
            first["steps"][1]["prompt"]: "Finch",
            first["steps"][2]["prompt"]: "Doe and Finch, because Doe has yet to leave.",
            second["review"]: "Toad remains after Wren leaves.",
            second["advance"]: "Jay returns and stays while Bat exits.",
            second["steps"][0]["prompt"]: "Ox",
            second["steps"][1]["prompt"]: "Empty, because Ox does not return.",
        }
        for item in packet["items"]:
            answer = responses[item["view"]["prompt"]]
            item.update(response=answer, decision="keep", reason="The cues identify the remaining cast.")
            if item["kind"] == "choice":
                item["optionReasons"] = ["Follows the last cue.", "Stays on stage.", "Last to arrive."]
            if item["kind"] == "answer":
                item["answerCheck"].update(uniqueBecause="The only remaining puppet has one printed name.",
                                           nearMiss="Bee")
        self.sheet.write_text(json.dumps(packet), encoding="utf-8")
        self.cli(STUDY, "questions", self.source, "--review", self.sheet)
        self.cli(QUESTIONS, self.source, "--review", self.sheet)
        for cmd in builders:
            out = self.work / (cmd[0].stem + ".private.html")
            self.cli(*cmd, out, "--question-review", self.sheet)
            self.assertNotIn(b"Follows the last cue.", out.read_bytes())
            self.assertNotIn(b"one printed name.", out.read_bytes())
        # A change hidden from the blind reader must still invalidate the old review.
        first["steps"][1]["feedback"][0] = "Check which direction Doe moved."
        self.source.write_text(json.dumps(course), encoding="utf-8")
        self.cli(STUDY, "questions", self.source, "--review", self.sheet, ok=False)
        for cmd in builders:
            self.cli(*cmd, rejected, "--question-review", self.sheet, ok=False)
            self.assertFalse(rejected.exists())

    def test_optional_review_of_saved_html_omits_private_progress(self):
        book = self.work / "paper stage.private.html"
        self.cli(STUDY, "build", self.source, "--output", book)
        marker = b'<script id="progress" type="application/json">'
        before, _, data = book.read_bytes().partition(marker)
        payload, end, after = data.partition(b"</script>")
        state = json.loads(payload)
        state["paths"][0]["profile"] = dict(project="PRIVATE_PROGRESS_MARKER", goal="Direct a play.")
        saved = before + marker + json.dumps(state).encode() + end + after
        book.write_bytes(saved)
        output = self.cli(STUDY, "questions", book)
        output += self.cli(QUESTIONS, book, "--worksheet", self.sheet)
        self.assertNotIn("PRIVATE_PROGRESS_MARKER", output)
        self.assertNotIn(b"PRIVATE_PROGRESS_MARKER", self.sheet.read_bytes())
        self.assertEqual(len(json.loads(self.sheet.read_bytes())["items"]), 8)
        self.assertEqual(book.read_bytes(), saved)


if __name__ == "__main__":
    unittest.main()
