"""Spaced review from the active path's dated attempts. See assets/recall.js."""
from datetime import datetime, timedelta, timezone

from build_workbook import require
from diagnostics import practice_answered, resolved_steps
from knowledge_map import _validate_quick_attempt, attempt_outcome
from scheduling import study_budget


DAY = timedelta(days=1)
PRIORITY = ("retry", "revisit", "supported", "uncertain", "reported", "independent")


def _timestamp(value):
    """Only compare instants. Week names and dates without a zone are not evidence."""
    if not isinstance(value, str):
        return None
    try:
        t = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        if t.tzinfo and 1 < t.year < 9999:
            return t.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        pass
    return None


def _status(task, attempt, probe=False):
    if attempt.get("skipped") or attempt.get("ungraded"):
        return None
    result = attempt_outcome("probe" if probe else "check", task, attempt)
    if not result:
        return None
    if result["status"] == "reported":
        flags = attempt.get("criteria", [])
        if (attempt.get("hint") or attempt.get("confidence") in ("unsure", "guessing")
                or ("caseUpdate" in task and not practice_answered(task, attempt))
                or len(flags) != len(task["criteria"]) or not all(flags)):
            return "revisit"
    return result["status"]


def _observe(previous, status, lesson, finished, delayed):
    # A later exercise in the same lesson must not erase a missed cold attempt.
    # Ordinary practice cannot lengthen the interval. Avoid back-to-back retests.
    days = 1
    due = finished + DAY
    if status == "independent":
        if delayed:
            days = min(30, previous["intervalDays"] * 2)
            due = finished + days * DAY
        elif previous:
            days = previous["intervalDays"]
            due = max(due, previous["dueAt"])
            status = previous["status"]
            lesson = previous["lesson"]
        else:
            days, due = 2, finished + 2 * DAY
    elif status == "reported":
        days, due = 2, finished + 2 * DAY
    return dict(lesson=lesson, status=status, intervalDays=days, dueAt=due)


def _opening(entry, unit, goals, items, used):
    choice = entry["recallOpening"]
    require(isinstance(choice, dict) and set(choice) == {"objectiveId", "check"}
            and not {"profileOpening", "mapOpening", "neutralOpening"}.intersection(entry),
            "Use just one valid lesson opening")
    key, number = choice["objectiveId"], choice["check"]
    started = _timestamp(entry.get("started"))
    require(isinstance(key, str) and key in items and started
            and started >= items[key].get("pausedUntil", items[key]["dueAt"])
            and type(number) is int and 1 <= number <= len(goals[key]["recallChecks"])
            and (key, number) not in used, "Use a fresh, due recall check")
    if entry.get("finished"):
        finished = _timestamp(entry["finished"])
        require(finished and finished >= started, "Recall cannot finish before it starts")
    task = goals[key]["recallChecks"][number - 1]
    require(task["minutes"] <= unit.get("openingMinutes", 0), "Keep recall within the opening")
    _validate_quick_attempt(task, entry["attempts"][0], entry["unlocked"] or entry["finished"])
    used.add((key, number))
    return key, task


def timeline(goals, path, log):
    """Replay each dated record, validating frozen checks against the history then available."""
    items, used = {}, set()
    for i, (unit, entry) in enumerate(zip(path["lessons"], log)):
        if entry is None:
            break
        recall = _opening(entry, unit, goals, items, used) if "recallOpening" in entry else None
        finished = _timestamp(entry.get("finished"))
        if not finished:
            continue
        outcomes = {}

        def record(task, attempt, key=None, probe=False):
            key = key or task.get("objectiveId")
            if key in goals:
                status = _status(task, attempt, probe)
                if status:
                    outcomes[key] = status

        for j, attempt in enumerate(entry.get("diagnostic", {}).get("attempts", [])):
            record(unit["diagnostic"]["probes"][j], attempt, probe=True)
        gap = entry.get("mapOpening", {})
        if gap.get("quickCheck") and gap["objectiveId"] in goals:
            key = gap["objectiveId"]
            record(goals[key]["quickCheck"], entry["attempts"][0], key)
        for j, task in enumerate(resolved_steps(unit, entry), int(i > 0)):
            record(task, entry["attempts"][j])
        if recall:
            key, task = recall
            outcomes.pop(key, None)
            if entry["attempts"][0].get("skipped"):
                # Leave the original due date intact. Do not ask again immediately.
                items[key]["pausedUntil"] = finished + DAY
            else:
                record(task, entry["attempts"][0], key)
        for key, status in outcomes.items():
            delayed = bool(recall and key == recall[0])
            items[key] = _observe(items.get(key), status, i + 1, finished, delayed)
    return items, used


def spaced_review(goals, path, state, report, now=None):
    instant = _timestamp(now) if now is not None else datetime.now(timezone.utc)
    require(instant is not None, "Use a timestamp with a time zone")
    log = state["log"]
    items, used = timeline(goals, path, log)
    view = dict(items=[], next=None, reason="waiting")
    available = {}
    for key, goal in goals.items():
        if key not in items:
            continue
        checks = goal["recallChecks"]
        available[key] = [j for j in range(1, len(checks) + 1) if (key, j) not in used]
        item = items[key].copy()
        paused = item.pop("pausedUntil", None)
        if paused and instant < paused:
            item["pausedUntil"] = paused.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        due = item["dueAt"]
        view["items"].append(dict(item, objectiveId=key, due=due <= instant,
                                  dueAt=due.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                                  remainingChecks=len(available[key])))

    index = next((i for i, r in enumerate(log) if not r or not r.get("finished")), len(log))
    if index == len(log):
        return dict(view, reason="complete")
    if log[index]:
        return dict(view, reason="active")
    due = [item for item in view["items"] if item["due"] and "pausedUntil" not in item]
    if not due:
        if any("pausedUntil" in item for item in view["items"]):
            view["reason"] = "paused"
        return view
    coach = path["lessons"][index - 1].get("tutor", {})
    if (report.get("openingCorrection") or report["knowledgeMap"]["recommendation"]
            or coach.get("correction") or coach.get("prerequisite")):
        return dict(view, reason="priority")
    budget = report.get("schedule") or study_budget(path, state, report["minutes"])
    if budget["shortfall"]:
        return dict(view, reason="budget")
    if "schedule" in report:
        slot = budget["slots"][index + 1 - budget["fromLesson"]]
        if budget["windows"][slot]["shortfall"]:
            return dict(view, reason="budget")

    minutes = path["lessons"][index]["openingMinutes"]
    # A failed delayed check takes precedence over an ordinary reminder. Due
    # dates still determine eligibility, and history never changes a started lesson.
    results = {item["objectiveId"]: item for item in report["retention"]["items"]}
    due.sort(key=lambda item: (results.get(item["objectiveId"], {}).get("action") != "rebuild",
                               item["dueAt"], PRIORITY.index(item["status"])))
    view["reason"] = "exhausted"
    for item in due:
        key = item["objectiveId"]
        tasks = goals[key]["recallChecks"]
        result = results.get(key, {})
        action = result.get("action")
        focus = {"rebuild": "foundation", "transfer": "transfer"}.get(action)
        # Only paired banks ask for a planned comparison. Reserve the changed
        # case for a real gap from practice, even after an ordinary warm-up.
        paired = {"recall", "transfer"} <= {task.get("reviewFocus") for task in tasks}
        if paired:
            last = _timestamp(result.get("lastPracticeAt"))
            recover = action == "rebuild" or item["status"] not in ("independent", "reported")
            if not last or instant - last < 3 * DAY:
                original = available[key]
                available[key] = [n for n in original if tasks[n - 1].get("reviewFocus") != "transfer"]
                if original and not available[key] and view["reason"] == "exhausted":
                    view["reason"] = "deferred"
                focus = "recall"
            else:
                focus = "recall" if action == "explain" else "transfer"
            if recover:
                # Prefer any simpler task, but do not retire the only remaining
                # opportunity to retry once the actual gap is long enough.
                focus = "foundation"
                available[key].sort(key=lambda n: tasks[n - 1].get("reviewFocus") == "transfer")
        elif action == "explain":
            last = next(c for c in reversed(result["checks"]) if c["gapDays"] and c["outcome"] != "skipped")
            focus = "transfer" if last["gapDays"] >= 7 else None
        if focus:
            available[key].sort(key=lambda n: tasks[n - 1].get("reviewFocus") != focus)
        for number in available[key]:
            if tasks[number - 1]["minutes"] <= minutes:
                return dict(view, next=dict(objectiveId=key, check=number), reason="ready")
            view["reason"] = "tooShort"
    return view
