"""Compare the first observed attempt with fresh openings after measured gaps."""

from confidence import first_outcome
from diagnostics import resolved_steps
from recall import _status, _timestamp


def _instant(value):
    # The workbook records instants to millisecond precision.
    parsed = _timestamp(value)
    if parsed:
        return parsed.replace(microsecond=parsed.microsecond // 1000 * 1000)
    return None


def _iso(value):
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def retention_outcome(task, attempt, diagnostic=False):
    if attempt.get("ungraded"):
        return None
    if attempt.get("skipped"):
        return "skipped"
    if task["kind"] == "practice":
        return _status(task, attempt, diagnostic)
    outcome = first_outcome(task, attempt, diagnostic)
    if outcome == "independent" and attempt.get("confidence") in ("guessing", "unsure"):
        return "uncertain"
    return outcome


def _summary(key, baseline):
    return dict(objectiveId=key, baseline=baseline, checks=[], longestDays=None,
                afterWeek=dict(independent=0, attempted=0), afterMonth=dict(independent=0, attempted=0),
                afterThreeDays={role: dict(independent=0, attempted=0) for role in ("recall", "transfer")},
                action="wait")


def _append(item, lesson, task, attempt, started, previous):
    number, prior = previous
    days = (started - prior).days if prior and started >= prior else None
    outcome = retention_outcome(task, attempt)
    if not outcome:
        return
    event = dict(lesson=lesson, at=_iso(started), kind=task["kind"], outcome=outcome,
                 gapDays=days, fromLesson=number)
    focus = task.get("reviewFocus")
    if focus:
        event["reviewFocus"] = focus
    item["checks"].append(event)
    if not days or outcome == "skipped":
        return
    if outcome in ("independent", "miss"):
        # An untagged question may be novel or routine. Never infer its purpose
        # from a longer delay, the format, or a successful first answer.
        groups = [(7, item["afterWeek"]), (30, item["afterMonth"])]
        if focus in item["afterThreeDays"]:
            groups.append((3, item["afterThreeDays"][focus]))
        for threshold, counts in groups:
            if days >= threshold:
                counts["attempted"] += 1
                if outcome == "independent":
                    counts["independent"] += 1
    if outcome == "independent":
        item["longestDays"] = max(days, item["longestDays"] or 0)
        if focus == "transfer" and days >= 3:
            item["action"] = "explain"
        else:
            item["action"] = "transfer" if days >= 7 or focus == "recall" else "verify"
    elif outcome == "uncertain":
        item["action"] = "verify"
    elif outcome == "reported":
        item["action"] = "observe"
    else:
        item["action"] = "rebuild"


def retention_report(goals, path, log):
    """Replay one path. Only a completed, fresh recall opening can measure retention.

    Record the initial result once. Measure the next gap from the most recent
    practice, including practice that followed a failed or skipped opening.
    Never infer the delay from a scheduled day or a projected review interval.
    """
    items, previous = {}, {}
    for number, (unit, entry) in enumerate(zip(path["lessons"], log), 1):
        if not entry or not entry.get("finished"):
            break
        started, finished = _instant(entry.get("started")), _instant(entry["finished"])
        if started and finished and finished < started:
            finished = None
        opening = entry["attempts"][0]
        recall = entry.get("recallOpening")
        exposed = set()
        if recall:
            key = recall["objectiveId"]
            if key in items and started and finished:
                task = goals[key]["recallChecks"][recall["check"] - 1]
                _append(items[key], number, task, opening, started, previous[key])
            exposed.add(key)
        if "warmup" in opening:
            exposed.add(opening["warmup"]["objectiveId"])

        def observe(task, attempt, key, diagnostic=False):
            if key not in goals:
                return
            exposed.add(key)
            if key not in items and finished:
                outcome = retention_outcome(task, attempt, diagnostic)
                if outcome and outcome != "skipped":
                    baseline = dict(lesson=number, at=_iso(finished), kind=task["kind"], outcome=outcome)
                    items[key] = _summary(key, baseline)

        for j, attempt in enumerate(entry.get("diagnostic", {}).get("attempts", [])):
            probe = unit["diagnostic"]["probes"][j]
            observe(probe, attempt, probe["objectiveId"], True)
        gap = entry.get("mapOpening", {})
        if gap.get("quickCheck") and gap["objectiveId"] in goals:
            key = gap["objectiveId"]
            observe(goals[key]["quickCheck"], opening, key)
        for j, task in enumerate(resolved_steps(unit, entry), int(number > 1)):
            observe(task, entry["attempts"][j], task.get("objectiveId"))
        for key in exposed:
            # Undated practice breaks the chain. Never fall back to an older
            # timestamp that would make the next measured gap look longer.
            prior = previous.get(key, (None, None))[1]
            valid = finished and (not prior or finished >= prior)
            previous[key] = (number, finished if valid else None)
    for key, item in items.items():
        latest = previous[key][1]
        item["lastPracticeAt"] = _iso(latest) if latest else None
        # Naming a symbol or recalling a convention can be the entire goal.
        roles = {task.get("reviewFocus") for task in goals[key]["recallChecks"]}
        if item["action"] == "transfer" and "recall" in roles and "transfer" not in roles:
            item["action"] = "verify"
    return dict(items=[items[key] for key in goals if key in items])
