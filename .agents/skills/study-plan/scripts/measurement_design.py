"""Authoring rules for optional, matched checks in an ordinary lesson."""
import unicodedata


def _question(step):
    # A changed title or shuffled options do not make a fresh question.
    prompt = " ".join(unicodedata.normalize("NFKC", step["prompt"]).casefold().split())
    # Whitespace and case in the stimulus can alter the required decision.
    return prompt.rstrip(".!?。؟ "), step.get("code", "").replace("\r\n", "\n").rstrip()


def _check_answers(before, after):
    """Disjoint keys under one matching rule prevent copying any accepted variant."""
    if before["kind"] == "answer":
        from diagnostics import matches_answer
        if any(before.get(k) != after.get(k) for k in ("match", "spacing")):
            raise ValueError("Use the same matching rule on both measured answers")
        copyable = any(matches_answer(after, key) for key in before["answers"])
    elif before["kind"] == "choice":
        # Answer positions can move. Preserve case and indentation in code options.
        def correct(task):
            text = task["choices"][task["correct"]].replace("\u200b", "").replace("\ufeff", "")
            return unicodedata.normalize("NFC", text).rstrip()
        copyable = correct(before) == correct(after)
    else:
        return
    if copyable:
        raise ValueError(f"Use different correct answers for {before['objectiveId']} so copying cannot pass both checks")


def check_lesson_repeats(lessons):
    """Protect both sides of each pair without comparing mutually exclusive branches."""
    from build_workbook import activity_groups

    prior, measured = set(), set()
    for number, unit in enumerate(lessons, 1):
        current, pairs = set(), set()
        for _, tasks in activity_groups(unit):
            for task in tasks:
                key = _question(task)
                if key in measured or ("measure" in task and key in prior):
                    raise ValueError(f"Lesson {number} repeats a measured check or reuses an earlier lesson prompt")
                if "measure" in task:
                    pairs.add(key)
                current.add(key)
        prior.update(current)
        measured.update(pairs)


def check_measurement_bank(course):
    """Catch cosmetic copies in reserved tasks as well as verbatim repeats."""
    from build_workbook import activity_groups

    measured = {_question(task) for path in course["paths"] for lesson in path["lessons"]
                for _, tasks in activity_groups(lesson) for task in tasks if "measure" in task}
    if not measured:
        return
    for goal in course.get("objectives", []):
        if "quickCheck" in goal and _question(goal["quickCheck"]) in measured:
            raise ValueError("Use a fresh quickCheck instead of a measured check")
        if any(_question(task) in measured for task in goal.get("recallChecks", [])):
            raise ValueError("Use fresh recallChecks instead of a measured check")
    for path in course["paths"]:
        if "followUp" in path and _question(path["followUp"]["task"]) in measured:
            raise ValueError("Use a fresh follow-up instead of a measured check")


def validate_measurements(steps, probes=()):
    """Check one actual route, including its compulsory preparation."""
    targets = {task.get("objectiveId") for task in steps if "measure" in task}
    if not targets:
        return
    assessed = {task["objectiveId"] for task in probes}
    seen = {_question(task) for task in probes}
    measured = set()
    waiting = {}
    for i, task in enumerate(steps):
        key = task.get("objectiveId")
        if task["kind"] == "trace":
            # A walkthrough with no declared scope may teach any target on this route.
            assessed.update(task.get("topic", {}).get("objectives", targets))
        question = _question(task)
        if question in measured or ("measure" in task and question in seen):
            raise ValueError("Give each measured check a fresh prompt or different code")
        if "measure" in task:
            role = task["measure"]
            if not key or role not in ("before", "after"):
                raise ValueError("Use measure before or after only on objective-linked checks")
            if {"teaching", "coach", "reason"}.intersection(task):
                raise ValueError("Keep coaching and embedded teaching outside measured checks")
            measured.add(question)
            if role == "before":
                if key in assessed or "learning" in task:
                    raise ValueError(f"Place the before check for {key} ahead of its teaching and practice")
                waiting[key] = i
            else:
                start = waiting.pop(key, None)
                if start is None or task["kind"] != steps[start]["kind"]:
                    raise ValueError(f"Pair the after check for {key} with a before check of the same kind")
                _check_answers(steps[start], task)
                uses = set(task.get("learning", {}).get("uses", ()))
                walkthroughs = [s for s in steps[start+1:i] if s["kind"] == "trace"
                                and key in s.get("topic", {}).get("objectives", [key])]
                taught = {name for s in walkthroughs for name in s.get("teaches", ())}
                if not walkthroughs or not uses.issubset(taught):
                    raise ValueError(f"Teach {key} in a walkthrough between the before and after checks")
        if key:
            assessed.add(key)
        seen.add(question)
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
