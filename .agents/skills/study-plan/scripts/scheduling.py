"""Project learner-approved lesson variants and book them within study windows."""
from copy import deepcopy

from build_workbook import iso_day, require
from course_memory import _line


def _deferrals(path, state):
    """Map one-based lesson numbers to saved minutes, never trusting stored totals."""
    savings = {}
    if "scope" in state:
        scope = state["scope"]
        require(isinstance(scope, dict) and set(scope) == {"version", "deferred"}
                and type(scope["version"]) is int and scope["version"] == 1
                and isinstance(scope["deferred"], list), "Invalid lesson scope")
        previous = 0
        for number in scope["deferred"]:
            require(type(number) is int and previous < number <= len(path["lessons"]),
                    "List distinct deferred lessons in course order")
            unit = path["lessons"][number - 1]
            require("flex" in unit, "This lesson has no shorter option")
            savings[number] = sum(unit["steps"][i - 1]["minutes"] for i in unit["flex"]["steps"])
            previous = number
    for number, record in enumerate(state.get("log", []), 1):
        if record is not None:
            require(isinstance(record, dict) and record.get("shortened", False) is (number in savings),
                    "Keep the original scope of every started lesson")
    return savings


def effective_path(path, state):
    """Project the authored path for this learner. Leave the original available for restoration."""
    savings = _deferrals(path, state)
    if not savings:
        return path
    result = deepcopy(path)
    rows = _rows(result)
    for number, minutes in savings.items():
        unit = result["lessons"][number - 1]
        flex = unit.pop("flex")
        omit = set(flex["steps"])
        unit["steps"] = [step for i, step in enumerate(unit["steps"], 1) if i not in omit]
        row = rows[number - 1]
        row[2] -= minutes
        row[4] = flex["activity"]
    return result


def scope_report(path, state):
    """Describe tradeoffs to the reviewer without revealing unused exercises."""
    savings = _deferrals(path, state)
    deferred = []
    for number, unit in enumerate(path["lessons"], 1):
        if number in savings:
            deferred.append(dict(number=number, minutesSaved=savings[number], tradeoff=unit["flex"]["tradeoff"]))
        elif "deferredActivity" in unit:
            # The replacement already uses the shorter duration. Keep the tradeoff as history.
            item = unit["deferredActivity"]
            deferred.append(dict(number=number, minutesSaved=item["minutesSaved"], tradeoff=item["tradeoff"]))
    return dict(deferred=deferred)


def _calendar_date(value, field):
    require(iso_day(value, field) >= "1000-01-01", f"Use a year from 1000 to 9999 for {field}")


def _validate_windows(windows, path, deadline=None):
    maximum = max(100, len(path["lessons"]))
    cap = path.get("maxWindowMinutes", 1440)
    require(isinstance(windows, list) and 1 <= len(windows) <= maximum,
            f"Use 1 to {maximum} study windows")
    if deadline is not None:
        _calendar_date(deadline, "the study deadline")
    labels = set()
    previous = ""
    for window in windows:
        require(isinstance(window, dict) and set(window) - {"date"} == {"label", "minutes"}
                and _line(window["label"], 80) and window["label"] not in labels,
                "Give each study window a distinct short label")
        labels.add(window["label"])
        require(type(window["minutes"]) is int and 0 <= window["minutes"] <= cap,
                f"Use whole minutes from 0 to {cap} for each study window")
        if "date" in window:
            require(deadline is not None, "A dated study window needs a deadline")
            _calendar_date(window["date"], "the study window")
            require(previous <= window["date"] <= deadline,
                    "Keep study windows in date order on or before the deadline")
            previous = window["date"]
        else:
            require(deadline is None or not window["minutes"], "Date each available study window")


def _rows(path):
    return [row for group in path["groups"] for row in group["sessions"]]


def _logged(record):
    actual = record.get("actual")
    require(actual is None or type(actual) is int and 0 <= actual <= 1440,
            "Use whole logged minutes from 0 to 1440")
    return actual


def _charges(path, state):
    """Count each lesson once, including time spent before the current schedule."""
    rows = _rows(path)
    require(len(rows) == len(state["log"]), "Inconsistent lesson history")
    charges = []
    for row, record in zip(rows, state["log"]):
        planned = row[2]
        if record is None:
            charges.append(("needed", planned))
            continue
        actual = _logged(record)
        if actual is None:
            actual = planned
        if record.get("finished"):
            charges.append(("used", actual))
        else:
            charges.append(("reserved", max(planned, actual)))
    # A separately agreed return has no lesson number or editable slot.
    # Keep it out of the schedulable minutes, even if a lesson overruns.
    if "followUp" in path:
        record = state.get("followUp", {})
        require(isinstance(record, dict), "Invalid follow-up record")
        if "declinedAt" not in record and "missedAt" not in record:
            kind = "used" if "submittedAt" in record else "reserved"
            charges.append((kind, path["followUp"]["task"]["minutes"]))
    return charges


def _budget(limit, charges):
    totals = dict(used=0, reserved=0, needed=0)
    for kind, minutes in charges:
        totals[kind] += minutes
    left = limit - totals["used"] - totals["reserved"]
    return dict(totals, remaining=max(0, left), shortfall=max(0, totals["needed"] - left))


def study_budget(path, state, limit):
    """Budget for an effective path, even without a custom schedule."""
    return _budget(limit, _charges(path, state))


def preview_schedule(path, state, limit, windows, deadline=None):
    """Book each untouched lesson in the earliest window that still fits it."""
    _validate_windows(windows, path, deadline)
    charges = _charges(effective_path(path, state), state)
    budget = _budget(limit, charges)
    slots = []
    room = [window["minutes"] for window in windows]
    slot = 0
    unplaced = None
    for number, (kind, minutes) in enumerate(charges, 1):
        if kind != "needed":
            continue
        while slot < len(room) and room[slot] < minutes:
            slot += 1
        if slot == len(room):
            unplaced = number
            break
        slots.append(slot)
        room[slot] -= minutes
    return dict(budget, slots=slots, unplaced=unplaced,
                feasible=bool(slots) and unplaced is None and not budget["shortfall"])


def validate_schedule(path, state):
    path = effective_path(path, state)
    log = state["log"]
    for record in log:
        if record is None:
            continue
        if "scheduledDate" in record:
            require("scheduledFor" in record, "A saved date needs its study window")
            _calendar_date(record["scheduledDate"], "the saved study date")
        if "scheduledFor" in record:
            require(_line(record["scheduledFor"], 80), "Invalid saved study window label")
        if "schedule" in state:
            _logged(record)
    if "schedule" not in state:
        return
    schedule = state["schedule"]
    require(isinstance(schedule, dict)
            and set(schedule) - {"deadline"} == {"version", "fromLesson", "windows", "slots"}
            and ("deadline" not in schedule or schedule["deadline"] is not None)
            and type(schedule["version"]) is int and schedule["version"] == 1,
            "Invalid study schedule")
    first = schedule["fromLesson"]
    require(type(first) is int and 1 <= first <= len(log)
            and all(record is not None for record in log[:first-1]),
            "A study schedule must include all unstarted lessons")
    windows, slots = schedule["windows"], schedule["slots"]
    _validate_windows(windows, path, schedule.get("deadline"))
    require(isinstance(slots, list) and len(slots) == len(log) - first + 1
            and all(type(i) is int and 0 <= i < len(windows) for i in slots)
            and slots == sorted(slots), "Assign each scheduled lesson in order")
    # Check the booked plan. A lesson may later shrink or take longer in practice.
    booked = [0] * len(windows)
    for row, slot in zip(_rows(path)[first-1:], slots):
        booked[slot] += row[2]
        require(booked[slot] <= windows[slot]["minutes"], "Lessons exceed their study window")


def scheduled_rows(path, state):
    """Relabel copies for display only. Row capacity belongs to the original course."""
    rows = [list(row) for row in _rows(effective_path(path, state))]
    if "schedule" in state:
        schedule = state["schedule"]
        for index, slot in enumerate(schedule["slots"], schedule["fromLesson"] - 1):
            rows[index][0] = schedule["windows"][slot]["label"]
    for row, record in zip(rows, state["log"]):
        if record and "scheduledFor" in record:
            row[0] = record["scheduledFor"]
    return rows


def schedule_report(path, state, limit):
    """Show both constraints separately. The same overrun can affect both."""
    schedule = state["schedule"]
    charges = _charges(effective_path(path, state), state)
    groups = [[] for _ in schedule["windows"]]
    for slot, charge in zip(schedule["slots"], charges[schedule["fromLesson"]-1:]):
        groups[slot].append(charge)
    windows = [dict(window, **_budget(window["minutes"], items))
               for window, items in zip(schedule["windows"], groups)]
    return dict(schedule, windows=windows, slots=schedule["slots"][:],
                windowShortfall=sum(w["shortfall"] for w in windows),
                **_budget(limit, charges))
