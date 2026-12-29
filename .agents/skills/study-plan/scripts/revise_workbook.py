"""Inspect an exported progress copy, or substitute an unstarted lesson in a new copy.

Only JSON data is read. The source page and embedded Python examples are never run.
"""
import argparse
import json
import uuid
from pathlib import Path

from build_workbook import CHECKS, render, require, required_checks, validate
from diagnostics import matches_answer, resolved_steps, validate_diagnostic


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
            unit = path["lessons"][i]
            validate_diagnostic(unit, entry)
            expected = len(resolved_steps(unit, entry)) + int(i != 0)
            require(len(entry["attempts"]) == expected and
                    0 <= entry["step"] <= entry["unlocked"] < expected,
                    "Lesson record has the wrong number of steps")
            for attempt in entry["attempts"]:
                require(isinstance(attempt["tries"], list) and isinstance(attempt["criteria"], list),
                        "Unexpected attempt data")
    return course, progress


def diagnostic_evidence(unit, record):
    diagnostic = unit["diagnostic"]
    state = record["diagnostic"]
    route = state["route"]
    reason = None
    if route:
        reason = diagnostic["guidedReason"] if route == "guided" else diagnostic[route]["reason"]
    probes = []
    for task, attempt in zip(diagnostic["probes"], state["attempts"]):
        result = attempt["result"]
        item = dict(task=task, objectiveId=task["objectiveId"], result=result,
                    hint=attempt["hint"], confidence=attempt["confidence"], status="unknown")
        if result not in (None, "new", "skip"):
            value = attempt["input"]
            item["response"] = task["choices"][int(value)] if task["kind"] == "choice" else value
            if task["kind"] == "practice":
                item["self_assessed"] = [list(pair) for pair in zip(task["criteria"], attempt["criteria"])]
                item["status"] = "reported"
            elif result == "correct":
                if attempt["hint"]:
                    item["status"] = "supported"
                elif attempt["confidence"] not in ("guessing", "unsure"):
                    item["status"] = "independent"
        probes.append(item)
    return dict(route=route, reason=reason, probes=probes)


def check_status(task, attempt):
    if not attempt["ok"] or attempt["shown"]:
        return "unknown"
    if task["kind"] == "practice":
        return "reported"
    tries = attempt["tries"]
    if not tries:
        return "unknown"
    value = str(tries[-1]) if task["kind"] == "choice" else tries[-1]
    if not matches_answer(task, value):
        return "unknown"
    return "supported" if attempt["hint"] or len(tries) > 1 else "independent"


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
        unit = path["lessons"][i]
        steps = resolved_steps(unit, record)
        if record.get("diagnostic") and not record["diagnostic"]["route"]:
            steps = []  # No variant has been selected or attempted yet.
        for j, task in enumerate(steps):
            if task["kind"] not in CHECKS:
                continue
            attempt = record["attempts"][j + int(i != 0)]
            responses = attempt["tries"]
            if task["kind"] == "choice":
                responses = [task["choices"][n] for n in responses]
            item = dict(task=task["title"], kind=task["kind"], attempts=responses,
                        hint=attempt["hint"], solution=attempt["shown"], checked=attempt["ok"])
            if "objectiveId" in task:
                item.update(objectiveId=task["objectiveId"], prompt=task["prompt"],
                            status=check_status(task, attempt))
            if "hintAfter" in attempt:
                item["attemptsBeforeHint"] = attempt["hintAfter"]
            if task.get("skill"):
                item["skill"] = task["skill"]
            if task["kind"] == "practice":
                item["response"] = attempt.get("response", "")
                if "beforeCriteria" in attempt:
                    item["beforeCriteria"] = attempt["beforeCriteria"]
                flags = attempt["criteria"]
                item["self_assessed"] = [
                    [name, bool(k < len(flags) and flags[k])] for k, name in enumerate(task["criteria"])
                ]
            evidence.append(item)
        lesson = dict(number=i+1, session=sessions[i], actual=record["actual"],
                      finished=record["finished"], checks=evidence,
                      reflection=record["notes"], self_rating=record["self"])
        if "diagnostic" in record:
            lesson["diagnostic"] = diagnostic_evidence(unit, record)
        history.append(lesson)
    result = dict(course=course["title"], goal=path["goal"], minutes=course["limit"],
                  history=history, upcoming=[dict(number=i+1, session=sessions[i])
                                             for i, entry in enumerate(log) if entry is None])
    if "objectives" in course:
        result["objectives"] = course["objectives"]
    return result


def guard_replacement(original, replacement):
    """Protect the scheduled targets in both offline and connected revisions."""
    require(isinstance(replacement, dict) and "tutor" not in replacement,
            "Do not pre-grade a future lesson")
    if original.get("readings"):
        replacement.setdefault("readings", original["readings"])
    required = required_checks(original)
    if required:
        require(replacement.get("diagnostic") == original.get("diagnostic"),
                "Keep the original diagnostic and its alternatives")
        require(replacement.get("readings") == original.get("readings"),
                "Keep the assigned sources for the next lesson")
        require(required <= required_checks(replacement),
                "Keep every required objectiveId and evidence type in the replacement lesson")
    elif original.get("readings"):
        require(set(original["readings"]) <= set(replacement["readings"]),
                "Keep assigned sources for the next lesson")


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
    replacement = dict(change["lesson"], revised=True)
    guard_replacement(path["lessons"][i], replacement)
    path["lessons"][i] = replacement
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
