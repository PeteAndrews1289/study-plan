"""Compare teaching approaches using evidence from the active study path only.

Browser and Python decisions use the same exposure, freshness and ranking rules.
A lesson plan is not an exposure. Only a learner's completed check after one
observed explanation can contribute a scored first attempt.
"""
import re

from build_workbook import CHECKS, activity_groups, require
from confidence import first_outcome
from diagnostics import SPACE, matches_answer, resolved_steps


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
                        and set(record) - {"feedback"} == {"seen", "done"} and type(record["done"]) is bool,
                        "Unexpected teaching activity")
                methods = [option["method"] for option in task["teaching"]["options"]]
                seen = record["seen"]
                require(isinstance(seen, list) and all(m in methods for m in seen)
                        and len(set(seen)) == len(seen), "Unknown or duplicate teaching method")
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


def _history(state, lessons, goals, rows):
    events, questions = [], set()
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
        opening = entry.get("mapOpening", {})
        if opening.get("quickCheck"):
            questions.add(_signature(goals[opening["objectiveId"]]["quickCheck"]))
        check = 0
        for index, task in enumerate(resolved_steps(unit, entry), int(number > 1)):
            if task["kind"] not in CHECKS:
                continue
            check += 1
            signature = _signature(task)
            if "teaching" in task and number > cleared:
                attempt = entry["attempts"][index]
                record = attempt.get("teaching", {})
                seen = record.get("seen", [])
                withheld = row["checks"][check - 1].get("ungraded")
                outcome = _outcome(task, attempt, seen, signature in questions, withheld)
                events.append(dict(lesson=number, check=check, objectiveId=task["objectiveId"],
                                   level=task["teaching"]["level"], kind=task["kind"],
                                   minutes=task["minutes"], teachingMinutes=task["teaching"]["minutes"],
                                   method=seen[0] if seen else None, outcome=outcome))
                if not withheld and "feedback" in record:
                    events[-1]["feedback"] = record["feedback"]
            questions.add(signature)
    return events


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


def recommend_teaching(task, number, events, preferences, memory=()):
    teaching = task["teaching"]
    context = dict(objectiveId=task["objectiveId"], level=teaching["level"], kind=task["kind"],
                   minutes=task["minutes"], teachingMinutes=teaching["minutes"])
    stats = {item["method"]: dict(method=item["method"], independent=0, attempts=0)
             for item in teaching["options"]}
    # Self-rated and other unscored practice can guide rotation without counting as wins.
    exposures = dict.fromkeys(stats, 0)
    latest = latest_scored = None
    for event in events:
        method = event["method"]
        if (method not in stats or event["outcome"] == "ungraded"
                or any(event[key] != value for key, value in context.items())):
            continue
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
    return dict(objectiveId=task["objectiveId"], level=teaching["level"], kind=task["kind"],
                stepNumber=number, method=method, reason=reason, stats=list(stats.values()))


def teaching_report(state, lessons, goals, history, issues):
    """Preserve the report shape for existing courses without teaching alternatives."""
    result = {}
    if "teachingPreferences" in state:
        result["teachingPreferences"] = state["teachingPreferences"]
    if not any("teaching" in step for unit in lessons for _, group in activity_groups(unit) for step in group):
        return result
    events = result["teachingHistory"] = _history(state, lessons, goals, history)
    if len(history) < len(lessons) and (not history or history[-1]["finished"]):
        upcoming = lessons[len(history)]
        if "diagnostic" not in upcoming:
            for number, step in enumerate(upcoming["steps"], 1):
                if "teaching" in step and not any(k in issues for k in step.get("claimIds", [])):
                    result["teachingPlan"] = recommend_teaching(
                        step, number, events, state.get("teachingPreferences", {}),
                        state.get("memory", {}).get("items", []))
                    break
    return result
