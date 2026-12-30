"""An offline mock of the optional Ollama transport. No running service required."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / ".agents/skills/study-plan/scripts"), str(ROOT / "tools")]
from learner_cases import cases
from review_protocol import request
from tutor_review import evidence
import ollama_reviewer as local


META = dict(model_info={"general.architecture": "local"}, capabilities=["completion"])


class LocalReviewerTests(unittest.TestCase):
    def setUp(self):
        _, course, progress, _, _ = next(x for x in cases() if x[0] == "Ben")
        self.packet = request(evidence(course, progress))

    def test_socratic_turn_receives_one_question_instead_of_lesson_instructions(self):
        from socratic import packet
        turn = packet(dict(prompt="Which room fits?", reasoning="We all fit.", previous=[]))
        result = dict(done=True, done_reason="stop", prompt_eval_count=400,
                      message=dict(content='{"focus":"done","quote":"","question":""}'))
        with patch.object(local, "post", side_effect=[META, result]) as post:
            self.assertEqual(json.loads(local.review(turn, "test"))["focus"], "done")
        _, body = post.call_args.args
        self.assertEqual(body["format"], turn["responseSchema"])
        self.assertNotIn("next.steps", str(body["messages"]))
        self.assertIn(turn["evidence"]["reasoning"], body["messages"][1]["content"])

    def test_no_fallback_or_cloud_selection(self):
        for name in ("", "  ", "remote:Cloud"):
            with patch.object(local, "post") as post, self.assertRaises(ValueError):
                local.review(self.packet, name)
            post.assert_not_called()
        for meta in ({}, dict(META, remote_model="x"), dict(META, remote_host="x")):
            with patch.object(local, "post", return_value=meta) as post, self.assertRaises(ValueError):
                local.review(self.packet, "test")
            post.assert_called_once_with("/api/show", {"model": "test"}, timeout=10)

    def test_future_prompts_keys_and_old_budget_are_omitted(self):
        info = self.packet["evidence"]
        info["availableNextMinutes"] = 4
        info["nextLesson"]["steps"][0]["teaching"] = dict(
            level="core", minutes=1, options=[dict(example="secret")])
        original = deepcopy(info)
        safe = local.outline(info)
        self.assertEqual(original, info)
        self.assertEqual(safe["upcoming"][0]["session"], info["upcoming"][0]["session"][:3])
        self.assertNotIn(info["nextLesson"]["steps"][0]["prompt"], json.dumps(safe))
        self.assertNotIn("secret", json.dumps(safe))
        self.assertNotIn("answers", safe["nextLesson"]["steps"][0])
        self.assertNotIn("minutes", safe["nextLesson"]["steps"][0])
        self.assertEqual(safe["nextLesson"]["steps"][0]["teaching"], dict(level="core", minutes=1))
        self.assertIn("sum to 3", local.budget(safe))
        self.assertIn("Total 4", local.budget(safe))
        self.assertEqual(local.budget({}), "")

    def test_the_model_supplies_the_bound_probe_once(self):
        original = deepcopy(self.packet)
        info = self.packet["evidence"]
        chosen = info["adaptation"]["mode"]
        other = "advance" if chosen == "review" else "review"
        draft = dict(skills=[dict(objectiveId="target", probe="New question?")],
                     next={other: "Another question?"})
        result = dict(done=True, done_reason="stop", prompt_eval_count=3500,
                      message=dict(content=json.dumps(draft)))
        with patch.object(local, "post", side_effect=[META, result]) as post:
            reply = local.review(self.packet, "test")
        self.assertEqual(original, self.packet)
        endpoint, body = post.call_args[0]
        self.assertEqual(endpoint, "/api/chat")
        self.assertNotIn("think", body)
        fields = body["format"]["properties"]["next"]
        self.assertNotIn(chosen, fields["required"])
        self.assertNotIn(chosen, fields["properties"])
        self.assertIn(other, fields["required"])
        self.assertEqual(json.loads(reply)["next"], {chosen: "New question?", other: "Another question?"})

    def test_no_guessing_between_multiple_or_absent_probes(self):
        probe = dict(objectiveId="target", probe="Question?")
        for draft in (dict(skills=[], next={}), dict(skills=[probe, probe], next={}),
                      dict(skills=[probe], next=dict(review="Another"))):
            with self.assertRaises(ValueError):
                local.protocol_reply(json.dumps(draft), ("review", "target"))
        with self.assertRaises(ValueError):
            local.protocol_reply('{"skills":[],"skills":[]}', ("review", "target"))
        self.assertEqual(local.protocol_reply("unchanged", None), "unchanged")

    def test_oversized_and_truncated_results_never_return_as_reviews(self):
        for result in (dict(done=False), dict(done=True, done_reason="length"),
                       dict(done=True, done_reason="stop", prompt_eval_count=16384)):
            with patch.object(local, "post", side_effect=[META, result]), self.assertRaises(ValueError):
                local.review(self.packet, "test")
        self.packet["evidence"]["facts"] = ["a" * 60001]
        with patch.object(local, "post", return_value=META) as post, self.assertRaises(ValueError):
            local.review(self.packet, "test")
        self.assertEqual(post.call_count, 1)

    def test_loopback_only_no_redirects_and_bounded_reads(self):
        with patch.object(local.http.client, "HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 302
            with self.assertRaises(ValueError):
                local.post("/api/show", {})
            connection.assert_called_once_with("127.0.0.1", 11434, timeout=205)
            connection.return_value.close.assert_called_once()
            response.status = 200
            response.read.return_value = b"x" * (8 * 1024 * 1024 + 1)
            with self.assertRaises(ValueError):
                local.post("/api/show", {})
            response.read.assert_called_once_with(8 * 1024 * 1024 + 1)


if __name__ == "__main__":
    unittest.main()
