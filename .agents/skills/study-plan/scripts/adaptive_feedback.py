"""Use the same lesson evidence and first-submission findings for every tutor."""
from build_workbook import CHECKS, require
from diagnostics import matches_answer
from socratic import validate_reply


def first_reason(check):
    """Only writing captured before the corresponding reveal can ground a probe."""
    if check["kind"] == "practice":
        return check.get("beforeCriteria", "")
    return (check.get("learning", {}).get("beforeFeedback") or check.get("beforeFeedback")
            or "")


def _assisted(check):
    return (check["hint"] or check["solution"] or len(check["attempts"]) > 1
            or check.get("dialogue") or check.get("coach", {}).get("probe"))


def _independent(check):
    return (check.get("status") == "independent" and not check.get("ungraded")
            and not _assisted(check) and len(check["attempts"]) == 1
            and check.get("confidence") not in ("guessing", "unsure"))


def _can_show_repair(check):
    # A locked written explanation can settle a specific flawed inference
    # without certifying the quality of an unheard or unseen performance.
    return _independent(check) or (check["kind"] == "practice" and not _assisted(check)
                                   and bool(first_reason(check).strip()))


def _different(a, b, task):
    """A changed setting alone may still reward the very same shortcut."""
    def pair(item):
        response = item["attempts"][0] if item["attempts"] else first_reason(item)
        return [" ".join(text.casefold().split()) for text in (item["prompt"], response)]
    if task.get("kind") == "answer" and task.get("answers") and a["attempts"]:
        if matches_answer(task, a["attempts"][0]):
            return False
    return all(x and y and x != y for x, y in zip(pair(a), pair(b)))


def _open_flaws(history, tasks_for):
    """Keep a demonstrated flaw open across bare successes until a contrasting repair."""
    pending = {}
    for lesson in history:
        review = lesson.get("review", {})
        if review.get("historical"):
            continue
        for row in review.get("answerReviews", ()):
            item = lesson["checks"][row["check"] - 1]
            goal = item.get("objectiveId")
            if not goal or item.get("ungraded") or row["result"] in ("ambiguous", "unclear"):
                continue
            if row["method"] == "flawed":
                pending[goal] = item
            elif (goal in pending and row["result"] == "valid" and row["method"] == "sound"
                  and _can_show_repair(item) and _different(pending[goal], item, tasks_for(lesson)[row["check"]-1])):
                del pending[goal]
    return pending


def _prior(history, check, task):
    """Use the most recent check of this objective. Never skip past a setback."""
    key = check.get("objectiveId")
    if not key:
        return None
    for lesson in reversed(history[:-1]):
        for n, item in reversed(list(enumerate(lesson["checks"], 1))):
            if item.get("objectiveId") != key:
                continue
            review = lesson.get("review", {})
            finding = next((r for r in review.get("answerReviews", ()) if r["check"] == n), None)
            if (review.get("historical") or item.get("ungraded") or not finding):
                return None
            if finding["result"] == "invalid" or finding["method"] in ("flawed", "incomplete"):
                return "revisit"
            if (_independent(item) and finding["result"] == "valid" and finding["method"] == "sound"
                    and first_reason(item) and _different(item, check, task)):
                return "sound"
            return None
    return None


def feedback_guide(info, tasks_for=None):
    """Give the host eligibility, never an inferred method or unattempted key."""
    record = info["history"][-1]
    checks = record["checks"]
    tasks = _checks(info["submittedLesson"])
    targets = {t["check"]: t for t in info.get("answerReviewTargets", ())}
    latest = {}
    for n, item in enumerate(checks, 1):
        latest[item.get("objectiveId", n)] = n
    current = sorted(n for n in latest.values() if n in targets)
    learner = record.get("learner", {})
    preference = learner.get("feedbackPreference", "auto")
    pending = _open_flaws(info["history"][:-1], tasks_for or (lambda r: r["checks"]))
    guide = dict(latest=current, support=[], question=[], challenge=[], preference=preference,
                 recheck=[n for n in current if checks[n-1].get("objectiveId") in pending],
                 complete=len(current) == len(latest))
    if not current:
        return guide
    if pending:
        guide["contrast"] = [n for n in guide["recheck"] if _can_show_repair(checks[n-1]) and
                             _different(pending[checks[n-1]["objectiveId"]], checks[n-1], tasks[n-1])]
    # Only a free, already-budgeted opening may carry an extra intervention.
    free = ("nextLesson" in info and not any(k in info for k in (
        "openingCorrection", "openingGap", "openingRecall", "replan", "nextMock", "teachingPlan"))
        and "mock" not in record and preference == "auto" and not learner.get("question")
        and "requiredMode" not in info and record["self_rating"] == "ready"
        and learner.get("pace") != "slower")
    plan = info.get("adaptation", {})
    challenge = (free and plan.get("action") in (None, "stretch")
                 and guide["complete"] and not guide["recheck"]
                 and not any(source.get("ungraded") for source in record.get("stepSources", ()))
                 and all(_independent(item) for item in checks))
    for n in current:
        item, task = checks[n - 1], tasks[n - 1]
        goal = item.get("objectiveId")
        assisted = _assisted(item)
        if assisted:
            guide["support"].append(n)
        if (not free or assisted or not goal or not targets[n]["methodAvailable"]
                or item.get("learning", {}).get("purpose") == "recall"
                or item.get("confidence") == "guessing" or "rehearsal" in task
                or plan.get("objectiveId", goal) != goal):
            continue
        prior = _prior(info["history"], item, task)
        if prior != "revisit" and n not in guide["recheck"]:
            guide["question"].append(n)
        if challenge and prior == "sound":
            guide["challenge"].append(n)
    return guide


def choose_feedback(info, feedback):
    """Pick one move after the host reads the actual reasoning. Never change a grade."""
    guide = info.get("feedbackGuide")
    if not guide:
        return None
    rows = {row["check"]: row for row in feedback.get("answerReviews", ())}
    record = info["history"][-1]
    checks = record["checks"]
    targets = {row["check"]: row for row in info.get("answerReviewTargets", ())}
    current = guide["latest"]

    def move(action, reason, n=None, verified=False):
        result = dict(action=action, reason=reason, verified=verified)
        if n:
            result["check"] = n
            if "objectiveId" in checks[n - 1]:
                result["objectiveId"] = checks[n - 1]["objectiveId"]
        return result

    requested = guide["preference"] == "direct"
    if not rows:
        if requested:
            return move("explain", "requested")
        if guide["recheck"]:
            return move("explain", "recheck")
        previously_reviewed = any(r.get("review", {}).get("answerReviews") for r in info["history"][:-1])
        if guide["preference"] == "auto" and not previously_reviewed:
            return None  # Preserve plain v1 reviews without a new instruction or a prior flaw.
        return move("move-on", "no-evidence")
    if not current:
        return move("explain", "requested") if requested else move("move-on", "no-evidence")
    # An issue in the material calls for clarification, never remediation of the learner.
    decisions = []
    pending = pending_objectives(info, feedback)
    for n in current:
        row = rows.get(n)
        if not row:
            continue
        result, method = row["result"], row["method"]
        matched = targets[n].get("firstMatched")
        if result == "ambiguous" or (matched is not None and result in ("valid", "invalid")
                                     and (result == "valid") != matched):
            decisions.append((1, n, "explain", "item"))
        elif method == "flawed":
            decisions.append((5, n, "explain", "reasoning"))
        elif result == "invalid":
            decisions.append((4, n, "explain", "slip" if method == "sound" else "result"))
        elif method == "incomplete":
            if (n in guide["question"] and row.get("methodQuote")
                    and checks[n-1].get("objectiveId") not in pending):
                decisions.append((3, n, "question", "missing-link"))
            else:
                decisions.append((4, n, "explain", "missing-link"))
        elif result == "unclear":
            decisions.append((2, n, "explain", "unclear"))
        elif checks[n-1].get("objectiveId") in pending:
            decisions.append((2, n, "explain", "recheck"))
    if requested:
        return move("explain", "requested", max(decisions)[1] if decisions else current[-1])
    if decisions:
        _, n, action, reason = max(decisions)
        return move(action, reason, n)
    verified = guide["complete"] and all(
        n in rows and rows[n]["result"] == "valid" and rows[n]["method"] == "sound"
        and _independent(checks[n - 1]) for n in current)
    if verified and guide["challenge"]:
        return move("challenge", "transfer", guide["challenge"][-1], True)
    return move("move-on", "demonstrated" if verified else "unverified", current[-1], verified)


def pending_objectives(info, feedback):
    guide = info.get("feedbackGuide", {})
    checks = info["history"][-1]["checks"]
    pending = {checks[n-1]["objectiveId"] for n in guide.get("recheck", ())}
    for row in feedback.get("answerReviews", ()):
        if (row["check"] in guide.get("contrast", ()) and row["method"] == "sound"
                and row["result"] == "valid"):
            pending.discard(checks[row["check"]-1]["objectiveId"])
    current = dict(checks=checks, review=feedback)
    return pending | set(_open_flaws([current], lambda _: _checks(info["submittedLesson"])))


def _checks(lesson):
    return [s for s in lesson["steps"] if s["kind"] in CHECKS]


def validate_saved_move(tasks, tutor):
    move = tutor["feedbackMove"]
    reasons = dict(explain=("item", "reasoning", "slip", "result", "missing-link", "recheck",
                            "requested", "unclear"),
                   question=("missing-link",), challenge=("transfer",))
    reasons["move-on"] = ("no-evidence", "unverified", "demonstrated")
    require(isinstance(move, dict) and isinstance(move.get("action"), str)
            and move.get("reason") in reasons.get(move["action"], ())
            and move.get("verified") is (move["reason"] in ("transfer", "demonstrated"))
            and set(move) <= {"action", "reason", "verified", "check", "objectiveId"},
            "Invalid feedback move")
    n = move.get("check")
    require((n is None and move["reason"] in ("no-evidence", "requested", "recheck")
             and "objectiveId" not in move)
            or (type(n) is int and 1 <= n <= len(tasks)
                and move.get("objectiveId") == tasks[n-1].get("objectiveId")
                and (move["reason"] == "requested" or
                     any(r["check"] == n for r in tutor.get("answerReviews", ())))),
            "Invalid feedback check")
    if move["action"] in ("question", "challenge"):
        require(move.get("objectiveId") and tutor.get("adapted") is True
                and tutor.get("mode") == ("review" if move["action"] == "question" else "advance"),
                "Expected a scheduled feedback opening")


def check_question(info, feedback, move, prompt):
    """An optional, fresh warm-up. Keep it distinct from the pre-feedback dialogue."""
    n = move["check"]
    item = info["history"][-1]["checks"][n - 1]
    row = next(r for r in feedback["answerReviews"] if r["check"] == n)
    task = _checks(info["submittedLesson"])[n - 1]
    evidence = dict(reasoning=first_reason(item), prompt=task["prompt"], previous=[])
    validate_reply(evidence, dict(focus="evidence", quote=row["methodQuote"], question=prompt))
    require(row["methodQuote"] in prompt, "Use the learner's quoted phrase in the warm-up question")
    require(all(prompt not in text for text in [feedback[k] for k in ("observed", "focus", "plan", "verify")]
                + [r["explanation"] for r in feedback["answerReviews"]]),
            "Leave the question in the warm-up only")
