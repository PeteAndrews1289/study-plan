"""Model-independent review round trips using invented work and a tiny test adapter."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/study-plan/scripts"
sys.path.insert(0, str(SCRIPTS))
from learner_cases import attempt, cases
from review_exchange import adapter
from tutor_review import evidence, read_saved
from tutor_server import _render, WorkbookServer


class ExchangeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.book = self.folder / "course.private.html"
        self.request = self.folder / "request.private.json"
        self.reply = self.folder / "reply.private.json"
        name, self.course, self.progress, _, _ = next(cases())
        self.progress["paths"][0]["profile"] = dict(project="Piñata", goal="Scale a recipe.")
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        self.data = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        self.reply.write_text(json.dumps(self.data), encoding="utf-8")
        self.script = self.folder / "chosen tutor.py"
        self.log = self.folder / "received.json"
        self.script.write_text(
            "from pathlib import Path\nimport sys\n"
            "p = Path(__file__).parent\n"
            "(p / 'received.json').write_bytes(sys.stdin.buffer.read())\n"
            "sys.stdout.buffer.write((p / 'reply.private.json').read_bytes())\n", encoding="utf-8")

    def cli(self, *args, success=True, script=ROOT / "study.py"):
        result = subprocess.run([sys.executable, "-B", str(script), *args],
                                env=dict(os.environ, PATH="", PYTHONUTF8="1"), cwd=self.folder,
                                capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        self.assertNotIn("Piñata", result.stdout + result.stderr)
        return result

    def exchange(self, *, apply=False, success=True):
        return self.cli("review", self.book, "--request", self.request,
                        *(["--response", self.reply] if apply else []), success=success)

    def info(self):
        return evidence(*read_saved(self.book.read_text(encoding="utf-8")))

    def test_file_review_works_without_a_model_installation_or_sign_in(self):
        original = self.book.read_bytes()
        self.exchange()
        self.assertEqual(self.book.read_bytes(), original)
        packet = json.loads(self.request.read_text(encoding="utf-8"))
        self.assertEqual(packet["basis"], self.info()["basis"])
        self.assertEqual(packet["protocol"], "study-plan.review.v1")
        self.assertEqual(packet["evidence"]["profile"]["project"], "Piñata")
        self.assertNotIn("basis", packet["evidence"])
        self.assertIn("requestId", packet["instructions"])
        self.assertIn("requestId", packet["responseSchema"]["required"])
        self.assertEqual(packet["responseSchema"]["properties"]["requestId"],
                         dict(type="string", enum=[packet["requestId"]]))
        self.reply.write_text(json.dumps(dict(self.data, requestId=packet["requestId"])), encoding="utf-8")
        self.exchange(apply=True)
        course, progress = read_saved(self.book.read_text(encoding="utf-8"))
        self.assertEqual(progress["paths"], self.progress["paths"])
        self.assertEqual(course["paths"][0]["lessons"][1]["review"], self.data["next"]["review"])
        self.exchange(apply=True, success=False)
        self.assertFalse(self.log.exists())

    def test_earlier_review_excludes_all_unfinished_work_and_still_detects_edits(self):
        log = self.progress["paths"][0]["log"]
        opening = dict(objectiveId="target", prompt="Explain.", response="draft-only opening")
        log[1] = dict(log[0], finished=None, notes="draft-only note", question="draft-only question",
                      work="draft-only work", beforeRubric="draft-only explanation",
                      attempts=[attempt(warmup=opening), attempt("draft-only answer", rating="confident"),
                                attempt(ok=False)])
        self.progress.update(current=1, page="lesson")
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        self.exchange()
        packet = json.loads(self.request.read_text(encoding="utf-8"))
        info = packet["evidence"]
        self.assertNotIn("draft-only", json.dumps(packet))
        self.assertEqual([item["number"] for item in info["history"]], [1])
        self.assertNotIn("nextLesson", info)
        self.assertEqual(info["minutesRemaining"], 0)
        self.assertEqual(info["confidenceHistory"][0]["confidence"], "unsure")
        self.assertEqual(len(info["confidenceHistory"]), 1)

        feedback = {key: value for key, value in self.data.items() if key not in ("next", "adaptation")}
        self.reply.write_text(json.dumps(feedback), encoding="utf-8")
        adapter(self.script)(self.info())
        self.assertEqual(json.loads(self.log.read_text(encoding="utf-8"))["evidence"], info)

        # Drafts are private, but a change still invalidates a pending reply.
        log[1]["work"] = "different private work"
        log[1]["attempts"][1] = attempt("42", rating="guessing")
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        self.request = self.folder / "second.private.json"
        self.exchange()
        changed = json.loads(self.request.read_text(encoding="utf-8"))
        self.assertEqual(changed["evidence"], info)
        self.assertNotEqual(changed["basis"], packet["basis"])
        self.assertNotEqual(changed["requestId"], packet["requestId"])

    def test_standalone_exchange_honors_a_correction_and_preserves_it(self):
        correction = dict(lesson=1, check=1, status="corrected", targetLesson=2,
                          text="I need to work on explaining equal amounts per serving.")
        self.progress["paths"][0]["personalization"] = dict(
            version=1, clearedThrough=0, decisions=[correction])
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        helper = SCRIPTS / "review_exchange.py"
        self.cli(self.book, "--request", self.request, script=helper)
        packet = json.loads(self.request.read_text(encoding="utf-8"))
        info = packet["evidence"]
        self.assertEqual(info["openingCorrection"]["text"], correction["text"])
        self.assertNotIn("adaptation", info)
        self.data.pop("adaptation")
        self.data["correction"] = dict(lesson=1, check=1)
        self.data["feedback"]["plan"] = "Start by explaining how each serving gets the same amount."
        self.data["next"]["review"] = "Two bowls use 30 g of oats. Explain why six bowls need 90 g."
        self.reply.write_text(json.dumps(dict(self.data, requestId=packet["requestId"])), encoding="utf-8")
        self.cli(self.book, "--request", self.request, "--response", self.reply, script=helper)
        course, progress = read_saved(self.book.read_text(encoding="utf-8"))
        # Only the pending opening is consumed. The learner's correction remains.
        del correction["targetLesson"]
        correction["reviewedIn"] = 1
        self.assertEqual(progress["paths"], self.progress["paths"])
        lessons = course["paths"][0]["lessons"]
        self.assertEqual(lessons[0]["tutor"]["correction"], self.data["correction"])
        self.assertEqual(lessons[1]["review"], self.data["next"]["review"])

    def test_existing_export_stale_profile_and_untrusted_reply_do_not_write(self):
        self.exchange()
        exported = self.request.read_bytes()
        self.exchange(success=False)
        self.assertEqual(self.request.read_bytes(), exported)
        original = self.book.read_bytes()
        request_id = json.loads(exported)["requestId"]
        valid = dict(self.data, requestId=request_id)
        duplicate = '{"requestId":"other",' + json.dumps(valid)[1:]
        for raw in [json.dumps(self.data), duplicate, json.dumps(dict(valid, basis=self.info()["basis"]))]:
            self.reply.write_text(raw, encoding="utf-8")
            self.exchange(apply=True, success=False)
            self.assertEqual(original, self.book.read_bytes())
        self.reply.write_text(json.dumps(valid), encoding="utf-8")
        self.progress["paths"][0]["profile"]["goal"] = "New goal."
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        latest = self.book.read_bytes()
        result = self.exchange(apply=True, success=False)
        self.assertIn("changed", result.stderr)
        self.assertEqual(self.book.read_bytes(), latest)
        self.assertEqual(self.request.read_bytes(), exported)

    def test_reply_does_not_follow_identical_answers_into_a_different_export(self):
        self.progress["copy"] = "private-first-export"
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        self.exchange()
        self.assertNotIn("private-first-export", self.request.read_text(encoding="utf-8"))
        packet = json.loads(self.request.read_text(encoding="utf-8"))
        self.reply.write_text(json.dumps(dict(self.data, requestId=packet["requestId"])), encoding="utf-8")
        self.progress["copy"] = "different-export"
        self.book.write_text(_render(self.course, self.progress), encoding="utf-8")
        before = self.book.read_bytes()
        result = self.exchange(apply=True, success=False)
        self.assertIn("changed", result.stderr)
        self.assertEqual(self.book.read_bytes(), before)

    def test_reply_for_another_book_with_the_same_schema_is_rejected(self):
        self.exchange()
        packet = json.loads(self.request.read_text(encoding="utf-8"))
        # Both reviews ask for a new probe for the same objective ID and status.
        name, course, progress, _, _ = next(row for row in cases() if row[0] == "Fay")
        book = self.folder / "archives.private.html"
        request = self.folder / "archives.private.json"
        book.write_text(_render(course, progress), encoding="utf-8")
        self.cli("review", book, "--request", request)
        other = json.loads(request.read_text(encoding="utf-8"))
        for data in (packet, other):
            del data["responseSchema"]["properties"]["requestId"]
        self.assertEqual(packet["responseSchema"], other["responseSchema"])
        self.assertNotEqual(packet["requestId"], other["requestId"])
        draft = json.loads((ROOT / "tests/fixtures/first_drafts.json").read_text(encoding="utf-8"))[name]
        self.reply.write_text(json.dumps(dict(draft, requestId=other["requestId"])), encoding="utf-8")
        original = self.book.read_bytes()
        self.exchange(apply=True, success=False)
        self.assertEqual(self.book.read_bytes(), original)
        self.cli("review", book, "--request", request, "--response", self.reply)

    def test_requires_private_names_and_one_explicit_reviewer(self):
        public = self.folder / "request.json"
        self.cli("review", self.book, "--request", public, success=False)
        self.assertFalse(public.exists())
        self.cli("start", "market", "--codex", "--reviewer", self.script, success=False)
        with self.assertRaises(ValueError):
            adapter(self.reply)
        self.assertFalse(self.log.exists())

    def test_adapter_runs_only_at_review_and_receives_no_basis_or_path(self):
        server = WorkbookServer(self.book, adapter(self.script), provider=self.script.name)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def call(route, data=None):
            connection = http.client.HTTPConnection(*server.server_address, timeout=5)
            try:
                connection.request("GET" if data is None else "POST", server.route + route,
                                   None if data is None else json.dumps(data),
                                   {"Content-Type": "application/json", "Origin": server.origin})
                response = connection.getresponse()
                content = response.read()
                self.assertIn(response.status, (200, 202))
                return json.loads(content) if route else None
            finally:
                connection.close()

        call("")
        self.assertEqual(call("review")["provider"], "chosen tutor.py")
        self.progress["revision"] += 1
        call("save", dict(version=1, revision=1, progress=self.progress))
        self.assertFalse(self.log.exists())
        response = call("review", dict(version=1, revision=2, number=1))
        self.assertEqual(response["provider"], "chosen tutor.py")
        deadline = time.monotonic() + 10
        while response["state"] == "running" and time.monotonic() < deadline:
            time.sleep(0.03)
            response = call("review")
        self.assertEqual(response["state"], "ready", response)
        packet = json.loads(self.log.read_text(encoding="utf-8"))
        self.assertNotIn("basis", packet)
        self.assertNotIn("requestId", packet)
        self.assertNotIn(self.book.name, self.log.read_text(encoding="utf-8"))
        self.assertEqual(packet["evidence"]["profile"]["project"], "Piñata")
        self.assertEqual(self.info()["history"][0]["review"]["mode"], "review")

    def test_adapter_errors_redact_private_logs_and_paths(self):
        self.script.write_text("import sys\nprint('private stdout')\nsys.exit('private error')\n")
        with self.assertRaises(RuntimeError) as failed:
            adapter(self.script)(self.info())
        self.assertNotIn("private", str(failed.exception))
        self.assertNotIn(str(self.folder), str(failed.exception))
        with patch("review_exchange.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("secret", 240)) as run:
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                adapter(self.script)(self.info())
            self.assertEqual(run.call_args.args[0], [sys.executable, "-B", str(self.script.resolve())])
            self.assertFalse(run.call_args.kwargs["shell"])


if __name__ == "__main__":
    unittest.main()
