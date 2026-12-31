"""Authoring rules for optional, matched checks in an ordinary lesson."""
import unicodedata


def _question(step):
    # A changed title or shuffled options do not make a fresh question.
    def clean(value):
        return " ".join(unicodedata.normalize("NFKC", value).casefold().split())

    # Whitespace and case in the stimulus can alter the required decision.
    return clean(step["prompt"]), step.get("code", "").replace("\r\n", "\n").rstrip()


def check_previous_lessons(lessons):
    """Reject repeats from any earlier route, without comparing mutually exclusive branches."""
    from build_workbook import activity_groups

    prior = set()
    for number, unit in enumerate(lessons, 1):
        current = set()
        for _, tasks in activity_groups(unit):
            for task in tasks:
                key = _question(task)
                if "measure" in task and key in prior:
                    raise ValueError(f"Lesson {number} needs a fresh measured check not used in an earlier lesson")
                current.add(key)
        prior.update(current)


def validate_measurements(steps, probes=()):
    """Check one actual route, including its compulsory preparation."""
    if not any("measure" in task for task in steps):
        return
    assessed = {task["objectiveId"] for task in probes}
    seen = {_question(task) for task in probes}
    waiting = {}
    for i, task in enumerate(steps):
        key = task.get("objectiveId")
        if task["kind"] == "trace":
            assessed.update(task.get("topic", {}).get("objectives", []))
        if "measure" in task:
            role = task["measure"]
            if not key or role not in ("before", "after"):
                raise ValueError("Use measure before or after only on objective-linked checks")
            if {"teaching", "coach", "reason"}.intersection(task):
                raise ValueError("Keep coaching and embedded teaching outside measured checks")
            if _question(task) in seen:
                raise ValueError("Give each measured check a fresh prompt or different code")
            if role == "before":
                if key in assessed or "learning" in task:
                    raise ValueError(f"Place the before check for {key} ahead of its teaching and practice")
                waiting[key] = i
            else:
                start = waiting.pop(key, None)
                if start is None or task["kind"] != steps[start]["kind"]:
                    raise ValueError(f"Pair the after check for {key} with a before check of the same kind")
                uses = set(task.get("learning", {}).get("uses", ()))
                walkthroughs = [s for s in steps[start+1:i] if s["kind"] == "trace"
                                and key in s.get("topic", {}).get("objectives", [key])]
                taught = {name for s in walkthroughs for name in s.get("teaches", ())}
                if not walkthroughs or not uses.issubset(taught):
                    raise ValueError(f"Teach {key} in a walkthrough between the before and after checks")
        if key:
            assessed.add(key)
        seen.add(_question(task))
    if waiting:
        raise ValueError(f"Add an after check for {next(iter(waiting))} on this route")


def preserve_measurements(original, replacement):
    """Keep scheduled pairs on their original routes when editing future material."""
    from build_workbook import activity_groups

    def markers(lesson):
        # Offline edits are checked for required fields before full validation.
        return {(route, task["objectiveId"], task["kind"], task["measure"])
                for route, tasks in activity_groups(lesson) for task in tasks
                if task.get("measure") in ("before", "after") and "objectiveId" in task}

    planned = markers(original)
    if planned and not planned <= markers(replacement):
        raise ValueError("Keep each measured pair on its route with the same objective and kind")
