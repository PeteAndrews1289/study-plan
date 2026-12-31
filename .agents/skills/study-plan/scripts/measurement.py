"""Replay the active path's learning checks. No new save state or model calls."""
from adaptive_feedback import _track
from build_workbook import CHECKS, activity_groups
from diagnostics import matches_answer, practice_answered, resolved_steps
from learner_profile import inactive_corrections, review_needs_source_check, withdrawn_reviews
from retention import retention_outcome


SCORED = {"independent", "miss"}
RETRY = {"miss", "supported", "revisit"}


def _event(task, attempt, lesson, check, *, probe=False, withheld=False, blank=False, review=None):
    """Keep the checked result distinct from a reviewer's interpretation of the method."""
    event = dict(lesson=lesson, check=check, kind=task["kind"])
    if probe:
        event["diagnostic"] = True
    if withheld or attempt.get("ungraded"):
        return dict(event, outcome="withheld")
    if blank:
        return dict(event, outcome="unanswered")
    event["outcome"] = retention_outcome(task, attempt, probe) or "unanswered"
    if review and (attempt.get("tries") or task["kind"] == "practice" and attempt.get("ok")):
        result = review["result"]
        event["reviewResult"] = result
        if result in ("ambiguous", "unclear") or (
                task["kind"] != "practice" and
                matches_answer(task, str(attempt["tries"][0])) != (result == "valid")):
            event["outcome"] = "disputed"
        else:
            event["method"] = review["method"]
    return event


def _reviewed_writing(task, attempt, event):
    """Written evidence can be compared without claiming to have witnessed a performance."""
    return (event["outcome"] in ("reported", "revisit") and event.get("reviewResult") in ("valid", "invalid")
            and attempt.get("compared") and practice_answered(task, attempt)
            and not any(attempt.get(key) for key in ("hint", "shown", "dialogue"))
            and attempt.get("confidence") not in ("guessing", "unsure"))


def _action(item, delayed_action):
    """Suggest one next move. Later practice in a lesson cannot erase a cold miss."""
    latest, delayed = item["latest"], item["delayed"]
    if latest and latest["outcome"] in ("withheld", "disputed"):
        return "review"
    if item.get("openRules") or latest and latest.get("method") == "flawed":
        return "repair"
    if latest and latest.get("reviewResult") == "invalid":
        return "retry"
    event = latest
    if delayed and (not latest or delayed["lesson"] > latest["lesson"] or delayed.get("finalReturn")):
        event = delayed
    elif delayed and delayed["lesson"] == latest["lesson"]:
        # A miss on either task matters. Otherwise keep the cold result unless
        # the learner still needed support or verification during practice.
        if delayed["outcome"] in RETRY or latest["outcome"] == "independent":
            # Use the later method for advice only. Never attach it to the saved opening.
            event = dict(delayed, method=latest.get("method"))
    if not event:
        return "wait"
    if event["outcome"] in RETRY:
        return "retry"
    # A skipped or unmeasured return cannot clear an outstanding delayed setback.
    if "gapDays" in event and delayed_action == "rebuild" and event["outcome"] in ("skipped", "independent"):
        return "retry"
    if event["outcome"] == "reported":
        return "observe"
    if event["outcome"] != "independent":
        return "verify"
    if event.get("method") in ("incomplete", "unseen"):
        return "explain"
    if "gapDays" in event:
        # An unmeasured success cannot inherit an earlier recommendation to advance.
        return delayed_action if event["gapDays"] else "verify"
    return "transfer" if event.get("method") == "sound" else "explain"


def _delays(history, items, timing):
    scored, advice = set(), {}
    for skill in history.get("retention", {}).get("items", []):
        key = skill["objectiveId"]
        if key not in items:
            continue
        advice[key] = skill["action"]
        for event in skill["checks"]:
            items[key]["delayed"] = {k: event[k] for k in ("lesson", "kind", "gapDays", "outcome",
                                                          "reviewFocus") if k in event}
            if event["gapDays"] and event["outcome"] in SCORED:
                scored.add(key)
    final = history.get("followUp", {})
    if final.get("status") == "complete" and final["objectiveId"] in items:
        key = final["objectiveId"]
        advice[key] = final["action"]
        items[key]["delayed"] = dict(lesson=timing["lessons"], kind=final["kind"], finalReturn=True,
                                     gapDays=final["gapDays"], outcome=final["outcome"])
        if final["gapDays"] and final["outcome"] in SCORED:
            scored.add(key)
    return len(scored), advice


def learning_measurement(goals, path, state, history):
    """Mirror assets/measurement.js. Count coverage by objective, time by logged lesson."""
    keys = {t.get("objectiveId") for unit in path["lessons"] for _, tasks in activity_groups(unit)
            for t in tasks if t["kind"] in CHECKS}
    final_key = path.get("followUp", {}).get("task", {}).get("objectiveId")
    items = {key: dict(objectiveId=key, prepared=bool(goal.get("recallChecks") or key == final_key),
                       first=None, latest=None, pairs=[], delayed=None)
             for key, goal in goals.items() if key in keys}
    hidden = withdrawn_reviews(state) | inactive_corrections(state, history, path["lessons"])
    timing = dict(lessons=0, logged=0, actual=0, planned=0)

    def observe(key, event):
        if key in items:
            if items[key]["first"] is None:
                items[key]["first"] = event
            items[key]["latest"] = event

    pending = {}
    for row in history["history"]:
        if not row["finished"]:
            break
        n = row["number"]
        timing["lessons"] += 1
        if row["actual"] is not None:
            timing["logged"] += 1
            timing["actual"] += row["actual"]
            timing["planned"] += row["session"][2]
        unit, entry = path["lessons"][n-1], state["log"][n-1]
        probes = row.get("diagnostic", {}).get("probes", [])
        for j, probe in enumerate(probes):
            attempt = entry["diagnostic"]["attempts"][j]
            if attempt.get("result") not in (None, "skip", "new"):
                observe(probe["objectiveId"], _event(unit["diagnostic"]["probes"][j], attempt,
                                                     n, j+1, probe=True, withheld=probe.get("ungraded")))
        if "mapCheck" in row:
            key = row["mapCheck"]["objectiveId"]
            observe(key, _event(goals[key]["quickCheck"], entry["attempts"][0], n, 0))
        tutor = unit.get("tutor", {})
        reviews = {r["check"]: r for r in tutor.get("answerReviews", [])}
        if n in hidden or review_needs_source_check(row, tutor):
            reviews.clear()
        if reviews:
            _track(pending, row, tutor)
        before, check = {}, 0
        opening = entry.get("recallOpening") or entry.get("mapOpening") or entry["attempts"][0].get("warmup", {})
        sources = row.get("stepSources", [])
        for j, task in enumerate(resolved_steps(unit, entry)):
            if task["kind"] not in CHECKS:
                continue
            check += 1
            key = task.get("objectiveId")
            if key not in items:
                continue
            record = row["checks"][check-1]
            attempt = entry["attempts"][j + int(n > 1)]
            event = _event(task, attempt, n, check, withheld=record.get("ungraded"),
                           blank=record.get("unanswered"), review=reviews.get(check))
            observe(key, event)
            if task.get("measure") == "before":
                before[key] = (j, event, task, attempt)
            if task.get("measure") == "after" and key in before:
                start, initial, prior_task, prior_attempt = before[key]
                pair = dict(lesson=n, before=initial, after=event,
                            comparable=all(e["outcome"] in SCORED for e in (initial, event)))
                if opening.get("objectiveId") == key:
                    pair.update(comparable=False, context="warmup")
                if any(s.get("ungraded") for s in sources[start+1:j]):
                    pair.update(comparable=False, context="withheld")
                if (task["kind"] == "practice" and "context" not in pair
                        and prior_task["criteria"] == task["criteria"]
                        and _reviewed_writing(prior_task, prior_attempt, initial)
                        and _reviewed_writing(task, attempt, event)):
                    pair.update(comparable=True, basis="reviewed-writing")
                items[key]["pairs"].append(pair)
    measured, advice = _delays(history, items, timing)
    for item in items.values():
        if item["objectiveId"] in pending:
            item["openRules"] = len(pending[item["objectiveId"]])
        item["action"] = _action(item, advice.get(item["objectiveId"]))
    coverage = dict(objectives=len(items), prepared=sum(i["prepared"] for i in items.values()),
                    paired=sum(bool(i["pairs"]) for i in items.values()), measured=measured)
    return dict(coverage=coverage, timing=timing, items=list(items.values()))
