"""A learner can request one question without submitting the lesson for review."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from learner_cases import attempt, cases
from review_exchange import adapter
from review_protocol import MAX_RESPONSE_BYTES, decode_response, request
from tutor_invoke import generate
from tutor_server import WorkbookServer, _render


QUESTION = dict(focus="assumption", quote="Walk", question="When would walking miss the curtain?")
DONE = dict(focus="done", quote="", question="")


class SocraticServer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "story.private.html"
        _, self.course, self.state, *_ = next(row for row in cases() if row[0] == "Nia")
        self.state.update(current=0, page="lesson")
        path = self.state["paths"][0]
        path["profile"] = dict(project="Private project")
        entry = path["log"][0]
        entry.update(step=0, unlocked=0, finished=None, self="", notes="Private reflection",
                     attempts=[attempt(ok=False, response="Walk to the theatre."), attempt(ok=False)])
        self.book.write_text(_render(self.course, self.state), encoding="utf-8")
        self.stub = Mock(return_value=QUESTION)
        self.server = self.launch(self.stub)
        self.cursor = dict(version=1, revision=1, path=0, lesson=0, step=0)

    def launch(self, reviewer):
        server = WorkbookServer(self.book, reviewer, provider="Fictional")
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def call(self, data=None, *, server=None, route="socratic", headers=None):
        server = server or self.server
        conn = http.client.HTTPConnection(*server.server_address, timeout=5)
        try:
            if data is None:
                conn.request("GET", server.route + route)
            else:
                body = data if isinstance(data, str) else json.dumps(data)
                base = {"Origin": server.origin, "Content-Type": "application/json"}
                conn.request("POST", server.route + route, body, base if headers is None else headers)
            response = conn.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_no_automatic_or_cross_origin_requests_and_no_arbitrary_input(self):
        self.assertEqual(404, self.call()[0])
        self.assertEqual(503, self.call(self.cursor, server=self.launch(None))[0])
        self.assertEqual(403, self.call(self.cursor, headers={})[0])
        self.assertEqual(415, self.call(self.cursor, headers={"Origin": self.server.origin})[0])
        self.assertEqual(413, self.call(" " * 513)[0])
        for body in (dict(self.cursor, version=True), dict(self.cursor, revision=2),
                     dict(self.cursor, revised=1), dict(self.cursor, revised=True), dict(self.cursor, revised=0),
                     dict(self.cursor, path=-1), dict(self.cursor, path=1), dict(self.cursor, lesson=1),
                     dict(self.cursor, step=1), dict(self.cursor, prompt="Custom text"),
                     json.dumps(self.cursor)[:-1] + ',"step":0}', "[]"):
            with self.subTest(body=body):
                self.assertEqual(409, self.call(body)[0])
        self.stub.assert_not_called()

    def test_request_only_uses_the_active_draft_and_never_saves_the_reply(self):
        before = self.book.read_bytes()
        self.assertEqual(self.call(self.cursor), (200, QUESTION))
        self.stub.assert_called_once()
        info, = self.stub.call_args.args
        self.assertEqual(set(info), {"socratic"})
        data = info["socratic"]
        self.assertEqual(data["reasoning"], "Walk to the theatre.")
        steps = self.course["paths"][0]["lessons"]
        for hidden in ("Private project", "Private reflection", steps[0]["steps"][0]["criteria"][0],
                       steps[1]["steps"][0]["prompt"]):
            self.assertNotIn(hidden, json.dumps(info))
        self.stub.return_value = DONE
        self.assertEqual(self.call(self.cursor), (200, DONE))
        self.assertEqual(self.call(route="review")[1]["state"], "ready")
        self.assertEqual(self.book.read_bytes(), before)

    def test_second_question_uses_the_reply_and_cannot_replace_the_first(self):
        self.assertEqual(self.call(self.cursor), (200, QUESTION))
        draft = self.state["paths"][0]["log"][0]["attempts"][0]
        first = dict(QUESTION, reasoning=draft["response"], reply="My friends always wait for me.")
        draft.update(dialogue=[first], hint=True, hintAfter=0)
        self.state.update(revision=2)
        saved = self.call(dict(version=1, revision=1, progress=self.state), route="save")
        self.assertEqual(saved[0], 200)
        second = dict(focus="evidence", quote="friends always wait",
                      question="What have your friends said about holding the curtain?")
        self.stub.return_value = second
        self.assertEqual(self.call(dict(self.cursor, revision=2)), (200, second))
        data = self.stub.call_args.args[0]["socratic"]
        self.assertEqual(data["reasoning"], first["reply"])
        self.assertEqual(data["previous"], [first])
        latest = self.book.read_bytes()
        draft.pop("dialogue")
        self.state.update(revision=3)
        self.assertEqual(self.call(dict(version=1, revision=2, progress=self.state), route="save")[0], 409)
        self.assertEqual(self.book.read_bytes(), latest)

    def test_errors_do_not_leak_the_draft_or_block_retry(self):
        before = self.book.read_bytes()
        self.stub.side_effect = [dict(QUESTION, quote="Private text"), dict(QUESTION, extra="Private text"),
                                 TimeoutError("Private text"), RuntimeError("Private text"), QUESTION]
        for _ in range(4):
            status, error = self.call(self.cursor)
            self.assertEqual(status, 502)
            self.assertNotIn("Private text", str(error))
            self.assertNotIn("Walk", str(error))
        self.assertEqual(self.call(self.cursor), (200, QUESTION))
        self.assertEqual(self.book.read_bytes(), before)

    def test_follow_up_can_use_a_revision_without_inventing_a_reply(self):
        draft = self.state["paths"][0]["log"][0]["attempts"][0]
        first = dict(QUESTION, reasoning=draft["response"], reply="")
        draft.update(dialogue=[first], response="Take the bus.", hint=True, hintAfter=0)
        self.state.update(revision=2)
        self.assertEqual(self.call(dict(version=1, revision=1, progress=self.state), route="save")[0], 200)
        self.stub.return_value = dict(focus="evidence", quote="bus", question="When will the bus arrive?")
        self.assertEqual(self.call(dict(self.cursor, revision=2, revised=1))[0], 200)
        data = self.stub.call_args.args[0]["socratic"]
        self.assertTrue(data["revised"])
        self.assertEqual(data["previous"][0]["reply"], "")
        self.assertEqual(data["reasoning"], "Take the bus.")

    def test_busy_tutor_still_allows_saves_and_discards_stale_questions(self):
        started, release = threading.Event(), threading.Event()

        def delayed(_):
            started.set()
            if not release.wait(10):
                raise RuntimeError("Test timed out")
            return QUESTION

        self.stub.side_effect = delayed
        second = self.launch(self.stub)
        with ThreadPoolExecutor(max_workers=1) as pool:
            response = pool.submit(self.call, self.cursor)
            try:
                self.assertTrue(started.wait(5))
                self.assertTrue(self.server.active(0))
                for server in (self.server, second):
                    self.assertEqual(409, self.call(self.cursor, server=server)[0])
                    result = self.call(dict(version=1, revision=1, number=1), server=server, route="review")
                    self.assertEqual((result[0], result[1]["state"]), (409, "failed"))
                    self.assertIn("Try review again", result[1]["message"])
                    self.assertEqual(result[1]["provider"], server.provider)
                    self.assertEqual(server.review_status["state"], "ready")
                update = deepcopy(self.state)
                update["paths"][0]["log"][0]["attempts"][0]["response"] = "I changed my mind."
                update["revision"] = 2
                saved = self.call(dict(version=1, revision=1, progress=update), route="save")
                self.assertEqual(saved, (200, dict(version=1, revision=2)))
                latest = self.book.read_bytes()
            finally:
                release.set()
            status, error = response.result()
        self.assertEqual(status, 409)
        self.assertNotIn(QUESTION["question"], str(error))
        self.assertEqual(self.book.read_bytes(), latest)
        self.stub.assert_called_once()

    def test_in_place_replacement_cannot_expose_another_draft_at_the_same_revision(self):
        self.state["paths"][0]["log"][0]["attempts"][0]["response"] = "Another learner's work"
        self.book.write_text(_render(self.course, self.state), encoding="utf-8")
        status, error = self.call(self.cursor)
        self.assertEqual(status, 409)
        self.assertNotIn("Another learner", str(error))
        self.stub.assert_not_called()

    def test_later_lesson_counts_the_warm_up_and_respects_an_active_review(self):
        _, _, state, *_ = next(row for row in cases() if row[0] == "Nia")
        state.update(revision=2, current=1, page="lesson")
        entry = deepcopy(self.state["paths"][0]["log"][0])
        entry.update(step=1, unlocked=1)
        entry["attempts"].insert(0, attempt(ok=False))
        state["paths"][0]["log"][1] = entry
        self.assertEqual(self.call(dict(version=1, revision=1, progress=state), route="save")[0], 200)
        cursor = dict(self.cursor, lesson=1, revision=2, step=1)
        self.assertEqual(self.call(dict(cursor, step=0))[0], 409)
        self.assertEqual(self.call(cursor), (200, QUESTION))
        info = self.stub.call_args.args[0]["socratic"]
        self.assertEqual(info["prompt"], self.course["paths"][0]["lessons"][1]["steps"][0]["prompt"])

        release = threading.Event()

        def reviewing(_):
            release.wait(5)
            raise RuntimeError("Simulated review ended.")

        self.stub.side_effect = reviewing
        try:
            self.assertEqual(self.call(dict(version=1, revision=2, number=1), route="review")[0], 202)
            self.assertEqual(self.call(cursor)[0], 409)
        finally:
            release.set()
        deadline = time.monotonic() + 5
        while self.server.review_status["state"] == "running" and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(self.server.review_status["state"], "failed")

    def test_adapter_and_codex_paths_receive_only_the_question_packet(self):
        self.assertEqual(self.call(self.cursor), (200, QUESTION))
        info, = self.stub.call_args.args
        packet = request(info)
        self.assertEqual(packet["evidence"], info["socratic"])
        self.assertEqual(set(packet["responseSchema"]["properties"]), set(QUESTION))
        self.assertNotIn("Walk to the theatre.", packet["instructions"])
        script = self.book.with_name("test adapter.py")
        script.write_text(
            "import json,sys\nfrom pathlib import Path\n"
            "Path(__file__).with_suffix('.json').write_bytes(sys.stdin.buffer.read())\n"
            f"print(json.dumps({QUESTION!r}))\n", encoding="utf-8")
        self.assertEqual(adapter(script)(info), QUESTION)
        self.assertEqual(json.loads(script.with_suffix(".json").read_text(encoding="utf-8")), packet)

        def model(cmd, **kwargs):
            self.assertNotIn("Walk to the theatre.", " ".join(cmd))
            self.assertEqual(json.loads(kwargs["input"]), packet["evidence"])
            schema = Path(cmd[cmd.index("--output-schema") + 1])
            self.assertEqual(json.loads(schema.read_text(encoding="utf-8")), packet["responseSchema"])
            Path(cmd[cmd.index("--output-last-message") + 1]).write_text(json.dumps(DONE), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0)

        with patch("tutor_invoke.subprocess.run", side_effect=model):
            self.assertEqual(generate("stub", info), DONE)
        for invalid in (json.dumps(dict(QUESTION, quote="A different answer")),
                        json.dumps(QUESTION)[:-1] + ',"quote":"Walk"}',
                        json.dumps(QUESTION) + " " * MAX_RESPONSE_BYTES):
            with self.assertRaises(ValueError):
                decode_response(info, invalid)


if __name__ == "__main__":
    unittest.main()
