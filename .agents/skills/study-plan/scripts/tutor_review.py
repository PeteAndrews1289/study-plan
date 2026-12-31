"""Read the current learner's evidence and apply a tutor-authored response locally.

The process never calls a model. The host skill reads the report, teaches the
learner and supplies the new content. No browser session or API key is needed.
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from adaptive_feedback import (check_preference, check_question, choose_feedback, feedback_guide,
                               pending_objectives, recall_retries, respect_opening_preference,
                               respect_probe_preference)
from answer_review import review_targets, uncertain_objectives, validate_findings
from build_workbook import CHECKS, activity_groups, require, required_checks, strings, render, teaching_strings
from confidence import recommend
from diagnostics import resolved_steps, validate_lesson_answers
from learner_profile import inactive_corrections, latest_checks, review_needs_source_check, withdrawn_reviews
from revise_workbook import (guard_replacement, independent_checks, read_saved, read_json_element,
                             reject_source_edits, replace_unit, report, source_evidence, task_for_review)
from scheduling import effective_path, scheduled_rows, study_budget
from tutor_server import atomic_write, book_lock


def read_book(page):
    require(read_json_element(page, "progress") is not None,
            "No activity saved. Open the connected workbook and finish a lesson first.")
    return read_saved(page)


def minimum_minutes(unit):
    """Reserve a slot for every locked task and every remaining evidence type."""
    # The ordinary count already grants one minute for the protected check's
    # evidence type. Keep its full duration, including the example, exactly once.
    extra = sum(step["minutes"] - 1 for step in unit["steps"] if "teaching" in step)
    if "claimIds" not in unit["steps"][0]:
        return 2 + max(1, len(required_checks(unit))) + extra
    locked = sum(bool(task["claimIds"]) for task in unit["steps"])
    extra += sum(1 for step in unit["steps"] if step["claimIds"] and "caseUpdate" in step)
    checks = independent_checks(unit["steps"])
    return 1 + locked + len(checks) + int(not unit["steps"][-1]["claimIds"]) + extra


def plan_prerequisite(history, course, spare):
    """Reserve ordinary assessments first. Never send a prepared answer to the reviewer."""
    gap = dict(history["knowledgeMap"]["recommendation"])
    if gap["quickCheck"]:
        goal = next(obj for obj in course["objectives"] if obj["id"] == gap["objectiveId"])
        probe = goal["quickCheck"]
        if probe["minutes"] <= spare:
            history["openingProbe"] = {key: probe[key] for key in ("title", "prompt", "minutes")}
        else:
            gap["quickCheck"] = False
    history.update(openingGap=gap, requiredMode="review")


def planned_recall(history, course, spare):
    """Reserve the private check only if the revised window can still fit it."""
    selected = history.get("spacedReview", {}).get("next")
    if not selected:
        return None
    goal = next(obj for obj in course["objectives"] if obj["id"] == selected["objectiveId"])
    minutes = goal["recallChecks"][selected["check"] - 1]["minutes"]
    if minutes <= spare:
        return dict(objectiveId=goal["id"], check=selected["check"], minutes=minutes)
    return None


def opening_adaptation(history, number):
    """Select an eligible target only when the next opening can still change."""
    record = history["history"][number - 1]
    blocked = {key for key, check in latest_checks(record).items() if check.get("ungraded")}
    events = [event for event in history["confidenceHistory"]
              if event["lesson"] != number or event["objectiveId"] not in blocked]
    ready = (record["self_rating"] == "ready" and record["learner"].get("pace") != "slower"
             and not recall_retries(history)
             and all(check["status"] == "independent" for check in record["checks"])
             and not any(step.get("ungraded") for step in record.get("stepSources", [])))
    return recommend(events, number, ready)


def reviewed_lesson(unit, issues, mappings=None):
    """Filter any withdrawn keys from completed and upcoming lesson material."""
    if mappings is None:
        mappings = [source_evidence(step, issues) for step in unit["steps"]]
    steps = [task_for_review(task, source) for task, source in zip(unit["steps"], mappings)]
    return dict(unit, steps=steps)


def has_hidden_material(unit):
    return any("teaching" in step or "caseUpdate" in step or "measure" in step
               for _, group in activity_groups(unit) for step in group)


def teaching_context(unit, entry=None, cleared=False):
    """Retain only seen examples. Keep future checks and their keys local."""
    if entry is None:
        if not has_hidden_material(unit):
            # Future practice material can contain worked solutions to other checks.
            return dict(unit, steps=[{k: v for k, v in step.items() if k not in ("coach", "topic")}
                                     for step in unit["steps"]])
        # A reflection, code sample or warm-up can repeat the answer. Share only
        # the structure needed to retain source assignments, objectives and time.
        outline = {k: unit[k] for k in ("openingMinutes", "readings") if k in unit}
        fields = ("kind", "minutes", "objectiveId", "claimIds", "ungraded", "claimIssues")
        outline["steps"] = []
        for step in unit["steps"]:
            item = {k: step[k] for k in fields if k in step}
            if "teaching" in step:
                item["teaching"] = {k: step["teaching"][k] for k in ("level", "minutes")}
            if "caseUpdate" in step and step.get("claimIds"):
                item["minimumMinutes"] = 2
            outline["steps"].append(item)
        return outline

    steps = list(unit["steps"])
    for index, step in enumerate(steps):
        if not {"teaching", "coach", "caseUpdate"}.intersection(step):
            continue
        attempt = entry["attempts"][index + int(bool(unit.get("openingMinutes")))]
        if "caseUpdate" in step and (not attempt.get("decisionLocked") or attempt.get("ungraded")):
            steps[index] = task_for_review(step, {"ungraded": True})
            continue
        if cleared or attempt.get("ungraded"):
            steps[index] = {k: v for k, v in step.items() if k not in ("teaching", "coach")}
            continue
        if "coach" in step:
            if step["kind"] == "trace":
                # This passage was presented up front. Exposure does not imply comprehension.
                continue
            # Unopened examples and comparison answers are neither work nor evidence.
            actions = {"reading": "read", "prerequisite": "borrowed", "rephrase": "rephrased",
                       "probe": "comparedProbe", "transfer": "comparedTransfer", "commitFirst": "options"}
            visible = {k: v for k, v in step["coach"].items() if attempt.get("coach", {}).get(actions[k])}
            steps[index] = {k: v for k, v in step.items() if k != "coach"}
            if visible:
                steps[index]["coach"] = visible
            continue
        if "teaching" not in step:
            continue
        config = step["teaching"]
        seen = attempt.get("teaching", {}).get("seen", [])
        visible = dict(config, options=[item for item in config["options"] if item["method"] in seen])
        steps[index] = dict(step, teaching=visible)
    return dict(unit, steps=steps)


def evidence(course, progress):
    active = progress["active"]
    state = progress["paths"][active]
    path = effective_path(course["paths"][active], state)
    history = report(course, progress)
    rows = [row for g in path["groups"] for row in g["sessions"]]
    latest = None
    hidden = withdrawn_reviews(state) | inactive_corrections(state, history, path["lessons"])
    # Keep drafts in the local report only. Calculate schedules and learning
    # evidence first so a started lesson stays reserved and cannot be rewritten.
    history["history"] = [row for row in history["history"] if row["finished"]]
    skills = {}
    budget = history.get("schedule") or study_budget(path, state, course["limit"])
    for record in history["history"]:
        number = record["number"]
        unit = path["lessons"][number - 1]
        entry = state["log"][number - 1]
        record["learner"] = {k: entry[k] for k in ("work", "question", "pace", "feedbackPreference")
                             if entry.get(k)}
        if "beforeRubric" in entry:
            record["firstExplanation"] = entry["beforeRubric"]
        if unit.get("tutor") and number not in hidden:
            review = record["review"] = deepcopy(unit["tutor"])
            # The key may have been withdrawn since the finding was written.
            if review_needs_source_check(record, review):
                review["historical"] = True
                if "answerReviews" in review:
                    review["answerReviews"] = [row for row in review["answerReviews"]
                                               if not record["checks"][row["check"] - 1].get("ungraded")]
            previous = latest_checks(record)
            for item in review.get("skills", []):
                key = item["objectiveId"] if "objectives" in course else item["skill"].casefold()
                if previous.get(key, {}).get("ungraded"):
                    item.update(status="unknown", ungraded=True, claimIssues=previous[key]["claimIssues"])
                skills[key] = dict(item, lesson=number)
            if review.get("historical"):
                review.pop("feedbackMove", None)
        latest = number
    history.update(profile=state.get("profile", {}), skills=list(skills.values()),
                   facts=course["facts"], subject=course.get("subject"), project=path["name"],
                   request=course["request"], scope=path["omit"],
                   number=latest, minutesRemaining=budget["remaining"])
    if "maxWindowMinutes" in path:
        history["maxWindowMinutes"] = path["maxWindowMinutes"]
    if course.get("sources"):
        history.update(sources=course["sources"], sourceNote=course.get("sourceNote", ""))
    # Expose a correction as an opening instruction only during a new review
    # with enough time. Other decisions stay in the active learner profile.
    correction = history.pop("openingCorrection", None)
    teaching = history.pop("teachingPlan", None)
    # Some courses reuse the task prompt in the plain-language timetable.
    for item in history["upcoming"]:
        if has_hidden_material(path["lessons"][item["number"] - 1]):
            item["session"] = item["session"][:3]
    if latest is not None:
        submitted = path["lessons"][latest-1]
        reviewed = bool(submitted.get("tutor"))
        if latest in hidden:
            submitted = {k: v for k, v in submitted.items() if k != "tutor"}
        entry = state["log"][latest-1]
        if any(key in entry for key in ("profileOpening", "neutralOpening", "mapOpening", "recallOpening")):
            # Both stored alternatives were bypassed. Only the actual warm-up is evidence.
            submitted = {k: v for k, v in submitted.items() if k not in ("review", "advance")}
        if "diagnostic" in submitted:
            # The attempted probes are already in history. Exclude unchosen exercises.
            submitted = dict(submitted, steps=resolved_steps(submitted, state["log"][latest-1]))
            del submitted["diagnostic"]
        if "claims" in course:
            record = history["history"][latest-1]
            submitted = reviewed_lesson(submitted, history["claimIssues"], record["stepSources"])
            if "review" in record:
                submitted["tutor"] = record["review"]
        cleared = latest <= state.get("personalization", {}).get("clearedThrough", 0)
        history["submittedLesson"] = teaching_context(submitted, entry, cleared)
        if not reviewed:
            targets = review_targets(history["submittedLesson"], history["history"][latest-1]["checks"])
            if targets:
                history["answerReviewTargets"] = targets
        if (latest < len(rows) and state["log"][latest] is None
                and not (reviewed and latest in hidden)):
            tail = sum(r[2] for r in rows[latest+1:])
            window = state["log"][latest-1].get("nextMinutes", rows[latest][2])
            require(type(window) is int and 3 <= window <= rows[latest][1],
                    "Check the requested next lesson duration")
            room = min(window, rows[latest][2], max(0, history["minutesRemaining"] - tail))
            if "schedule" in history:
                schedule = history["schedule"]
                slot = schedule["slots"][latest + 1 - schedule["fromLesson"]]
                shared = schedule["windows"][slot]
                # An earlier overrun must not take time reserved for later checks.
                later = shared["needed"] - rows[latest][2]
                room = min(room, max(0, shared["remaining"] - later))
            history["availableNextMinutes"] = room
            upcoming = path["lessons"][latest]
            reserved = minimum_minutes(upcoming) - 1  # Everything except the one-minute opening.
            if "mock" in upcoming:
                # Preserve the planned questions and withhold keys from the earlier review.
                history["nextMock"] = upcoming["mock"]["kind"]
                if room < rows[latest][2]:
                    history["replan"] = "The complete mock needs its full session. Replan before starting."
            elif any("measure" in task for task in upcoming["steps"]):
                # Keep both fresh items and the intervening teaching local and intact.
                history["nextMeasurement"] = True
                if room < rows[latest][2]:
                    history["replan"] = "The paired checks need the planned session. Replan before starting."
            elif room > reserved:
                # Redact the whole outline before an expired source can remove
                # the marker for a hidden case but leave a revealing reflection.
                visible = teaching_context({k: v for k, v in upcoming.items() if k != "deferredActivity"})
                if "claims" in course:
                    visible = reviewed_lesson(visible, history["claimIssues"])
                history["nextLesson"] = visible
                recall = planned_recall(history, course, room - reserved)
                if teaching and not reviewed:
                    history["teachingPlan"] = teaching
                if correction and not reviewed:
                    history.update(openingCorrection=correction, requiredMode="review")
                elif history.get("knowledgeMap", {}).get("recommendation") and not reviewed:
                    plan_prerequisite(history, course, room - reserved)
                elif recall and not reviewed:
                    history.update(openingRecall=recall, requiredMode="review")
                elif "confidenceHistory" in history and not reviewed:
                    adaptation = opening_adaptation(history, latest)
                    if adaptation:
                        history["adaptation"] = adaptation
                    elif (state["log"][latest-1].get("pace") == "slower"
                          or state["log"][latest-1]["self"] == "review"):
                        history["requiredMode"] = "review"
            else:
                history["replan"] = "Too little time remains for all required checks after reserving later sessions."
        if not reviewed:
            history["feedbackGuide"] = feedback_guide(history)
    # Exclude routine navigation and status updates. Any learner edits invalidate a draft.
    relevant = [course, active, state["log"], state.get("profile", {})]
    # Bind replies to the export locally without disclosing its ID to a tutor.
    if "copy" in progress:
        relevant.append({"copy": progress["copy"]})
    if "personalization" in state:
        relevant.append(state["personalization"])
    if "teachingPreferences" in state:
        relevant.append(state["teachingPreferences"])
    if "memory" in state:
        relevant.append(state["memory"])
    if "schedule" in state:
        relevant.append(state["schedule"])
    if "scope" in state:
        relevant.append(state["scope"])
    if "followUp" in history:
        # A launch, draft, submission or deadline change invalidates old feedback.
        relevant.extend((state.get("followUp"), history["followUp"]))
    if "spacedReview" in history:
        # A check can become due during a review without an edit to the saved file.
        relevant.append(history["spacedReview"])
        relevant.append(history["retention"])
    if "claimIssues" in history:
        # A source can expire while a draft is being generated, without a file edit.
        relevant.append(history["claimIssues"])
    data = json.dumps(relevant, sort_keys=True, ensure_ascii=True).encode()
    history["basis"] = hashlib.sha256(data).hexdigest()
    return history


def observations(info, items):
    require(isinstance(items, list) and 1 <= len(items) <= 3, "Choose 1 to 3 skill observations")
    if "objectives" in info:
        labels = {obj["id"]: obj["label"] for obj in info["objectives"]}
        record = info["history"][info["number"] - 1]
        # A successful opening cannot override a later attempt that needed help.
        latest = latest_checks(record)
        result = []
        for item in items:
            strings(item, "objectiveId status evidence probe")
            if "claims" in info:
                require(set(item) <= {"objectiveId", "status", "evidence", "probe", "skill"},
                        "Do not attach new source information to an observation")
            key = item["objectiveId"]
            require(key in labels, "Use a known objectiveId for each observation")
            require(item["status"] in ("unknown", latest.get(key, {}).get("status")),
                    "Tie each status to the latest check of that objective in the completed lesson")
            result.append(dict(item, skill=labels[key]))
        return result  # The course validator checks distinct IDs on render.
    seen = set()
    for item in items:
        strings(item, "skill status evidence probe")
        key = item["skill"].casefold()
        require(key not in seen, "Record a skill once per review")
        seen.add(key)
        require(item["status"] in ("independent", "supported", "reported", "unknown"),
                "Choose an evidence status for each skill")
    return items


def validate_opening(info, response, skills, lesson):
    """Bind the target's fresh probe to the one opening the learner will see."""
    plan = info["adaptation"]
    key, mode = plan["objectiveId"], plan["mode"]
    require(response.get("adaptation") == dict(objectiveId=key, action=plan["action"])
            and response["mode"] == mode, "Use the requested adaptation, objectiveId and mode")
    strings(lesson, mode)
    opening = lesson[mode]
    require(any(item["objectiveId"] == key and item["probe"] == opening for item in skills),
            "Use the target objective's probe verbatim as the selected opening")

    require_fresh_opening(info, lesson, opening)


def require_fresh_opening(info, lesson, opening):
    def normalized(text):
        return " ".join(text.casefold().split())

    original = info["nextLesson"]
    existing = [original["review"], original["advance"]]
    for record in info["history"]:
        # A prerequisite can come from an older lesson. A new check should
        # test transfer instead of replaying the question that exposed it.
        existing.extend(check["prompt"] for check in record["checks"] if "prompt" in check)
        for check in record["checks"]:
            coach = check.get("coach", {})
            existing.extend(coach[key]["prompt"] for key in ("probe", "transfer") if key in coach)
            existing.extend(teaching_strings(check.get("caseUpdate", {})))
        existing.extend(probe["task"]["prompt"] for probe in record.get("diagnostic", {}).get("probes", []))
        for key in ("mapCheck", "recallCheck"):
            if key in record:
                existing.append(record[key]["prompt"])
        if "warmup" in record:
            existing.append(record["warmup"]["prompt"])
    for step in info["submittedLesson"]["steps"] + original["steps"] + lesson["steps"]:
        existing.extend(teaching_strings(step.get("coach", {})))
        existing.extend(teaching_strings(step.get("caseUpdate", {})))
        existing.extend(teaching_strings(step.get("topic", {})))
        if "prompt" in step:
            existing.append(step["prompt"])
        if step["kind"] == "answer" and "answers" in step:
            existing.extend(step["answers"] + [step["success"]])
        elif step["kind"] == "choice" and "choices" in step:
            existing.extend([step["choices"][step["correct"]], step["feedback"][step["correct"]]])
        elif step["kind"] == "practice":
            existing.extend(step.get("criteria", []))
    require(normalized(opening) not in {normalized(text) for text in existing},
            "Write a fresh opening instead of copying a scheduled task or answer")


def _exercise(task):
    """Compare actual stimuli. Preserve case, punctuation and code indentation."""
    change = task.get("caseUpdate", {})
    choices = tuple(sorted(task["choices"])) if task["kind"] == "choice" else ()
    return (task["kind"], task["prompt"].strip(), task.get("code"), choices,
            change.get("prompt"), change.get("evidence"))


def require_fresh_checks(info, path, state, replacement, mode):
    """Check only new assessments on the active route, after the opening is selected."""
    seen = set()
    for row in info["history"]:
        if "mock" in row:
            continue
        index = row["number"] - 1
        steps = resolved_steps(path["lessons"][index], state["log"][index])
        checks = (step for step in steps if step["kind"] in CHECKS)
        for task, result in zip(checks, row["checks"]):
            if not result.get("ungraded") and (result["checked"] or result["solution"]):
                seen.add(_exercise(task))
        for probe in row.get("diagnostic", {}).get("probes", []):
            if probe["result"] == "correct":
                seen.add(_exercise(probe["task"]))

    # Workbook validation separately protects the private recall and prerequisite
    # banks. Here the generated opening may just be an unused fallback.
    opening = None if "openingRecall" in info or "openingProbe" in info else replacement[mode].strip()
    scheduled = Counter((task.get("objectiveId"), _exercise(task))
                        for task in info["nextLesson"]["steps"] if task["kind"] in CHECKS)
    for n, task in enumerate(replacement["steps"], 1):
        if task["kind"] not in CHECKS:
            continue
        key = _exercise(task)
        # An existing exercise can be retitled or retimed. Consume it only
        # once so the tutor cannot insert a second copy of the same task.
        target = (task.get("objectiveId"), key)
        carried = scheduled[target] > 0
        if carried:
            scheduled[target] -= 1
        if not (task.get("claimIds") or "rehearsal" in task or "teaching" in task
                or task.get("learning", {}).get("purpose") == "recall"):
            copies_opening = task["prompt"].strip() == opening and not (task.get("code") or "caseUpdate" in task)
            unchanged = carried and opening == info["nextLesson"].get(mode)
            require((carried or key not in seen) and (unchanged or not copies_opening),
                    f"Step {n} needs a fresh check. Change the decision or evidence before trying again.")
        seen.add(key)


def revised_page(page, response, *, expected=None):
    course, progress = read_book(page)
    require(expected is None or expected.accepts(course, progress),
            "Reopen the replaced workbook")
    if "claims" in course:
        reject_source_edits(response)
    info = evidence(course, progress)
    number = info["number"]
    require(number is not None, "Wait for a completed lesson")
    require(response.get("basis") == info["basis"],
            "Work or course has changed since inspection. Read the current evidence again")
    require(type(response.get("number")) is int and response["number"] == number,
            "Review the latest completed lesson")
    mode = response.get("mode")
    require(mode in ("review", "advance"), "Use review or advance for the next opening")
    if "requiredMode" in info:
        require(mode == info["requiredMode"],
                "Use review mode for a prerequisite, recall check, correction or request to slow down or have another try")
    require("adaptation" in info or "adaptation" not in response,
            "No confidence adaptation was requested for this review")
    correction = info.get("openingCorrection")
    if correction:
        target = response.get("correction")
        require(isinstance(target, dict) and set(target) == {"lesson", "check"}
                and all(type(target[k]) is int and target[k] == correction[k] for k in target),
                "Acknowledge the learner's correction for the requested lesson and check")
    else:
        require("correction" not in response, "No opening correction is pending")
    gap = info.get("openingGap")
    if gap:
        require(response.get("prerequisite") == {key: gap[key] for key in ("objectiveId", "forObjectiveId")},
                "Use the requested prerequisite and the objective that needs it")
    else:
        require("prerequisite" not in response, "No prerequisite opening was requested")
    teaching = info.get("teachingPlan")
    if teaching:
        require(response.get("teaching") == {key: teaching[key] for key in ("objectiveId", "method")},
                "Use the selected teaching method for the requested objective")
    else:
        require("teaching" not in response, "No teaching method was requested")
    feedback = response["feedback"]
    strings(feedback, "observed focus plan verify")
    require(set(feedback) <= {"observed", "focus", "plan", "verify", "answerReviews"},
            "Unexpected feedback key")
    validate_findings(info, feedback)
    move = choose_feedback(info, feedback)
    path = course["paths"][progress["active"]]
    require(not path["lessons"][number-1].get("tutor"), "This lesson was already reviewed")
    skills = None
    if "skills" in response or "objectives" in info:
        skills = observations(info, response.get("skills"))
        uncertain = uncertain_objectives(info, feedback) | pending_objectives(info, feedback)
        for skill in skills:
            if skill.get("objectiveId") in uncertain:
                skill["status"] = "unknown"
    change = response.get("next")
    adaptation = info.get("adaptation")
    retry = move and move.get("check") in info["feedbackGuide"].get("recallRetry", ())
    if "nextLesson" in info:
        require(isinstance(change, dict), "Provide the full next lesson and a summary")
        if "claims" in course:
            reject_source_edits(change)
        replacement = deepcopy(change["lesson"])
        state = progress["paths"][progress["active"]]
        scheduled = effective_path(path, state)
        upcoming = scheduled["lessons"][number]
        guard_replacement(upcoming, replacement, course.get("objectives", ()), context=info)
        # Compare the proposed opening against the private original locally.
        info = dict(info, nextLesson=upcoming)
        if "adaptation" in info:
            validate_opening(info, response, skills, replacement)
        if move:
            # A confidence recommendation predates the review of the actual reasoning.
            # Keep the two generated alternatives and select only an eligible one.
            action = move["action"]
            if adaptation and adaptation["action"] == "stretch" and action != "challenge":
                mode = "review"
                adaptation = None
            elif action == "challenge":
                mode = "advance"
            elif action in ("question", "explain"):
                mode = "review"
            strings(replacement, mode)
            restored = respect_opening_preference(info, feedback, replacement, mode)
            if restored:
                adaptation = None
            # A host may already have selected review while leaving a stretch
            # probe on the skill. Keep any reserved opening and its target.
            retry = (retry and not adaptation and not any(key in info for key in (
                "openingGap", "openingCorrection", "openingRecall", "teachingPlan")))
            if restored or retry or action in ("question", "challenge") or mode != response["mode"]:
                opening = replacement[mode]
                if not restored:
                    require_fresh_opening(info, replacement, opening)
                if action == "question":
                    check_question(info, feedback, move, opening)
                key = move.get("objectiveId") or info.get("adaptation", {}).get("objectiveId")
                for skill in skills or ():
                    if key and skill.get("objectiveId") == key:
                        skill["probe"] = opening
            if adaptation and (move["reason"] == "item" or
                               adaptation["objectiveId"] in uncertain_objectives(info, feedback)):
                # A provisional key mismatch or a correct guess is not a diagnosis.
                adaptation = None
        if "openingProbe" in info:
            probe = info["openingProbe"]
            require(replacement.get("review") == probe["prompt"]
                    and type(replacement.get("openingMinutes")) is int
                    and replacement["openingMinutes"] >= probe["minutes"],
                    "Keep the prepared prerequisite prompt and allow enough time for its check")
        elif "openingRecall" in info:
            require(type(replacement.get("openingMinutes")) is int
                    and replacement["openingMinutes"] >= info["openingRecall"]["minutes"],
                    "Leave enough opening time for the prepared recall check")
        elif correction or gap:
            strings(replacement, "review")
            require_fresh_opening(info, replacement, replacement["review"])
        summary = change["summary"]
        require(isinstance(summary, list) and len(summary) == 3,
                "Supply a short title, activity and success check")
        rows = [row for g in path["groups"] for row in g["sessions"]]
        row = rows[number]
        # If previous logged work consumed slack, explicitly reclaim time in this slot.
        working = scheduled_rows(path, state)
        tail = sum(r[2] for r in working[number+1:])
        minutes = change.get("minutes", working[number][2])
        require(type(minutes) is int and 0 < minutes <= row[1] and minutes <= row[2]
                and minutes <= info["availableNextMinutes"],
                "Keep or shorten the planned duration without exceeding this window")
        require(minutes + tail <= info["minutesRemaining"],
                "The old plan no longer fits. Replan remaining sessions before applying")
        row[2:] = [minutes] + summary
        replacement["revised"] = True
        replace_unit(path, state, number, replacement)
    else:
        require(change is None, "No unstarted immediate next lesson. Return feedback only")
        if retry:
            mode = "review"
    check_preference(info, feedback, skills, summary if change else ())
    if move:
        respect_probe_preference(info, feedback, move, skills, replacement[mode] if change else None)
    tutor = path["lessons"][number-1]["tutor"] = dict(feedback, mode=mode, adapted=bool(change))
    if move:
        tutor["feedbackMove"] = move
        # Keep the original writing in the attempt. Never persist an extra quote in history.
        if "answerReviews" in feedback:
            tutor["answerReviews"] = []
            for row in feedback["answerReviews"]:
                saved = {k: v for k, v in row.items() if k != "methodQuote"}
                if "repair" in row:
                    saved["repair"] = {k: row["repair"][k] for k in ("lesson", "check")}
                tutor["answerReviews"].append(saved)
    if adaptation:
        tutor["adaptation"] = adaptation
    if gap:
        path["lessons"][number-1]["tutor"]["prerequisite"] = gap
    if teaching:
        # Historical recommendation only. The attempt records actual exposure.
        path["lessons"][number-1]["tutor"]["teaching"] = dict(response["teaching"])
    if correction:
        path["lessons"][number-1]["tutor"]["correction"] = response["correction"]
        # The reviewed prompt now owns this opening. Later edits may target it
        # again, without re-reviewing or rewriting a learner's previous work.
        for choice in progress["paths"][progress["active"]]["personalization"]["decisions"]:
            if choice.get("targetLesson") == number + 1:
                del choice["targetLesson"]
                if all(choice[key] == correction[key] for key in ("lesson", "check")):
                    choice["reviewedIn"] = number
    if skills:
        path["lessons"][number-1]["tutor"]["skills"] = skills
    validate_lesson_answers(dict(steps=[], tutor=path["lessons"][number-1]["tutor"]), number)
    course["version"] = progress["version"] = progress["version"] + 1
    progress["revision"] = progress.get("revision", 0) + 1
    if not any(r and not r["finished"] for r in progress["paths"][progress["active"]]["log"]):
        progress.update(page="result", current=number-1)
    marker = '<script id="progress" type="application/json">'
    data = json.dumps(progress, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    updated = render(course).replace(marker + "null</script>", marker + data + "</script>", 1)
    read_saved(updated)
    if change:
        # These learner-facing fields are visible before the next independent response.
        preview = [*summary[:2], *(feedback[k] for k in ("observed", "focus", "plan", "verify"))]
        validate_lesson_answers(replacement, number + 1, previous=upcoming, preview=preview)
        require_fresh_checks(info, scheduled, state, replacement, mode)
    return updated


def apply(book, response, *, expected=None):
    require(book.name.endswith(".private.html") and not book.is_symlink(), "Apply only to a private workbook")
    with book_lock(book):
        updated = revised_page(book.read_text(encoding="utf-8-sig"), response, expected=expected)
        atomic_write(book, updated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path, help="Local learner workbook ending in .private.html")
    parser.add_argument("--apply", type=Path, help="Private tutor response JSON, applied in place")
    args = parser.parse_args()
    try:
        if args.apply:
            apply(args.book, json.loads(args.apply.read_text(encoding="utf-8-sig")))
            print("Tutor review saved. The connected workbook can now refresh.")
        else:
            course, progress = read_book(args.book.read_text(encoding="utf-8-sig"))
            print(json.dumps(evidence(course, progress), ensure_ascii=True, indent=2))
    except (OSError, ValueError, KeyError, AttributeError, TypeError, IndexError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
