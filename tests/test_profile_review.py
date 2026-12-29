"""Check what the next tutor actually sees when a learner changes a decision."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import cases
from review_protocol import normalize, request
from tutor_review import evidence, read_saved, revised_page
from tutor_server import _render


class ProfileReviewTests(unittest.TestCase):
    def load(self, name="Ada"):
        _, self.course, self.progress, _, _ = next(item for item in cases() if item[0] == name)
        self.state = self.progress["paths"][0]
        self.prefs = self.state["personalization"] = dict(version=1, clearedThrough=0, decisions=[])
        self.draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]

    def page(self):
        return _render(self.course, self.progress)

    def info(self):
        return evidence(*read_saved(self.page()))

    def review(self):
        updated = revised_page(self.page(), normalize(self.info(), self.draft))
        self.course, self.progress = read_saved(updated)
        self.state = self.progress["paths"][0]
        self.prefs = self.state["personalization"]

    def test_suppressed_interpretation_stays_out_of_every_review_field(self):
        self.load()
        self.draft["feedback"]["focus"] = "Obsolete hypothesis"
        self.draft["skills"][0]["evidence"] = "Obsolete evidence"
        self.review()
        self.assertIn("Obsolete", json.dumps(self.info()))
        previous = deepcopy(self.state["log"])
        for action in ("removed", "dismissed", "corrected", "reset"):
            with self.subTest(action=action):
                if action == "reset":
                    self.prefs.update(clearedThrough=1, decisions=[])
                else:
                    choice = dict(lesson=1, check=1, status=action)
                    if action == "corrected":
                        choice.update(text="I need to compare methods.", targetLesson=2)
                    self.prefs["decisions"] = [choice]
                info = self.info()
                self.assertNotIn("Obsolete", json.dumps(request(info)))
                self.assertNotIn("openingCorrection", info)
                self.assertNotIn("review", info["history"][0])
                self.assertNotIn("tutor", info["submittedLesson"])
                self.assertEqual(info["skills"], [])
                self.assertEqual(info["confidenceHistory"][0]["outcome"], "independent")
                self.assertEqual(previous, self.state["log"])
                self.assertIn("Obsolete", self.page())
                with self.assertRaisesRegex(ValueError, "already reviewed"):
                    revised_page(self.page(), normalize(info, self.draft))

    def test_decision_invalidates_a_pending_reply_without_changing_a_score(self):
        self.load()
        before = self.info()
        stale = normalize(before, self.draft)
        self.prefs["decisions"] = [dict(lesson=1, check=1, status="dismissed", targetLesson=2)]
        info = self.info()
        self.assertEqual(before["confidenceHistory"], info["confidenceHistory"])
        with self.assertRaisesRegex(ValueError, "changed since inspection"):
            revised_page(self.page(), stale)
        self.draft.pop("adaptation")
        self.draft["correction"] = dict(lesson=1, check=1)
        normalized = normalize(info, self.draft)
        normalized["next"]["lesson"]["review"] = info["nextLesson"]["review"]
        with self.assertRaisesRegex(ValueError, "fresh opening"):
            revised_page(self.page(), normalized)
        normalized["correction"]["check"] = True
        with self.assertRaisesRegex(ValueError, "Acknowledge"):
            revised_page(self.page(), normalized)

    def test_editing_an_earlier_correction_also_retires_the_review_that_used_it(self):
        self.load("Hana")
        self.prefs["decisions"] = [dict(lesson=1, check=1, status="corrected",
                                         text="Check the noun first.", targetLesson=3)]
        self.draft.pop("adaptation")
        self.draft.update(mode="review", correction=dict(lesson=1, check=1))
        self.draft["feedback"]["focus"] = "Retired focus"
        self.draft["skills"][0]["evidence"] = "Retired skill"
        self.draft["next"]["review"] = "Retired opening"
        self.review()
        decision = self.prefs["decisions"][0]
        self.assertEqual(decision["reviewedIn"], 2)
        self.assertIn("Retired focus", json.dumps(self.info()))
        decision.pop("reviewedIn")
        decision.update(text="I need to compare endings.", targetLesson=3)
        self.assertNotIn("Retired", json.dumps(self.info()))
        # Starting lesson three consumes the new adjustment, without reviving the old one.
        decision.pop("targetLesson")
        lesson = self.course["paths"][0]["lessons"][2]
        entry = self.state["log"][2] = deepcopy(self.state["log"][1])
        entry.update(profileOpening=dict(lesson=1, check=1, status="corrected"))
        while len(entry["attempts"]) < 1 + len(lesson["steps"]):
            entry["attempts"].insert(1, deepcopy(entry["attempts"][0]))
        entry["step"] = entry["unlocked"] = len(lesson["steps"])
        info = self.info()
        self.assertNotIn("Retired", json.dumps(request(info)))
        self.assertNotIn("review", info["submittedLesson"])
        self.assertIn("compare endings", json.dumps(info["learnerProfile"]))

    def test_insufficient_time_leaves_the_profile_but_never_offers_a_replacement(self):
        self.load()
        self.prefs["decisions"] = [dict(lesson=1, check=1, status="corrected",
                                         text="Use a drawing.", targetLesson=2)]
        self.state["log"][0]["actual"] = self.course["limit"]
        info = self.info()
        self.assertIn("replan", info)
        self.assertNotIn("nextLesson", info)
        self.assertNotIn("openingCorrection", info)
        self.assertIn("Use a drawing.", json.dumps(info["learnerProfile"]))


if __name__ == "__main__":
    unittest.main()
