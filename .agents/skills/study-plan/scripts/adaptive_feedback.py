"""Use the same lesson evidence and first-submission findings for every tutor."""
import re
import unicodedata

from build_workbook import CHECKS, require
from diagnostics import matches_answer
from socratic import MARKS, validate_reply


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


def _case(item):
    """Ignore cosmetic edits. Code indentation and the actual new evidence matter."""
    update = item.get("caseUpdate", {})
    return (_plain(item["prompt"]).rstrip(".!?。؟ "), item.get("code", "").rstrip(),
            _plain(update.get("prompt", "")), _plain(update.get("evidence", "")))


def _can_contrast(item, earlier):
    return (not item.get("ungraded") and _can_show_repair(item) and bool(first_reason(item).strip())
            and _case(item) != _case(earlier))


def _track(pending, lesson, review, *, checking=False):
    """Use the same chronological rule for a new reply and a reopened workbook.

    Several rules can be open on one objective. A single observation can
    resolve only the rule it explicitly tested.
    """
    for row in review.get("answerReviews", ()):
        n = row["check"]
        item = lesson["checks"][n - 1]
        goal = item.get("objectiveId")
        if "repair" in row:
            ref = row["repair"]
            key = (ref["lesson"], ref["check"])
            prior = pending.get(goal, {}).get(key)
            settles = (prior and row["result"] == "valid" and row["method"] == "sound"
                       and _can_contrast(item, prior))
            if checking:
                require(settles, "Link a repair to the open rule on this objective and use fresh unaided work")
            if settles:
                del pending[goal][key]
                if not pending[goal]:
                    del pending[goal]
        elif (goal and not item.get("ungraded") and row["result"] in ("valid", "invalid")
              and row["method"] == "flawed"):
            pending.setdefault(goal, {})[lesson["number"], n] = item


def _open_flaws(history):
    pending = {}
    for lesson in history:
        review = lesson.get("review", {})
        if not review.get("historical"):
            _track(pending, lesson, review)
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


def recall_retries(info):
    """A successful repeat in the same session cannot certify delayed recall.

    Only hold the objective practised after that opening. A later lesson gets
    its own assessment, and a different objective can still progress.
    """
    record = info["history"][-1]
    practised = {check.get("objectiveId") for check in record["checks"]}
    return {item["objectiveId"] for item in info.get("learningMeasurement", {}).get("items", ())
            if item["objectiveId"] in practised and item["delayed"]
            and item["delayed"]["lesson"] == record["number"]
            and not item["delayed"].get("finalReturn") and item["action"] != "transfer"}


def feedback_guide(info):
    """Give the host eligibility, never an inferred method or unattempted key."""
    record = info["history"][-1]
    checks = record["checks"]
    tasks = _checks(info["submittedLesson"])
    targets = {t["check"]: t for t in info.get("answerReviewTargets", ())}
    latest, eligible = {}, {}
    for n, item in enumerate(checks, 1):
        key = item.get("objectiveId", n)
        latest[key] = n
        if n in targets:
            eligible[key] = n
    current = sorted(eligible.values())
    learner = record.get("learner", {})
    preference = learner.get("feedbackPreference", "auto")
    pending = _open_flaws(info["history"][:-1])
    guide = dict(latest=current, support=[], question=[], challenge=[], preference=preference,
                 recheck=[n for n in current if checks[n-1].get("objectiveId") in pending],
                 complete=eligible == latest)
    if not current:
        return guide
    retry = recall_retries(info)
    if retry:
        guide["recallRetry"] = [n for n in current if checks[n-1].get("objectiveId") in retry]
    if guide["recheck"]:
        guide["openRules"] = [dict(objectiveId=key, lesson=j, check=k)
                              for key, refs in pending.items() if key in eligible for j, k in refs]
    # A second check can also repair an earlier rule within this same lesson.
    # Eligibility is never proof. The tutor must test the actual old prediction.
    earlier = {goal: list(refs.values()) for goal, refs in pending.items()}
    candidates = []
    for n, target in targets.items():
        item = checks[n-1]
        goal = item.get("objectiveId")
        if not goal:
            continue
        if (target.get("firstMatched", True) and "mock" not in record
                and "rehearsal" not in tasks[n-1]
                and any(_can_contrast(item, other) for other in earlier.get(goal, ()))):
            candidates.append(n)
        if target["methodAvailable"]:
            earlier.setdefault(goal, []).append(item)
    if candidates or guide["recheck"]:
        guide["contrast"] = candidates
    # Only a free, already-budgeted opening may carry an extra intervention.
    free = ("nextLesson" in info and not any(k in info for k in (
        "openingCorrection", "openingGap", "openingRecall", "replan", "nextMock", "teachingPlan"))
        and "mock" not in record and preference == "auto" and not learner.get("question")
        and "requiredMode" not in info and record["self_rating"] == "ready"
        and learner.get("pace") != "slower")
    plan = info.get("adaptation", {})
    challenge = (free and plan.get("action") in (None, "stretch")
                 and guide["complete"] and not guide["recheck"] and not retry
                 and not any(source.get("ungraded") for source in record.get("stepSources", ()))
                 and all(_independent(item) for item in checks))
    for n in current:
        item, task = checks[n - 1], tasks[n - 1]
        goal = item.get("objectiveId")
        assisted = _assisted(item)
        if assisted:
            guide["support"].append(n)
        if (not free or assisted or not goal or goal in retry or latest[goal] != n
                or not targets[n]["methodAvailable"]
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
    retry = guide.get("recallRetry")
    if not rows:
        if requested:
            return move("explain", "requested", retry[-1] if retry else None)
        if guide["recheck"]:
            return move("explain", "recheck")
        if retry:
            return move("explain", "recall", retry[-1])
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
        return move("explain", "requested", max(decisions)[1] if decisions else (retry or current)[-1])
    if decisions:
        _, n, action, reason = max(decisions)
        return move(action, reason, n)
    if retry:
        return move("explain", "recall", retry[-1])
    verified = guide["complete"] and all(
        n in rows and rows[n]["result"] == "valid" and rows[n]["method"] == "sound"
        and _independent(checks[n - 1]) for n in current)
    if verified and guide["challenge"]:
        return move("challenge", "transfer", guide["challenge"][-1], True)
    return move("move-on", "demonstrated" if verified else "unverified", current[-1], verified)


def pending_objectives(info, feedback):
    history = info["history"]
    pending = _open_flaws(history[:-1])
    _track(pending, history[-1], feedback, checking=True)
    return set(pending)


def _checks(lesson):
    return [s for s in lesson["steps"] if s["kind"] in CHECKS]


def _plain(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _quotes_reason(info, feedback, text):
    """Match an anchored probe even if an older host omitted the optional quote."""
    def contains(phrase):
        if not phrase or phrase not in text:
            return False
        # Use whole words for Latin text. Some scripts have no spaces between words.
        if any("LATIN" in unicodedata.name(c, "") for c in phrase) or phrase.isdecimal():
            return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))
        return True

    def triples(value):
        words = re.findall(r"\w+", value)
        return set(zip(words, words[1:], words[2:]))

    checks = info["history"][-1]["checks"]
    for row in feedback.get("answerReviews", ()):
        anchor = _plain(row.get("methodQuote", ""))
        if contains(anchor):
            return True
        writing = _plain(first_reason(checks[row["check"] - 1])).rstrip(".!?。؟")
        if contains(writing):
            return True
        if not anchor and row["method"] in ("incomplete", "flawed") and triples(writing) & triples(text):
            return True
    return False


def check_preference(info, feedback, skills, summary):
    """Protect feedback, including feedback-only reviews, and visible plan and map text."""
    if info.get("feedbackGuide", {}).get("preference") not in ("brief", "direct"):
        return
    statements = [feedback[k] for k in ("observed", "focus", "plan", "verify")]
    statements.extend(r["explanation"] for r in feedback.get("answerReviews", ()))
    for field in statements:
        text = _plain(field)
        if any(mark in text for mark in MARKS):
            require(("replan" in info or not text.endswith(tuple(MARKS)))
                    and not _quotes_reason(info, feedback, text),
                    "Respect the learner's preference. Explain in statements without a follow-up question")
    # An independent exercise may legitimately be phrased as a question.
    for field in [s["evidence"] for s in skills or ()] + list(summary):
        require(isinstance(field, str), "Use text for the plan and skill evidence")
        text = _plain(field)
        if any(mark in text for mark in MARKS):
            require(not _quotes_reason(info, feedback, text),
                    "Remove the declined follow-up from the plan and skill evidence")


def respect_opening_preference(info, feedback, lesson, mode):
    """Retain scheduled practice if a declined probe came back as ordinary practice."""
    if info["feedbackGuide"]["preference"] not in ("brief", "direct"):
        return False
    if "openingProbe" in info or "openingRecall" in info:
        return False  # A locally prepared check takes priority and is validated separately.
    proposed = _plain(lesson[mode])
    if not any(mark in proposed for mark in MARKS) or not _quotes_reason(info, feedback, proposed):
        return False
    require(not ("openingGap" in info or "openingCorrection" in info),
            "Keep the required practice without a follow-up about the learner's explanation")
    lesson[mode] = info["nextLesson"][mode]
    return True


def respect_probe_preference(info, feedback, move, skills, opening):
    """A separately authored knowledge-map probe can also repeat a declined question."""
    if info["feedbackGuide"]["preference"] not in ("brief", "direct"):
        return
    for skill in skills or ():
        probe = _plain(skill["probe"])
        if skill["probe"] == opening or not any(mark in probe for mark in MARKS):
            continue
        if _quotes_reason(info, feedback, probe):
            require(opening and move.get("objectiveId") and skill.get("objectiveId") == move["objectiveId"]
                    and not any(key in info for key in ("openingProbe", "openingRecall", "openingGap",
                                                         "openingCorrection")),
                    "Write a fresh skill probe without a follow-up about the learner's explanation")
            skill["probe"] = opening


def validate_saved_move(tasks, tutor):
    move = tutor["feedbackMove"]
    reasons = dict(explain=("item", "reasoning", "slip", "result", "missing-link", "recheck",
                            "requested", "unclear", "recall"),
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
                     (move["reason"] == "recall" and "answerReviews" not in tutor) or
                     any(r["check"] == n for r in tutor.get("answerReviews", ())))),
            "Invalid feedback check")
    if move["reason"] == "recall":
        require(move.get("objectiveId") and tutor.get("mode") == "review", "Expected a recall review")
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
