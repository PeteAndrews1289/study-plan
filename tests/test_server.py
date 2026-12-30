"""Exercise the loopback-only workbook bridge against isolated temporary books."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from email.message import Message
import http.client
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/study-plan/scripts"
sys.path.insert(0, str(SCRIPTS))
from revise_workbook import read_saved, revise
from tutor_server import Handler, WorkbookServer, atomic_write, book_lock, initialize

COURSE = ROOT / "examples/drawing.json"


class TutorServerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "My course" / "lesson.private.html"
        initialize(self.book, COURSE)
        server = self.server = WorkbookServer(self.book)
        self.route = server.route
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.meta = dict(version=1, revision=0)
        self.progress = dict(format=2, id="drawing-from-life", version=1, active=0, revision=1,
                             copy=read_saved(self.book.read_text(encoding="utf-8"))[1]["copy"],
                             paths=[dict(week=0, log=[None, None, None])])

    def request(self, method="GET", route="", body=None, headers=None):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=6)
        try:
            url = route if route.startswith("/") else self.route + route
            conn.request(method, url, body=body, headers=headers or {})
            result = conn.getresponse()
            self.assertEqual(result.getheader("Cache-Control"), "no-store")
            self.assertIsNone(result.getheader("Access-Control-Allow-Origin"))
            text = result.read().decode()
            return result.status, text if result.getheader("Content-Type").startswith("text/") else json.loads(text)
        finally:
            conn.close()

    def post(self, progress=None, **changes):
        request = dict(self.meta, progress=progress or self.progress)
        request.update(changes)
        return self.request("POST", "save", json.dumps(request),
                            {"Origin": self.server.origin, "Content-Type": "application/json"})

    def test_local_launcher_never_needs_a_hostname_lookup(self):
        with patch("socket.getfqdn", side_effect=AssertionError("Unexpected DNS lookup")):
            with WorkbookServer(self.book) as server:
                self.assertEqual(server.server_address, ("127.0.0.1", server.server_port))
                self.assertEqual(server.server_name, "127.0.0.1")
                self.assertEqual(server.origin, "http://127.0.0.1:" + str(server.server_port))

    def test_saved_progress_reopens_without_leaking_route_or_original_markup(self):
        self.book.write_text(self.book.read_text(encoding="utf-8") + "<p>untrusted</p>", encoding="utf-8")
        self.assertNotIn("untrusted</p>", self.request()[1])
        self.assertEqual((200, self.meta), self.request(route="status"))
        self.progress["memo"] = "A & B </script> <p>learner text</p>"
        result = self.post()
        self.assertEqual(result, (200, dict(version=1, revision=1)))
        self.assertEqual(result, self.request(route="status"))
        initialize(self.book, ROOT / "examples/spanish.json")
        saved = self.book.read_text(encoding="utf-8")
        self.assertNotIn(self.route, saved)
        self.assertNotIn("<p>learner text</p>", saved)
        self.assertEqual(read_saved(saved)[1], self.progress)
        self.assertEqual(read_saved(self.request()[1])[1], self.progress)

    def test_wrong_origin_host_and_path_cannot_access_or_edit_workbook(self):
        before = self.book.read_bytes()
        with redirect_stderr(io.StringIO()) as log:
            for headers in ({"Host": "somewhere.invalid"}, {"Origin": "null"},
                            {"Sec-Fetch-Site": "cross-site"}):
                self.assertEqual(403, self.request(headers=headers)[0])
            for route in ("/", "/status", "anything", "../", "status?other=1"):
                self.assertEqual(404, self.request(route=route)[0])
            for headers in ({}, {"Origin": "https://example.org"}):
                self.assertEqual(403, self.request("POST", "save", "{}", headers)[0])
            self.assertEqual(415, self.request("POST", "save", "{}", {"Origin": self.server.origin})[0])
        self.assertNotIn(self.route, log.getvalue())
        self.assertEqual(before, self.book.read_bytes())

    def test_invalid_progress_or_revision_does_not_write(self):
        before = self.book.read_bytes()
        for values in (dict(id="another-course"), dict(paths=[]), dict(revision=2), dict(active=3)):
            self.assertEqual(409, self.post(dict(self.progress, **values))[0])
        self.assertEqual(409, self.post(revision=-1)[0])
        self.assertEqual(409, self.post(version=2)[0])
        self.assertEqual(before, self.book.read_bytes())

    def test_disconnected_tab_gets_no_second_response(self):
        for writes in ((ConnectionResetError(),), (None, ConnectionAbortedError()),
                       (None, BrokenPipeError())):
            with self.subTest(disconnect=writes[-1]):
                handler = Handler.__new__(Handler)
                handler.server = self.server
                handler.command = "GET"
                handler.path = self.route
                handler.request_version = "HTTP/1.1"
                handler.requestline = "GET " + self.route + " HTTP/1.1"
                handler.headers = Message()
                handler.headers["Host"] = self.server.host
                handler.close_connection = False
                handler.wfile = Mock()
                handler.wfile.write.side_effect = writes
                handler.do_GET()
                self.assertTrue(handler.close_connection)
                self.assertEqual(handler.wfile.write.call_count, len(writes))

    def test_header_rejections_reply_before_discarding_a_small_post(self):
        # Model a client that sends the body separately. Closing with unread
        # bytes can reset the connection and hide the rejection on Windows.
        for status, path, length, extra, consumed in (
                (403, "save", "2", {}, 2),
                (404, "missing", "2", {"Origin": self.server.origin}, 2),
                (415, "review", "2", {"Origin": self.server.origin}, 2),
                (413, "review", "513", {"Origin": self.server.origin,
                                       "Content-Type": "application/json"}, 513),
                (403, "save", "99999999", {}, 0),
                (403, "save", "bad", {}, 0),
                (403, "save", "2", {"Transfer-Encoding": "chunked"}, 0)):
            with self.subTest(status=status, path=path, length=length, headers=extra):
                handler = Handler.__new__(Handler)
                handler.server = self.server
                handler.command = "POST"
                handler.path = self.route + path
                handler.headers = Message()
                handler.headers["Host"] = self.server.host
                handler.headers["Content-Length"] = length
                for key, value in extra.items():
                    handler.headers[key] = value
                handler.connection = Mock()
                handler.rfile = io.BytesIO(b"x" * 1024)
                handler.reply = Mock(side_effect=lambda *_: self.assertEqual(handler.rfile.tell(), 0))
                handler.do_POST()
                handler.reply.assert_called_once()
                self.assertEqual(handler.reply.call_args.args[0], status)
                self.assertEqual(handler.rfile.tell(), consumed)
                if consumed:
                    self.assertLessEqual(handler.connection.settimeout.call_args.args[0], 1)

    def test_chat_link_navigates_only_to_top_level_document(self):
        headers = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate",
                   "Sec-Fetch-Dest": "document"}
        self.assertEqual(200, self.request(headers=headers)[0])
        self.assertEqual(403, self.request(route="status", headers=headers)[0])
        self.assertEqual(403, self.request("POST", "save", "{}", headers)[0])
        headers["Sec-Fetch-Dest"] = "iframe"
        self.assertEqual(403, self.request(headers=headers)[0])

    def test_process_lock_protects_workbook_during_replacement(self):
        child = (
            "import sys\n"
            "from tutor_server import book_lock\n"
            "print('ready', flush=True)\n"
            "with book_lock(sys.argv[1]): print('locked')\n"
        )
        with book_lock(self.book):
            atomic_write(self.book, self.book.read_text(encoding="utf-8"))
            proc = subprocess.Popen([sys.executable, "-B", "-c", child, str(self.book)],
                                    cwd=SCRIPTS, stdout=subprocess.PIPE, text=True)
            self.addCleanup(proc.stdout.close)
            self.assertEqual(proc.stdout.readline().strip(), "ready")
            with self.assertRaises(subprocess.TimeoutExpired):
                proc.wait(0.15)
        self.assertEqual(proc.wait(5), 0)
        self.assertEqual(proc.stdout.read().strip(), "locked")

    def test_two_tabs_and_tutor_cannot_lose_each_others_updates(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda n: self.post(dict(self.progress, memo=n)), range(2)))
        self.assertEqual(sorted(status for status, _ in results), [200, 409])
        with book_lock(self.book):
            page = self.book.read_text(encoding="utf-8")
            course, progress = read_saved(page)
            change = {"number": 2, "lesson": course["paths"][0]["lessons"][1]}
            change["lesson"]["review"] = "Look closely at the outer edge."
            atomic_write(self.book, revise(page, change))
        self.assertEqual(409, self.post(dict(self.progress, revision=2), revision=1)[0])
        # revise() creates a separate export. The previous link must not follow it.
        self.assertEqual(409, self.request(route="status")[0])
        self.assertEqual(409, self.request()[0])
        initialize(self.book)
        updated = self.book.read_text(encoding="utf-8")
        self.assertIn(change["lesson"]["review"], updated)
        self.assertEqual(progress["memo"], read_saved(updated)[1]["memo"])

    def test_cli_exits_when_idle_and_startup_url_is_only_emitted_once(self):
        run = subprocess.run([sys.executable, "-B", str(SCRIPTS / "tutor_server.py"),
                              str(self.book), "--no-open", "--idle-minutes", "0.001"],
                             check=True, text=True, capture_output=True, timeout=8)
        self.assertRegex(run.stdout.strip(), r"^http://127\.0\.0\.1:\d+/[A-Za-z0-9_-]{32,}/$")
        self.assertEqual("", run.stderr)


if __name__ == "__main__":
    unittest.main()
