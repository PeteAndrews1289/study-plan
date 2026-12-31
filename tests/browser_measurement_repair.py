"""The learner and tutor must see the same evidence after reopening a workbook."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
import test_answer_review
import test_confidence
import test_source_review
from review_protocol import decode_response
from revise_workbook import read_saved, report
from test_learning_measurement import reviewed_recall
from test_rule_repair import example
from tutor_review import evidence, revised_page
from tutor_server import _render


class MeasurementRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = api.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def replay(self, course, progress):
        content = _render(course, progress)
        measurement = report(*read_saved(content))["learningMeasurement"]
        with tempfile.TemporaryDirectory() as folder, self.browser.new_page(offline=True) as page:
            path = Path(folder) / "repair.html"
            path.write_text(content, encoding="utf-8")
            page.goto(path.as_uri())
            self.assertEqual(page.evaluate("learningMeasurement()"), measurement)
        return {item["objectiveId"]: item for item in measurement["items"]}

    def test_expired_source_retires_other_findings_in_the_same_review(self):
        fixture = test_source_review.SourceReviewTests()
        fixture.setUp()
        course, progress = fixture.reviewed_delivery()
        active = self.replay(course, progress)["clarity"]
        self.assertEqual((active["action"], active["openRules"]), ("repair", 1))
        course["sources"][1]["reviewOn"] = "2005-12-31"
        held = self.replay(course, progress)
        self.assertEqual(held["delivery"]["latest"]["outcome"], "withheld")
        self.assertEqual(held["clarity"]["action"], "explain")
        self.assertNotIn("openRules", held["clarity"])

    def test_correct_opening_does_not_establish_reasoning_on_later_practice(self):
        for method in ("incomplete", "unseen"):
            item = self.replay(*reviewed_recall(method))["scale"]
            self.assertEqual(item["delayed"]["outcome"], "independent")
            self.assertEqual(item["latest"]["method"], method)
            self.assertEqual(item["action"], "explain")

    def test_disputed_key_takes_priority_over_an_open_rule(self):
        fixture = test_answer_review.AnswerReviewTests()
        fixture.setUp()
        reply = decode_response(fixture.info, json.dumps(fixture.draft))
        item = self.replay(*read_saved(revised_page(fixture.page, reply)))["target"]
        self.assertEqual(item["openRules"], 1)
        self.assertEqual((item["first"]["reviewResult"], item["latest"]["reviewResult"]), ("valid", "invalid"))
        self.assertEqual((item["latest"]["outcome"], item["action"]), ("disputed", "review"))

    def test_diagnostic_and_selected_route_have_distinct_evidence(self):
        fixture = test_confidence.HistoryTests()
        fixture.setUp()
        fixture.log[1] = None
        item = self.replay(fixture.course, fixture.progress)["count"]
        self.assertTrue(item["first"]["diagnostic"])
        self.assertEqual((item["first"]["kind"], item["latest"]["kind"]), ("answer", "choice"))
        self.assertNotIn("diagnostic", item["latest"])

    def check_repair(self, expected_rules, *, repeat=False, prompts=None, code=None):
        course, progress, reply = example()
        page = _render(course, progress)
        response = decode_response(evidence(*read_saved(page)), json.dumps(reply))
        course, progress = read_saved(revised_page(page, response))
        first, second = [unit["steps"][0] for unit in course["paths"][0]["lessons"][:2]]
        if repeat:
            second["prompt"] = first["prompt"]
        if prompts:
            first["prompt"], second["prompt"] = prompts
        if code:
            first["code"], second["code"] = code
        item = self.replay(course, progress)["target"]
        self.assertEqual(item.get("openRules", 0), expected_rules)
        self.assertEqual(item["action"], "repair" if expected_rules else "transfer")

    def test_fresh_contrast_retires_only_the_linked_rule(self):
        self.check_repair(0)

    def test_reused_case_does_not_retire_a_rule_on_saved_link_alone(self):
        self.check_repair(1, repeat=True)

    def test_cosmetic_changes_do_not_create_a_new_case(self):
        self.check_repair(1, prompts=("Find the way home from Straße A.", "ＦＩＮＤ   the way home from STRASSE A？"),
                          code=("turn()", "turn()  \n"))

    def test_changed_code_can_supply_the_contrast(self):
        self.check_repair(0, repeat=True, code=("if ready:\n    walk()\nturn()", "if ready:\n    walk()\n    turn()"))


if __name__ == "__main__":
    unittest.main()
