"""Serve one private study workbook with optional on-demand tutor reviews."""
import argparse
from contextlib import contextmanager, ExitStack
import errno
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import secrets
from socketserver import TCPServer
import stat
import tempfile
import threading
import time
import webbrowser

from build_workbook import MARKER, embed_progress, render, render_new, require
from follow_up import preserve_follow_up
from revise_workbook import preserve_case_decisions, preserve_dialogues, read_json_element, read_saved


INVALID = (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError)
MAX_BODY = 8 * 1024 * 1024


@contextmanager
def book_lock(path, blocking=True):
    """Coordinate edits with the tutor process. The stable, empty lock file can stay."""
    path = Path(path)
    with path.with_name("." + path.name + ".lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        # Closing the descriptor releases the lock even after an exception.
        yield


def _retry_locked_io(operation, *, replace_target=None):
    """Retry one idempotent disk operation inside book_lock, never the request."""
    # A sync client can hold a short sharing or byte-range lock on Windows.
    for delay in (0.025, 0.05, 0.1, 0.2):
        try:
            return operation()
        except OSError as error:
            code = getattr(error, "winerror", None)
            # Rename over an open Windows reader can report ACCESS_DENIED
            # even for a writable file. Never treat general denials this way.
            busy_reader = (code == 5 and replace_target is not None
                           and replace_target.is_file() and replace_target.stat().st_mode & stat.S_IWRITE
                           and os.access(replace_target, os.W_OK))
            if code not in (32, 33) and not busy_reader:
                raise
            time.sleep(delay)
    return operation()


def _file_stamp(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_mode


def atomic_write(path, text):
    """Replace a workbook in one filesystem operation. Caller holds book_lock."""
    path = Path(path)
    original = _retry_locked_io(lambda: _file_stamp(path))

    def commit():
        # External sync tools do not participate in book_lock. Refuse to
        # replace a different file if one appeared while we were waiting.
        require(_file_stamp(path) == original, "Workbook changed during save")
        os.replace(temp.name, path)

    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                       dir=path.parent, delete=False)
    try:
        with temp:
            temp.write(text)
            temp.flush()
            _retry_locked_io(lambda: os.fsync(temp.fileno()))
        _retry_locked_io(commit, replace_target=path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def _render(course, progress):
    return embed_progress(render(course), progress)


def _read(path):
    def read_page():
        require(not path.is_symlink(), "Use a regular workbook file")
        return path.read_text(encoding="utf-8-sig")

    page = _retry_locked_io(read_page)
    if read_json_element(page, "progress") is None:
        course, progress = read_json_element(page, "data"), None
    else:
        course, progress = read_saved(page)
    revision = (progress or {}).get("revision", 0)
    require(type(revision) is int and revision >= 0, "Invalid revision")
    return course, progress, dict(version=course.get("version", 1), revision=revision)


def initialize(path, course_file=None, *, question_review=None):
    """Create only missing workbooks. Existing progress always takes precedence."""
    path = Path(path)
    require(path.name.endswith(".private.html") and not path.is_symlink(),
            "Choose a regular file ending in .private.html")
    require(path.exists() or course_file, "Supply --course for a new workbook")
    path.parent.mkdir(parents=True, exist_ok=True)
    with book_lock(path):
        if not path.exists():
            from question_review import check_build
            course = json.loads(Path(course_file).read_text(encoding="utf-8-sig"))
            page = render_new(course)[0]
            check_build(course, question_review, quiet=True)
            atomic_write(path, page)
        else:
            require(question_review is None, "Use --question-review only when creating a new workbook.")
            course, progress, _ = _read(path)
            _render(course, progress)


class OpenWorkbook:
    """Track the last version seen on this private link, always under book_lock."""

    def __init__(self, course, progress):
        self.identity = course["id"], (progress or {}).get("copy")
        self.revision = -1
        self.accepts(course, progress)

    def accepts(self, course, progress):
        # Two separate exports can have the same revision. Two copies of the
        # same export (and older books without an ID) can also diverge in place.
        state = progress or {}
        revision = state.get("revision", 0)
        if (course["id"], state.get("copy")) != self.identity or revision < self.revision:
            return False
        data = json.dumps([course, progress], sort_keys=True, separators=(",", ":")).encode()
        stamp = hashlib.sha256(data).digest()
        if revision == self.revision:
            return stamp == self.stamp
        self.revision, self.stamp = revision, stamp
        return True


def save(path, request, *, expected=None):
    with book_lock(path):
        course, previous, status = _read(path)
        require(expected is None or expected.accepts(course, previous),
                "Reopen the replaced workbook")
        for key, value in status.items():
            require(type(request[key]) is int and request[key] == value, "Stale workbook")
        progress = request["progress"]
        # A different export may have the very same course edition and revision.
        require(isinstance(progress, dict) and progress.get("copy") == (previous or {}).get("copy"),
                "This file was replaced with another workbook copy")
        revision = progress["revision"]
        require(type(revision) is int and revision == status["revision"] + 1,
                "Invalid next revision")
        updated = _render(course, progress)
        read_saved(updated)
        preserve_follow_up(previous, progress)
        preserve_case_decisions(previous, progress)
        preserve_dialogues(previous, progress)
        atomic_write(path, updated)
        if expected is not None:
            expected.accepts(course, progress)
        return dict(version=status["version"], revision=revision)


def review_request(pairs, socratic=False):
    """Only accept the exact numeric identifiers. Never accept prompts, paths or commands."""
    keys = {"version", "revision", "path", "lesson", "step"} if socratic else {"version", "revision", "number"}
    data = dict(pairs)
    if socratic and data.get("revised") == 1:
        keys.add("revised")
    require(len(pairs) == len(keys) and set(data) == keys
            and all(type(x) is int and x >= 0 for x in data.values()), "Invalid request")
    return data


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Never log the capability URL or learner text.
        pass

    def reply(self, status, data, html=False):
        if self.path == self.server.route + "review" and not html:
            data = dict(data, provider=self.server.provider)
        content = (data if html else json.dumps(data)).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        try:
            self.end_headers()
            self.wfile.write(content)
        except ConnectionError:
            # The browser can leave during a large download. Do not mistake
            # this for a file failure and attempt a second HTTP response.
            self.close_connection = True

    def reject(self, status, data=None):
        """Reject from headers alone, before touching any submitted data."""
        self.close_connection = True
        self.reply(status, data or {})
        # Some clients send headers and body separately. Closing immediately
        # can reset a Windows socket before the client reads the rejection.
        # Discard only a small, unambiguous body with a single time budget.
        lengths = self.headers.get_all("Content-Length", [])
        if self.command != "POST" or "Transfer-Encoding" in self.headers or len(lengths) != 1:
            return
        try:
            remaining = int(lengths[0])
            if not 0 < remaining <= 8192:
                return
            deadline = time.monotonic() + 0.25
            while remaining:
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    return
                self.connection.settimeout(timeout)
                chunk = self.rfile.read1(remaining)
                if not chunk:
                    return
                remaining -= len(chunk)
        except (OSError, ValueError):
            pass  # Malformed length, timeout or disconnect after rejection.

    def allowed(self, writing=False):
        origins = self.headers.get_all("Origin", [])
        # Opening the workbook link from a chat is a document navigation.
        # It does not authorize any cross-site reads of status or writes.
        navigating = (not writing and self.path == self.server.route
                      and self.headers.get("Sec-Fetch-Mode") == "navigate"
                      and self.headers.get("Sec-Fetch-Dest") == "document")
        if (self.headers.get_all("Host") != [self.server.host]
                or ((writing or origins) and origins != [self.server.origin])
                or (not navigating and self.headers.get("Sec-Fetch-Site", "none")
                    not in ("same-origin", "none"))):
            self.reject(403, {"error": "Use the local workbook link"})
            return False
        return True

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == self.server.route + "review":
            return self.reply(200, self.server.review_status)
        if self.path not in (self.server.route, self.server.route + "status"):
            return self.reply(404, {})
        try:
            with book_lock(self.server.book):
                course, progress, status = _read(self.server.book)
                if not self.server.open_book.accepts(course, progress):
                    return self.reply(409, {"error": "This file changed. Reopen the local launcher."})
            if self.path == self.server.route:
                page = _render(course, progress)
                self.server.last_use = time.monotonic()
                return self.reply(200, page, html=True)
            self.reply(200, status)
        except INVALID + (OSError,):
            self.reply(503, {"error": "Workbook unavailable"})

    def do_POST(self):
        if not self.allowed(writing=True):
            return
        review = self.path == self.server.route + "review"
        socratic = self.path == self.server.route + "socratic"
        if not review and not socratic and self.path != self.server.route + "save":
            return self.reject(404)
        if (self.headers.get_content_type() != "application/json"
                or "Transfer-Encoding" in self.headers):
            return self.reject(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > (512 if review or socratic else MAX_BODY):
                return self.reject(413)
            require(length > 0, "Empty body")
            body = self.rfile.read(length)
            require(len(body) == length, "Incomplete body")
            if review or socratic:
                request = json.loads(body, object_pairs_hook=lambda pairs: review_request(pairs, socratic))
                require(isinstance(request, dict), "Invalid request")
                if socratic:
                    return self.reply(*self.server.ask_question(request))
                return self.reply(*self.server.start_review(request))
            status = save(self.server.book, json.loads(body), expected=self.server.open_book)
        except INVALID:
            if socratic:
                return self.reply(409, {"error": "Check the saved step and your draft before asking again."})
            if review:
                return self.reply(409, dict(state="failed", message=(
                    "Check that your latest lesson is finished, saved and awaiting review. "
                    "Refresh the workbook before trying again.")))
            return self.reply(409, {"error": "Stale or invalid progress"})
        except OSError:
            if socratic:
                return self.reply(503, {"error": "Could not read your workbook."})
            if review:
                return self.reply(503, dict(state="failed", message="Could not read your workbook."))
            return self.reply(503, {"error": "Could not save workbook"})
        self.server.last_use = time.monotonic()
        self.reply(200, status)


class WorkbookServer(ThreadingHTTPServer):
    daemon_threads = False
    timeout = 0.5

    def server_bind(self):
        # HTTPServer resolves a hostname here, which can stall an offline launch.
        # This server always uses the numeric loopback address, even in the URL.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def __init__(self, path, reviewer=None, provider=None):
        # Bind before opening the socket. Never follow a swapped file on a live link.
        path = Path(path)
        with book_lock(path):
            course, progress, _ = _read(path)
            self.open_book = OpenWorkbook(course, progress)
        super().__init__(("127.0.0.1", 0), Handler)
        self.book = Path(path)
        self.host = f"{self.server_name}:{self.server_port}"
        self.origin = "http://" + self.host
        self.route = "/" + secrets.token_urlsafe(32) + "/"
        self.last_use = time.monotonic()
        self.reviewer = reviewer
        self.provider = provider
        self.review_gate = threading.Lock()
        self.asking = False
        self.review_status = (dict(state="ready", message="Ready for review.") if reviewer else
                              dict(state="off", message="No reviewer connected. Use study.py review to prepare a private request, "
                                                        "or share a selected excerpt in chat."))

    def _reserve_reviewer(self, stack):
        """Called under review_gate. Both kinds of model call share one lease per book."""
        if self.reviewer is None:
            return 503, self.review_status
        if self.review_status["state"] == "running":
            return 409, self.review_status
        if self.asking:
            return 409, dict(state="failed", provider=self.provider, message=(
                "Your tutor is preparing a question. Try review again when it finishes."))
        review_file = self.book.with_name("review." + self.book.name)
        try:
            stack.enter_context(book_lock(review_file, blocking=False))
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            return 409, dict(state="failed", provider=self.provider, message=(
                "The tutor is busy in another session. Try review again when it finishes."))

    def _snapshot(self, request):
        """Read and check the exact saved revision under book_lock."""
        course, progress, status = _read(self.book)
        require(progress and self.open_book.accepts(course, progress)
                and all(request[k] == value for k, value in status.items()), "Stale workbook")
        return course, progress

    def ask_question(self, request):
        """Ask about one saved draft. Only the browser can add the turn to its own work."""
        from socratic import turn_info, validate_reply
        with ExitStack() as stack:
            with self.review_gate:
                blocked = self._reserve_reviewer(stack)
                if blocked:
                    return blocked[0], {"error": "The tutor is busy or unavailable."}
                with book_lock(self.book):
                    course, progress = self._snapshot(request)
                    path, lesson = progress["active"], progress["current"]
                    require(path == request["path"] and lesson == request["lesson"]
                            and progress["paths"][path]["log"][lesson]["step"] == request["step"],
                            "Choose the current lesson step")
                    info = turn_info(course, progress, revised="revised" in request)
                self.asking = True
            try:
                try:
                    # A read-only question may take time. Allow saves, never replay a request.
                    reply = self.reviewer(info)
                    validate_reply(info["socratic"], reply)
                except Exception:
                    # An adapter exception or invalid output may contain private learner text.
                    return 502, {"error": "The tutor could not provide a question. Your draft is unchanged."}
                with book_lock(self.book):
                    self._snapshot(request)
                return 200, reply
            finally:
                with self.review_gate:
                    self.asking = False
                    self.last_use = time.monotonic()

    def start_review(self, request):
        """Reserve one review per workbook, without blocking browser saves during generation."""
        from tutor_review import evidence
        with self.review_gate, ExitStack() as stack:
            blocked = self._reserve_reviewer(stack)
            if blocked:
                return blocked
            with book_lock(self.book):
                course, progress = self._snapshot(request)
                info = evidence(course, progress)
                require(info["number"] == request["number"]
                        and not course["paths"][progress["active"]]["lessons"][info["number"] - 1].get("tutor"),
                        "Finish a new lesson before requesting review")
            self.last_use = time.monotonic()
            self.review_status = dict(state="running", message="Your tutor is reviewing your work…")
            lease = stack.pop_all()
            try:
                threading.Thread(target=self._review, args=(info, lease), daemon=False).start()
            except RuntimeError:
                lease.close()
                self.review_status = dict(state="failed", message="Could not start a review. Try again.")
                return 503, self.review_status
            return 202, self.review_status

    def _review(self, info, lease):
        result = dict(state="failed", message="Could not complete the review. Your work is saved. Try again.")
        try:
            from tutor_review import apply
            try:
                reply = self.reviewer(info)
            except RuntimeError as error:
                # The generator uses RuntimeError only for controlled messages safe for the UI.
                result = dict(state="failed", message=str(error))
                return
            apply(self.book, reply, expected=self.open_book)
            result = dict(state="ready", message="Review saved.")
        except INVALID:
            result = dict(state="failed", message=(
                "The review did not match the latest saved work or lesson requirements. "
                "Your work is saved. Try again."))
        except Exception:
            # Other exceptions may contain learner data, model output or local paths.
            pass
        finally:
            with self.review_gate:
                lease.close()
                self.last_use = time.monotonic()
                self.review_status = result

    def active(self, idle_seconds):
        with self.review_gate:
            return (self.asking or self.review_status["state"] == "running"
                    or time.monotonic() - self.last_use < idle_seconds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--course", type=Path, help="Course JSON for a new workbook")
    parser.add_argument("--question-review", type=Path, help="Require a current private review with a new course")
    parser.add_argument("--no-open", action="store_true")
    provider = parser.add_mutually_exclusive_group()
    provider.add_argument("--codex", action="store_true",
                          help="Enable Review my work using the local Codex CLI when clicked")
    provider.add_argument("--reviewer", type=Path, metavar="SCRIPT.py",
                          help="Run this trusted Python adapter on review. It can read and share learner data.")
    parser.add_argument("--idle-minutes", type=float, default=180,
                        help="Stop after this many minutes without a page load or save")
    args = parser.parse_args()
    try:
        require(math.isfinite(args.idle_minutes) and args.idle_minutes > 0,
                "Idle time must be positive")
        reviewer = None
        provider_name = None
        if args.codex:
            import tutor_invoke
            provider_name = "Codex"
            exe = tutor_invoke.locate_codex()
            if exe:
                reviewer = lambda info: tutor_invoke.generate(exe, info)
        elif args.reviewer:
            from review_exchange import adapter
            reviewer = adapter(args.reviewer)
            provider_name = args.reviewer.name
        initialize(args.workbook, args.course, question_review=args.question_review)
        with WorkbookServer(args.workbook, reviewer, provider=provider_name) as server:
            if args.codex and reviewer is None:
                server.review_status = dict(state="unavailable", message=(
                    "Codex CLI was not found. Use your study chat or install Codex and reopen the workbook."))
            url = server.origin + server.route
            print(url, flush=True)
            if not args.no_open:
                webbrowser.open(url)
            while server.active(args.idle_minutes * 60):
                server.handle_request()
    except KeyboardInterrupt:
        pass
    except INVALID + (OSError,) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
