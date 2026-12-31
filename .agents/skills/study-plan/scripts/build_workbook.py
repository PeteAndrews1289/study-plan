"""Render a local, single-file study workbook. No server or third-party modules."""

import argparse
from datetime import date
import json
from pathlib import Path
import re
import unicodedata
import uuid
from urllib.parse import urlsplit

from measurement_design import check_lesson_repeats, check_measurement_bank, validate_measurements
from visual_engine import VisualBook


MARKER = '<script id="progress" type="application/json">'


def require(test, message):
    if not test:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def strings(obj, keys, optional=""):
    require(isinstance(obj, dict), "Expected an object")
    for key in keys.split():
        require(text(obj.get(key)), f"Expected text for {key}")
    for key in optional.split():
        if key in obj:
            require(text(obj[key]), f"Expected text for {key}")


def array(obj, key, *, of_text=False):
    items = obj.get(key)
    require(isinstance(items, list) and items, f"Expected a nonempty array for {key}")
    if of_text:
        require(all(text(item) for item in items), f"Expected text entries for {key}")
    return items


def text_rows(obj, key, size):
    for row in array(obj, key):
        require(isinstance(row, list) and len(row) == size and all(text(x) for x in row),
                f"Each row of {key} needs {size} text entries")


def positive(value):
    return type(value) is int and value > 0


def identifier(value):
    require(text(value) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value),
            "Use a stable id made of lowercase letters, digits and single hyphens")
    return value


CHECKS = ("choice", "answer", "practice")
TEACHING_METHODS = ("worked", "visual", "analogy", "experiment", "contrast")


DOCUMENTS = {"envelope": 11, "notebook": 14, "ledger": 18, "ticket": 18, "specimen": 18}


def validate_documents(step):
    """Keep the record readable without the illustration or its decorative label."""
    require(step.get("kind") == "trace" and not {"visual", "figure", "reveal"}.intersection(step),
            "Use documents on a plain trace only")
    items = array(step, "documents")
    text_rows(step, "lines", 3)
    require(len(items) == len(step["lines"]) <= 12, "Use one document per line and at most 12 lines")
    for item, row in zip(items, step["lines"]):
        strings(item, "art title caption question")
        require(set(item) == {"art", "title", "caption", "question", "mark"} and item["art"] in DOCUMENTS,
                "Use a built-in document with title, caption, question and mark")
        require(len(item["title"]) <= 72 and len(item["caption"]) <= 160 and len(item["question"]) <= 240,
                "Keep the document title, caption and question short")
        mark = item["mark"]
        require(isinstance(mark, str) and len(mark) <= DOCUMENTS[item["art"]]
                and (not mark or (mark.isprintable() and mark.strip() == mark
                                   and (mark in item["caption"] or mark in row[0]))),
                "Leave mark empty or repeat a short exact phrase from the visible text")


def teaching_strings(value):
    """Look for a copied transfer question inside nested labels or scenarios."""
    if isinstance(value, str):
        yield " ".join(value.casefold().split())
    elif isinstance(value, list):
        for item in value:
            yield from teaching_strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from teaching_strings(item)


def validate_passages(sections, example=None):
    """Visible, distinct paragraphs. Pedagogical quality needs a separate cold read."""
    require(isinstance(sections, list) and 2 <= len(sections) <= 8,
            "Use two to eight sections for a reading topic")
    seen = {"title": set(), "text": set()}
    for part in (sections if example is None else sections + [example]):
        require(isinstance(part, dict) and set(part) == {"title", "text"},
                "Each reading section needs a title and text")
        for key, limit in (("title", 120), ("text", 2400)):
            value = part[key]
            require(text(value) and len(value) <= limit, f"Check reading section {key}")
            visible = " ".join("".join(ch for ch in value if unicodedata.category(ch)
                                       not in ("Cf", "Cc", "Cs")).split())
            require(visible and visible not in seen[key], f"Give each section distinct visible {key}")
            seen[key].add(visible)


def validate_topic(step, objectives):
    topic = step["topic"]
    require(step.get("kind") == "trace" and "coach" not in step and "documents" not in step
            and isinstance(topic, dict) and set(topic) - {"objectives"} == {"title", "sections", "example"},
            "Place a topic on a walkthrough without a second reading or document")
    strings(topic, "title")
    require(len(topic["title"]) <= 120 and any(ch.isalnum() for ch in topic["title"]),
            "Use a short visible reading topic title")
    require(isinstance(topic["example"], dict), "Include a worked example for the reading topic")
    validate_passages(topic["sections"], topic["example"])
    if "objectives" in topic:
        keys = array(topic, "objectives", of_text=True)
        require(len(set(keys)) == len(keys) and all(k in objectives for k in keys),
                "Link a reading topic to distinct course objectives")


def validate_teaching_options(step, visuals=None):
    """An explanation and its separate transfer task share one scheduled step."""
    spec = step["teaching"]
    require(step["kind"] in CHECKS and step.get("objectiveId") and not step.get("claimIds"),
            "Only a self-contained objective check can compare teaching approaches")
    require(isinstance(spec, dict) and set(spec) == {"level", "minutes", "options"},
            "Supply a teaching level, minutes and options")
    identifier(spec["level"])
    require(positive(spec["minutes"]) and spec["minutes"] < step["minutes"],
            "Leave at least one minute for the independent check")
    options = array(spec, "options")
    require(2 <= len(options) <= len(TEACHING_METHODS), "Offer two to five teaching approaches")
    used, examples = set(), set()
    question = " ".join(step["prompt"].casefold().split())
    for option in options:
        strings(option, "method title explanation example")
        method = option["method"]
        allowed = {"method", "title", "explanation", "example"}
        if "sections" in option:
            validate_passages(option["sections"])
            allowed.add("sections")
        if "visual" in option:
            require(method == "visual", "Only the visual teaching option may contain a visual")
            allowed.update(("purpose", "visual"))
            strings(option, "purpose")
            require(len(option["purpose"]) <= 240, "Describe the visual's teaching purpose in 240 characters")
            # The whole explanation precedes a single hidden check. No trace rows.
            (visuals if visuals is not None else VisualBook()).include(option["visual"], 1)
        require(set(option) == allowed and method in TEACHING_METHODS and method not in used,
                "Use distinct known teaching methods and only their display fields")
        used.add(method)
        content = tuple(" ".join(option[k].casefold().split()) for k in ("explanation", "example"))
        exposed = any(question == value or (" " in question and question in value)
                      for key, field in option.items() if key != "method"
                      for value in teaching_strings(field))
        require(content not in examples and not exposed,
                "Use different explanations and keep the transfer question separate")
        examples.add(content)


def validate_rehearsal(step):
    """Voice is an optional aid to a self-assessment, never another answer type."""
    spec = step["rehearsal"]
    require(step["kind"] == "practice" and isinstance(spec, dict)
            and set(spec) == {"textPrompt", "seconds"},
            "Only practice steps can offer rehearsal with textPrompt and seconds")
    strings(spec, "textPrompt")
    require(len(spec["textPrompt"]) <= 360, "Keep the rehearsal text prompt within 360 characters")
    available = step["minutes"] - step.get("teaching", {}).get("minutes", 0)
    require(positive(spec["seconds"]) and 5 <= spec["seconds"] <= min(120, 30 * available),
            "Use 5–120 seconds per rehearsal and reserve time for playback within the step")


def validate_case_update(step):
    """One new record changes the context before the learner sees any criteria."""
    update = step["caseUpdate"]
    require(step["kind"] == "practice" and not {"rehearsal", "teaching"}.intersection(step)
            and "transfer" not in step.get("coach", {}),
            "Use caseUpdate on ordinary practice without rehearsal, teaching or a coach transfer")
    require(step["minutes"] >= 2, "Reserve at least two minutes for both case decisions")
    strings(update, "title evidence prompt")
    require(set(update) == {"title", "evidence", "prompt"}
            and update["title"].splitlines() == [update["title"]],
            "Use caseUpdate with a single-line title, evidence and prompt")
    for key, value in update.items():
        require(len(value) <= (100 if key == "title" else 2000)
                and any(not c.isspace() and unicodedata.category(c) not in ("Cf", "Cc", "Cs")
                        for c in value), f"Give caseUpdate {key} short visible text")

    def clean(value):
        return " ".join(value.casefold().split())

    require(len({clean(step["prompt"]), clean(update["evidence"]), clean(update["prompt"])}) == 3,
            "Give the case a distinct new record and second question")
    require(len({clean(line) for line in array(step, "criteria", of_text=True)}) >= 2,
            "Give separate case criteria for the first decision and the response to the update")


def validate_coach(step):
    """Optional, authored help for one ordinary check. No executable or graded branches."""
    coach = step["coach"]
    blocks = {"reading": {"title", "text", "example"}, "prerequisite": {"title", "text"},
              "probe": {"prompt", "comparison"}, "transfer": {"prompt", "comparison"}}
    trace = step.get("kind") == "trace"
    require(isinstance(coach, dict) and coach and "teaching" not in step
            and (step.get("kind") in CHECKS or (trace and set(coach) == {"reading"}))
            and set(coach) <= set(blocks) | {"rephrase", "commitFirst"},
            "Use coach on ordinary checks or a reading alone on an ungraded trace")
    if "commitFirst" in coach:
        require(step["kind"] == "choice" and coach["commitFirst"] is True,
                "Use commitFirst only on a choice and set it to true")
    require("probe" not in coach or step["kind"] != "practice",
            "A probe needs an objectively checked first miss")

    def check(key, value):
        require(text(value) and len(value) <= (100 if key == "title" else 2000)
                and any(not c.isspace() and unicodedata.category(c) not in ("Cf", "Cc", "Cs")
                        for c in value), f"Give coach {key} short visible text")

    prompts = {" ".join(step["prompt"].split())}
    for name, keys in blocks.items():
        if name not in coach:
            continue
        block = coach[name]
        require(isinstance(block, dict) and set(block) == keys, f"Check the coach {name} fields")
        for key in keys:
            check(key, block[key])
        if "prompt" in keys:
            prompt = " ".join(block["prompt"].split())
            require(prompt not in prompts, f"Give the coach {name} a different question")
            prompts.add(prompt)
        elif name == "reading":
            example = " ".join(block["example"].split())
            require(example not in prompts and example != " ".join(block["text"].split()),
                    "Show a distinct worked example in the reading")
    if "rephrase" in coach:
        check("rephrase", coach["rephrase"])
        require(" ".join(coach["rephrase"].split()) not in prompts,
                "Use different wording for the coach rephrase")


def validate_step(step, objectives=frozenset(), visuals=None, *, ordinary=False):
    strings(step, "kind label title prompt", "skill code revisit")
    require(ordinary or "measure" not in step, "Use measure only on ordinary lesson checks")
    require(positive(step.get("minutes")), "Step minutes must be a positive integer")
    kind = step["kind"]
    require("match" not in step or kind == "answer", "Only an answer step can specify match")
    if objectives and kind in CHECKS:
        key = step.get("objectiveId")
        require(text(key) and key in objectives, "Each check needs a known objectiveId")
    else:
        require("objectiveId" not in step, "Only checks with course objectives may use objectiveId")
    if "coach" in step:
        validate_coach(step)
    if "topic" in step:
        validate_topic(step, objectives)
    if "teaching" in step:
        validate_teaching_options(step, visuals)
    if "rehearsal" in step:
        validate_rehearsal(step)
    if "caseUpdate" in step:
        validate_case_update(step)
    if "documents" in step:
        validate_documents(step)
    if "revealParts" in step:
        frames = step["revealParts"]
        require(kind == "trace" and step.get("reveal") == "on-request" and "figure" not in step
                and isinstance(frames, list) and isinstance(step.get("lines"), list)
                and len(frames) == len(step["lines"]), "Use one revealParts list per line in an on-request trace")
        for names in frames:
            require(isinstance(names, list) and len(names) <= 80
                    and all(text(name) and len(name) <= 32 for name in names)
                    and len(set(names)) == len(names), "Use distinct short names in each revealParts list")
    if "reveal" in step:
        require(kind == "trace" and step["reveal"] == "on-request"
                and "visual" not in step and step.get("figure") in (None, "text-times-number"),
                "Use on-request explanations with a plain trace or type example")
    if "visual" in step:
        require(kind == "trace" and "figure" not in step,
                "Use visual only on a trace without a legacy figure")
    if "figure" in step:
        require(kind == "trace" and step["figure"] in ("mug-rim", "coffee", "text-times-number"),
                "Use a supported figure on a trace")
        if step["figure"] == "mug-rim":
            require(isinstance(step.get("lines"), list) and len(step["lines"]) == 3,
                    "A mug-rim trace needs three drawing stages")
    if kind == "choice":
        choices = array(step, "choices", of_text=True)
        feedback = array(step, "feedback", of_text=True)
        answer = step.get("correct")
        require(len(choices) == len(feedback) >= 2 and type(answer) is int
                and 0 <= answer < len(choices), "Check choice count, feedback and correct index")
    elif kind == "trace":
        text_rows(step, "lines", 3)
        if "visual" in step:
            (visuals if visuals is not None else VisualBook()).include(step["visual"], len(step["lines"]))
    elif kind == "answer":
        strings(step, "hint success retry", "field")
        array(step, "answers", of_text=True)
        if "errors" in step:
            text_rows(step, "errors", 2)
        if "match" in step:
            from diagnostics import validate_match
            validate_match(step)
    elif kind == "practice":
        strings(step, "hint")
        array(step, "criteria", of_text=True)
    elif kind == "reflect":
        strings(step, "rubric")
    else:
        raise ValueError(f"Unknown activity {kind}")


def required_checks(unit):
    """Keep the evidence type as well as the objective, even in a rewritten lesson."""
    required = set()
    for step in array(unit, "steps"):
        strings(step, "kind", "objectiveId")
        if step["kind"] in CHECKS and "objectiveId" in step:
            method = "performance" if step["kind"] == "practice" else "prepared"
            required.add((step["objectiveId"], method))
    return required


def validate_learning(steps, omitted=()):
    """Verify teaching is reachable along this route. IDs are local to one lesson."""
    available = {}
    for n, task in enumerate(steps, 1):
        if n in omitted:
            continue
        if "teaches" in task:
            require(task["kind"] == "trace" or "teaching" in task,
                    "Only a walkthrough or a teaching comparison can introduce a skill")
            for key in array(task, "teaches", of_text=True):
                require(identifier(key) not in available, "Introduce each teaching ID once per route")
                available[key] = task
        if "learning" not in task:
            continue
        link = task["learning"]
        require(task["kind"] in CHECKS and isinstance(link, dict)
                and set(link) == {"purpose", "uses"} and link["purpose"] in ("practice", "recall", "apply", "perform"),
                "Link an ordinary check to teaching with purpose practice, recall, apply or perform")
        require(link["purpose"] != "perform" or task["kind"] == "practice",
                "Use a practical task for an observable performance")
        uses = array(link, "uses", of_text=True)
        require(len(set(uses)) == len(uses), "List each required teaching ID once")
        for key in uses:
            source = available.get(identifier(key))
            if source is None and omitted and "prerequisite" in task.get("coach", {}):
                # The full route was checked first. Only an explicitly optional example is absent.
                continue
            require(source is not None, f"Step {n} needs earlier teaching for {key} on this route")
            if "teaching" in source or "teaching" in task:
                # The comparison is protected on rewrite and can be skipped by the learner.
                require(source is task and link["purpose"] == "practice",
                        "Link an optional teaching comparison only to its own practice")
            source_claims, task_claims = source.get("claimIds", []), task.get("claimIds", [])
            require(isinstance(source_claims, list) and isinstance(task_claims, list)
                    and all(claim in task_claims for claim in source_claims),
                    "Include the source claims of linked teaching on the check")
            require(not task_claims or source_claims,
                    "Keep teaching for a source-protected check protected by its relevant claims")


def validate_steps(container, opening, planned, objectives, visuals=None, *, probes=()):
    steps = array(container, "steps")
    for i, step in enumerate(steps, 1):
        try:
            validate_step(step, objectives, visuals, ordinary="mock" not in container)
            require(step["kind"] != "reflect" or i == len(steps),
                    "Only the final step may be a reflection")
        except ValueError as exc:
            raise ValueError(f"Step {i} — {exc}") from exc
    validate_learning(steps)
    validate_measurements(steps, probes)
    taught = [s for s in steps if "teaching" in s]
    assigned = set()
    for i, task in enumerate(steps):
        for key in task.get("topic", {}).get("objectives", []):
            require(key not in assigned and any(t.get("objectiveId") == key and "teaching" not in t
                                                for t in steps[i+1:]),
                    "Link each topic objective to a later practice step in this lesson only once")
            assigned.add(key)
    require(len(taught) <= 1, "Use one teaching comparison per lesson")
    if taught:
        target = taught[0]
        require(next(s for s in steps if s.get("objectiveId") == target["objectiveId"]) is target,
                "Place the teaching comparison on the first check of that objective")
    used = opening + sum(step["minutes"] for step in steps)
    require(used == planned, f"Opening and steps use {used} minutes, expected {planned}")
    require(steps[-1]["kind"] == "reflect", "End each lesson with a reflection")
    require(any(step["kind"] in CHECKS for step in steps),
            "Include a choice, written answer or practical task before reflection")
    return required_checks(container)


def validate_tutor_skills(items, objectives):
    require(isinstance(items, list) and 1 <= len(items) <= 3, "Choose 1 to 3 skill observations")
    seen = set()
    for item in items:
        strings(item, "objectiveId skill status evidence probe")
        key = item["objectiveId"]
        require(key in objectives, "Unknown tutor objectiveId")
        require(key not in seen, "Record an objective once per review")
        seen.add(key)
        require(item["status"] in ("independent", "supported", "reported", "unknown"),
                "Choose an evidence status for each objective")


def validate_mock(lesson):
    """A single block of prepared questions, then a separate debrief."""
    config = lesson["mock"]
    strings(config, "kind brief")
    require(set(config) - {"followUps"} == {"kind", "brief"}
            and config["kind"] in ("exam", "interview"),
            "Use a mock exam or interview with a brief and optional followUps")
    steps = lesson["steps"]
    require(all("caseUpdate" not in step for step in steps), "Keep caseUpdate outside a mock")
    require(not {"diagnostic", "flex"}.intersection(lesson)
            and all(not step.get("claimIds") and "teaching" not in step and "coach" not in step for step in steps),
            "Keep diagnostics, optional cuts, source-linked steps and teaching outside a mock")
    require(len(steps) >= 3 and all(step["kind"] in CHECKS for step in steps[:-1]),
            "Use two or more mock questions before the reflection")
    if "followUps" in config:
        positions = array(config, "followUps")
        require(all(positive(n) and 2 <= n < len(steps) for n in positions)
                and positions == sorted(set(positions)),
                "List distinct follow-up question numbers in order, starting at 2")


def validate_lesson(lesson, number, planned, objectives=frozenset(), visuals=None):
    require(isinstance(lesson, dict), "Expected a lesson object")
    require("followUp" not in lesson, "Place the optional followUp on its path")
    if "source" in lesson or "run" in lesson:
        strings(lesson, "source run")
    if objectives and "tutor" in lesson:
        tutor = lesson["tutor"]
        require(isinstance(tutor, dict), "Expected a tutor review")
        if "skills" in tutor:
            validate_tutor_skills(tutor["skills"], objectives)
    opening = lesson.get("openingMinutes", 0)
    if number == 1:
        require(type(opening) is int and opening == 0, "The first lesson starts with its steps")
    else:
        require(positive(opening), "Include positive openingMinutes for the adaptive start")
        strings(lesson, "review advance")
    if "diagnostic" not in lesson or "mock" in lesson:
        validate_steps(lesson, opening, planned, objectives, visuals)
        if "mock" in lesson:
            validate_mock(lesson)
        return

    require(number == 1 and objectives, "A diagnostic needs lesson one and course objectives")
    diagnostic = lesson["diagnostic"]
    strings(diagnostic, "guidedReason")
    probes = array(diagnostic, "probes")
    require(len(probes) <= 2, "Use one or two diagnostic probes")
    for i, probe in enumerate(probes, 1):
        try:
            require("caseUpdate" not in probe, "Keep caseUpdate outside a diagnostic probe")
            require(not {"teaching", "coach", "learning", "teaches"}.intersection(probe),
                    "Keep teaching out of diagnostic probes")
            validate_step(probe, objectives)
            require(probe["kind"] in CHECKS, "A diagnostic probe must be a check")
            if "hint" in probe:
                strings(probe, "hint")
            require(probe["kind"] != "practice" or len(probes) == 1,
                    "A practical self-check must be the only diagnostic probe")
        except ValueError as exc:
            raise ValueError(f"Diagnostic probe {i} — {exc}") from exc

    # Reserve both checks even when an early decision lets the learner finish sooner.
    budget = sum(probe["minutes"] for probe in probes)
    coverage = validate_steps(lesson, budget, planned, objectives, visuals, probes=probes)
    for route in ("practice", "challenge"):
        if route == "challenge" and probes[0]["kind"] == "practice" and route not in diagnostic:
            continue
        try:
            variant = diagnostic.get(route)
            strings(variant, "reason")
            tested = validate_steps(variant, budget, planned, objectives, visuals, probes=probes)
            require(len(variant["steps"]) == len(lesson["steps"]), "Keep the same step count")
            require(tested == coverage, "Keep the same assessed objectives and evidence types")
        except ValueError as exc:
            raise ValueError(f"Diagnostic {route} route — {exc}") from exc


def validate_flex(unit, final):
    """An author can mark a walkthrough or redundant practice as optional."""
    require(not final and "diagnostic" not in unit, "Keep the diagnostic and final lesson intact")
    flex = unit["flex"]
    strings(flex, "activity tradeoff")
    require(set(flex) == {"steps", "activity", "tradeoff"}, "Unexpected flex field")
    steps = unit["steps"]
    positions = array(flex, "steps")
    require(all(positive(n) and n <= len(steps) for n in positions)
            and positions == sorted(set(positions)), "List distinct flex step numbers in order")
    omitted = set(positions)
    for n in omitted:
        step = steps[n - 1]
        require("measure" not in step, "Keep both measured checks in the shorter lesson")
        require(not step.get("claimIds") and "teaching" not in step
                and (step["kind"] == "trace" or step.get("objectiveId")),
                "Keep reflection, assigned claims, teaching and unlabelled checks")
    remaining = [s for n, s in enumerate(steps, 1) if n not in omitted]
    validate_learning(steps, omitted)
    validate_measurements(remaining)

    def order(items):
        return list(dict.fromkeys(s["objectiveId"] for s in items if "objectiveId" in s))

    def standalone(items):
        # A claim that expires cannot substitute for a self-contained check.
        checks = [s for s in items if not s.get("claimIds")]
        return required_checks(dict(steps=checks)) if checks else set()

    require(order(remaining) == order(steps)
            and standalone(remaining) == standalone(steps),
            "Keep every objective, evidence type and prerequisite in order")


def validate_path(path, limit, objectives=frozenset(), visuals=None):
    strings(path, "name detail goal omit")
    if "maxWindowMinutes" in path:
        require(positive(path["maxWindowMinutes"]) and path["maxWindowMinutes"] <= 1440,
                "Set a whole-minute study window limit from 1 to 1440")
    slots = []
    for group in array(path, "groups"):
        strings(group, "title label")
        for row in array(group, "sessions"):
            require(isinstance(row, list) and len(row) == 6, "Each session needs six entries")
            when, cap, minutes, name, activity, test = row
            require(all(text(x) for x in (when, name, activity, test)),
                    "A session needs a label, name, activity and check")
            require(positive(minutes) and positive(cap) and minutes <= cap,
                    f"Check the duration of {name}")
            require(cap <= path.get("maxWindowMinutes", cap), "Session exceeds the study window limit")
            slots.append(minutes)
    require(sum(slots) <= limit, f"Planned {sum(slots)} minutes exceeds the {limit} minute limit")
    lessons = array(path, "lessons")
    require(len(lessons) == len(slots), f"Expected {len(slots)} lessons, got {len(lessons)}")
    for i, (lesson, minutes) in enumerate(zip(lessons, slots), 1):
        try:
            validate_lesson(lesson, i, minutes, objectives, visuals)
            if "flex" in lesson:
                validate_flex(lesson, i == len(lessons))
            if "deferredActivity" in lesson:
                item = lesson["deferredActivity"]
                strings(item, "tradeoff")
                require(lesson.get("revised") is True and "flex" not in lesson
                        and set(item) == {"tradeoff", "minutesSaved"} and positive(item["minutesSaved"]),
                        "Invalid prior deferral")
        except ValueError as exc:
            raise ValueError(f"Lesson {i} — {exc}") from exc
    if any("measure" in task for unit in lessons for _, tasks in activity_groups(unit) for task in tasks):
        check_lesson_repeats(lessons)


def validate_readings(item, references):
    if "readings" in item:
        assigned = array(item, "readings", of_text=True)
        require(len(assigned) == len(set(assigned)) and set(assigned) <= references,
                "Readings must refer to distinct known source IDs")


def iso_day(value, field):
    """Require a calendar date common to the renderer and the browser."""
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"Use YYYY-MM-DD for {field}") from None
    require(day.isoformat() == value, f"Use YYYY-MM-DD for {field}")
    return value


def activity_groups(lesson):
    """Enumerate authored tasks even when a branch has never been opened."""
    yield "steps", lesson["steps"]
    if "diagnostic" in lesson:
        diagnostic = lesson["diagnostic"]
        yield "probes", diagnostic["probes"]
        for route in ("practice", "challenge"):
            if route in diagnostic:
                yield route, diagnostic[route]["steps"]


def reference_list(obj, field, known):
    refs = obj.get(field)
    require(isinstance(refs, list) and all(text(x) and x in known for x in refs)
            and len(refs) == len(set(refs)), f"Use an array of distinct known IDs for {field}")
    return refs


def validate_sources(course):
    """Check the saved record's structure. Eligibility can change after rendering."""
    mapped = "claims" in course
    references = set()
    if "sourceNote" in course:
        strings(course, "sourceNote")
    if "sources" in course:
        for item in array(course, "sources"):
            strings(item, "id title issuer section url scope")
            key = identifier(item["id"])
            require(key not in references, "Duplicate source id")
            references.add(key)
            url = urlsplit(item["url"])
            require(url.scheme == "https" and url.hostname and url.username is None and url.port != 0
                    and not any(c.isspace() or ord(c) < 32 or c == "\\" for c in item["url"]),
                    "Use a direct HTTPS source URL without credentials")
            if not mapped:
                require(not {"authority", "edition", "checkedOn", "reviewOn", "effectiveOn"} & item.keys(),
                        "Include claims when providing verification metadata")
                continue
            strings(item, "edition authority checkedOn reviewOn", "effectiveOn")
            require(item["authority"] in ("controlling", "primary", "secondary"),
                    f"Unknown authority for {key}")
            for field in ("checkedOn", "reviewOn", "effectiveOn"):
                if field in item:
                    iso_day(item[field], f"{key}.{field}")
            require(item["reviewOn"] > item["checkedOn"], f"{key} needs reviewOn after checkedOn")

    claims = {}
    if mapped:
        require(course.get("objectives"), "Include objectives when declaring claims")
        for claim in array(course, "claims"):
            strings(claim, "id role status statement applicability", "issue")
            key = identifier(claim["id"])
            require(key not in claims, f"Duplicate claim id {key}")
            require(claim["role"] in ("requirement", "reference", "supplement"),
                    f"Unknown role for {key}")
            status = claim["status"]
            require(status in ("verified", "conflict", "unverified", "superseded", "out-of-scope"),
                    f"Unknown status for {key}")
            require(status == "verified" or "issue" in claim, f"Describe the issue for {key}")
            require(status != "verified" or "issue" not in claim, f"Resolve the issue for {key} first")
            claims[key] = reference_list(claim, "sourceIds", references)
            # A missing source can be logged, then retired when a new source is found.
            require(claims[key] or status in ("unverified", "superseded"), f"Missing sourceIds for {key}")

    for objective in course.get("objectives", []):
        validate_readings(objective, references)
    for pi, path in enumerate(course["paths"], 1):
        for li, lesson in enumerate(path["lessons"], 1):
            try:
                validate_readings(lesson, references)
                assigned = set(lesson.get("readings", ()))
                for group, tasks in activity_groups(lesson):
                    for pos, task in enumerate(tasks, 1):
                        if not mapped:
                            require("claimIds" not in task, "Include claims when using claimIds")
                            continue
                        try:
                            keys = reference_list(task, "claimIds", claims)
                        except ValueError as exc:
                            raise ValueError(f"{group} {pos} — {exc}") from exc
                        for key in keys:
                            require(assigned.issuperset(claims[key]),
                                    f"{group} {pos} needs every source for {key} in lesson readings")
            except ValueError as exc:
                raise ValueError(f"Path {pi} — Lesson {li} — {exc}") from exc


def prerequisite_order(objectives):
    """Return prerequisite-first IDs in linear time, including disconnected goals."""
    dependents = {goal["id"]: [] for goal in objectives}
    pending = {}
    for goal in objectives:
        key = goal["id"]
        before = reference_list(goal, "prerequisites", dependents) if "prerequisites" in goal else []
        require(key not in before, "An objective cannot be its own prerequisite")
        pending[key] = len(before)
        for other in before:
            dependents[other].append(key)
    order = [key for key, count in pending.items() if not count]
    for key in order:
        for other in dependents[key]:
            pending[other] -= 1
            if pending[other] == 0:
                order.append(other)
    require(len(order) == len(pending), "Cycle in objective prerequisites")
    return order


def validate_quick_checks(course):
    """Private prerequisite and spaced checks need fresh, self-contained prompts."""
    def signature(task):
        return tuple(" ".join(task.get(field, "").casefold().split()) for field in ("prompt", "code"))

    linked, seen = set(), set()
    for path in course["paths"]:
        for unit in path["lessons"]:
            for _, tasks in activity_groups(unit):
                for task in tasks:
                    if task["kind"] in CHECKS:
                        seen.add(signature(task))
                        if task.get("claimIds"):
                            linked.add(task["objectiveId"])
    for goal in course["objectives"]:
        checks = [("quickCheck", goal["quickCheck"])] if "quickCheck" in goal else []
        if "recallChecks" in goal:
            checks.extend(("recallChecks", t) for t in array(goal, "recallChecks"))
        for field, task in checks:
            validate_step(task)
            require("caseUpdate" not in task, f"Keep caseUpdate outside {field}")
            require(not {"coach", "teaches", "learning"}.intersection(task), f"Keep coaching outside {field}")
            if "reviewFocus" in task:
                require(field == "recallChecks" and task["reviewFocus"] in ("foundation", "recall", "transfer"),
                        "Use foundation, recall or transfer as reviewFocus on recall checks")
            require(task["kind"] in CHECKS, f"Use an answer, choice or practice for {field}")
            require(goal["id"] not in linked and not ({"claimIds", "readings"} & task.keys()),
                    f"Use a self-contained {field} for an objective without linked claims")
            key = signature(task)
            require(key not in seen, f"Use a fresh {field} instead of repeating an existing task")
            seen.add(key)


def validate_follow_ups(course, objectives):
    """Reserve one new question outside the ordinary lesson sequence."""
    def signature(task):
        return tuple(" ".join(task.get(k, "").casefold().split()) for k in ("prompt", "code"))

    seen = {signature(task) for path in course["paths"] for unit in path["lessons"]
            for _, tasks in activity_groups(unit) for task in tasks}
    for goal in course.get("objectives", []):
        for task in goal.get("recallChecks", []):
            seen.add(signature(task))
        if "quickCheck" in goal:
            seen.add(signature(goal["quickCheck"]))
    visible = dict(course, paths=[{k: v for k, v in p.items() if k != "followUp"} for p in course["paths"]])
    public_strings = set(teaching_strings(visible))
    for path in course["paths"]:
        if "followUp" not in path:
            continue
        spec = path["followUp"]
        require(isinstance(spec, dict) and set(spec) - {"deadline"} == {"afterDays", "task"}
                and positive(spec["afterDays"]) and spec["afterDays"] <= 365,
                "For a follow-up, give afterDays from 1 to 365 and a fresh task")
        if "deadline" in spec:
            iso_day(spec["deadline"], "the follow-up deadline")
        task = spec["task"]
        require(isinstance(task, dict) and "caseUpdate" not in task, "Keep caseUpdate outside a follow-up")
        require(task.get("kind") in CHECKS and objectives
                and not {"teaching", "coach", "teaches", "learning", "rehearsal",
                         "claimIssues", "ungraded", "readings"}.intersection(task),
                "Use one follow-up answer, choice or performance without teaching aids")
        validate_step(task, objectives)
        minutes = task["minutes"]
        total = sum(row[2] for group in path["groups"] for row in group["sessions"])
        require(minutes <= path.get("maxWindowMinutes", 1440) and total + minutes <= course["limit"],
                "Fit the follow-up inside the original study limit and one study window")
        prompt, code = signature(task)
        require(signature(task) not in seen and (code or prompt not in public_strings),
                "Use a fresh follow-up instead of repeating a question")
        seen.add(signature(task))
        # The comparison is against the last check of this skill in the final
        # lesson, whichever diagnostic route the learner takes. Use its sources.
        if "claims" in course:
            ids = reference_list(task, "claimIds", {c["id"] for c in course["claims"]})
        else:
            require("claimIds" not in task, "Include claims when using claimIds")
            ids = []
        for group, tasks in activity_groups(path["lessons"][-1]):
            if group == "probes":
                continue
            baseline = next((t for t in reversed(tasks) if t.get("objectiveId") == task["objectiveId"]), None)
            require(baseline and (baseline["kind"] == "practice") == (task["kind"] == "practice"),
                    "Check the same objective and evidence type in every final lesson route")
            retired = {c["id"] for c in course.get("claims", ()) if c["status"] == "superseded"}
            # Replacing an obsolete final question must not block a source refresh.
            # Its old follow-up stays unavailable while any claim is retired.
            require(set(ids) == set(baseline.get("claimIds", ())) or retired.intersection(ids),
                    "Keep the final check and follow-up linked to the same claims")


def validate_illustration(art):
    """Allow decorative ink only. The course cannot supply markup, text or external assets."""
    if isinstance(art, str):
        require(art in ("produce", "postcard", "art", "code", "language", "math", "interview", "story", "reading"),
                "Choose a built-in illustration or draw a cover using layers")
        return
    require(isinstance(art, dict) and set(art) - {"coverParts"} == {"version", "layers"}
            and type(art["version"]) is int and art["version"] == 1
            and isinstance(art["layers"], list) and 1 <= len(art["layers"]) <= 80,
            "Use illustration version 1 with 1 to 80 layers")
    inks = ("none", "ink", "paper", "wheat", "gold", "coral", "rose", "moss", "sea", "fog", "lake", "night")
    arity = {"M": 2, "L": 2, "Q": 4, "C": 6, "Z": 0}
    count = 0
    for index, layer in enumerate(art["layers"], 1):
        where = f"illustration layer {index}"
        require(isinstance(layer, list) and 2 <= len(layer) <= 5, f"Use [fill, path, stroke, width, part] for {where}")
        if len(layer) == 5:
            require(text(layer[4]) and len(layer[4]) <= 32 and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", layer[4]),
                    f"Use a short lowercase part name for {where}")
        fill, path = layer[:2]
        stroke = layer[2] if len(layer) >= 3 else "ink"
        width = layer[3] if len(layer) >= 4 else 1.7
        require(fill in inks + ("hatch", "dots") and stroke in inks and (fill, stroke) != ("none", "none"),
                f"Choose visible paper inks for {where}")
        require(type(width) in (int, float) and 0.5 <= width <= 4, f"Use a width from 0.5 to 4 for {where}")
        require(isinstance(path, str) and 0 < len(path) <= 12000, f"Use a short path for {where}")
        tokens = path.split(" ")
        i, active, drawn = 0, False, False
        while i < len(tokens):
            op = tokens[i]
            require(op in arity and (op == "M" or active), f"Begin each path in {where} with M and use M L Q C Z")
            count += 1
            require(count <= 400, "Use up to 400 commands across the illustration")
            end = i + 1 + arity[op]
            require(end <= len(tokens), f"Missing coordinates in {where}")
            for n, value in enumerate(tokens[i + 1:end]):
                require(re.fullmatch(r"[0-9]{1,3}", value) and int(value) <= (154 if n % 2 else 440),
                        f"Keep {where} inside 440 by 154 using whole numbers")
            active = op != "Z"
            drawn = drawn or op in ("L", "Q", "C")
            i = end
        require(drawn, f"Draw at least one line or curve in {where}")
    parts = {layer[4] for layer in art["layers"] if len(layer) == 5}
    if "coverParts" in art:
        selected = art["coverParts"]
        require(isinstance(selected, list) and len(selected) <= len(parts)
                and all(text(name) and name in parts for name in selected)
                and len(selected) == len(set(selected)), "Choose distinct illustration part names in coverParts")
    return parts


def validate(course, *, visuals=None):
    if visuals is None:
        visuals = VisualBook()
    strings(course, "title request question rhythm", "subject lessonNote")
    parts = validate_illustration(course["illustration"]) if "illustration" in course else None
    identifier(course.get("id"))
    require(positive(course.get("version", 1)), "Version must be a positive integer")
    require(positive(course.get("limit")), "Specify a positive total minute limit")
    array(course, "facts", of_text=True)
    if "context" in course:
        array(course, "context", of_text=True)
    objectives = set()
    if "objectives" in course:
        for item in array(course, "objectives"):
            strings(item, "id label area criterion")
            key = identifier(item["id"])
            require(key not in objectives, f"Duplicate objective id {key}")
            objectives.add(key)
    ids = set()
    for index, path in enumerate(array(course, "paths")):
        try:
            require(isinstance(path, dict), "Expected a path object")
            path_id = identifier(path.get("id", str(index)))
            require(path_id not in ids, f"Duplicate path id {path_id}")
            ids.add(path_id)
            validate_path(path, course["limit"], objectives, visuals)
            if parts is not None:
                scenes = (task["revealParts"] for unit in path["lessons"] for _, tasks in activity_groups(unit)
                          for task in tasks if "revealParts" in task)
                for frames in scenes:
                    require("coverParts" in course["illustration"], "Set illustration coverParts so the cover shows only the starting scene")
                    require(all(parts.issuperset(frame) for frame in frames),
                            "Use known illustration part names in revealParts")
        except ValueError as exc:
            raise ValueError(f"Path {index + 1} — {exc}") from exc
    validate_sources(course)
    if objectives:
        prerequisite_order(course["objectives"])
        if any("quickCheck" in goal or "recallChecks" in goal for goal in course["objectives"]):
            validate_quick_checks(course)
    if any("followUp" in path for path in course["paths"]):
        validate_follow_ups(course, objectives)
    check_measurement_bank(course)


def visual_assets(visuals):
    """Share the same offline rendering code between lessons and example galleries."""
    if not visuals.plans:
        return "", ""
    assets = Path(__file__).resolve().parents[1] / "assets"
    stems = ["visual-engine"]
    if any(spec["version"] == 2 for _, spec, _ in visuals.plans):
        stems.append("explorers")
    if any(spec.get("type") == "map" for _, spec, _ in visuals.plans):
        stems.append("atlas")

    def combine(ext):
        return "\n".join((assets / (name + ext)).read_text(encoding="utf-8") for name in stems)
    return combine(".js"), combine(".css")


def render(course):
    from socratic import packet

    visuals = VisualBook()
    validate(course, visuals=visuals)
    template = Path(__file__).resolve().parents[1] / "assets" / "workbook.html"
    data = json.dumps(course, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Keep authored strings inside the JSON script element, including literal HTML.
    profile = (template.parent / "profile.js").read_text(encoding="utf-8")
    page = template.read_text(encoding="utf-8").replace("/*__PROFILE_CODE__*/", profile)
    knowledge = (template.parent / "knowledge-map.js").read_text(encoding="utf-8")
    page = page.replace("/*__KNOWLEDGE_MAP__*/", knowledge)
    teaching = (template.parent / "teaching.js").read_text(encoding="utf-8")
    page = page.replace("/*__TEACHING_CODE__*/", teaching)
    memory = (template.parent / "course-memory.js").read_text(encoding="utf-8")
    page = page.replace("/*__MEMORY_CODE__*/", memory)
    scheduling = (template.parent / "scheduling.js").read_text(encoding="utf-8")
    page = page.replace("/*__SCHEDULING_CODE__*/", scheduling)
    restructuring = (template.parent / "restructuring.js").read_text(encoding="utf-8")
    page = page.replace("/*__RESTRUCTURING_CODE__*/", restructuring)
    recall = (template.parent / "recall.js").read_text(encoding="utf-8")
    page = page.replace("/*__RECALL_CODE__*/", recall)
    retention = (template.parent / "retention.js").read_text(encoding="utf-8")
    page = page.replace("/*__RETENTION_CODE__*/", retention)
    for marker, filename in (("/*__MEASUREMENT__*/", "measurement.js"),
                             ("/*__MEASURE_PANEL__*/", "measurement-panel.js"),
                             ("/*__MEASURE_CSS__*/", "measurement.css")):
        page = page.replace(marker, (template.parent / filename).read_text(encoding="utf-8"))
    if any("followUp" in path for path in course["paths"]):
        follow_up = (template.parent / "follow-up.js").read_text(encoding="utf-8")
    else:
        follow_up = ("function validFollowUp(p,state){return !Object.hasOwn(state,'followUp')}\n"
                     "function followUpMinutes(){return 0}")
    page = page.replace("/*__FOLLOW_UP_CODE__*/", follow_up)
    calendar = (template.parent / "calendar.js").read_text(encoding="utf-8")
    page = page.replace("/*__CALENDAR_CODE__*/", calendar)
    for marker, filename in (("/*__LESSON_DESIGN__*/", "lesson-design.js"),
                             ("/*__COACH_CODE__*/", "coach.js"),
                             ("/*__SOCRATIC_CODE__*/", "socratic.js"),
                             ("/*__PACE_CODE__*/", "study-pace.js"),
                             ("/*__COACH_CSS__*/", "coach.css"),
                             ("/*__LESSON_CSS__*/", "lesson-design.css"),
                             ("/*__MOCK_CODE__*/", "mock-practice.js"),
                             ("/*__MOCK_CSS__*/", "mock-practice.css")):
        page = page.replace(marker, (template.parent / filename).read_text(encoding="utf-8"))
    # Copy only trusted local artwork. Text stays inside the escaped JSON below.
    documents = ""
    if '"documents":' in data:
        art = (template.parent / "documents.html").read_text(encoding="utf-8")
        for name in DOCUMENTS:
            if f'"art":"{name}"' in data:
                start = art.index(f'<template id="document-{name}">')
                documents += art[start:art.index("</template>", start) + len("</template>")] + "\n"
    page = page.replace("<!--__DOCUMENTS__-->", documents)
    # Only workbooks with a rehearsal need recorder code or local media playback.
    voice = '"rehearsal":' in data
    page = page.replace("/*__VOICE_CODE__*/", (template.parent / "voice.js").read_text(encoding="utf-8")
                        if voice else "const voicePractice = null;")
    page = page.replace("/*__VOICE_CSS__*/", (template.parent / "voice.css").read_text(encoding="utf-8")
                        if voice else "")
    if voice:
        page = page.replace("default-src 'none';", "default-src 'none'; media-src blob:;", 1)
    # Keep plain workbooks small. Insert both data sets in one pass so literal
    # placeholder strings in labels, examples or formulas cannot change markup.
    js, css = visual_assets(visuals)
    page = page.replace("/*__VISUAL_ENGINE__*/", js).replace("/*__VISUAL_CSS__*/", css)
    tables = json.dumps(visuals.plans, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    payloads = {"__COURSE_DATA__": data, "__VISUAL_DATA__": tables,
                "__SOCRATIC_PACKET__": json.dumps(packet({}), separators=(",", ":"))}
    return re.sub("__COURSE_DATA__|__VISUAL_DATA__|__SOCRATIC_PACKET__",
                  lambda match: payloads[match[0]].replace("<", "\\u003c"), page)


def embed_progress(base, progress):
    require(MARKER + "null</script>" in base, "Missing progress placeholder")
    data = json.dumps(progress, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return base.replace(MARKER + "null</script>", MARKER + data + "</script>", 1)


def render_new(course):
    """Start each private build with its own history, even if the course ID is reused."""
    from diagnostics import validate_answer_fields
    page = render(course)
    validate_answer_fields(course)
    state = dict(format=2, id=course["id"], version=course.get("version", 1),
                 active=0, page="brief", revision=0, copy=uuid.uuid4().hex,
                 paths=[dict(week=0, log=[None] * len(p["lessons"])) for p in course["paths"]])
    return embed_progress(page, state), state


def main():
    from question_review import check_build
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path, help="Lesson JSON")
    parser.add_argument("--question-review", type=Path, help="Require a complete, current .private.json question review")
    parser.add_argument("output", type=Path, help="New HTML file")
    parser.add_argument("--public-example", action="store_true",
                        help="Build a reproducible public example with shared progress by course ID and version")
    args = parser.parse_args()
    try:
        course = json.loads(args.course.read_text(encoding="utf-8-sig"))
        if args.public_example:
            from diagnostics import validate_answer_fields
            page = render(course)
            validate_answer_fields(course)
        else:
            page, _ = render_new(course)
        check_build(course, args.question_review)
        require(args.output.suffix.lower() == ".html", "Use an .html output path")
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(page)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
