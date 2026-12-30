"""Install Study Plan, launch a workbook or exchange a review with a tutor."""
import argparse
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import tempfile

VERSION = "1.0.0-alpha.1"
ROOT = Path(__file__).resolve().parent
SKILL = Path(".agents/skills/study-plan")
EXAMPLES = ("python-with-ai", "drawing", "spanish", "ang-cyber-board", "market", "storytelling", "pluto", "ratios",
            "mock-exam", "mock-interview", "archive")

VISUAL_COURSES = ("atlas", "compare", "relations", "fieldbook", "rehearsal")
STARTERS = EXAMPLES + VISUAL_COURSES


def example_source(name):
    if name not in STARTERS:
        raise ValueError("Use a course ID from study.py list")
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
    "assets/follow-up.js",
    "references/local-tutor.md",
    "references/source-guide.md",
    "references/tutoring.md",
    "references/workbook.md",
    "references/visuals.md",
    "references/adaptive-visuals.md",
    "references/explorers.md",
    "references/maps.md",
    "references/visual.schema.json",
    "scripts/build_workbook.py",
    "scripts/visual_engine.py",
    "scripts/atlas.py",
    "scripts/check_time.py",
    "scripts/diagnostics.py",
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
