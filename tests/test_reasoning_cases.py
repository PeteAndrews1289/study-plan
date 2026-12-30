"""The offline case format admits only evidence a live tutor could receive."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / ".agents/skills/study-plan/scripts")]
from reasoning_cases import validate_cases


class ReasoningCases(unittest.TestCase):
    def setUp(self):
        self.left = dict(prompt="どちらの線が長いですか？", reasoning="上の線です。", previous=[])
        self.right = dict(self.left, reasoning="長さは同じです。")
        self.cases = [dict(id="a-1", evidence=self.left, expect="probe", rationale="Missing support"),
                      dict(id="b_2", evidence=self.right, expect="either", rationale="Consider scale")]
        self.pair = dict(id="p01", subject="図形", contrast="Compare how they measure.", cases=self.cases)
        self.data = dict(version=1, pairs=[self.pair])

    def accept(self):
        original = deepcopy(self.data)
        self.assertIs(validate_cases(self.data), self.data)
        self.assertEqual(self.data, original)

    def reject(self, obj, key, *values):
        for value in values:
            with self.subTest(field=key, value=repr(value)[:60]), self.assertRaises(ValueError):
                old = obj.copy()
                try:
                    obj[key] = value
                    validate_cases(self.data)
                finally:
                    obj.clear()
                    obj.update(old)

    def test_suite_shape_and_private_metadata(self):
        self.accept()
        for invalid in (None, [], {}, {"version": 1}):
            with self.assertRaises(ValueError):
                validate_cases(invalid)
        self.reject(self.data, "version", True, 1.0, 2)
        self.reject(self.data, "pairs", [], {}, [None])
        self.reject(self.pair, "cases", self.cases[:1], self.cases * 2, [[], self.cases[1]])
        self.reject(self.pair, "subject", "\u200b", "  ", "a" * 201)
        self.reject(self.pair, "contrast", 1, None, "")
        self.reject(self.cases[0], "expect", [], "done", "Probe")
        self.reject(self.cases[0], "rationale", {}, "a" * 4001)
        self.reject(self.cases[0], "course", {})
        self.reject(self.cases[0], "evidence", None, {}, [])

    def test_portable_ids_unique_across_pairs(self):
        self.reject(self.cases[0], "id", "B_2", "../a", "c\\d", ".", "a.json", "NUL", "con", "com1",
                    "LPT5", "x:", "a" * 65, "", True)
        self.reject(self.data, "pairs", [self.pair, dict(self.pair, id="p02")],
                    [self.pair, dict(self.pair, cases=[dict(c, id="x" + c["id"]) for c in self.cases])])

    def test_controlled_pairs_require_distinct_reasoning_and_identical_visible_task(self):
        self.reject(self.left, "reasoning", "\t" + self.right["reasoning"], "\u200b", None, "\ud800",
                    "✍" * 14001, "🖌" * 7001)
        self.reject(self.left, "prompt", "変更", " ", {})
        for key in ("hint", "expect", "feedback", "correct", "rationale", "initialDecision", "kind"):
            self.reject(self.left, key, "private")
        for e in (self.left, self.right):
            e.update(code="━━━\n───", choices=["上", "下", "同じ"])
        self.accept()
        self.reject(self.left, "code", "別の図", [], " ")
        self.reject(self.left, "choices", ["下", "上", "同じ"], ["上"], ["a", {}], ["e\u0301", "é"])
        self.reject(self.left, "reasoning", "🖌" * 901)

    def test_active_case_update_allows_a_pass_but_never_hidden_fields(self):
        update = dict(title="再測定", evidence="上の線は３センチです。", prompt="何が分かりましたか？")
        for e in (self.left, self.right):
            e.update(caseUpdate=dict(update))
        self.accept()
        for e in (self.left, self.right):
            e["initialDecision"] = "下かもしれません。"
        self.accept()
        self.reject(self.left, "initialDecision", "別の判断", "", "x" * 2001)
        self.reject(self.left, "caseUpdate", [], {}, dict(update, rubric="secret"), dict(update, title="x\ny"),
                    dict(update, prompt=update["evidence"]), dict(update, evidence="別の長さです。"))
        self.reject(self.left, "choices", ["上", "下"])

    def test_matching_context_does_not_excuse_hidden_fields_or_invalid_history(self):
        update = dict(title="New record", evidence="A scale is shown.", prompt="What does the scale change?")
        prior = dict(reasoning="同じです。", focus="clarify", quote="同じ", question="何が同じですか？", reply="")
        for extra in (dict(choices=["e\u0301", "é"]), dict(choices=["a", {"answer": True}]),
                      dict(caseUpdate=dict(update, rubric="secret")), dict(initialDecision="No record"),
                      dict(caseUpdate=update, choices=["A", "B"]), dict(revised=True),
                      dict(revised=True, previous=[dict(prior, quote="別の")]),
                      dict(revised=True, previous=[dict(prior, question=self.left["prompt"])]),
                      dict(revised=True, previous=[dict(prior, rationale="secret")])):
            data = deepcopy(self.data)
            for case in data["pairs"][0]["cases"]:
                case["evidence"].update(extra)
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                validate_cases(data)

    def test_followup_is_grounded_in_prior_turn_and_current_reply(self):
        prior = dict(reasoning="الخط الأول أطول.", focus="evidence", quote="أطول",
                     question="كيف قست الخط الأول؟")
        for e, reply in zip((self.left, self.right), ("استخدمت مسطرة.", "خمنت فقط.")):
            e.update(prompt="أي الخطين أطول؟", previous=[dict(prior, reply=reply)], reasoning=reply)
        self.cases[0]["expect"] = "stop"
        self.accept()
        turn = self.left["previous"][0]
        self.reject(self.left, "previous", {}, [None], [turn, turn], [dict(turn, focus="done", quote="", question="")])
        self.reject(self.left, "reasoning", "Edited without a revision")
        self.reject(turn, "quote", "خمنت", "استخدمت")
        self.reject(turn, "question", self.left["prompt"], "كيف؟ لماذا؟", "أي مسطرة؟")
        self.reject(turn, "hidden", "private")
        self.reject(turn, "reply", "أطول", "🖌" * 1001)

    def test_revision_changes_main_answer_and_can_follow_an_unanswered_probe(self):
        self.reject(self.left, "revised", 1, False, True)
        prior = dict(reasoning="同じです。", focus="clarify", quote="同じ", question="何が同じですか？", reply="")
        for e in (self.left, self.right):
            e.update(revised=True, previous=[dict(prior)])
        self.accept()
        self.reject(self.left, "reasoning", prior["reasoning"] + "  ")
        self.reject(self.left, "revised", 1, False, "true")
        self.reject(self.left["previous"][0], "reply", "別の回答", "a" * 2001)
        self.reject(self.left["previous"][0], "revised", True)
