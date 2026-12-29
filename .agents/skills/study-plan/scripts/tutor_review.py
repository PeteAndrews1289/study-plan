"""Read the current learner's evidence and apply a tutor-authored response locally.

The process never calls a model. The host skill reads the report, teaches the
learner and supplies the new content. No browser session or API key is needed.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from build_workbook import require, strings, render
from revise_workbook import read_saved, read_json_element, report
from tutor_server import atomic_write, book_lock


def read_book(page):
    require(read_json_element(page, "progress") is not None,
            "No activity saved. Open the connected workbook and finish a lesson first.")
    return read_saved(page)


def evidence(course, progress):
    active = progress["active"]
    state = progress["paths"][active]
    path = course["paths"][active]
    history = report(course, progress)
    rows = [row for g in path["groups"] for row in g["sessions"]]
    latest = None
    skills = {}
    used = 0
    for record in history["history"]:
        number = record["number"]
        unit = path["lessons"][number - 1]
        entry = state["log"][number - 1]
        record["learner"] = {k: entry[k] for k in ("work", "question", "pace") if entry.get(k)}
        if "beforeRubric" in entry:
            record["firstExplanation"] = entry["beforeRubric"]
        assessed = [j for j, task in enumerate(unit["steps"])
                    if task["kind"] in ("answer", "choice", "practice")]
        for check, j in zip(record["checks"], assessed):
            attempt = entry["attempts"][j + int(number > 1)]
            if check["kind"] == "practice":
                check["response"] = attempt.get("response", "")
                if "beforeCriteria" in attempt:
                    check["beforeCriteria"] = attempt["beforeCriteria"]
            if "hintAfter" in attempt:
                check["attemptsBeforeHint"] = attempt["hintAfter"]
            if unit["steps"][j].get("skill"):
                check["skill"] = unit["steps"][j]["skill"]
        if unit.get("tutor"):
            record["review"] = unit["tutor"]
            for item in unit["tutor"].get("skills", []):
                skills[item["skill"].casefold()] = dict(item, lesson=number)
        if record["finished"]:
            latest = number
            used += record["actual"] if record["actual"] is not None else record["session"][2]
    history.update(profile=state.get("profile", {}), skills=list(skills.values()),
                   facts=course["facts"], subject=course.get("subject"), project=path["name"],
                   request=course["request"], scope=path["omit"],
                   number=latest, minutesRemaining=max(0, course["limit"] - used))
    if course.get("sources"):
        history.update(sources=course["sources"], sourceNote=course.get("sourceNote", ""))
    if latest is not None:
        history["submittedLesson"] = path["lessons"][latest-1]
        if latest < len(rows) and state["log"][latest] is None:
            tail = sum(r[2] for r in rows[latest+1:])
            window = state["log"][latest-1].get("nextMinutes", rows[latest][2])
            require(type(window) is int and 3 <= window <= rows[latest][1],
                    "Check the requested next lesson duration")
            room = min(window, rows[latest][2], max(0, history["minutesRemaining"] - tail))
            history["availableNextMinutes"] = room
            if room >= 3:  # Opening, practice and reflection each need at least a minute.
                history["nextLesson"] = path["lessons"][latest]
            else:
                history["replan"] = "Too little time remains for this slot after reserving later sessions."
    # Exclude routine navigation and status updates. Any learner edits invalidate a draft.
    relevant = [course, active, state["log"], state.get("profile", {})]
    data = json.dumps(relevant, sort_keys=True, ensure_ascii=True).encode()
    history["basis"] = hashlib.sha256(data).hexdigest()
    return history


def revised_page(page, response):
    course, progress = read_book(page)
    info = evidence(course, progress)
    number = info["number"]
    require(number is not None, "Wait for a completed lesson")
    require(response.get("basis") == info["basis"],
            "Work or course has changed since inspection. Read the current evidence again")
    require(type(response.get("number")) is int and response["number"] == number,
            "Review the latest completed lesson")
    mode = response.get("mode")
    require(mode in ("review", "advance"), "Use review or advance for the next opening")
    feedback = response["feedback"]
    strings(feedback, "observed focus plan verify")
    require(set(feedback) == {"observed", "focus", "plan", "verify"}, "Unexpected feedback key")
    path = course["paths"][progress["active"]]
    require(not path["lessons"][number-1].get("tutor"), "This lesson was already reviewed")
    if "skills" in response:
        items = response["skills"]
        require(isinstance(items, list) and 1 <= len(items) <= 3, "Choose 1 to 3 skill observations")
        seen = set()
        for item in items:
            strings(item, "skill status evidence probe")
            key = item["skill"].casefold()
            require(key not in seen, "Record a skill once per review")
            seen.add(key)
            require(item["status"] in ("independent", "supported", "reported", "unknown"),
                    "Choose an evidence status for each skill")
    change = response.get("next")
    if "nextLesson" in info:
        require(isinstance(change, dict), "Provide the full next lesson and a summary")
        replacement = deepcopy(change["lesson"])
        require("tutor" not in replacement, "Do not pre-grade a future lesson")
        if info["nextLesson"].get("readings"):
            assigned = info["nextLesson"]["readings"]
            replacement.setdefault("readings", assigned)
            require(set(assigned) <= set(replacement["readings"]), "Keep assigned sources for the next lesson")
        summary = change["summary"]
        require(isinstance(summary, list) and len(summary) == 3,
                "Supply a short title, activity and success check")
        rows = [row for g in path["groups"] for row in g["sessions"]]
        row = rows[number]
        # If previous logged work consumed slack, explicitly reclaim time in this slot.
        tail = sum(r[2] for r in rows[number+1:])
        minutes = change.get("minutes", row[2])
        require(type(minutes) is int and 0 < minutes <= row[1] and minutes <= row[2]
                and minutes <= info["availableNextMinutes"],
                "Keep or shorten the planned duration without exceeding this window")
        require(minutes + tail <= info["minutesRemaining"],
                "The old plan no longer fits. Replan remaining sessions before applying")
        row[2:] = [minutes] + summary
        replacement["revised"] = True
        path["lessons"][number] = replacement
    else:
        require(change is None, "No unstarted immediate next lesson. Return feedback only")
    path["lessons"][number-1]["tutor"] = dict(feedback, mode=mode, adapted=bool(change))
    if "skills" in response:
        path["lessons"][number-1]["tutor"]["skills"] = response["skills"]
    course["version"] = progress["version"] = progress["version"] + 1
    progress["revision"] += 1
    if not any(r and not r["finished"] for r in progress["paths"][progress["active"]]["log"]):
        progress.update(page="result", current=number-1)
    marker = '<script id="progress" type="application/json">'
    data = json.dumps(progress, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    updated = render(course).replace(marker + "null</script>", marker + data + "</script>", 1)
    read_saved(updated)
    return updated


def apply(book, response):
    require(book.name.endswith(".private.html") and not book.is_symlink(), "Apply only to a private workbook")
    with book_lock(book):
        updated = revised_page(book.read_text(encoding="utf-8-sig"), response)
        atomic_write(book, updated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path, help="Local learner workbook ending in .private.html")
    parser.add_argument("--apply", type=Path, help="Private tutor response JSON, applied in place")
    args = parser.parse_args()
    try:
        if args.apply:
            apply(args.book, json.loads(args.apply.read_text(encoding="utf-8-sig")))
            print("Tutor review saved. The connected workbook can now refresh.")
        else:
            course, progress = read_book(args.book.read_text(encoding="utf-8-sig"))
            print(json.dumps(evidence(course, progress), ensure_ascii=True, indent=2))
    except (OSError, ValueError, KeyError, AttributeError, TypeError, IndexError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
