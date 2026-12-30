"""Review the authored questions in a course or workbook, without running the page."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import unicodedata

from build_workbook import CHECKS, activity_groups, require, validate
from question_signals import signals
from source_check import claim_issues


def _text(kind, prompt, **context):
    return dict(kind=kind, prompt=prompt, **context)


def _task_items(location, task):
    yield location, task
    coach = task.get("coach", {})
    context = dict(original=task["prompt"], claimIds=task.get("claimIds", []))
    if "rephrase" in coach:
        yield location + ".coach.rephrase", _text("rephrase", coach["rephrase"], **context)
    for key in ("probe", "transfer"):
        if key in coach:
            yield location + ".coach." + key, _text(key, coach[key]["prompt"], **context)
    if "revisit" in task:
        yield location + ".revisit", _text("revisit", task["revisit"])
    if "rehearsal" in task:
        yield location + ".rehearsal.textPrompt", _text("spoken", task["rehearsal"]["textPrompt"])
    for i, document in enumerate(task.get("documents", [])):
        yield f"{location}.documents[{i}].question", _text(
            "document", document["question"], title=document["title"],
            caption=document["caption"], observation=task["lines"][i][0])


def lesson_items(lesson, prefix):
    for field in ("review", "advance"):
        if field in lesson:
            yield prefix + "." + field, _text("opening", lesson[field])
    for group, tasks in activity_groups(lesson):
        path = {"steps": "steps", "probes": "diagnostic.probes",
                "practice": "diagnostic.practice.steps", "challenge": "diagnostic.challenge.steps"}[group]
        for i, task in enumerate(tasks):
            yield from _task_items(f"{prefix}.{path}[{i}]", task)
    tutor = lesson.get("tutor")
    if isinstance(tutor, dict):
        if "verify" in tutor:
            yield prefix + ".tutor.verify", _text("verify", tutor["verify"])
        for i, skill in enumerate(tutor.get("skills", [])):
            yield f"{prefix}.tutor.skills[{i}].probe", _text("probe", skill["probe"])


def items(course):
    """Walk the question fields. Mock follow-ups and shorter plans reference existing steps."""
    yield "question", _text("orientation", course["question"])
    for i, goal in enumerate(course.get("objectives", [])):
        if "quickCheck" in goal:
            yield from _task_items(f"objectives[{i}].quickCheck", goal["quickCheck"])
        for j, task in enumerate(goal.get("recallChecks", [])):
            yield from _task_items(f"objectives[{i}].recallChecks[{j}]", task)
    for i, path in enumerate(course["paths"]):
        for j, lesson in enumerate(path["lessons"]):
            yield from lesson_items(lesson, f"paths[{i}].lessons[{j}]")
        if "followUp" in path:
            yield from _task_items(f"paths[{i}].followUp.task", path["followUp"]["task"])


def visible(value):
    return isinstance(value, str) and any(
        not c.isspace() and unicodedata.category(c) not in ("Cf", "Cc", "Cs") for c in value)


def check_display(location, task):
    """Only reject definite display problems. Preserve case, punctuation and code indentation."""
    require(visible(task["prompt"]), f"{location} needs a visible prompt")
    kind = task["kind"]
    fields = {"choice": ("choices", "feedback"), "answer": ("answers", "success", "retry", "hint"),
              "practice": ("criteria", "hint"), "reflect": ("rubric",)}
    for key in fields.get(kind, ()):
        values = task[key] if isinstance(task[key], list) else [task[key]]
        require(all(visible(value) for value in values), f"{location} needs visible {key}")


def findings(entries):
    """Report possible giveaways without including the questions or the key."""
    notes = []
    seen = {}
    positions = {}
    group, sequence = None, None
    linked = {}
    for location, task in entries:
        # Examples follow their objective or the immediately following run of
        # checks. Never combine mutually exclusive routes or different lessons.
        prefix, _, index = location.rpartition(".steps[")
        if group != prefix:
            group, sequence, linked = prefix, None, {}
        example = None
        if prefix and index.rstrip("]").isdigit():
            if task["kind"] not in CHECKS or "teaching" in task:
                sequence = None
            if "topic" in task:
                topic = task["topic"]
                passage = topic["example"]["text"]
                if "objectives" in topic:
                    linked.update(dict.fromkeys(topic["objectives"], passage))
                else:
                    sequence = passage
            elif task["kind"] in CHECKS and "teaching" not in task:
                example = linked.get(task.get("objectiveId"), sequence)
        for code, message in signals(task, earlier_example=example):
            notes.append((location, code, message))
        if task["kind"] not in CHECKS:
            continue
        # Mutually exclusive diagnostic variants and paths can reuse the same item.
        branch = location.split(".lessons[")[0]
        if ".diagnostic." in location:
            branch += "." + location.split(".diagnostic.")[1].split(".")[0]
        choices = task["choices"] if task["kind"] == "choice" else ()
        if choices:
            positions.setdefault(branch, []).append((location, task["correct"]))
        key = (branch, task["prompt"].strip(), task.get("code", ""), tuple(choices))
        if key in seen:
            notes.append((location, "repeat", f"Same task as {seen[key]}. Check for a fresh decision."))
        seen[key] = location
    for group in positions.values():
        if len(group) >= 4 and len({position for _, position in group}) == 1:
            notes.append((group[0][0], "position", "The same option position works throughout this set. "
                          "Check whether the order is giving away the key."))
    return notes


def teaching_gaps(course):
    """Flag runs of checks before instruction, without classifying intentional retrieval as an error."""
    for i, path in enumerate(course["paths"]):
        for j, unit in enumerate(path["lessons"]):
            if "mock" in unit:
                continue
            for group, steps in activity_groups(unit):
                if group == "probes":
                    continue
                checks = 0
                for task in steps:
                    if (task["kind"] == "trace" or task.get("teaching")
                            or task.get("coach", {}).get("reading")):
                        break
                    if task["kind"] in CHECKS:
                        checks += 1
                if checks >= 3:
                    location = f"paths[{i}].lessons[{j}].{group}"
                    yield (location, "teach-first", f"{checks} checks before any instruction. "
                           "If this is new material, add a short reading and a separate worked example. "
                           "Leave deliberate retrieval or assessment unaided.")


def show_advisories(notes):
    for location, code, message in notes:
        print(f"  {location} [{code}] {message}", file=sys.stderr)


def _reading_text(block):
    visible = {key: block[key] for key in ("method", "title", "explanation", "purpose") if key in block}
    if "sections" in block:
        visible["sections"] = [dict(title=s["title"], text=s["text"]) for s in block["sections"]]
    example = block["example"]
    visible["example"] = dict(title=example["title"], text=example["text"]) if isinstance(example, dict) else example
    return visible


def _view(task):
    # Deliberately select fields. Never copy the task, the solution, or a learner log.
    view = {k: task[k] for k in ("title", "prompt", "code", "field", "caption", "observation", "original")
            if isinstance(task.get(k), str)}
    if "coach" in task:
        view["availableHelp"] = {k: v for k, v in task["coach"].items()
                                 if k in ("reading", "prerequisite", "rephrase", "commitFirst")}
    if "teaching" in task:
        view["teaching"] = dict(options=[_reading_text(entry) for entry in task["teaching"]["options"]])
    if "topic" in task:
        view["topic"] = _reading_text(task["topic"])
    if task["kind"] == "choice":
        view["choices"] = list(task["choices"])
    if task["kind"] == "trace":
        view["observations"] = [row[0] for row in task["lines"]]
    return view


def worksheet(course):
    """A private, key-free first read. Bind even the unseen key, readings and prior examples."""
    canonical = json.dumps(course, sort_keys=True, allow_nan=False, separators=(",", ":"))
    blocked = claim_issues(course)
    rows = []
    for location, task in items(course):
        row = dict(id=location, kind=task["kind"], view=_view(task),
                   response="", reason="", decision="")
        if blocked.keys() & set(task.get("claimIds", [])):
            row["view"]["discussionOnly"] = True
            for key in ("availableHelp", "teaching", "topic"):
                row["view"].pop(key, None)
        elif task["kind"] == "choice":
            row["optionReasons"] = [""] * len(task["choices"])
        rows.append(row)
    context = {}
    for i, path in enumerate(course["paths"]):
        context[f"paths[{i}]"] = dict(name=path["name"], detail=path["detail"], goal=path["goal"])
        for j, lesson in enumerate(path["lessons"]):
            if "mock" in lesson:
                context[f"paths[{i}].lessons[{j}]"] = lesson["mock"]["brief"]
    sheet = dict(format=1, edition=hashlib.sha256(canonical.encode()).hexdigest(),
                 reviewer="", context=context, items=rows)
    choices = [row for row in rows if "optionReasons" in row]
    if len(choices) >= 3:
        sheet["shortcut"] = dict(rule="", picks={row["id"]: "" for row in choices}, finding="")
    return sheet


def _check_shortcut(choices, shortcut):
    """Score a reviewer's guess from wording alone. Never score this as learner work."""
    require(isinstance(shortcut, dict) and visible(shortcut.get("rule")) and
            visible(shortcut.get("finding")), "Record a possible shortcut and what happened when you tried it.")
    picks = shortcut.get("picks")
    require(isinstance(picks, dict) and picks.keys() == choices.keys(), "Check the full choice set.")
    hits = attempts = 0
    for location, task in choices.items():
        guess = picks[location]
        require(guess == "" or guess in task["choices"], f"{location} needs an exact shortcut guess or a blank.")
        if guess:
            attempts += 1
            hits += guess == task["choices"][task["correct"]]
    require(attempts, "Try a shortcut that selects at least one option.")
    if hits == attempts and attempts >= 3:
        require(visible(shortcut.get("justification")),
                "The shortcut worked on every guess. Revise the set or add shortcut.justification "
                "explaining why the underlying skill is still necessary.")
    return hits, attempts, len(choices)


def verify(course, review):
    """Verify coverage, freshness and key agreement. Meaning and independence need judgment."""
    from diagnostics import matches_answer
    expected = worksheet(course)
    require(isinstance(review, dict) and type(review.get("format")) is int and review["format"] == 1 and
            review.get("edition") == expected["edition"] and review.get("context") == expected["context"],
            "Question review missing or outdated. Make a fresh worksheet for this draft.")
    require(review.get("reviewer") in ("self", "fresh", "human"),
            "Identify the reviewer as self, fresh or human.")
    rows = review.get("items")
    require(isinstance(rows, list) and len(rows) == len(expected["items"]),
            "Review every item in the worksheet.")
    choices = {}
    for (location, task), blank, row in zip(items(course), expected["items"], rows):
        require(isinstance(row, dict) and all(row.get(k) == blank[k] for k in ("id", "kind", "view")),
                f"{location} is missing, reordered or changed. Recheck the draft.")
        require(visible(row.get("response")) and visible(row.get("reason")),
                f"{location} needs a response, a reason and a resolved decision before delivery.")
        if blank["view"].get("discussionOnly"):
            require(row.get("decision") == "ungraded", f"{location} has a blocked claim. Mark it ungraded.")
            continue
        require(row.get("decision") == "keep", f"{location} needs a resolved decision before delivery.")
        if task["kind"] == "choice":
            choices[location] = task
            require(row["response"] == task["choices"][task["correct"]],
                    f"{location} disagrees with the key. Check the question and each option.")
            reasons = row.get("optionReasons")
            require(isinstance(reasons, list) and len(reasons) == len(task["choices"]) and
                    all(visible(r) for r in reasons) and len({r.strip() for r in reasons}) == len(reasons),
                    f"{location} needs a distinct rationale for every choice.")
        if task["kind"] == "answer":
            require(matches_answer(task, row["response"]),
                    f"{location} disagrees with the accepted answers. Check for valid alternatives.")
    score = _check_shortcut(choices, review.get("shortcut")) if "shortcut" in expected else None
    return review["reviewer"], score


def _private(path):
    path = path.expanduser().absolute()
    require(path.name.endswith(".private.json") and not path.drive.startswith("\\\\") and
            ":" not in str(path.relative_to(path.anchor)), "Choose a local review file ending in .private.json.")
    # Match the project CLI's private path rules in a standalone skill install.
    for part in [*reversed(path.parents), path]:
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        require(not stat.S_ISLNK(info.st_mode) and
                not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                "Use a private file outside linked folders.")
        if part == path:
            require(stat.S_ISREG(info.st_mode), "Choose a regular review file.")
    return path


def check_build(course, review_path=None, *, quiet=False):
    """For new builds only. Keep review material out of the generated HTML."""
    reviewer, score = None, None
    if review_path is not None:
        review = json.loads(_private(review_path).read_text(encoding="utf-8-sig"))
        reviewer, score = verify(course, review)
    entries = list(items(course))
    notes = findings(entries)
    notes.extend(teaching_gaps(course))
    status = f"review recorded ({reviewer})" if reviewer else "automated checks only"
    if score:
        hits, attempts, total = score
        print(f"Shortcut matched {hits} of {attempts} guesses. No guess on {total - attempts}.", file=sys.stderr)
        if hits == attempts:
            notes.append(("set", "shortcut", "The shortcut worked on every guess. Check for a counterexample."))
    if not quiet or notes or reviewer:
        print(f"Questions: {len(entries)} prompts, {status}. Advisories: {len(notes)}.", file=sys.stderr)
    show_advisories(notes)


def add_arguments(parser):
    parser.add_argument("course", type=Path, help="Course JSON or trusted workbook HTML")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--worksheet", type=Path, help="New key-free .private.json review form")
    mode.add_argument("--review", type=Path, help="Check a completed .private.json review")


def run(args):
    from diagnostics import validate_answer_fields
    from revise_workbook import read_json_element
    require(args.course.suffix.lower() in (".json", ".html") and args.course.is_file(),
            "Choose a regular course JSON or workbook HTML file.")
    data = args.course.read_text(encoding="utf-8-sig")
    course = read_json_element(data, "data") if args.course.suffix.lower() == ".html" else json.loads(data)
    try:
        validate(course)
        validate_answer_fields(course)
        check_build(course, args.review)
        if args.worksheet is not None:
            payload = json.dumps(worksheet(course), ensure_ascii=False, indent=2) + "\n"
            fd = os.open(_private(args.worksheet), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
            print("Saved a private worksheet without keys. Check its contents before sharing.")
    except (TypeError, AttributeError, KeyError, IndexError, RecursionError):
        raise ValueError("Check the course and worksheet against the documented format.") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    try:
        run(parser.parse_args())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
