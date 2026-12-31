"""A single opt-in, delayed comparison after the ordinary course is complete."""

from datetime import datetime, timedelta, timezone

from build_workbook import require
from diagnostics import SPACE, matches_answer, resolved_steps
from retention import retention_outcome, _instant, _iso
from scheduling import study_budget


def _window(path, state):
    spec = path["followUp"]
    deadlines = [s["deadline"] for s in (spec, state.get("schedule", {})) if "deadline" in s]
    deadline = min(deadlines) if deadlines else None
    last = state["log"][-1] or {}
    start, end = _instant(last.get("started")), _instant(last.get("finished"))
    due = end + timedelta(days=spec["afterDays"]) if start and end and start <= end else None
    return due, deadline


def _stamp(value):
    instant = _instant(value)
    require(instant and _iso(instant) == value, "Use a UTC follow-up timestamp in milliseconds")
    return instant


def validate_follow_up_record(path, state):
    """Validate raw work. No stored score, status or elapsed gap is authoritative."""
    if "followUp" not in state:
        return
    data = state["followUp"]
    require("followUp" in path and all(e and e.get("finished") for e in state["log"])
            and isinstance(data, dict) and type(data.get("version")) is int and data["version"] == 1,
            "A follow-up needs a completed plan and the original question")
    due, deadline = _window(path, state)
    if set(data) == {"version", "declinedAt"}:
        _stamp(data["declinedAt"])
        return
    if set(data) == {"version", "missedAt"}:
        missed = _stamp(data["missedAt"])
        require(due and missed >= due, "A follow-up cannot be missed before its due time")
        return
    submitted = "submittedAt" in data
    fields = {"version", "openedAt", "response", "hint"}
    if submitted:
        fields.update(("submittedAt", "assistance"))
    require(set(data) == fields, "Unexpected follow-up fields")
    opened = _stamp(data["openedAt"])
    require(due and opened >= due, "Wait for the full follow-up interval")
    task = path["followUp"]["task"]
    value = data["response"]
    require(isinstance(value, str) and len(value.encode("utf-16-le")) <= 4096
            and type(data["hint"]) is bool and (not data["hint"] or task.get("hint")),
            "Invalid follow-up response or hint")
    if task["kind"] == "choice":
        require(not value or value in {str(i) for i in range(len(task["choices"]))},
                "Invalid follow-up choice")
    if submitted:
        end = _stamp(data["submittedAt"])
        require(end >= opened and value.strip(SPACE) and data["assistance"] in ("alone", "helped", "unsure")
                and (not data["hint"] or data["assistance"] == "helped"),
                "Submit a single response with the actual assistance used")
    else:
        end = opened
    require(not deadline or end.date().isoformat() <= deadline, "Keep the follow-up inside the deadline")


def preserve_follow_up(previous, updated):
    """Once a connected workbook has recorded help or a result, keep it."""
    if not previous:
        return
    for before, after in zip(previous["paths"], updated["paths"]):
        old = before.get("followUp")
        if not old:
            continue
        new = after.get("followUp", {})
        if "openedAt" not in old or "submittedAt" in old:
            require(old == new, "Keep the saved follow-up decision or answer")
        else:
            require(old["openedAt"] == new.get("openedAt") and (not old["hint"] or new.get("hint")),
                    "Keep the follow-up start and any help used")
        require(before["log"][-1]["finished"] == after["log"][-1]["finished"],
                "Keep the original follow-up interval")


def follow_up_report(path, state, limit, issues, now=None):
    """Only transmit timing and derived evidence, including on a completed check."""
    spec, record = path["followUp"], state.get("followUp", {})
    task = spec["task"]
    key = task["objectiveId"]
    current = _instant(now) if now is not None else datetime.now(timezone.utc)
    require(current, "Use a timestamp with a time zone")
    due, deadline = _window(path, state)
    view = dict(objectiveId=key, kind=task["kind"], minutes=task["minutes"], afterDays=spec["afterDays"],
                deadline=deadline, dueAt=_iso(due) if due else None, status="planned", action="wait")
    entry = state["log"][-1]
    if not entry or not entry.get("finished"):
        return view
    if "declinedAt" in record:
        return dict(view, status="declined")
    if "missedAt" in record:
        return dict(view, status="missed")
    if not due:
        return dict(view, status="unavailable", reason="clock")
    if deadline and due.date().isoformat() > deadline:
        return dict(view, status="unavailable", reason="deadline")
    submitted = record.get("submittedAt")
    if deadline and not submitted and current.date().isoformat() > deadline:
        return dict(view, status="missed")
    if study_budget(path, state, limit)["shortfall"]:
        return dict(view, status="unavailable", reason="time")
    if any(k in issues for k in task.get("claimIds", ())):
        return dict(view, status="unavailable", reason="source")
    steps = resolved_steps(path["lessons"][-1], entry)
    j = max(i for i, step in enumerate(steps) if step.get("objectiveId") == key)
    previous = entry["attempts"][j + int(len(state["log"]) > 1)]
    baseline = retention_outcome(steps[j], previous)
    if not baseline or baseline == "skipped":
        return dict(view, status="unavailable", reason="baseline")
    view["baseline"] = baseline
    opened = _instant(record.get("openedAt"))
    if opened and current < _instant(submitted or record["openedAt"]):
        return dict(view, status="unavailable", reason="clock")
    if current < due:
        return dict(view, status="waiting")
    view["late"] = (opened or current) - due >= timedelta(days=1)
    if not opened:
        return dict(view, status="ready")
    view.update(openedAt=record["openedAt"], gapDays=(opened - _instant(entry["finished"])).days)
    if not submitted:
        return dict(view, status="open")
    if record["assistance"] == "helped":
        outcome = "supported"
    elif task["kind"] == "practice":
        outcome = "reported"
    elif record["assistance"] == "unsure":
        outcome = "uncertain"
    else:
        outcome = "independent" if matches_answer(task, record["response"]) else "miss"
    action = {"independent": "transfer" if view["gapDays"] >= 7 else "verify",
              "miss": "rebuild", "supported": "rebuild", "reported": "observe", "uncertain": "verify"}
    return dict(view, status="complete", submittedAt=submitted, outcome=outcome, action=action[outcome])
