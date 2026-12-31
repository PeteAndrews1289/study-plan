"""Derive one path's profile from eligible work and explicit learner decisions.

Store decisions, never a second copy of an answer or a tutor's interpretation.
Ordinary check indices stay stable even when a source expires. A prepared
prerequisite check has its own final index, regardless of when it ran.
"""
from build_workbook import CHECKS, positive, require
from diagnostics import SPACE, resolved_steps


FIELDS = ("goal", "project", "experience", "preferences")
APPROACHES = ("trace", "compare", "demonstrate")
ADJUSTMENTS = ("corrected", "dismissed")


def _short_text(value, limit):
    # Browser maxlength is measured in UTF-16 code units.
    return isinstance(value, str) and len(value.encode("utf-16-le")) <= 2 * limit


def _reference(item, attempted):
    require(isinstance(item, dict) and positive(item.get("lesson")) and positive(item.get("check")),
            "Expected a lesson and check number in the profile")
    key = item["lesson"], item["check"]
    require(key in attempted, "Profile decisions require a completed lesson and an attempted check")
    if "approach" in item:
        require(item.get("status") == "corrected" and item["approach"] in APPROACHES,
                "Choose a supported approach for a correction")
    return key


def validate_profile(state, lessons):
    """Validate references independently of today's eligibility for grading."""
    stated = state.get("profile", {})
    require(isinstance(stated, dict) and set(stated) <= set(FIELDS)
            and all(_short_text(value, 1800) for value in stated.values()), "Invalid learner profile")
    if "personalization" not in state and not any(
            row and ("profileOpening" in row or "neutralOpening" in row) for row in state["log"]):
        return
    attempted = set()
    finished = 0
    for number, (unit, entry) in enumerate(zip(lessons, state["log"]), 1):
        if not entry:
            continue
        if "neutralOpening" in entry:
            require(number > 1 and entry["neutralOpening"] is True and "profileOpening" not in entry,
                    "Invalid neutral opening")
        if "profileOpening" in entry:
            # A started lesson keeps a minimal, text-free snapshot even after a reset.
            snapshot = entry["profileOpening"]
            _reference(snapshot, attempted)
            require(snapshot.get("status") in ADJUSTMENTS
                    and set(snapshot) <= {"lesson", "check", "status", "approach"},
                    "Invalid profile opening")
        if entry.get("finished"):
            finished = number
            check = 0
            for index, task in enumerate(resolved_steps(unit, entry), int(number > 1)):
                if task["kind"] not in CHECKS:
                    continue
                check += 1
                attempt = entry["attempts"][index]
                if (attempt.get("ok") if task["kind"] == "practice" else attempt["tries"]):
                    attempted.add((number, check))
            if entry.get("mapOpening", {}).get("quickCheck") or "recallOpening" in entry:
                opening = entry["attempts"][0]
                if opening["tries"] or (opening["ok"] and not opening["shown"]):
                    attempted.add((number, check + 1))

    if "personalization" not in state:
        return
    prefs = state["personalization"]
    require(isinstance(prefs, dict) and set(prefs) == {"version", "clearedThrough", "decisions"}
            and type(prefs["version"]) is int and prefs["version"] == 1
            and type(prefs["clearedThrough"]) is int and 0 <= prefs["clearedThrough"] <= finished
            and isinstance(prefs["decisions"], list), "Invalid profile settings")
    seen = set()
    for item in prefs["decisions"]:
        key = _reference(item, attempted)
        require(key[0] > prefs["clearedThrough"] and key not in seen,
                "Keep only one current decision per check after a reset")
        seen.add(key)
        status = item.get("status")
        allowed = {"lesson", "check", "status"}
        if status in ADJUSTMENTS:
            if "targetLesson" in item:
                target = item["targetLesson"]
                require(positive(target) and key[0] < target <= len(lessons),
                        "Choose a later lesson for the adjustment")
                allowed.add("targetLesson")
            if "reviewedIn" in item:
                number = item["reviewedIn"]
                require(positive(number) and key[0] <= number <= finished and "targetLesson" not in item
                        and lessons[number - 1].get("tutor", {}).get("correction")
                        == {"lesson": key[0], "check": key[1]}, "Invalid correction review")
                allowed.add("reviewedIn")
            if status == "corrected":
                require(_short_text(item.get("text"), 1200) and item["text"].strip(SPACE),
                        "Enter a nonempty learner correction of at most 1200 characters")
                allowed.update(("text", "approach"))
        elif status == "confirmed":
            require(item.get("origin", "offline") in ("offline", "tutor", "evidence"),
                    "Invalid confirmation origin")
            allowed.add("origin")
        else:
            require(status == "removed", "Unknown profile decision")
        require(set(item) <= allowed, "Unexpected profile decision fields")


def _suggestion(check):
    """Keep these prompts aligned with the workbook's offline suggestions."""
    if check["kind"] == "practice":
        return "A fresh demonstration could help check your self-assessment."
    if check["solution"] or check["hint"]:
        return "It may help to try a similar task without the cue."
    if len(check["attempts"]) > 1 or not check["checked"]:
        return "It may help to compare your first approach with another one."
    if check.get("confidence") in ("guessing", "unsure"):
        return "A fresh example could help check your reasoning."
    return "You may be ready to try a variation."


def _eligible(check):
    if check.get("ungraded"):
        return False
    return bool(check["checked"] if check["kind"] == "practice" else check["attempts"])


def _identity(number, index, check, decision):
    item = dict(lesson=number, check=index, status=decision.get("status", "tentative"))
    if "objectiveId" in check:
        item["objectiveId"] = check["objectiveId"]
    if item["status"] == "corrected":
        item["text"] = decision["text"].strip(SPACE)
        if "approach" in decision:
            item["approach"] = decision["approach"]
    return item


def profile_checks(row):
    """Reserve the final index for a completed opening so ordinary decisions never move."""
    return row["checks"] + [row[field] for field in ("mapCheck", "recallCheck") if field in row]


def inactive_corrections(state, history, lessons):
    """All feedback tied to an edited or no longer eligible correction is historical."""
    active = {}
    for decision in state.get("personalization", {}).get("decisions", []):
        if "reviewedIn" in decision:
            lesson, check = decision["lesson"], decision["check"]
            if _eligible(profile_checks(history["history"][lesson - 1])[check - 1]):
                active[decision["reviewedIn"]] = dict(lesson=lesson, check=check)
    return {number for number, unit in enumerate(lessons or [], 1)
            if (unit.get("tutor") or {}).get("correction") != active.get(number)}


def latest_checks(record):
    """Follow the order of actual work, including any opening before ordinary checks."""
    checks = list(record.get("diagnostic", {}).get("probes", []))
    checks.extend(record[key] for key in ("mapCheck", "recallCheck") if key in record)
    return {check["objectiveId"]: check for check in checks + record["checks"] if "objectiveId" in check}


def review_needs_source_check(record, review):
    """Retire the whole interpretation if a finding or a rated skill loses its source."""
    if any(record["checks"][r["check"] - 1].get("ungraded") for r in review.get("answerReviews", ())):
        return True
    latest = latest_checks(record)
    return any(skill["status"] != "unknown" and latest.get(skill.get("objectiveId"), {}).get("ungraded")
               for skill in review.get("skills", ()))


def withdrawn_reviews(state):
    """A general tutor narrative can refer to several checks in its lesson."""
    prefs = state.get("personalization", {})
    hidden = set(range(1, prefs.get("clearedThrough", 0) + 1))
    hidden.update(d["lesson"] for d in prefs.get("decisions", []) if d["status"] != "confirmed")
    return hidden


def profile_view(state, history, lessons=None):
    """Build the active view on demand, with dated references back to the work."""
    stated = {k: v.strip(SPACE) for k, v in state.get("profile", {}).items() if v.strip(SPACE)}
    prefs = state.get("personalization", {})
    decisions = {(d["lesson"], d["check"]): d for d in prefs.get("decisions", [])}
    hidden = withdrawn_reviews(state)
    retired = inactive_corrections(state, history, lessons)
    observations = []
    for row in history["history"]:
        number = row["number"]
        if not row["finished"] or number <= prefs.get("clearedThrough", 0):
            continue
        tutor = lessons[number - 1].get("tutor") if lessons else None
        if number in retired or not isinstance(tutor, dict):
            tutor = {}
        skills = tutor.get("skills", [])
        adaptation = tutor.get("adaptation")
        target = adaptation.get("objectiveId") if isinstance(adaptation, dict) else None
        last = {c["objectiveId"]: j for j, c in enumerate(row["checks"], 1) if "objectiveId" in c}
        # Regular checks are later evidence even though the opening has the last index.
        opening = row.get("mapCheck") or row.get("recallCheck")
        if opening:
            last.setdefault(opening["objectiveId"], len(row["checks"]) + 1)
        for index, check in enumerate(profile_checks(row), 1):
            decision = decisions.get((number, index), {})
            if not _eligible(check) or decision.get("status") in ("dismissed", "removed"):
                continue
            item = _identity(number, index, check, decision)
            item.update(task=check["task"], date=row["finished"])
            if index > len(row["checks"]):
                item["kind"] = "opening"
            observations.append(item)
            if item["status"] == "corrected":
                continue
            item["interpretation"] = _suggestion(check)
            key = item.get("objectiveId")
            origin = decision.get("origin", "offline")
            if item["status"] == "confirmed" and origin == "offline":
                continue  # A subsequent review cannot inherit an earlier confirmation.
            skill = None
            if last.get(key) == index:
                skill = next((s for s in skills if s["objectiveId"] == key), None)
            if not skill:
                item["status"] = "tentative"
                continue
            focus = tutor.get("focus") if len(skills) == 1 or target == key else None
            preferred = focus or skill["evidence"]
            specific = number in hidden or origin == "evidence"
            item["interpretation"] = skill["evidence"] if specific else preferred
            # Only the learner can confirm the replacement for a withdrawn focus.
            if origin == "tutor" and preferred != item["interpretation"]:
                item["status"] = "tentative"
    profile = dict(version=1, stated=stated, observations=observations)
    if "teachingPreferences" in state:
        profile["teachingPreferences"] = state["teachingPreferences"]
    return profile


def opening_correction(state, history):
    """Use the most recently edited eligible adjustment for the untouched opening."""
    rows = history["history"]
    if not rows or not rows[-1]["finished"] or len(rows) == len(state["log"]):
        return None
    for decision in reversed(state.get("personalization", {}).get("decisions", [])):
        if decision.get("targetLesson") == len(rows) + 1:
            number, index = decision["lesson"], decision["check"]
            check = profile_checks(rows[number - 1])[index - 1]
            if _eligible(check):
                return _identity(number, index, check, decision)
    return None
