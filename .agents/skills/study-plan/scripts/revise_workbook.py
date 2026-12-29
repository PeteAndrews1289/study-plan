"""Inspect an exported progress copy, or substitute an unstarted lesson in a new copy.

Only JSON data is read. The source page and embedded Python examples are never run.
"""
import argparse
import json
import uuid
from pathlib import Path

from build_workbook import render, require, validate


def read_json_element(page, key):
    start = f'<script id="{key}" type="application/json">'
    require(page.count(start) == 1, f"Missing or duplicate {key} data")
    value, end, _ = page.split(start, 1)[1].partition("</script>")
    require(end, f"Incomplete {key} data")
    return json.loads(value)


def read_saved(page):
    course = read_json_element(page, "data")
    validate(course)
    progress = read_json_element(page, "progress")
    require(isinstance(progress, dict) and progress.get("format") == 2,
            "Use Save a copy with progress in the workbook before sharing it")
    require(progress["id"] == course["id"] and progress["version"] == course.get("version", 1),
            "The progress belongs to a different course or edition")
    require(type(progress["active"]) is int and 0 <= progress["active"] < len(course["paths"])
            and len(progress["paths"]) == len(course["paths"]), "Inconsistent course paths")
    for path, state in zip(course["paths"], progress["paths"]):
        require(len(state["log"]) == len(path["lessons"]) and type(state["week"]) is int
                and 0 <= state["week"] < len(path["groups"]), "Inconsistent lesson history")
        for i, entry in enumerate(state["log"]):
            if entry is None:
                continue
            require(i == 0 or (state["log"][i-1] or {}).get("finished"),
                    "Lesson sequence is inconsistent")
            expected = len(path["lessons"][i]["steps"]) + int(i != 0)
            require(len(entry["attempts"]) == expected and
                    0 <= entry["step"] <= entry["unlocked"] < expected,
                    "Lesson record has the wrong number of steps")
            for attempt in entry["attempts"]:
                require(isinstance(attempt["tries"], list) and isinstance(attempt["criteria"], list),
                        "Unexpected attempt data")
    return course, progress


def report(course, progress):
    active = progress["active"]
    path = course["paths"][active]
    log = progress["paths"][active]["log"]
    sessions = [row for group in path["groups"] for row in group["sessions"]]
    history = []
    for i, record in enumerate(log):
        if record is None:
            continue
        evidence = []
        for j, task in enumerate(path["lessons"][i]["steps"]):
            if task["kind"] not in ("answer", "choice", "practice"):
                continue
            attempt = record["attempts"][j + int(i != 0)]
            responses = attempt["tries"]
            if task["kind"] == "choice":
                responses = [task["choices"][n] for n in responses]
            item = dict(task=task["title"], kind=task["kind"], attempts=responses,
                        hint=attempt["hint"], solution=attempt["shown"], checked=attempt["ok"])
            if task["kind"] == "practice":
                flags = attempt["criteria"]
                item["self_assessed"] = [
                    [name, bool(k < len(flags) and flags[k])] for k, name in enumerate(task["criteria"])
                ]
            evidence.append(item)
        history.append(dict(number=i+1, session=sessions[i], actual=record["actual"],
                            finished=record["finished"], checks=evidence,
                            reflection=record["notes"], self_rating=record["self"]))
    return dict(course=course["title"], goal=path["goal"], minutes=course["limit"],
                history=history, upcoming=[dict(number=i+1, session=sessions[i])
                                           for i, entry in enumerate(log) if entry is None])


def revise(page, change):
    course, progress = read_saved(page)
    active = progress["active"]
    path = course["paths"][active]
    number = change["number"]
    require(type(number) is int and 1 <= number <= len(path["lessons"]),
            "Specify an existing lesson number starting at 1")
    i = number - 1
    require(progress["paths"][active]["log"][i] is None,
            "Keep work already started. Choose an untouched lesson")
    path["lessons"][i] = dict(change["lesson"], revised=True)
    slots = [row for group in path["groups"] for row in group["sessions"]]
    if "summary" in change:
        summary = change["summary"]
        require(isinstance(summary, list) and len(summary) == 3, "Supply title, activity and check")
        slots[i][3:] = summary
    # A new edition uses a separate local save key. The original file is untouched.
    course["version"] = progress["version"] = progress["version"] + 1
    progress.update(copy=uuid.uuid4().hex, revision=0)
    # The fresh template and JSON escaping prevent copying markup or scripts from a supplied page.
    base = render(course)
    marker = '<script id="progress" type="application/json">'
    payload = json.dumps(progress, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return base.replace(marker + "null</script>", marker + payload + "</script>", 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--change", type=Path, help="Lesson replacement JSON")
    parser.add_argument("--output", type=Path, help="New .private.html file")
    args = parser.parse_args()
    try:
        page = args.workbook.read_text(encoding="utf-8-sig")
        if not args.change and not args.output:
            print(json.dumps(report(*read_saved(page)), indent=2, ensure_ascii=True))
            return
        require(args.change and args.output and args.output.name.endswith(".private.html"),
                "Supply --change and a new --output ending in .private.html")
        revised = revise(page, json.loads(args.change.read_text(encoding="utf-8-sig")))
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(revised)
    except (ValueError, KeyError, OSError, TypeError, AttributeError, IndexError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
