"""Scorecards show final teaching outcomes and reviewer notes only."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import teaching_review as review
from tutor_scorecard import render


def report(rows, pairs=None):
    pairs = pairs or {}
    for row in rows.values():
        row["outcome"] = review.outcome(row)
    return dict(assistant="Sample tutor", reviewer="Independent reader", rubric="teaching",
                suite="reasoning" if pairs else "transfer", round="first", cases=rows,
                pairs=pairs, summary=review.summarize(rows, pairs))


def rated(note, *failed):
    return dict(note=note, failed=list(failed), overall="fail" if failed else "pass")


class Document(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.ids, self.links, self.tags, self.words = [], [], [], []
        self.feed(page)
        self.close()
        self.text = " ".join(" ".join(self.words).split())

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for key, value in attrs:
            if key == "id":
                self.ids.append(value)
            if key == "href":
                self.links.append(value)

    def handle_data(self, text):
        self.words.append(text)


class TutorScorecard(unittest.TestCase):
    def test_all_cases_count_and_automatic_miss_survives_a_passing_rating(self):
        def case(structure="accepted", **fields):
            return dict(structure=structure, subject="Maps", turn=1, expectedDecision="probe", **fields)
        rows = {
            "a": case(decision="stop", decisionMatches=False, rating=rated("My rating was positive.")),
            "b": case(decision="probe", decisionMatches=True, rating=rated("One focused question.")),
            "c": case("missing"), "d": case("invalid"),
            "e": case(decision="probe", decisionMatches=True, rating=None),
            "f": case(decision="probe", decisionMatches=True, rating=rated("Too generic.", "specificity")),
        }
        pairs = {
            "one": dict(subject="Maps", cases=["a", "b"], outcome="fail", rating=rated("Pair note.")),
            "two": dict(subject="Maps", cases=["c", "d"], outcome="incomplete"),
            "three": dict(subject="Maps", cases=["e", "f"], outcome="fail",
                          rating=rated("Same question for both.", "adaptation")),
        }
        result = report(rows, pairs)
        before = deepcopy(result)
        page = Document(render(result))
        self.assertEqual(result, before)
        for content in ("1 of 6 planned cases passed", "Fail 2 Unrated 1 Missing 1 Invalid 1",
                        "Probe 3 1 1 1", "Stop 1 0 1 0", "Automatic failure · Expected probe",
                        "My rating was positive.", "specificity × 1", "0 of 3 pairs passed",
                        "Fail 2 · Unrated 0 · Incomplete 1", "a (fail) and b (pass)", "Pair note.",
                        "Failed criteria · adaptation"):
            self.assertIn(content, page.text)
        self.assertEqual(len(page.ids), len(set(page.ids)))
        self.assertEqual(set(page.links), {"#" + key for key in page.ids})
        self.assertEqual(page.links.count("#pair-1"), 2)

    def test_whole_lesson_and_empty_review_have_no_reasoning_breakdown(self):
        result = report({"Sample": dict(structure="accepted", rating=None)})
        result.update(round="repairs", reviewer=None)
        page = Document(render(result))
        for word in ("Sample tutor", "No reviewer yet", "repairs", "Fictional cases only",
                     "0 of 1 planned cases passed", "Unrated 1"):
            self.assertIn(word, page.text)
        self.assertFalse(page.links)
        self.assertNotIn("Tutor decisions", page.text)
        self.assertNotIn("pairs passed", page.text)
        with self.assertRaisesRegex(ValueError, "teaching"):
            render({"summary": {}})

    def test_only_explicit_summary_fields_and_escaped_notes_are_included(self):
        injection = '</p><script>alert(1)</script><img src="remote">&'
        private = "PRIVATE_CONTENT"
        rating = dict(rated(injection, "accuracy"), replyA=private, moveB=private)
        result = report({injection: dict(structure="accepted", rating=rating, id=private,
                                         evidence=private, response=private, error=private, draft=private)})
        result.update(assistant=injection, reviewer="Reader & Co", scope=private)
        raw = render(result)
        self.assertNotIn(private, raw)
        self.assertIn("Reader &amp; Co", raw)
        self.assertIn("&quot;remote&quot;", raw)
        page = Document(raw)
        self.assertEqual(page.text.count(injection), 3)
        self.assertTrue({"script", "img", "link", "iframe", "form"}.isdisjoint(page.tags))
        self.assertIn("default-src 'none'", raw)


if __name__ == "__main__":
    unittest.main()
