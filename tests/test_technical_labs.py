"""The public cases must be possible to replay and score from the supplied records."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_demo import public_content, render, study, validate_answer_fields
from question_review import findings, items, teaching_gaps, transfer_templates, worksheet


def lab(name):
    return json.loads(study.example_source(name).read_text(encoding="utf-8"), object_hook=public_content)


class TechnicalLabs(unittest.TestCase):
    def test_clean_build_and_independent_follow_up(self):
        for name in study.LABS:
            with self.subTest(name=name):
                course = lab(name)
                path, = course["paths"]
                steps = path["lessons"][0]["steps"]
                follow = path["followUp"]
                self.assertEqual(name, course["id"])
                self.assertIn("references/" + name + ".md", study.FILES)
                validate_answer_fields(course)
                page = render(course)
                self.assertEqual(page.encode("utf-8"), study.example_source(name).with_suffix(".html").read_bytes())
                self.assertIn('<script id="progress" type="application/json">null</script>', page)
                self.assertFalse(findings(list(items(course))))
                self.assertFalse(list(teaching_gaps(course)))
                self.assertFalse(list(transfer_templates(course)))
                self.assertEqual(sum(s["minutes"] for s in steps), path["maxWindowMinutes"])
                self.assertEqual(course["limit"], path["maxWindowMinutes"] + follow["task"]["minutes"])
                self.assertEqual(follow["afterDays"], 4)
                self.assertNotIn(follow["task"]["prompt"], {s["prompt"] for s in steps})
                self.assertIn(follow["task"]["objectiveId"], {s.get("objectiveId") for s in steps})
                challenges = [row["challenge"] for row in worksheet(course)["items"] if "challenge" in row]
                self.assertTrue(any("observable" in check for check in challenges))
                self.assertTrue(any("changedFact" in check for check in challenges))

    def test_cyber_hold_scope_and_continuity_are_independent(self):
        steps = lab("defensive-cyber")["paths"][0]["lessons"][0]["steps"]
        visual, = [s["visual"] for s in steps if "visual" in s]
        outcomes = {tuple(row["at"]): list(map(int, row["values"])) for row in visual["outcomes"]}
        for desk_hold in (0, 1):
            for spare in (0, 1):
                leaving = 0 if desk_hold else 1
                waiting = 20 if desk_hold and not spare else 0
                self.assertEqual(outcomes[desk_hold, spare], [leaving, waiting])

    def test_ai_delivery_rate_ignores_reply_and_missing_reference(self):
        steps = lab("ai-engineering")["paths"][0]["lessons"][0]["steps"]
        task, = [s for s in steps if s["kind"] == "answer"]
        eligible = []
        for line in task["code"].splitlines()[1:]:
            tool, reference, sent, reply = line.split()
            if reference.isdigit():
                eligible.append(tool == "D" or reference == sent)
        self.assertEqual(4, len(eligible))
        percent = 100 * sum(eligible) // len(eligible)
        self.assertEqual(set(task["answers"]), {str(percent), str(percent) + "%"})
        change, = [s for s in steps if s["kind"] == "choice" and s["objectiveId"] == "measure"]
        self.assertEqual(change["choices"][change["correct"]], "75% to 100%")
