"""Install Study Plan, create or upgrade a workbook and review it with a tutor."""
import argparse
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import tempfile
import uuid

VERSION = "1.0.0-alpha.6"
ROOT = Path(__file__).resolve().parent
SKILL = Path(".agents/skills/study-plan")
EXAMPLES = ("python-with-ai", "drawing", "spanish", "ang-cyber-board", "market", "storytelling", "pluto", "ratios",
            "mock-exam", "mock-interview", "archive", "press", "learning-check")

VISUAL_COURSES = ("atlas", "compare", "relations", "fieldbook", "rehearsal")
LABS = ("ai-engineering", "defensive-cyber")
STARTERS = EXAMPLES + VISUAL_COURSES + LABS


def example_source(name):
    if name not in STARTERS:
        raise ValueError("Use a course ID from study.py list")
    if name in LABS:
        return checked(ROOT, "docs/labs/" + name + ".json")
    folder = "examples/visuals/" if name in VISUAL_COURSES else "examples/"
    return checked(ROOT, folder + name + ".json")


# Install only public skill files. Never copy a whole checkout or study history.
FILES = (
    "LICENSE",
    "SKILL.md",
    "agents/openai.yaml",
    "assets/workbook.html",
    "assets/profile.js",
    "assets/knowledge-map.js",
    "assets/teaching.js",
    "assets/course-memory.js",
    "assets/scheduling.js",
    "assets/restructuring.js",
    "assets/calendar.js",
    "assets/lesson-design.js",
    "assets/coach.js",
    "assets/coach.css",
    "assets/socratic.js",
    "assets/study-pace.js",
    "assets/documents.html",
    "assets/visual-engine.js",
    "assets/visual-engine.css",
    "assets/explorers.js",
    "assets/explorers.css",
    "assets/atlas.json",
    "assets/atlas.js",
    "assets/atlas.css",
    "assets/lesson-design.css",
    "assets/mock-practice.js",
    "assets/mock-practice.css",
    "assets/voice.js",
    "assets/voice.css",
    "assets/recall.js",
    "assets/retention.js",
    "assets/measurement.js",
    "assets/measurement-panel.js",
    "assets/measurement.css",
    "assets/follow-up.js",
    "references/starter.json",
    "references/local-tutor.md",
    "references/source-guide.md",
    "references/ai-engineering.md",
    "references/defensive-cyber.md",
    "references/tutoring.md",
    "references/question-review.md",
    "references/workbook.md",
    "references/visuals.md",
    "references/adaptive-visuals.md",
    "references/explorers.md",
    "references/maps.md",
    "references/visual.schema.json",
    "scripts/build_workbook.py",
    "scripts/measurement.py",
    "scripts/measurement_design.py",
    "scripts/visual_engine.py",
    "scripts/atlas.py",
    "scripts/check_time.py",
    "scripts/diagnostics.py",
    "scripts/answer_review.py",
    "scripts/adaptive_feedback.py",
    "scripts/question_review.py",
    "scripts/question_signals.py",
    "scripts/socratic.py",
    "scripts/confidence.py",
    "scripts/learner_profile.py",
    "scripts/knowledge_map.py",
    "scripts/teaching.py",
    "scripts/course_memory.py",
    "scripts/scheduling.py",
    "scripts/mock_practice.py",
    "scripts/recall.py",
    "scripts/retention.py",
    "scripts/follow_up.py",
    "scripts/refresh_sources.py",
    "scripts/review_exchange.py",
    "scripts/review_protocol.py",
    "scripts/revise_workbook.py",
    "scripts/source_check.py",
    "scripts/tutor_invoke.py",
    "scripts/tutor_review.py",
    "scripts/tutor_server.py",
)


def checked(root, relative):
    """Reject links and Windows junctions at any step beneath the selected root."""
    path = root
    for part in Path(relative).parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("A link or junction is in the way. Choose a regular folder.")
    return root / relative


def bundle():
    files = {}
    for name in FILES:
        source = checked(ROOT, SKILL / name)
        if not source.is_file():
            raise ValueError("Missing skill file " + name + ". Extract the complete release first.")
        files[name] = source.read_bytes()
    return files


def installation(project, files):
    root = project.expanduser() if project else Path.home()
    if not root.is_dir():
        raise ValueError("Choose an existing project folder.")
    root = root.resolve()
    target = checked(root, SKILL)
    if not target.exists():
        return target, "absent"
    if target.is_dir():
        for name, contents in files.items():
            existing = checked(target, name)
            if not existing.is_file() or existing.read_bytes() != contents:
                break
        else:
            return target, "current"
    return target, "different"


def install(project):
    files = bundle()
    target, state = installation(project, files)
    if state == "different":
        raise ValueError("An existing copy differs. Back it up and move it aside before installing. No files changed.")
    if state == "current":
        print("Study Plan is already current. No files changed.")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    # Stage on the same filesystem, so interruption cannot leave a partial skill.
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        staged = Path(temp) / "study-plan"
        for name, contents in files.items():
            dest = staged / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(contents)
        if os.path.lexists(target):
            raise ValueError("Another installation appeared. Retry to check it.")
        staged.rename(target)
    print("Installed Study Plan for " + ("this project." if project else "your user account."))
    print("In Codex, open a fresh chat and type $study-plan with your goal and study time.")
    print("Other assistants can use SKILL.md or exchange a review through private JSON files.")


def doctor(project):
    print("Python {}.{}.{}".format(*sys.version_info[:3]))
    files = bundle()
    print("Bundled skill OK")
    _, state = installation(project, files)
    print(("Project" if project else "User") + " installation " + state)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / SKILL / "scripts"))
    helper = runpy.run_path(str(ROOT / SKILL / "scripts/tutor_invoke.py"))
    found = helper["locate_codex"]()
    print("Codex CLI " + ("found. Sign-in was not checked." if found else "missing. Only --codex needs it."))
    print("Use review for a file exchange or --reviewer for a trusted local adapter.")


def private_path(path, suffix=".private.html"):
    path = path.expanduser().absolute()
    parts = path.relative_to(path.anchor)
    if not path.name.endswith(suffix) or path.drive.startswith("\\\\") or ":" in str(parts):
        raise ValueError("Use local filenames ending in " + suffix)
    return checked(Path(path.anchor), parts)


def saved_bytes(source):
    if not stat.S_ISREG(source.lstat().st_mode):
        raise ValueError("Choose a regular file.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(source, flags), "rb") as handle:
        if not os.path.samestat(os.fstat(handle.fileno()), source.lstat()):
            raise ValueError("The source changed. Retry with a saved file.")
        return handle.read()


def publish_copy(target, payload, suffix, source=None, original=None):
    if not target.parent.is_dir():
        raise ValueError("Choose an existing output folder.")
    if os.path.lexists(target):
        raise ValueError("Choose a new output filename. No files changed.")
    # Publish only a complete file. Rename on Windows and link on POSIX both
    # refuse an existing destination, even if it appeared while we were writing.
    staged = tempfile.NamedTemporaryFile(dir=target.parent, suffix=suffix, delete=False)
    try:
        with staged:
            staged.write(payload)
            staged.flush()
            os.fsync(staged.fileno())
        if source is not None and saved_bytes(private_path(source, source.suffix)) != original:
            raise ValueError("The source changed. Stop the launcher and retry with the latest saved file.")
        publish = os.rename if os.name == "nt" else os.link
        publish(staged.name, private_path(target, suffix))
    except FileExistsError:
        raise ValueError("Another file appeared. Choose a new output filename.") from None
    finally:
        Path(staged.name).unlink(missing_ok=True)

def author(args):
    """Copy an editable starter or build a fresh, independent private workbook."""
    files = bundle()
    if args.action == "new":
        target = private_path(args.course, ".private.json")
        publish_copy(target, files["references/starter.json"], ".private.json")
        if args.course == Path("course.private.json"):
            print("Created a two-lesson starter. Edit course.private.json, then run python study.py build.")
        else:
            print("Created a two-lesson starter. Edit the JSON, then use study.py build with the same filename.")
        return

    source = private_path(args.course, ".json")
    default = source.with_suffix(".html" if source.name.endswith(".private.json") else ".private.html")
    target = private_path(args.output or default)
    original = saved_bytes(source)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / SKILL / "scripts"))
    from build_workbook import render_new
    from question_review import check_build
    from source_check import audit
    from tutor_server import INVALID, read_saved
    try:
        course = json.loads(original.decode("utf-8-sig"))
        report = audit(course)
        page, state = render_new(course)
        check_build(course, args.question_review)
        if read_saved(page) != (course, state):
            raise ValueError("The workbook did not preserve the input course")
        payload = page.encode("utf-8")
    except ValueError:
        raise
    except INVALID + (ArithmeticError,):
        raise ValueError("Check the JSON fields against references/starter.json.") from None

    publish_copy(target, payload, ".private.html", source, original)
    if report["mode"] == "self-contained":
        print("Self-contained format. Check any factual claims, questions and answer keys before use.")
    else:
        print(report["notice"])
        if report["blocked"] or report["sourceIssues"]:
            print("Some evidence needs review. Run scripts/source_check.py on the draft for details.")
    if args.course == Path("course.private.json") and not args.output:
        print("Open course.private.html offline or run python study.py resume course.private.html.")
    else:
        print("Created an independent private workbook. Open it offline or use study.py resume with its filename.")


def upgrade(book, output):
    """Rebuild only saved data. Never launch the old HTML or update it in place."""
    source, target = private_path(book), private_path(output)
    if not target.parent.is_dir():
        raise ValueError("Choose an existing output folder.")
    if os.path.lexists(target):
        raise ValueError("Choose a new output filename. No files changed.")
    bundle()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / SKILL / "scripts"))
    from tutor_server import INVALID, _render, read_saved
    original = saved_bytes(source)
    try:
        course, saved = read_saved(original.decode("utf-8-sig"))
        revision = saved.get("revision", 0)
        if (type(revision) is not int or not 0 <= revision < 2**53 or
                "copy" in saved and not (isinstance(saved["copy"], str) and saved["copy"])):
            raise ValueError("Invalid save identity")
        state = dict(saved, copy=uuid.uuid4().hex, revision=0)
        expected = json.dumps((course, state), sort_keys=True, allow_nan=False)
        updated = _render(course, state)
        if json.dumps(read_saved(updated), sort_keys=True, allow_nan=False) != expected:
            raise ValueError("Round trip changed the workbook")
        payload = updated.encode("utf-8")
    except INVALID + (ArithmeticError,):
        raise ValueError("Use a complete, compatible workbook saved with progress. Keep the original.") from None

    publish_copy(target, payload, ".private.html", source, original)
    print("Created a new private workbook. Check your last answer before continuing. Keep the original.")


def start(args):
    bundle()
    if args.action == "resume":
        selected = args.book.expanduser()
        book = checked(selected.parent.resolve(), selected.name)
        if not book.name.endswith(".private.html") or not book.is_file():
            raise ValueError("Choose an existing workbook ending in .private.html")
        course = None
    else:
        book = checked(ROOT, ".private/" + args.example + ".private.html")
        course = example_source(args.example)
    for prefix in (".", ".review."):
        checked(book.parent, prefix + book.name + ".lock")
    scripts = ROOT / SKILL / "scripts"
    server = scripts / "tutor_server.py"
    # The server owns the browser, exit status and Ctrl+C handling.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(scripts))
    sys.argv = [str(server), str(book), "--idle-minutes", str(args.idle_minutes)]
    if course is not None:
        sys.argv.extend(["--course", str(course)])
    if args.codex:
        sys.argv.append("--codex")
    if args.reviewer:
        sys.argv.extend(["--reviewer", str(args.reviewer)])
    if args.no_open:
        sys.argv.append("--no-open")
    runpy.run_path(str(server), run_name="__main__")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="Study Plan " + VERSION)
    commands = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (("install", "Install the skill under .agents/skills"),
                            ("doctor", "Check the local setup without signing in")):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("--project", type=Path, metavar="PATH",
                         help="Use an existing project instead of your home folder")
    commands.add_parser("list", help="Show the bundled workbooks")
    cmd = commands.add_parser("new", help="Copy the editable two-lesson starter")
    cmd.add_argument("course", nargs="?", type=Path, default=Path("course.private.json"),
                     help="New .private.json file (default course.private.json)")
    cmd = commands.add_parser("build", help="Check course JSON and build a new private HTML workbook")
    cmd.add_argument("course", nargs="?", type=Path, default=Path("course.private.json"),
                     help="Course JSON filename (default course.private.json)")
    cmd.add_argument("--output", type=Path, help="New .private.html filename (default beside the draft)")
    cmd.add_argument("--question-review", type=Path, help="Require a complete, current .private.json question review")
    cmd = commands.add_parser("questions", help="Check every authored prompt or prepare a private review")
    cmd.add_argument("course", type=Path, help="Course JSON or trusted workbook HTML")
    mode = cmd.add_mutually_exclusive_group()
    mode.add_argument("--worksheet", type=Path, help="New key-free .private.json review form")
    mode.add_argument("--review", type=Path, help="Check a completed .private.json review")
    cmd = commands.add_parser("upgrade", help="Rebuild saved work as a new offline copy")
    cmd.add_argument("book", type=Path, help="Trusted .private.html file saved with progress")
    cmd.add_argument("--output", type=Path, required=True, help="New .private.html file in a private folder")
    cmd = commands.add_parser("review", help="Export a private review request or apply its JSON reply")
    cmd.add_argument("book", type=Path, help="Path to a .private.html workbook")
    cmd.add_argument("--request", type=Path, required=True, help="Private request file ending in .private.json")
    cmd.add_argument("--response", type=Path, help="Apply this .private.json response to the matching request")
    cmd = argparse.ArgumentParser(add_help=False)
    provider = cmd.add_mutually_exclusive_group()
    provider.add_argument("--codex", action="store_true", help="Enable on-demand reviews using Codex")
    provider.add_argument("--reviewer", type=Path, metavar="SCRIPT.py",
                          help="Run this trusted Python adapter on review. It can read and share learner data.")
    cmd.add_argument("--no-open", action="store_true", help="Print the local link without opening a browser")
    cmd.add_argument("--idle-minutes", type=float, default=180, help="Stop after this many idle minutes (default 180)")
    demo = commands.add_parser("start", parents=[cmd], help="Create or resume a local example workbook")
    demo.add_argument("example", choices=STARTERS)
    resume = commands.add_parser("resume", parents=[cmd], help="Continue an existing private workbook in place")
    resume.add_argument("book", type=Path, help="Existing .private.html file to update when you save")
    args = parser.parse_args()
    if sys.version_info < (3, 8):
        parser.error("Study Plan needs Python 3.8 or later.")
    try:
        if args.action == "install":
            install(args.project)
        elif args.action == "doctor":
            doctor(args.project)
        elif args.action in ("new", "build"):
            author(args)
        elif args.action == "questions":
            bundle()
            sys.dont_write_bytecode = True
            sys.path.insert(0, str(ROOT / SKILL / "scripts"))
            from question_review import run
            run(args)
        elif args.action == "upgrade":
            try:
                upgrade(args.book, args.output)
            except (OSError, RuntimeError):
                parser.error("Cannot read or publish a private copy. Check the paths and folder permissions.")
        elif args.action == "review":
            bundle()
            sys.dont_write_bytecode = True
            sys.path.insert(0, str(ROOT / SKILL / "scripts"))
            from review_exchange import exchange
            exchange(args.book, args.request, args.response)
        elif args.action == "list":
            for name in STARTERS:
                source = example_source(name)
                course = json.loads(source.read_text(encoding="utf-8"))
                print(f"{name:<18} {course['title']} ({course['limit']} min)")
        else:
            start(args)
    except ValueError as error:
        parser.error(str(error))
    except OSError as error:
        parser.error("Cannot access the release or installation folder. " + (error.strerror or "Check permissions."))


if __name__ == "__main__":
    main()
