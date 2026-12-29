"""Replay the published fictional learner evaluation without calling a model."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import cases
from tutor_invoke import normalize
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render


def run_case(course, progress, draft):
    source = _render(course, progress)
    info = evidence(*read_saved(source))
    # Replay the saved model output through the same normalization, validation
    # and rendering used by the button. Never edit the original fixture.
    reply = normalize(info, draft)
    updated, saved = read_saved(revised_page(source, reply))
    previous, upcoming = updated["paths"][0]["lessons"][-2:]
    mode = previous["tutor"]["mode"]
    return info, saved, upcoming, mode


class LessonDecisions(unittest.TestCase):
    def test_published_histories_and_first_drafts(self):
        path = ROOT / "tests/fixtures/first_drafts.json"
        drafts = json.loads(path.read_text(encoding="utf-8"))
        histories = list(cases())
        self.assertEqual(len(histories), len(drafts))
        self.assertEqual({case[0] for case in histories}, set(drafts))
        for name, course, progress, expected, reason in histories:
            with self.subTest(learner=name, subject=course["title"]):
                draft = drafts[name]
                info, saved, lesson, mode = run_case(course, progress, draft)
                actual = info.get("adaptation", {}).get("action")
                self.assertEqual(actual, expected, reason)
                self.assertEqual(progress["paths"], saved["paths"])
                self.assertEqual(lesson[mode], draft["next"][mode])
                self.assertEqual(lesson["openingMinutes"] + sum(t["minutes"] for t in lesson["steps"]),
                                 info["availableNextMinutes"])
                if expected:
                    self.assertEqual(lesson[mode], draft["skills"][0]["probe"])
                    self.assertEqual(mode, "advance" if expected == "stretch" else "review")
                elif info["history"][-1]["learner"].get("pace") == "slower":
                    self.assertEqual(mode, "review")
                if __name__ == "__main__":
                    print(f"{name:6} {course['title']:22} {actual or 'default':10} {mode}")


if __name__ == "__main__":
    unittest.main()
