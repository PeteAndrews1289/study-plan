"""Compare teaching approaches using evidence from the active study path only.

Browser and Python decisions use the same exposure, freshness and ranking rules.
A lesson plan is not an exposure. Only a learner's completed check after one
observed explanation can contribute a scored first attempt.
"""
import re

from build_workbook import CHECKS, activity_groups, require
from confidence import first_outcome
from diagnostics import SPACE, matches_answer, resolved_steps
from retention import retention_report


def _validate_result(task, attempt):
    """Check the raw work instead of accepting a claimed outcome or method score."""
    tries = attempt["tries"]
    require(all(type(attempt.get(key)) is bool for key in ("ok", "shown", "hint"))
            and ("hintAfter" not in attempt or attempt["hint"]),
            "Invalid teaching check result")
    if task["kind"] == "practice":
        flags = attempt["criteria"]
        require(not tries and not attempt["shown"] and len(flags) <= len(task["criteria"])
                and all(v is None or type(v) is bool for v in flags),
                "Invalid teaching self-assessment")
        return
    if task["kind"] == "choice":
        require(all(type(v) is int and 0 <= v < len(task["choices"]) for v in tries),
                "Invalid teaching check choice")
    else:
        require(all(isinstance(v, str) and v.strip(SPACE) for v in tries), "Invalid teaching answer")
    correct = [matches_answer(task, str(v)) for v in tries]
    require(not any(correct[:-1]) and attempt["ok"] == (attempt["shown"] or any(correct)),
            "Inconsistent teaching check result")


def validate_teaching(state, lessons):
    prefs = state.get("teachingPreferences", {})
    methods_by_goal = {}
    for unit in lessons:
        for _, group in activity_groups(unit):
            for step in group:
                if "teaching" in step:
                    methods = methods_by_goal.setdefault(step["objectiveId"], set())
                    methods.update(option["method"] for option in step["teaching"]["options"])
    require(isinstance(prefs, dict) and all(key in methods_by_goal and isinstance(method, str)
                                            and method in methods_by_goal[key]
                                            for key, method in prefs.items()),
            "Use a teaching method offered for this objective on the active path")
    for number, (unit, entry) in enumerate(zip(lessons, state["log"]), 1):
        if not entry:
            continue
        steps = resolved_steps(unit, entry)
        routed = "diagnostic" not in entry or entry["diagnostic"]["route"] is not None
        for index, attempt in enumerate(entry["attempts"]):
            pos = index - int(number > 1)
            task = steps[pos] if pos >= 0 and routed else {}
            if "teaching" in attempt:
                record = attempt["teaching"]
                require("teaching" in task and index <= entry["unlocked"] and isinstance(record, dict)
                        and set(record) - {"feedback", "textOnly"} == {"seen", "done"} and type(record["done"]) is bool,
                        "Unexpected teaching activity")
                methods = [option["method"] for option in task["teaching"]["options"]]
                seen = record["seen"]
                require(isinstance(seen, list) and all(m in methods for m in seen)
                        and len(set(seen)) == len(seen), "Unknown or duplicate teaching method")
                if "textOnly" in record:
                    require(record["textOnly"] is True and "visual" in seen and visual_format(task),
                            "Record a text fallback only for an interactive explanation")
                if "feedback" in record:
                    require(entry["finished"] and record["done"] and len(seen) == 1
                            and record["feedback"] in ("helpful", "change"),
                            "Rate a single explanation after finishing the lesson")
            if "teaching" not in task or attempt.get("ungraded"):
                continue
            _validate_result(task, attempt)
            require(attempt["ok"] or (not entry["finished"] and index >= entry["unlocked"]),
                    "Finish the teaching check before moving on")
            started = (any(attempt.get(k) for k in ("tries", "hint", "shown", "ok", "confidence",
                                                    "input", "criteria", "response", "compared"))
                       or attempt.get("selection", -1) != -1)
            require(not started or attempt.get("teaching", {}).get("done"),
                    "Choose or skip an explanation before starting the check")


def _signature(task):
    def clean(text):
        return " ".join(re.split("[" + SPACE + "]+", text.strip(SPACE).lower()))

    choices = task["choices"] if task["kind"] == "choice" else ()
    return clean(task["prompt"]), clean(task.get("code", "")), tuple(sorted(map(clean, choices)))


def _outcome(task, attempt, seen, repeated, withheld):
    if withheld:
        return "ungraded"
    if not seen:
        return "skipped"
    if len(seen) > 1:
        return "mixed"
    if repeated:
        return "repeated"
    result = first_outcome(task, attempt, diagnostic=False)
    if result == "reported":
        return "reported"
    if result in (None, "supported"):
        return "supported"
    if attempt.get("confidence") in ("guessing", "unsure"):
        return "uncertain"
    return result


SCORED = ("independent", "miss")
DIFFICULTY = ("miss", "supported", "uncertain")


def visual_format(task):
    for option in task.get("teaching", {}).get("options", []):
        if option.get("visual"):
            return option["visual"].get("type", "diagram")
    return None


def _link_delays(events, state, lessons, goals):
    """Link only the next observed recall after this exact practice, never a due date."""
    banks = {key: item for key, item in goals.items() if "recallChecks" in item}
    if not banks:
        return
    eligible = {(e["objectiveId"], e["lesson"]): e for e in events
                if e["outcome"] in SCORED and e["objectiveId"] in banks}
    if not eligible:
        return
    log = state["log"]
    for item in retention_report(banks, {"lessons": lessons}, log)["items"]:
        key = item["objectiveId"]
        for check in item["checks"]:
            source = check["fromLesson"]
            event = eligible.get((key, source))
            if not event or not check["gapDays"] or check["outcome"] not in SCORED:
                continue
            # Another check of this skill later in that session confounds the link.
            steps = resolved_steps(lessons[source-1], log[source-1])
            if sum(task.get("objectiveId") == key for task in steps) != 1:
                continue
            opening = log[check["lesson"]-1]["attempts"][0]
            if opening.get("confidence") not in ("guessing", "unsure"):
                event["delayed"] = {k: check[k] for k in ("lesson", "gapDays", "outcome")}


def _visual_trial(fmt, events, stats):
    """Compare against the most frequently tested nonvisual method. Ties use course order."""
    other = max((k for k in stats if k != "visual"), key=lambda k: stats[k]["attempts"])

    def summary(method):
        later = [e["delayed"]["outcome"] for e in events if e["method"] == method and "delayed" in e]
        return dict(stats[method], delayed=dict(independent=later.count("independent"), attempts=len(later)))

    visual, alternative = summary("visual"), summary(other)
    pattern = "early"
    if min(visual["attempts"], alternative["attempts"]) >= 2:
        # Use integer arithmetic at the 25 percentage point decision boundary.
        a, b = visual["attempts"], alternative["attempts"]
        diff = 4 * (visual["independent"] * b - alternative["independent"] * a)
        pattern = "ahead" if diff >= a*b else "behind" if diff <= -a*b else "similar"
    trial = dict(format=fmt, pattern=pattern, visual=visual, alternative=alternative)
    previous = None
    for event in events:
        if event["outcome"] not in SCORED:
            previous = None
            continue
        if (event["method"] == "visual" and previous and previous["method"] == other
                and "lesson" in previous and "lesson" in event):
            trial["lastPair"] = dict(beforeLesson=previous["lesson"], before=previous["outcome"],
                                     afterLesson=event["lesson"], after=event["outcome"])
        previous = event
    return trial


def _visual_pick(trial, method, reason, recent, latest, stats, exposures):
    """Respond to observed difficulty without overriding learner choices or a strong record."""
    if reason in ("preference", "memory", "change", "helpful"):
        return method, reason
    if latest and latest.get("delayed", {}).get("outcome") == "miss":
        recent = "miss"
    if latest and latest["method"] == "visual" and (recent in DIFFICULTY or latest["outcome"] in DIFFICULTY):
        other = min((k for k in stats if k != "visual"), key=lambda k: (stats[k]["attempts"], exposures[k]))
        return other, "visual-rethink"
    if method == "visual" and trial["pattern"] == "behind":
        return trial["alternative"]["method"], "visual-behind"
    if reason in ("promising", "switch"):
        return method, reason
    need = recent or (latest and latest["outcome"])
    if need in DIFFICULTY and trial["pattern"] != "behind":
        return "visual", "visual-gap"
    if reason == "start":
        return trial["alternative"]["method"], "baseline"
    if method == "visual":
        return method, "visual-test"
    return method, reason


def _history(state, lessons, goals, rows):
    events, questions, recent = [], set(), {}
    cleared = state.get("personalization", {}).get("clearedThrough", 0)
    for row in rows:
        if not row["finished"]:
            continue
        number = row["number"]
        unit, entry = lessons[number - 1], state["log"][number - 1]
        # A reset forgets the results but cannot make a familiar question new.
        # A skipped question was visible. An unvisited follow-up was not.
        for index, _ in enumerate(entry.get("diagnostic", {}).get("attempts", [])):
            questions.add(_signature(unit["diagnostic"]["probes"][index]))
        recall = entry.get("recallOpening")
        if recall:
            questions.add(_signature(goals[recall["objectiveId"]]["recallChecks"][recall["check"] - 1]))
        opening = entry.get("mapOpening", {})
        if opening.get("quickCheck"):
            questions.add(_signature(goals[opening["objectiveId"]]["quickCheck"]))
        check = 0
        for index, task in enumerate(resolved_steps(unit, entry), int(number > 1)):
            if task["kind"] not in CHECKS:
                continue
            check += 1
            signature = _signature(task)
            attempt = entry["attempts"][index]
            withheld = row["checks"][check - 1].get("ungraded")
            key = task.get("objectiveId")
            if number > cleared and key:
                recent.pop(key, None)
                if ("teaching" not in task and not withheld and "mock" not in unit
                        and signature not in questions and task["kind"] != "practice"):
                    recent[key] = _outcome(task, attempt, ["plain"], False, False)
            if "teaching" in task and number > cleared:
                record = attempt.get("teaching", {})
                seen = record.get("seen", [])
                outcome = _outcome(task, attempt, seen, signature in questions, withheld)
                if record.get("textOnly") and not withheld and len(seen) == 1:
                    outcome = "fallback"
                events.append(dict(lesson=number, check=check, objectiveId=task["objectiveId"],
                                   level=task["teaching"]["level"], kind=task["kind"],
                                   minutes=task["minutes"], teachingMinutes=task["teaching"]["minutes"],
                                   method=seen[0] if seen else None, outcome=outcome))
                if not withheld and not record.get("textOnly") and seen == ["visual"] and visual_format(task):
                    events[-1]["visualFormat"] = visual_format(task)
                if not withheld and "feedback" in record:
                    events[-1]["feedback"] = record["feedback"]
            questions.add(signature)
    if any(visual_format(step) for unit in lessons for _, group in activity_groups(unit) for step in group):
        _link_delays(events, state, lessons, goals)
    return events, recent


def _pick(stats, exposures, preferred, latest, latest_scored):
    """Explore evenly. A tentative lead needs at least two trials per method."""
    if preferred in stats:
        return preferred, "preference"
    previous = latest and latest["method"]
    reason = "explore" if latest else "start"
    choices = list(stats)
    if latest and latest.get("feedback") == "change":
        choices.remove(previous)
        reason = "change"
    elif latest and latest["outcome"] == "reported" and latest.get("feedback") == "helpful":
        return previous, "helpful"
    elif all(item["attempts"] >= 2 for item in stats.values()):
        def rate(key):
            return stats[key]["independent"] / stats[key]["attempts"]

        first, second = sorted(choices, key=rate, reverse=True)[:2]
        if rate(first) - rate(second) >= .25:
            if latest_scored["method"] != first or latest_scored["outcome"] != "miss":
                return first, "promising"
            choices.remove(first)
            reason = "switch"
    return min(choices, key=lambda key: (stats[key]["attempts"], exposures[key], key == previous)), reason


def recommend_teaching(task, number, events, preferences, memory=(), recent=None):
    teaching = task["teaching"]
    context = dict(objectiveId=task["objectiveId"], level=teaching["level"], kind=task["kind"],
                   minutes=task["minutes"], teachingMinutes=teaching["minutes"])
    stats = {item["method"]: dict(method=item["method"], independent=0, attempts=0)
             for item in teaching["options"]}
    # Self-rated and other unscored practice can guide rotation without counting as wins.
    exposures = dict.fromkeys(stats, 0)
    fmt = visual_format(task)
    matching = []
    latest = latest_scored = None
    for event in events:
        method = event["method"]
        if (method not in stats or event["outcome"] == "ungraded"
                or any(event[key] != value for key, value in context.items())):
            continue
        if event["outcome"] == "fallback" or (method == "visual" and event.get("visualFormat") != fmt):
            continue
        matching.append(event)
        latest = event
        if event["outcome"] != "mixed":
            exposures[method] += 1
        if event["outcome"] in ("independent", "miss"):
            latest_scored = event
            stats[method]["attempts"] += 1
            stats[method]["independent"] += int(event["outcome"] == "independent")
    method, reason = _pick(stats, exposures, preferences.get(task["objectiveId"]), latest, latest_scored)
    if reason == "start":
        for item in memory:
            if (item["kind"] == "method" and item["target"] == task["objectiveId"]
                    and item["method"] in stats):
                method, reason = item["method"], "memory"
                break
    extra = {}
    if fmt:
        trial = extra["visualTrial"] = _visual_trial(fmt, matching, stats)
        method, reason = _visual_pick(trial, method, reason, recent, latest, stats, exposures)
    return dict(objectiveId=task["objectiveId"], level=teaching["level"], kind=task["kind"],
                stepNumber=number, method=method, reason=reason, stats=list(stats.values()), **extra)


def teaching_report(state, lessons, goals, history, issues):
    """Preserve the report shape for existing courses without teaching alternatives."""
    result = {}
    if "teachingPreferences" in state:
        result["teachingPreferences"] = state["teachingPreferences"]
    if not any("teaching" in step for unit in lessons for _, group in activity_groups(unit) for step in group):
        return result
    events, recent = _history(state, lessons, goals, history)
    result["teachingHistory"] = events
    # Keep comparisons available for feedback even after the last scheduled lesson.
    comparisons = {}
    for event in events:
        if "visualFormat" not in event:
            continue
        context = {k: event[k] for k in ("objectiveId", "level", "kind", "minutes", "teachingMinutes")}
        key = (*context.values(), event["visualFormat"])
        if key not in comparisons:
            i = event["lesson"] - 1
            task = next(t for t in resolved_steps(lessons[i], state["log"][i]) if "teaching" in t)
            trial = recommend_teaching(task, 1, events, {})["visualTrial"]
            comparisons[key] = dict(context, **trial)
    if comparisons:
        result["visualComparisons"] = list(comparisons.values())
    if len(history) < len(lessons) and (not history or history[-1]["finished"]):
        upcoming = lessons[len(history)]
        if "diagnostic" not in upcoming:
            for number, step in enumerate(upcoming["steps"], 1):
                if "teaching" in step and not any(k in issues for k in step.get("claimIds", [])):
                    result["teachingPlan"] = recommend_teaching(
                        step, number, events, state.get("teachingPreferences", {}),
                        state.get("memory", {}).get("items", []), recent.get(step["objectiveId"]))
                    break
    return result
