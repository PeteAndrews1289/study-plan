"""Compare optional predictions with first attempts on a single study path."""

from diagnostics import matches_answer


def first_outcome(task, attempt, diagnostic):
    """Keep first-try evidence separate from eventual completion or correction."""
    if diagnostic:
        result = attempt["result"]
        if result in (None, "new", "skip"):
            return None
        if task["kind"] == "practice":
            return "reported"
        if attempt["hint"]:
            return "supported"
        return "independent" if result == "correct" else "miss"

    if task["kind"] == "practice":
        return "reported" if attempt["ok"] else None
    if not attempt["tries"]:
        return "supported" if attempt["shown"] else None
    # Old saves without hint timing cannot establish an unaided attempt.
    if attempt["hint"] and not attempt.get("hintAfter"):
        return "supported"
    first = attempt["tries"][0]
    if not matches_answer(task, str(first) if task["kind"] == "choice" else first):
        return "miss"
    return "supported" if attempt["shown"] else "independent"


def add_event(events, lesson, task, attempt, diagnostic=False):
    """Called for eligible checks only. A skipped rating carries no prediction."""
    outcome = first_outcome(task, attempt, diagnostic)
    if outcome:
        events.append(dict(objectiveId=task["objectiveId"], lesson=lesson, task=task["title"],
                           confidence=attempt.get("confidence"), outcome=outcome,
                           diagnostic=diagnostic))


# Highest priority first. Keep these choices aligned with the offline workbook.
REASONS = {
    "contrast": "You felt confident, but your first try missed the target.",
    "revisit": "You got this independently before and missed it this time.",
    "fade": "Your first try needed another step. Try again before taking a hint.",
    "observe": "You rated your own performance. A fresh demonstration will help check it.",
    "confirm": "You got it on your own despite some uncertainty.",
    "stretch": "You got this independently in two lessons and now feel confident.",
}


def _action(event, previous, gap, can_advance):
    rating, outcome = event["confidence"], event["outcome"]
    if not rating:
        return None
    prior_success = (previous and previous["outcome"] == "independent"
                     and previous["confidence"] != "guessing")
    if outcome == "miss":
        if rating == "confident":
            return "contrast"
        return "revisit" if prior_success else "fade"
    if outcome == "supported":
        return "fade"
    if gap:
        return None
    if outcome == "reported":
        return "observe"
    if rating in ("guessing", "unsure"):
        return "confirm"
    if can_advance and prior_success and not previous["diagnostic"]:
        return "stretch"
    return None


def recommend(events, number, can_advance):
    """Use the latest check per objective. Break ties by the most recent check."""
    baseline, previous, latest = {}, {}, {}
    gap = False
    for event in events:
        if event["lesson"] > number:
            continue
        key = event["objectiveId"]
        if event["diagnostic"]:
            if event["confidence"] and event["outcome"] in ("independent", "miss"):
                baseline[key] = event
        elif event["lesson"] == number:
            gap |= event["outcome"] in ("miss", "supported")
            latest.pop(key, None)  # Reinsert at the end in last-attempt order.
            latest[key] = event
        elif event["outcome"] != "reported":
            previous[key] = event

    candidates = {}
    for key, event in latest.items():
        action = _action(event, previous.get(key, baseline.get(key)), gap, can_advance)
        if action:
            candidates[action] = key
    for action, reason in REASONS.items():
        if action in candidates:
            key = candidates[action]
            prior = previous.get(key, {})
            if (action == "contrast" and prior.get("outcome") == "miss"
                    and prior["confidence"] == "confident"):
                reason = "Two confident predictions missed this target in different lessons."
            elif (action == "confirm" and prior.get("outcome") == "independent"
                  and prior["confidence"] in ("guessing", "unsure")):
                reason = "Your first answers were correct in two lessons, even though you felt unsure."
            elif action == "confirm" and latest[key]["confidence"] == "guessing":
                reason = "Your first answer was correct and you marked it as a guess."
            return dict(objectiveId=key, action=action, reason=reason,
                        mode="advance" if action == "stretch" else "review")
    return None
