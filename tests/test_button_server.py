"""On-demand review requests use invented learner records and a local stub, never a model."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from tutor_server import WorkbookServer, _render, main, save
from revise_workbook import read_saved


class ReviewButtonTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "art.private.html"
        # Exercise older private files without a copy ID, including replacements.
        course = json.loads((ROOT / "examples/drawing.json").read_text(encoding="utf-8"))
        self.book.write_text(_render(course, None), encoding="utf-8")
        entry = dict(step=3, unlocked=3, actual=16, started="2026-05-01", finished="2026-05-01",
                     notes="The mug rim looks pointed.", self="review",
                     attempts=[dict(tries=[], criteria=[], ok=True, hint=False, shown=False,
                                    lines=1, selection=-1, input="", message="") for _ in range(4)])
        self.progress = dict(id="drawing-from-life", version=1, revision=1, format=2,
                             active=0, current=0, page="result",
                             paths=[dict(week=0, log=[entry, None, None])])
        save(self.book, dict(version=1, revision=0, progress=self.progress))
        self.request = dict(version=1, revision=1, number=1)
        self.stub = Mock(side_effect=self.reply)
        self.server = self.open_server(self.stub)

    def open_server(self, reviewer):
        server = WorkbookServer(self.book, reviewer)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def call(self, data=None, server=None, headers=None, path="review"):
        server = server or self.server
        connection = http.client.HTTPConnection(*server.server_address, timeout=3)
        try:
            if data is None:
                connection.request("GET", server.route + path)
            else:
                body = data if isinstance(data, str) else json.dumps(data)
                base = {"Origin": server.origin, "Content-Type": "application/json"}
                connection.request("POST", server.route + path, body, base if headers is None else headers)
            response = connection.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def reply(self, info):
        self.assertEqual(info["history"][0]["reflection"], "The mug rim looks pointed.")
        lesson = info["nextLesson"]
        lesson["review"] = "Sketch two round rim shapes and compare both ends."
        return dict(number=info["number"], basis=info["basis"], mode="review",
                    feedback=dict(observed="You noticed a pointed end.", focus="Round the turn.",
                                  plan="Use two views.", verify="Try another angle."),
                    next=dict(lesson=lesson, summary=["Round ends", "Draw the rim", "Compare both ends"]))

    def wait_for_review(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status, body = self.call()
            self.assertEqual(status, 200)
            if body["state"] != "running":
                return body
            time.sleep(0.01)
        self.fail("Stub did not finish")

    def paused_stub(self):
        gate = threading.Event()
        self.addCleanup(gate.set)

        def paused(info):
            if not gate.wait(6):
                raise AssertionError("Stub timed out")
            return self.reply(info)
        self.stub.side_effect = paused
        return gate

    def test_opt_in_only_and_no_review_on_read(self):
        disabled = self.open_server(None)
        self.assertEqual("off", self.call(server=disabled)[1]["state"])
        self.assertEqual(503, self.call(self.request, server=disabled)[0])
        self.assertEqual("ready", self.call()[1]["state"])
        self.stub.assert_not_called()

    def test_cli_missing_codex_still_opens_book(self):
        invoke = Mock()
        invoke.locate_codex.return_value = None
        with patch.dict(sys.modules, tutor_invoke=invoke), patch.object(
                sys, "argv", ["tutor_server.py", str(self.book), "--no-open", "--codex"]), patch(
                "tutor_server.WorkbookServer.active", autospec=True, return_value=False) as active, patch(
                "builtins.print"):
            main()
        server = active.call_args.args[0]
        self.assertEqual("unavailable", server.review_status["state"])
        self.assertIsNone(server.reviewer)
        invoke.generate.assert_not_called()

    def test_post_requires_saved_complete_lesson_exact_keys_and_same_origin(self):
        for body in [dict(self.request, prompt="other"), dict(self.request, version=True),
                     dict(self.request, revision=0), dict(self.request, number=2), {},
                     '{"version":1,"revision":1,"number":1,"number":1}', "[]"]:
            self.assertEqual(409, self.call(body)[0], body)
        self.assertEqual(403, self.call(self.request, headers={})[0])
        for header in [{"Origin": "null"}, {"Host": "example.org"},
                       {"Sec-Fetch-Site": "cross-site"}]:
            headers = {"Origin": self.server.origin, "Content-Type": "application/json"}
            self.assertEqual(403, self.call(self.request, headers=dict(headers, **header))[0])
        self.assertEqual(415, self.call(self.request, headers={"Origin": self.server.origin})[0])
        self.progress["revision"] = 2
        self.progress["paths"][0]["log"][0]["finished"] = None
        save(self.book, dict(version=1, revision=1, progress=self.progress))
        self.assertEqual(409, self.call(dict(self.request, revision=2))[0])
        self.stub.assert_not_called()

    def test_two_launchers_many_clicks_one_job_then_same_book_refreshes(self):
        other = self.open_server(self.stub)
        gate = self.paused_stub()
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(lambda _: self.call(self.request), range(3)))
        self.assertEqual([202, 409, 409], sorted(code for code, _ in responses))
        self.assertTrue(all(body["state"] == "running" for _, body in responses))
        self.assertEqual(409, self.call(self.request, server=other)[0])
        self.assertEqual("running", self.call()[1]["state"])
        self.assertTrue(self.server.active(0))
        self.assertEqual((200, dict(version=1, revision=1)), self.call(path="status"))
        gate.set()
        self.assertEqual("ready", self.wait_for_review()["state"])
        self.assertEqual((200, dict(version=2, revision=2)), self.call(path="status"))
        course, progress = read_saved(self.book.read_text(encoding="utf-8"))
        self.assertEqual(self.progress["paths"], progress["paths"])
        self.assertTrue(course["paths"][0]["lessons"][0]["tutor"]["adapted"])
        self.assertIn("round rim", course["paths"][0]["lessons"][1]["review"])
        self.assertEqual(409, self.call(dict(self.request, version=2, revision=2))[0])
        self.stub.assert_called_once()

    def test_changed_evidence_while_reviewing_retains_the_newest_work(self):
        gate = self.paused_stub()
        self.assertEqual(202, self.call(self.request)[0])
        self.progress["revision"] = 2
        self.progress["paths"][0]["profile"] = dict(project="Mug collection")
        self.assertEqual(200, self.call(dict(version=1, revision=1, progress=self.progress), path="save")[0])
        latest = self.book.read_bytes()
        gate.set()
        self.assertEqual("failed", self.wait_for_review()["state"])
        self.assertEqual(self.book.read_bytes(), latest)
        self.assertEqual(202, self.call(dict(self.request, revision=2))[0])
        self.assertEqual("ready", self.wait_for_review()["state"])

    def test_replaced_export_is_never_sent_by_the_old_review_button(self):
        course, state = read_saved(self.book.read_text(encoding="utf-8"))
        state["copy"] = "first-export"
        self.book.write_text(_render(course, state), encoding="utf-8")
        current = self.open_server(self.stub)
        self.assertEqual((200, dict(version=1, revision=1)), self.call(path="status", server=current))
        state["copy"] = "second-export"
        state["paths"][0]["log"][0]["notes"] = "A different reflection."
        self.book.write_text(_render(course, state), encoding="utf-8")
        before = self.book.read_bytes()
        for path, data in (("", None), ("status", None), ("review", self.request)):
            code, body = self.call(data, path=path, server=current)
            self.assertEqual(code, 409)
            self.assertNotIn("second-export", str(body))
            self.assertNotIn("A different reflection.", str(body))
        self.stub.assert_not_called()
        self.assertEqual(before, self.book.read_bytes())

    def test_same_course_without_copy_id_rejects_a_divergent_revision(self):
        course, state = read_saved(self.book.read_text(encoding="utf-8"))
        self.assertNotIn("copy", state)
        # Remember a normal, acknowledged save before the two copies diverge.
        state.update(revision=2)
        update = dict(version=1, revision=1, progress=state)
        self.assertEqual(200, self.call(update, path="save")[0])
        state["paths"][0]["log"][0]["notes"] = "A different reflection."
        self.book.write_text(_render(course, state), encoding="utf-8")
        original = self.book.read_bytes()
        self.assertEqual(409, self.call(dict(self.request, revision=2))[0])
        self.assertEqual(409, self.call(path="status")[0])
        update.update(revision=2, progress=dict(state, revision=3))
        self.assertEqual(409, self.call(update, path="save")[0])
        self.stub.assert_not_called()
        self.assertEqual(original, self.book.read_bytes())

    def test_inflight_review_cannot_update_an_identical_replacement(self):
        gate = self.paused_stub()
        self.assertEqual(202, self.call(self.request)[0])
        course, state = read_saved(self.book.read_text(encoding="utf-8"))
        state["copy"] = "new-export"
        self.book.write_text(_render(course, state), encoding="utf-8")
        before = self.book.read_bytes()
        gate.set()
        self.assertEqual("failed", self.wait_for_review()["state"])
        self.assertEqual(before, self.book.read_bytes())

    def test_different_course_without_copy_id_requires_new_launcher(self):
        course, state = read_saved(self.book.read_text(encoding="utf-8"))
        state["id"] = course["id"] = "another-drawing"
        self.book.write_text(_render(course, state), encoding="utf-8")
        before = self.book.read_bytes()
        self.assertEqual(409, self.call(path="status")[0])
        self.assertEqual(409, self.call(self.request)[0])
        update = dict(version=1, revision=1, progress=dict(state, revision=2))
        self.assertEqual(409, self.call(update, path="save")[0])
        self.stub.assert_not_called()
        self.assertEqual(before, self.book.read_bytes())
        new = self.open_server(self.stub)
        self.assertEqual(200, self.call(update, path="save", server=new)[0])

    def test_failure_messages_and_invalid_output_can_retry(self):
        before = self.book.read_bytes()
        self.stub.side_effect = [ValueError("private text"), RuntimeError("Sign in to Codex."), {}]
        for attempt in range(3):
            self.assertEqual(202, self.call(self.request)[0])
            result = self.wait_for_review()
            self.assertEqual("failed", result["state"])
            self.assertNotIn("private text", result["message"])
            if attempt == 1:
                self.assertEqual("Sign in to Codex.", result["message"])
            self.assertEqual(before, self.book.read_bytes())
        self.stub.side_effect = self.reply
        self.assertEqual(202, self.call(self.request)[0])
        self.assertEqual("ready", self.wait_for_review()["state"])


if __name__ == "__main__":
    unittest.main()
