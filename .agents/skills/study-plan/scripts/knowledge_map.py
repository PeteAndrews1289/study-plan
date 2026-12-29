"""Derive one path's prerequisite evidence and select one useful opening.

The saved opening records which task the learner actually saw. Map status always
comes from their work, never from that snapshot, profile text or tutor claims.
"""
from build_workbook import CHECKS, activity_groups, prerequisite_order, require
from diagnostics import matches_answer, resolved_steps


PRIORITY = {"retry": 5, "supported": 4, "uncertain": 3, "reported": 2, "untested": 1}


def _ancestor(goals, key, target):
    pending, seen = [target], set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        before = goals[current].get("prerequisites", [])
        if key in before:
            return True
        pending.extend(before)
    return False


def _validate_quick_attempt(task, attempt, progressed):
    """Do not turn an edited 'ok' flag or a self-report into an independent pass."""
    tries, flags = attempt["tries"], attempt["criteria"]
    require(isinstance(tries, list) and isinstance(flags, list)
            and all(type(attempt.get(k)) is bool for k in ("ok", "hint", "shown"))
            and "warmup" not in attempt and "ungraded" not in attempt,
            "Invalid quick check attempt")
    if "skipped" in attempt:
        require(attempt["skipped"] is True and not tries and not attempt["ok"]
                and not attempt["shown"] and not any(flags) and not attempt.get("response"),
                "Skip a quick check only before submitting work")
        return
    require(not progressed or attempt["ok"], "Finish or skip the quick check before continuing")
    if task["kind"] == "practice":
        # Untouched checkboxes may be null inside a sparse JavaScript array.
        require(not tries and not attempt["shown"] and len(flags) <= len(task["criteria"])
                and all(v is None or type(v) is bool for v in flags),
                "Invalid quick check self-assessment")
        return
    require(not flags, "Only practical quick checks have criteria")
    if task["kind"] == "choice":
        require(all(type(v) is int and 0 <= v < len(task["choices"]) for v in tries),
                "Invalid quick check choice")
    else:
        require(all(isinstance(v, str) and v.strip() for v in tries), "Invalid quick check answer")
    correct = [matches_answer(task, str(v)) for v in tries]
    require(not any(correct[:-1]) and attempt["ok"] == (attempt["shown"] or any(correct)),
            "Inconsistent quick check result")


def validate_map_opening(goals, unit, entry, used):
    """Validate the frozen decision independently of later source or profile changes."""
    selection = entry["mapOpening"]
    require(unit.get("openingMinutes") and "profileOpening" not in entry and "neutralOpening" not in entry
            and isinstance(selection, dict) and set(selection) == {
                "objectiveId", "forObjectiveId", "status", "quickCheck"}
            and type(selection["quickCheck"]) is bool
            and isinstance(selection["status"], str) and selection["status"] in PRIORITY,
            "Invalid knowledge map opening")
    key, target = selection["objectiveId"], selection["forObjectiveId"]
    require(isinstance(key, str) and key in goals and isinstance(target, str) and target in goals
            and any(step.get("objectiveId") == target for step in unit["steps"])
            and _ancestor(goals, key, target), "Use a prerequisite of an assessed lesson objective")
    attempt = entry["attempts"][0]
    if selection["quickCheck"]:
        task = goals[key].get("quickCheck")
        require(task and task["minutes"] <= unit["openingMinutes"] and key not in used,
                "Use an available quick check within the opening budget")
        _validate_quick_attempt(task, attempt, entry["unlocked"] or entry["finished"])
        used.add(key)
    else:
        require(not attempt["tries"] and not attempt["criteria"] and not attempt.get("ok")
                and not attempt.get("shown") and "skipped" not in attempt
                and ("warmup" not in attempt or (isinstance(attempt["warmup"], dict)
                     and attempt["warmup"].get("objectiveId") == key)),
                "A practice opening cannot record a graded quick check")


def attempt_outcome(kind, task, attempt, withheld=False):
    """Rate a single check without inferring independence from the final answer alone."""
    probe = kind == "probe"
    result = attempt.get("result")
    if probe and result in (None, "new", "skip"):
        return
    tries = attempt.get("tries", [])
    shown = attempt.get("shown")
    practical = task["kind"] == "practice"
    help_used = ("solution" if shown else "hint" if attempt["hint"]
                 else "retry" if len(tries) > 1 else "none")
    if withheld:
        status = "ungraded"
    elif not probe and not (attempt["ok"] if practical else tries or shown):
        return
    elif practical:
        status = "reported"
    elif (result != "correct" if probe else
          shown or not attempt["ok"] or not matches_answer(task, str(tries[-1]))):
        status = "retry"
    elif attempt["hint"] or len(tries) > 1:
        status = "supported"
    elif attempt.get("confidence") in ("guessing", "unsure"):
        status = "uncertain"
    else:
        status = "independent"
    return dict(status=status, help=help_used)


def _record(nodes, lesson, number, kind, task, attempt, withheld):
    """Preserve a stable pointer to the exact check, including diagnostic variants."""
    result = attempt_outcome(kind, task, attempt, withheld)
    if result:
        nodes[task["objectiveId"]].update(lesson=lesson, check=number, kind=kind, **result)


def _recommend(goals, nodes, path, unit, used, issues):
    """Prefer the deepest unresolved prerequisite, then stronger evidence of need.

    A known or source-blocked branch stops here. A shared ancestor is evaluated
    just once. Preserve authored order when both depth and priority tie.
    """
    blocked = {task["objectiveId"] for lesson in path["lessons"]
               for _, tasks in activity_groups(lesson) for task in tasks
               if "objectiveId" in task and any(c in issues for c in task.get("claimIds", []))}
    best = {}
    for key in prerequisite_order(goals.values()):
        node = nodes[key]
        if key in blocked or node["status"] not in PRIORITY:
            continue
        winner = (0, PRIORITY[node["status"]], key)
        for parent in node["prerequisites"]:
            if parent in best:
                depth, priority, candidate = best[parent]
                if (depth + 1, priority) > winner[:2]:
                    winner = depth + 1, priority, candidate
        best[key] = winner

    rank = (0, 0)
    choice = None
    for step in unit["steps"]:
        target = step.get("objectiveId")
        if target not in best:
            continue
        depth, priority, key = best[target]
        if depth and (depth, priority) > rank:
            rank = depth, priority
            task = goals[key].get("quickCheck")
            quick = bool(task and key not in used and task["minutes"] <= unit["openingMinutes"])
            choice = dict(objectiveId=key, forObjectiveId=target,
                          status=nodes[key]["status"], quickCheck=quick)
    return choice


def knowledge_map(goals, path, log, history, issues):
    """Rebuild the active map. Ordinary evidence supersedes the same lesson's opening."""
    nodes = {key: dict(objectiveId=key, prerequisites=goal.get("prerequisites", []), status="untested")
             for key, goal in goals.items()}
    used = set()
    for row in history:
        if not row["finished"]:
            continue
        lesson = row["number"]
        unit, entry = path["lessons"][lesson - 1], log[lesson - 1]
        if "diagnostic" in row:
            for n, probe in enumerate(row["diagnostic"]["probes"], 1):
                _record(nodes, lesson, n, "probe", probe["task"],
                        entry["diagnostic"]["attempts"][n - 1], probe.get("ungraded"))
        if entry.get("mapOpening", {}).get("quickCheck"):
            key = entry["mapOpening"]["objectiveId"]
            used.add(key)
            if "mapCheck" in row:
                task = dict(goals[key]["quickCheck"], objectiveId=key)
                _record(nodes, lesson, 1, "opening", task, entry["attempts"][0], False)
        if "recallCheck" in row:
            opened = entry["recallOpening"]
            key = opened["objectiveId"]
            task = dict(goals[key]["recallChecks"][opened["check"] - 1], objectiveId=key)
            _record(nodes, lesson, 1, "recall", task, entry["attempts"][0], False)
        n = 0
        for j, task in enumerate(resolved_steps(unit, entry), int(lesson > 1)):
            if task["kind"] in CHECKS:
                n += 1
                _record(nodes, lesson, n, "check", task, entry["attempts"][j],
                        row["checks"][n - 1].get("ungraded"))

    choice = None
    if history and history[-1]["finished"] and len(history) < len(log):
        choice = _recommend(goals, nodes, path, path["lessons"][len(history)], used, issues)
    return dict(nodes=list(nodes.values()), recommendation=choice)
