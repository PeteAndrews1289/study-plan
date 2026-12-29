"""Render a local, single-file study workbook. No server or third-party modules."""

import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def require(test, message):
    if not test:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def strings(obj, keys, optional=""):
    require(isinstance(obj, dict), "Expected an object")
    for key in keys.split():
        require(text(obj.get(key)), f"Expected text for {key}")
    for key in optional.split():
        if key in obj:
            require(text(obj[key]), f"Expected text for {key}")


def array(obj, key, *, of_text=False):
    items = obj.get(key)
    require(isinstance(items, list) and items, f"Expected a nonempty array for {key}")
    if of_text:
        require(all(text(item) for item in items), f"Expected text entries for {key}")
    return items


def text_rows(obj, key, size):
    for row in array(obj, key):
        require(isinstance(row, list) and len(row) == size and all(text(x) for x in row),
                f"Each row of {key} needs {size} text entries")


def positive(value):
    return type(value) is int and value > 0


def identifier(value):
    require(text(value) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value),
            "Use a stable id made of lowercase letters, digits and single hyphens")
    return value


def validate_step(step):
    strings(step, "kind label title prompt", "skill code revisit")
    require(positive(step.get("minutes")), "Step minutes must be a positive integer")
    kind = step["kind"]
    if kind == "choice":
        choices = array(step, "choices", of_text=True)
        feedback = array(step, "feedback", of_text=True)
        answer = step.get("correct")
        require(len(choices) == len(feedback) >= 2 and type(answer) is int
                and 0 <= answer < len(choices), "Check choice count, feedback and correct index")
    elif kind == "trace":
        text_rows(step, "lines", 3)
    elif kind == "answer":
        strings(step, "hint success retry", "field")
        array(step, "answers", of_text=True)
        if "errors" in step:
            text_rows(step, "errors", 2)
    elif kind == "practice":
        strings(step, "hint")
        array(step, "criteria", of_text=True)
    elif kind == "reflect":
        strings(step, "rubric")
    else:
        raise ValueError(f"Unknown activity {kind}")


def validate_lesson(lesson, number, planned):
    require(isinstance(lesson, dict), "Expected a lesson object")
    if "source" in lesson or "run" in lesson:
        strings(lesson, "source run")
    opening = lesson.get("openingMinutes", 0)
    if number == 1:
        require(type(opening) is int and opening == 0, "The first lesson starts with its steps")
    else:
        require(positive(opening), "Include positive openingMinutes for the adaptive start")
        strings(lesson, "review advance")
    steps = array(lesson, "steps")
    for i, step in enumerate(steps, 1):
        try:
            validate_step(step)
            require(step["kind"] != "reflect" or i == len(steps),
                    "Only the final step may be a reflection")
        except ValueError as exc:
            raise ValueError(f"Step {i} — {exc}") from exc
    used = opening + sum(step["minutes"] for step in steps)
    require(used == planned, f"Opening and steps use {used} minutes, expected {planned}")
    require(steps[-1]["kind"] == "reflect", "End each lesson with a reflection")
    require(any(step["kind"] in ("choice", "answer", "practice") for step in steps),
            "Include a choice, written answer or practical task before reflection")


def validate_path(path, limit):
    strings(path, "name detail goal omit")
    slots = []
    for group in array(path, "groups"):
        strings(group, "title label")
        for row in array(group, "sessions"):
            require(isinstance(row, list) and len(row) == 6, "Each session needs six entries")
            when, cap, minutes, name, activity, test = row
            require(all(text(x) for x in (when, name, activity, test)),
                    "A session needs a label, name, activity and check")
            require(positive(minutes) and positive(cap) and minutes <= cap,
                    f"Check the duration of {name}")
            slots.append(minutes)
    require(sum(slots) <= limit, f"Planned {sum(slots)} minutes exceeds the {limit} minute limit")
    lessons = array(path, "lessons")
    require(len(lessons) == len(slots), f"Expected {len(slots)} lessons, got {len(lessons)}")
    for i, (lesson, minutes) in enumerate(zip(lessons, slots), 1):
        try:
            validate_lesson(lesson, i, minutes)
        except ValueError as exc:
            raise ValueError(f"Lesson {i} — {exc}") from exc


def validate(course):
    strings(course, "title request question rhythm", "subject lessonNote")
    identifier(course.get("id"))
    require(positive(course.get("version", 1)), "Version must be a positive integer")
    require(positive(course.get("limit")), "Specify a positive total minute limit")
    array(course, "facts", of_text=True)
    if "context" in course:
        array(course, "context", of_text=True)
    references = set()
    if "sourceNote" in course:
        strings(course, "sourceNote")
    if "sources" in course:
        for item in array(course, "sources"):
            strings(item, "id title issuer section url scope")
            key = identifier(item["id"])
            require(key not in references, "Duplicate source id")
            references.add(key)
            url = urlsplit(item["url"])
            require(url.scheme == "https" and url.hostname and url.username is None
                    and not any(c.isspace() or c == "\\" for c in item["url"]),
                    "Use a direct HTTPS source URL without credentials")
    ids = set()
    for index, path in enumerate(array(course, "paths")):
        try:
            require(isinstance(path, dict), "Expected a path object")
            path_id = identifier(path.get("id", str(index)))
            require(path_id not in ids, f"Duplicate path id {path_id}")
            ids.add(path_id)
            validate_path(path, course["limit"])
            for lesson in path["lessons"]:
                if "readings" in lesson:
                    assigned = array(lesson, "readings", of_text=True)
                    require(len(assigned) == len(set(assigned)) and set(assigned) <= references,
                            "Lesson readings must refer to distinct known source IDs")
        except ValueError as exc:
            raise ValueError(f"Path {index + 1} — {exc}") from exc


def render(course):
    validate(course)
    template = Path(__file__).resolve().parents[1] / "assets" / "workbook.html"
    data = json.dumps(course, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Keep authored strings inside the JSON script element, including literal HTML.
    return template.read_text(encoding="utf-8").replace("__COURSE_DATA__", data.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path, help="Lesson JSON")
    parser.add_argument("output", type=Path, help="New HTML file")
    args = parser.parse_args()
    try:
        page = render(json.loads(args.course.read_text(encoding="utf-8-sig")))
        require(args.output.suffix.lower() == ".html", "Use an .html output path")
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(page)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
