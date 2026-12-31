"""Inspect an exported progress copy, or substitute an unstarted lesson in a new copy.

Only JSON data is read. The source page and embedded Python examples are never run.
"""
import argparse
import json
import uuid
from pathlib import Path

from adaptive_feedback import validate_saved_move
from answer_review import validate_rows
from build_workbook import CHECKS, array, render, require, required_checks, validate
from confidence import add_event
from course_memory import validate_memory
from diagnostics import (SPACE, matches_answer, practice_answered, resolved_steps,
                         validate_diagnostic, validate_lesson_answers)
from knowledge_map import knowledge_map, validate_map_opening
from measurement import learning_measurement
from learner_profile import opening_correction, profile_view, validate_profile
from measurement_design import preserve_measurements
from mock_practice import mark_unanswered, mock_summary, validate_mock_record
from follow_up import follow_up_report, validate_follow_up_record
from recall import spaced_review, timeline
from retention import retention_report
from scheduling import effective_path, schedule_report, scheduled_rows, scope_report, validate_schedule
from socratic import browser_text as _browser_text, submitted, validate_dialogue
from source_check import claim_issues
from teaching import teaching_report, validate_teaching


def read_json_element(page, key):
    start = f'<script id="{key}" type="application/json">'
    require(page.count(start) == 1, f"Missing or duplicate {key} data")
    value, end, _ = page.split(start, 1)[1].partition("</script>")
    require(end, f"Incomplete {key} data")
    return json.loads(value)


def validate_coach_attempt(task, attempt):
    """Accept in-progress notes. Only the associated controls can lock them for review."""
    spec, saved = task.get("coach"), attempt["coach"]
    require(spec and isinstance(saved, dict), "Unexpected coaching record")
    flags = {"read": "reading", "skippedReading": "reading", "borrowed": "prerequisite",
             "rephrased": "rephrase", "options": "commitFirst",
             "comparedProbe": "probe", "comparedTransfer": "transfer"}
    notes = {"commit": "commitFirst", "probe": "probe", "transfer": "transfer"}
    for key, value in saved.items():
        if key in flags:
            require(flags[key] in spec and value is True, "Unexpected coaching action")
        elif key in notes:
            require(notes[key] in spec and isinstance(value, str) and len(value) <= 2000,
                    "Invalid coaching response")
        else:
            require(key == "commitConfidence" and "commitFirst" in spec
                    and value in ("guessing", "unsure", "confident"), "Unexpected coaching field")
    if saved.get("read") or saved.get("borrowed"):
        require(attempt.get("hint") is True and "hintAfter" in attempt,
                "Preserve the timing of reading or prerequisite help")
    if "probe" in saved or "comparedProbe" in saved:
        require(task["kind"] in ("choice", "answer") and attempt["tries"]
                and not matches_answer(task, str(attempt["tries"][0])),
                "A coaching probe follows a missed first attempt")
    if saved.get("comparedProbe"):
        require(attempt.get("ok"), "Finish the exercise before comparing the probe")
    if "transfer" in saved or "comparedTransfer" in saved:
        require(attempt.get("ok") or task["kind"] == "practice" and attempt.get("compared"),
                "Try the exercise before the transfer case")


def validate_case_attempt(task, attempt, unlocked, advanced):
    """Only an authored, reachable case can carry a first decision or a pass."""
    fields = {"initialDecision", "passReason", "decisionLocked"}
    if not task or "caseUpdate" not in task:
        require(fields.isdisjoint(attempt), "Unexpected case decision")
        return
    first = attempt.get("initialDecision", "")
    locked = attempt.get("decisionLocked", False)
    compared = attempt.get("compared", False)
    require(unlocked or (fields.isdisjoint(attempt) and not attempt.get("hint")
                         and not attempt.get("confidence")), "Unlock this case before answering")
    require(_browser_text(first, 2000) and ("decisionLocked" not in attempt
            or locked is True and "initialDecision" in attempt and (not first or first.strip(SPACE))),
            "Keep the initial decision or record an explicit pass")
    if "passReason" in attempt:
        reason = attempt["passReason"]
        require(not first and _browser_text(reason, 400) and reason.strip(SPACE),
                "A case pass can include a brief reason instead of an initial answer")
    require("response" not in attempt or locked and _browser_text(attempt["response"], 14000),
            "Reveal the case update before responding to it")
    require(("compared" not in attempt and "beforeCriteria" not in attempt)
            or locked and compared is True and _browser_text(attempt.get("beforeCriteria"), 14000),
            "Keep the case response from before comparison")
    # Unticked elements can be sparse in JS. JSON transports those gaps as null.
    flags = attempt["criteria"]
    require(not attempt["tries"] and attempt.get("shown") is False and type(attempt.get("ok")) is bool
            and (compared or not (attempt["ok"] or flags))
            and len(flags) <= len(task["criteria"]) and all(v is None or type(v) is bool for v in flags),
            "Use the case checklist only after comparison")
    require(not advanced or attempt["ok"] or attempt.get("ungraded") is True,
            "Complete the case self-check before moving on")


def preserve_case_decisions(previous, updated):
    """Connected saves may edit later work but cannot replace a revealed snapshot."""
    for old, new in zip((previous or {}).get("paths", []), updated["paths"]):
        for before, after in zip(old["log"], new["log"]):
            for index, saved in enumerate((before or {}).get("attempts", [])):
                if not saved.get("decisionLocked"):
                    continue
                attempts = (after or {}).get("attempts", [])
                keys = ["decisionLocked", "initialDecision", "passReason"]
                if saved.get("compared"):
                    keys.extend(("compared", "beforeCriteria"))
                require(index < len(attempts) and all(saved.get(k) == attempts[index].get(k) for k in keys),
                        "Preserve the recorded case decisions")


def preserve_dialogues(previous, updated):
    """Retain all prompts and submitted replies. Only the live reply is editable."""
    for old, new in zip((previous or {}).get("paths", []), updated["paths"]):
        for before, after in zip(old["log"], new["log"]):
            for index, saved in enumerate((before or {}).get("attempts", [])):
                old_turns = saved.get("dialogue", [])
                attempts = (after or {}).get("attempts", [])
                turns = attempts[index].get("dialogue", []) if index < len(attempts) else []
                if submitted(saved):
                    require(turns == old_turns, "Preserve submitted reasoning work")
                elif old_turns:
                    require(len(turns) >= len(old_turns) and turns[:len(old_turns)-1] == old_turns[:-1]
                            and all(turns[len(old_turns)-1][key] == value for key, value in old_turns[-1].items()
                                    if key != "reply"), "Preserve the questions and earlier reasoning")


def validate_lesson_feedback(value):
    """Keep optional course feedback distinct from responses and assessment evidence."""
    require(isinstance(value, dict) and set(value) == {"issue", "note", "share"}
            and value["issue"] in ("unclear", "missing", "giveaway", "disputed", "pace-fast", "pace-slow")
            and type(value["share"]) is bool, "Invalid lesson feedback")
    require(_browser_text(value["note"], 400), "Invalid lesson feedback note")


def read_saved(page):
    course = read_json_element(page, "data")
    validate(course)
    progress = read_json_element(page, "progress")
    require(isinstance(progress, dict) and progress.get("format") == 2,
            "Use Save a copy with progress in the workbook before sharing it")
    require(progress["id"] == course["id"] and progress["version"] == course.get("version", 1),
            "The progress belongs to a different course or edition")
    require(type(progress["active"]) is int and 0 <= progress["active"] < len(course["paths"])
            and len(progress["paths"]) == len(course["paths"]), "Inconsistent course paths")
    goals = {goal["id"]: goal for goal in course.get("objectives", [])}
    banks = {key: goal for key, goal in goals.items() if "recallChecks" in goal}
    for path, state in zip(course["paths"], progress["paths"]):
        used = set()
        require(len(state["log"]) == len(path["lessons"]) and type(state["week"]) is int
                and 0 <= state["week"] < len(path["groups"]), "Inconsistent lesson history")
        validate_schedule(path, state)
        path = effective_path(path, state)
        for i, entry in enumerate(state["log"]):
            if entry is None:
                continue
            if "feedbackPreference" in entry:
                require(entry["feedbackPreference"] in ("direct", "brief"),
                        "Choose direct or brief feedback or leave the preference empty")
            require(i == 0 or (state["log"][i-1] or {}).get("finished"),
                    "Lesson sequence is inconsistent")
            unit = path["lessons"][i]
            validate_diagnostic(unit, entry)
            steps = resolved_steps(unit, entry)
            tutor = unit.get("tutor", {})
            if "answerReviews" in tutor or "feedbackMove" in tutor:
                require(entry.get("finished"), "Only a completed lesson can have answer reviews")
                tasks = [task for task in steps if task["kind"] in CHECKS]
                if "answerReviews" in tutor:
                    validate_rows(tasks, tutor["answerReviews"], lesson=i + 1)
                if "feedbackMove" in tutor:
                    validate_saved_move(tasks, tutor)
            expected = len(steps) + int(i != 0)
            require(len(entry["attempts"]) == expected and
                    0 <= entry["step"] <= entry["unlocked"] < expected,
                    "Lesson record has the wrong number of steps")
            validate_mock_record(unit, entry, int(i != 0))
            if "mapOpening" in entry:
                require(i > 0, "A prerequisite opening requires a previous lesson")
                validate_map_opening(goals, unit, entry, used)
            for index, attempt in enumerate(entry["attempts"]):
                quick = index == 0 and (entry.get("mapOpening", {}).get("quickCheck") or "recallOpening" in entry)
                require(quick or "skipped" not in attempt, "Only a quick check can be skipped")
                require(isinstance(attempt["tries"], list) and isinstance(attempt["criteria"], list),
                        "Unexpected attempt data")
                j = index - int(i != 0)
                validate_case_attempt(steps[j] if j >= 0 else None, attempt,
                                      index <= entry["unlocked"] and ("diagnostic" not in entry
                                                                      or entry["diagnostic"]["route"]),
                                      index < entry["unlocked"] or entry.get("finished"))
                if "lessonFeedback" in attempt:
                    require(int(i != 0) <= index <= entry["unlocked"] and "mock" not in unit
                            and ("diagnostic" not in entry or entry["diagnostic"]["route"]),
                            "Lesson feedback requires an unlocked authored step")
                    validate_lesson_feedback(attempt["lessonFeedback"])
                if "warmup" in attempt:
                    note = attempt["warmup"]
                    require(i > 0 and index == 0 and isinstance(note, dict)
                            and set(note) == {"objectiveId", "prompt", "response"}
                            and all(isinstance(value, str) for value in note.values())
                            and any(obj["id"] == note["objectiveId"] for obj in course.get("objectives", [])),
                            "Invalid warm-up response")
                if "hintAfter" in attempt:
                    require(type(attempt["hintAfter"]) is int
                            and 0 <= attempt["hintAfter"] <= len(attempt["tries"]),
                            "Invalid hint timing")
                if {"coach", "activeSeconds", "reasoning", "revisited", "dialogue"}.intersection(attempt):
                    require(j >= 0 and index <= entry["unlocked"] and "mock" not in unit and steps[j]["kind"] in CHECKS
                            and ("diagnostic" not in entry or entry["diagnostic"]["route"]),
                            "Coaching and timing are for ordinary exercises only")
                    if "dialogue" in attempt:
                        validate_dialogue(steps[j], attempt)
                    if "coach" in attempt:
                        validate_coach_attempt(steps[j], attempt)
                    if "reasoning" in attempt:
                        require(steps[j].get("learning", {}).get("purpose") != "recall"
                                and steps[j]["kind"] in ("choice", "answer")
                                and _browser_text(attempt["reasoning"], 1800),
                                "Invalid written reasoning for a lesson check")
                    if "revisited" in attempt:
                        uses = steps[j].get("learning", {}).get("uses", [])
                        paired = steps[j].get("measure") == "after" and any(
                            s.get("measure") == "before" and s.get("objectiveId") == steps[j].get("objectiveId")
                            for s in steps[:j])
                        require(attempt["revisited"] is True and attempt.get("hint") is True
                                and "hintAfter" in attempt
                                and (paired or any(set(uses).intersection(s.get("teaches", [])) for s in steps[:j])),
                                "A revisited example needs a linked earlier step and recorded help")
                    if "activeSeconds" in attempt:
                        require(type(attempt["activeSeconds"]) is int and 3 <= attempt["activeSeconds"] <= 3600
                                and attempt.get("ok") is True and not attempt["shown"]
                                and not attempt.get("skipped"),
                                "Invalid active seconds for a completed exercise")
                if attempt.get("confidence") is not None:
                    require((quick or (j >= 0 and "objectiveId" in steps[j]))
                            and ("diagnostic" not in entry or entry["diagnostic"]["route"])
                            and attempt["confidence"] in ("guessing", "unsure", "confident"),
                            "Invalid confidence rating or check")
        if any(entry and "recallOpening" in entry for entry in state["log"]):
            timeline(banks, path, state["log"])
        validate_follow_up_record(path, state)
        validate_profile(state, path["lessons"])
        validate_memory(state, path["lessons"])
        validate_teaching(state, path["lessons"])
    return course, progress


def source_evidence(task, issues, attempt=None):
    """Recheck eligibility on every read, keeping the saved response intact."""
    if "claimIds" not in task:
        return dict(ungraded=True, claimIssues={}) if attempt and attempt.get("ungraded") else {}
    ids = task["claimIds"]
    blocked = {key: issues[key] for key in ids if key in issues}
    data = dict(claimIds=ids)
    if blocked or (attempt and attempt.get("ungraded")):
        data.update(ungraded=True, claimIssues=blocked)
        if attempt and attempt.get("discussion"):
            data["discussion"] = attempt["discussion"]
    return data


def task_for_review(task, source):
    """Show discussion prompts without disclosing withheld answer keys."""
    if not source.get("ungraded"):
        return task
    fields = ("kind", "title", "prompt", "minutes", "label", "objectiveId", "minimumMinutes")
    return {**{k: task[k] for k in fields if k in task}, **source}


def diagnostic_evidence(unit, record, issues):
    diagnostic = unit["diagnostic"]
    state = record["diagnostic"]
    route = state["route"]
    reason = None
    if route:
        reason = diagnostic["guidedReason"] if route == "guided" else diagnostic[route]["reason"]
    probes = []
    for task, attempt in zip(diagnostic["probes"], state["attempts"]):
        result = attempt["result"]
        source = source_evidence(task, issues)
        item = dict(task=task_for_review(task, source), objectiveId=task["objectiveId"],
                    result=result, hint=attempt["hint"], confidence=attempt["confidence"],
                    status="unknown", **source)
        if result not in (None, "new", "skip"):
            value = attempt["input"]
            item["response"] = task["choices"][int(value)] if task["kind"] == "choice" else value
            if item.get("ungraded"):
                item["result"] = "ungraded"
            elif task["kind"] == "practice":
                item["self_assessed"] = [list(pair) for pair in zip(task["criteria"], attempt["criteria"])]
                item["status"] = "reported"
            elif result == "correct":
                if attempt["hint"]:
                    item["status"] = "supported"
                elif attempt["confidence"] not in ("guessing", "unsure"):
                    item["status"] = "independent"
        probes.append(item)
    return dict(route=route, reason=reason, probes=probes)


def check_status(task, attempt):
    if not attempt["ok"] or attempt["shown"]:
        return "unknown"
    if task["kind"] == "practice":
        return "reported"
    tries = attempt["tries"]
    if not tries:
        return "unknown"
    value = str(tries[-1]) if task["kind"] == "choice" else tries[-1]
    if not matches_answer(task, value):
        return "unknown"
    if attempt["hint"] or len(tries) > 1:
        return "supported"
    return "unknown" if attempt.get("confidence") == "guessing" else "independent"


def coach_evidence(task, attempt):
    """Share actions and locked writing only. A comparison is no grade."""
    spec, saved = task.get("coach", {}), attempt.get("coach", {})
    data = {}
    if saved.get("read"):
        data["readingOpened"] = spec["reading"]["title"]
    if saved.get("skippedReading"):
        data["skippedReading"] = True
    if saved.get("borrowed"):
        data["prerequisiteOpened"] = spec["prerequisite"]["title"]
    if saved.get("rephrased"):
        data["rephrased"] = spec["rephrase"]
    if saved.get("options") and saved.get("commit", "").strip():
        data["beforeOptions"] = dict(response=saved["commit"], confidence=saved.get("commitConfidence"))
    for key in ("probe", "transfer"):
        if saved.get("compared" + key.title()):
            data[key] = {"prompt": spec[key]["prompt"]}
            if saved.get(key, "").strip():
                data[key]["beforeComparison"] = saved[key]
    return dict(data, ungraded=True) if data else None


def learning_evidence(task, attempt):
    """Describe what the interaction can establish. Only the reviewer interprets prose."""
    data = dict(task["learning"])
    if attempt.get("revisited"):
        data["revisited"] = True
    if task["kind"] == "practice":
        data.update(evidence="self-check", nextAction="observe")
        if practice_answered(task, attempt):
            data["nextAction"] = "inspect-work"
    else:
        data["evidence"] = "selection" if task["kind"] == "choice" else "short-answer"
        if attempt["tries"] and attempt.get("reasoning", "").strip():
            data["beforeFeedback"] = attempt["reasoning"]
        if check_status(task, attempt) != "independent":
            data["nextAction"] = "retry-unaided"
        elif data["purpose"] == "practice":
            data["nextAction"] = "change-case"
        elif data["purpose"] == "recall":
            data["nextAction"] = "recall-later"
        elif "beforeFeedback" in data:
            data["nextAction"] = "inspect-work"
        else:
            data["nextAction"] = "ask-why"
    return data


def check_evidence(task, attempt, issues):
    responses = attempt["tries"]
    if task["kind"] == "choice":
        responses = [task["choices"][n] for n in responses]
    source = source_evidence(task, issues, attempt)
    withheld = source.get("ungraded")
    item = dict(task=task["title"], kind=task["kind"], attempts=responses,
                hint=attempt["hint"], solution=attempt["shown"],
                checked=None if withheld else attempt["ok"], **source)
    if "objectiveId" in task:
        item.update(objectiveId=task["objectiveId"], prompt=task["prompt"],
                    confidence=attempt.get("confidence"),
                    status="unknown" if withheld else check_status(task, attempt))
    if "hintAfter" in attempt:
        item["attemptsBeforeHint"] = attempt["hintAfter"]
    if "dialogue" in attempt and (withheld or not submitted(attempt)):
        # The main answer can repeat the same private text as the dialogue.
        return item
    if not withheld:
        if "dialogue" in attempt:
            item.update(prompt=task["prompt"], dialogue=attempt["dialogue"])
            if "code" in task:
                item["code"] = task["code"]
            if task["kind"] == "choice":
                item["choices"] = task["choices"]
        if "learning" in task and (responses or attempt["ok"] or attempt.get("compared")):
            item["learning"] = learning_evidence(task, attempt)
            item["prompt"] = task["prompt"]
        elif responses and attempt.get("reasoning", "").strip():
            item.update(prompt=task["prompt"], beforeFeedback=attempt["reasoning"])
        if "coach" in attempt:
            coach = coach_evidence(task, attempt)
            if coach:
                item["coach"] = coach
        if "activeSeconds" in attempt:
            item.update(activeSeconds=attempt["activeSeconds"], stepMinutes=task["minutes"])
            if attempt.get("teaching", {}).get("seen"):
                item["includesTeaching"] = True
    if task.get("skill"):
        item["skill"] = task["skill"]
    if task["kind"] == "practice":
        if "caseUpdate" in task:
            if withheld or not attempt.get("decisionLocked"):
                return item
            item.update(prompt=task["prompt"], caseUpdate=task["caseUpdate"],
                        initialDecision=attempt["initialDecision"])
            if "code" in task:
                item["code"] = task["code"]
            if "passReason" in attempt:
                item["passReason"] = attempt["passReason"]
            if not attempt.get("compared"):
                return item
        item["response"] = attempt.get("response", "")
        if "beforeCriteria" in attempt:
            item["beforeCriteria"] = attempt["beforeCriteria"]
        if not withheld:
            flags = attempt["criteria"]
            item["self_assessed"] = [
                [name, bool(k < len(flags) and flags[k])] for k, name in enumerate(task["criteria"])
            ]
    # Two exercises can ask the same question about different programs.
    if not withheld and "code" in task and (item.get("beforeFeedback") or item.get("beforeCriteria")
                                             or item.get("learning", {}).get("beforeFeedback")):
        item["code"] = task["code"]
    return item


def shared_lesson_feedback(steps, record, opening, issues):
    """Use displayed step numbers. Share only opted-in comments and visible context."""
    notes = []
    for index, task in enumerate(steps, opening):
        attempt = record["attempts"][index]
        flag = attempt.get("lessonFeedback")
        if not flag or flag.get("share") is not True:
            continue
        item = dict(stepNumber=index + 1, issue=flag["issue"], note=flag["note"])
        withheld = source_evidence(task, issues, attempt).get("ungraded")
        if "teaching" in task and not withheld and not attempt.get("teaching", {}).get("done"):
            # Before the fresh check, only the step label is public in the lesson rail.
            item["title"] = task["label"]
        else:
            item.update(title=task["title"], prompt=task["prompt"])
            revealed = not task.get("coach", {}).get("commitFirst") or attempt.get("coach", {}).get("options")
            if task["kind"] == "choice" and not withheld and revealed:
                item["choices"] = task["choices"]
        notes.append(item)
    return notes


def public_objectives(course):
    """Keep unattempted checks and answer keys out of review and research packets."""
    return [{k: v for k, v in goal.items() if k not in ("quickCheck", "recallChecks")}
            for goal in course.get("objectives", [])]


def report(course, progress, now=None):
    goals = {goal["id"]: goal for goal in course.get("objectives", [])}
    issues = claim_issues(course) if "claims" in course else {}
    active = progress["active"]
    path = course["paths"][active]
    state = progress["paths"][active]
    log = state["log"]
    raw = path
    sessions = scheduled_rows(raw, state)
    path = effective_path(raw, state)
    history = []
    predictions = []
    for i, record in enumerate(log):
        unit = path["lessons"][i]
        if "mock" in unit and not (record and record["finished"]):
            # Even the timetable can contain the question or its success criterion.
            sessions[i] = sessions[i][:3]
            if record:
                history.append(dict(number=i+1, session=sessions[i], actual=record["actual"],
                                    finished=None, checks=[], reflection="", self_rating=""))
            continue
        if record is None:
            continue
        evidence = []
        steps = resolved_steps(unit, record)
        if "diagnostic" in record:
            diagnostic = diagnostic_evidence(unit, record, issues)
            if not diagnostic["route"]:
                steps = []  # No variant has been selected or attempted yet.
            if record["finished"]:
                for probe, attempt in zip(diagnostic["probes"], record["diagnostic"]["attempts"]):
                    if not probe.get("ungraded"):
                        add_event(predictions, i + 1, probe["task"], attempt, diagnostic=True)
        for j, task in enumerate(steps):
            if task["kind"] not in CHECKS:
                continue
            attempt = record["attempts"][j + int(i != 0)]
            item = check_evidence(task, attempt, issues)
            if "mock" in unit:
                mark_unanswered(item)
            if "objectiveId" in task and record["finished"] and not item.get("ungraded"):
                add_event(predictions, i + 1, task, attempt)
            evidence.append(item)
        lesson = dict(number=i+1, session=sessions[i], actual=record["actual"],
                      finished=record["finished"], checks=evidence,
                      reflection=record["notes"], self_rating=record["self"])
        if "mock" in unit:
            lesson["mock"] = mock_summary(unit, record, evidence)
        else:
            comments = shared_lesson_feedback(steps, record, int(i != 0), issues)
            if comments:
                lesson["lessonFeedback"] = comments
        if "scheduledDate" in record:
            lesson["scheduledDate"] = record["scheduledDate"]
        if record.get("mapOpening", {}).get("quickCheck"):
            key = record["mapOpening"]["objectiveId"]
            attempt = record["attempts"][0]
            if attempt.get("skipped"):
                lesson["skippedMapCheck"] = key
            else:
                task = dict(goals[key]["quickCheck"], objectiveId=key)
                opening = lesson["mapCheck"] = check_evidence(task, attempt, issues)
                # The enclosing objective's private quickCheck is omitted from the report.
                # Give every reviewer the question as seen, without the answer key.
                for field in ("code", "choices"):
                    if field in task:
                        opening[field] = task[field]
        if "recallOpening" in record:
            choice = record["recallOpening"]
            key = choice["objectiveId"]
            attempt = record["attempts"][0]
            if attempt.get("skipped"):
                lesson["skippedRecallCheck"] = key
            else:
                task = dict(goals[key]["recallChecks"][choice["check"] - 1], objectiveId=key)
                opening = lesson["recallCheck"] = check_evidence(task, attempt, issues)
                if opening["status"] == "independent" and attempt.get("confidence") == "unsure":
                    opening["status"] = "unknown"
                for field in ("code", "choices"):
                    if field in task:
                        opening[field] = task[field]
        if i and record["attempts"][0].get("warmup", {}).get("response", "").strip():
            # Warm-up notes can inform teaching but cannot establish a checked result.
            lesson["warmup"] = dict(record["attempts"][0]["warmup"], ungraded=True)
        if "diagnostic" in record:
            lesson["diagnostic"] = diagnostic
        if "claims" in course:
            lesson["stepSources"] = [
                dict(stepNumber=j + 1, **source_evidence(task, issues, record["attempts"][j + int(i != 0)]))
                for j, task in enumerate(steps)
            ]
            if steps and lesson["stepSources"][-1].get("ungraded"):
                lesson.update(self_rating=None, reflectionUngraded=True)
        history.append(lesson)
    result = dict(course=course["title"], goal=path["goal"], minutes=course["limit"],
                  history=history, upcoming=[dict(number=i+1, session=sessions[i])
                                             for i, entry in enumerate(log) if entry is None])
    if "objectives" in course:
        result["objectives"] = public_objectives(course)
        result["knowledgeMap"] = knowledge_map(goals, path, log, history, issues)
        result["confidenceHistory"] = predictions
    if "claims" in course:
        result.update(sources=course.get("sources", []), sourceNote=course.get("sourceNote", ""),
                      claims=course["claims"], claimIssues=issues)
    result["learnerProfile"] = profile_view(state, result, path["lessons"])
    if "memory" in state:
        result["courseMemory"] = state["memory"]
    if "schedule" in state:
        result["schedule"] = schedule_report(raw, state, course["limit"])
    choices = scope_report(raw, state)
    if choices["deferred"]:
        result["restructuring"] = choices
    result.update(teaching_report(state, path["lessons"], goals, history, issues))
    correction = opening_correction(state, result)
    if correction:
        result["openingCorrection"] = correction
    banks = {key: goal for key, goal in goals.items() if "recallChecks" in goal}
    if banks:
        result["retention"] = retention_report(banks, path, log)
        result["spacedReview"] = spaced_review(banks, path, state, result, now)
    if "followUp" in path:
        result["followUp"] = follow_up_report(path, state, course["limit"], issues, now)
    if goals:
        result["learningMeasurement"] = learning_measurement(goals, path, state, result)
    return result


def reject_source_edits(obj):
    protected = {"sources", "sourceNote", "claims", "claimIssues", "claimHistory",
                 "objectives", "ungraded", "sourceIds", "authority", "edition",
                 "effectiveOn", "checkedOn", "reviewOn"}
    require(isinstance(obj, dict) and not protected.intersection(obj),
            "Refresh sources separately from a lesson review")


def independent_checks(steps):
    independent = [step for step in steps if not step["claimIds"]]
    return required_checks(dict(steps=independent)) if independent else set()


def protect_steps(original, replacement):
    """Resolve protected activities locally without trusting reviewer-supplied content."""
    previous = original["steps"]
    claims = "claimIds" in previous[0]
    proposed = []
    for item in array(replacement, "steps"):
        if claims:
            reject_source_edits(item)
        require(isinstance(item, dict) and not {"teaching", "visualOption"}.intersection(item),
                "Use a keep reference for a teaching comparison")
        if item.get("kind") == "keep":
            n = item.get("stepNumber")
            require(set(item) == {"kind", "stepNumber", "minutes"} and type(n) is int
                    and 1 <= n <= len(previous)
                    and (previous[n - 1].get("claimIds") or "teaching" in previous[n - 1]),
                    "Keep only a source-linked or teaching step by number and minutes")
            saved = previous[n - 1]
            if "teaching" in saved:
                require(type(item["minutes"]) is int and item["minutes"] == saved["minutes"],
                        "Preserve the full teaching and assessment time")
            item = dict(saved, minutes=item["minutes"])
        if claims:
            require("claimIds" in item, "Declare claimIds on every step")
        proposed.append(item)
    require([s for s in proposed if "teaching" in s] == [s for s in previous if "teaching" in s],
            "Keep each scheduled teaching comparison exactly once")
    replacement["steps"] = proposed
    if not claims:
        return

    def locked(steps):
        return [dict(step, minutes=0) for step in steps if step["claimIds"]]

    require(locked(previous) == locked(proposed),
            "Keep source-linked steps, claims and answer keys intact and in order")
    require(independent_checks(previous) == independent_checks(proposed),
            "Keep self-contained checks separate from source-linked objectives")


def _new_trial(step, original, objectives, history):
    """A review can introduce a comparison only on a fresh, self-contained check."""
    require(objectives and "claimIds" not in original["steps"][0] and "diagnostic" not in original
            and not any("teaching" in task for task in original["steps"])
            and step.get("kind") in ("answer", "choice") and isinstance(step.get("objectiveId"), str)
            and (step["objectiveId"], "prepared") in required_checks(original),
            "Use a keep reference for existing teaching. Add a comparison only to a scheduled independent check")
    allowed = {"kind", "label", "title", "minutes", "prompt", "skill", "code", "objectiveId",
               "revisit", "teaching", "teaches", "learning"}
    allowed.update(("answers", "hint", "success", "retry", "field", "errors", "spacing", "match")
                   if step["kind"] == "answer" else ("choices", "correct", "feedback"))
    require(step.keys() <= allowed, "Supply only the teaching comparison and its fresh check")
    teaching = step["teaching"]
    require(isinstance(teaching, dict), "Expected a teaching comparison")
    options = array(teaching, "options")
    require(len(options) == 2 and all(isinstance(o, dict) for o in options)
            and any(o.get("method") == "worked" for o in options)
            and any(o.get("method") == "visual" and "visual" in o for o in options),
            "Use one worked and one interactive visual teaching option")

    def clean(prompt):
        return " ".join(prompt.casefold().split())

    require(isinstance(step.get("prompt"), str), "Supply a transfer prompt")
    prompt = clean(step["prompt"])
    for row in history:
        seen = row["checks"] + [p["task"] for p in row.get("diagnostic", {}).get("probes", [])]
        seen.extend(row[key] for key in ("mapCheck", "recallCheck", "warmup") if key in row)
        require(all(prompt != clean(task.get("prompt", "")) for task in seen),
                "Write a fresh teaching check instead of reusing an earlier prompt")


def _resolve_steps(original, replacement, objectives, context):
    """Resolve keep references before modifying any learner-facing explanations."""
    steps = array(replacement, "steps")
    changes = [(i, key) for i, task in enumerate(steps) if isinstance(task, dict)
               for key in ("teaching", "visualOption") if key in task]
    if not changes:
        return protect_steps(original, replacement)
    require(context is not None and len(changes) == 1, "Offer at most one authorized teaching comparison or visual update")
    index, key = changes[0]
    proposed = dict(steps[index])
    plan = context.get("teachingPlan")
    if key == "teaching":
        require(not plan, "Use a keep reference for protected teaching")
        _new_trial(proposed, original, objectives, context["history"])
    else:
        require(plan and plan["method"] == "visual" and plan.get("visualTrial")
                and proposed.get("kind") == "keep" and proposed.get("stepNumber") == plan["stepNumber"],
                "Offer a visual only on the selected protected teaching step")

    # Keep the normal exact-identity and duration guards. Never let a proposed
    # example change a question, answer, alternative method or source binding.
    change = proposed.pop(key)
    replacement["steps"] = list(steps)
    replacement["steps"][index] = proposed
    protect_steps(original, replacement)
    resolved = replacement["steps"][index]
    if key == "teaching":
        resolved["teaching"] = change
        return
    require(isinstance(change, dict) and change.get("method") == "visual"
            and isinstance(change.get("visual"), dict)
            and change["visual"].get("type", "diagram") == plan["visualTrial"]["format"]
            and resolved.get("objectiveId") == plan["objectiveId"] and "teaching" in resolved,
            "Keep the selected teaching objective and visual format")
    options = resolved["teaching"]["options"]
    require(any(o["method"] == "visual" and "visual" in o for o in options),
            "A protected comparison must already offer this visual")
    updated = [change if o["method"] == "visual" else o for o in options]
    resolved["teaching"] = dict(resolved["teaching"], options=updated)


def guard_replacement(original, replacement, objectives, *, context=None):
    """Protect the scheduled targets in both offline and connected revisions."""
    require(isinstance(replacement, dict) and "tutor" not in replacement,
            "Do not pre-grade a future lesson")
    require("mock" not in original and "mock" not in replacement,
            "Keep mock questions intact and separate from ordinary lesson revisions")
    if "claimIds" in original["steps"][0]:
        reject_source_edits(replacement)
    _resolve_steps(original, replacement, objectives, context)
    if any(obj.get("prerequisites") for obj in objectives):
        # The first occurrence of each skill breaks ties in map recommendations.
        def order(lesson):
            return list(dict.fromkeys(s["objectiveId"] for s in lesson["steps"] if "objectiveId" in s))

        require(order(replacement) == order(original),
                "Keep the scheduled objectives in their original order")
    if original.get("readings"):
        replacement.setdefault("readings", original["readings"])
    required = required_checks(original)
    if required:
        require(replacement.get("diagnostic") == original.get("diagnostic"),
                "Keep the original diagnostic and its alternatives")
        require(replacement.get("readings") == original.get("readings"),
                "Keep the assigned sources for the next lesson")
        require(required <= required_checks(replacement),
                "Keep every required objectiveId and evidence type in the replacement lesson")
        preserve_measurements(original, replacement)
    elif original.get("readings"):
        require(set(original["readings"]) <= set(replacement["readings"]),
                "Keep assigned sources for the next lesson")


def replace_unit(path, state, index, replacement):
    """A rewritten compact lesson becomes the new base, with its tradeoff on record."""
    require("deferredActivity" not in replacement, "Keep deferrals local to the workbook")
    number = index + 1
    for item in scope_report(path, state)["deferred"]:
        if item["number"] != number:
            continue
        require("flex" not in replacement, "Keep the approved shorter lesson")
        replacement["deferredActivity"] = {k: item[k] for k in ("tradeoff", "minutesSaved")}
        if "scope" in state and number in state["scope"]["deferred"]:
            state["scope"]["deferred"].remove(number)
            if not state["scope"]["deferred"]:
                del state["scope"]
        break
    path["lessons"][index] = replacement


def revise(page, change):
    course, progress = read_saved(page)
    if "claims" in course:
        reject_source_edits(change)
    active = progress["active"]
    path = course["paths"][active]
    number = change["number"]
    require(type(number) is int and 1 <= number <= len(path["lessons"]),
            "Specify an existing lesson number starting at 1")
    i = number - 1
    require(progress["paths"][active]["log"][i] is None,
            "Keep work already started. Choose an untouched lesson")
    replacement = dict(change["lesson"], revised=True)
    state = progress["paths"][active]
    working = effective_path(path, state)
    context = None
    if any(isinstance(s, dict) and ("teaching" in s or "visualOption" in s) for s in array(replacement, "steps")):
        context = report(course, progress)
        if i != len(context["history"]):
            context.pop("teachingPlan", None)
    previous = working["lessons"][i]
    guard_replacement(previous, replacement, course.get("objectives", ()), context=context)
    slots = [row for group in path["groups"] for row in group["sessions"]]
    effective = scheduled_rows(path, state)[i]
    slots[i][2], slots[i][4] = effective[2], effective[4]
    replace_unit(path, state, i, replacement)
    if "summary" in change:
        summary = change["summary"]
        require(isinstance(summary, list) and len(summary) == 3, "Supply title, activity and check")
        slots[i][3:] = summary
    # A new edition uses a separate local save key. The original file is untouched.
    course["version"] = progress["version"] = progress["version"] + 1
    progress.update(copy=uuid.uuid4().hex, revision=0)
    # The fresh template and JSON escaping prevent copying markup or scripts from a supplied page.
    base = render(course)
    marker = '<script id="progress" type="application/json">'
    payload = json.dumps(progress, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    updated = base.replace(marker + "null</script>", marker + payload + "</script>", 1)
    read_saved(updated)
    validate_lesson_answers(replacement, number, previous=previous)
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--change", type=Path, help="Lesson replacement JSON")
    parser.add_argument("--output", type=Path, help="New .private.html file")
    args = parser.parse_args()
    try:
        page = args.workbook.read_text(encoding="utf-8-sig")
        if not args.change and not args.output:
            print(json.dumps(report(*read_saved(page)), indent=2, ensure_ascii=True))
            return
        require(args.change and args.output and args.output.name.endswith(".private.html"),
                "Supply --change and a new --output ending in .private.html")
        revised = revise(page, json.loads(args.change.read_text(encoding="utf-8-sig")))
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(revised)
    except (ValueError, KeyError, OSError, TypeError, AttributeError, IndexError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
