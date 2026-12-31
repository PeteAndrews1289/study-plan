"""Resolve authored lesson routes and verify the saved opening evidence."""

from fractions import Fraction
import re
import unicodedata

from build_workbook import require
from question_review import check_display, findings, items, lesson_items, show_advisories, visible


def diagnostic_route(lesson, attempts):
    """Match the workbook decision. None means the next check is still needed."""
    for index, attempt in enumerate(attempts):
        result = attempt["result"]
        if result is None:
            return None
        if result in ("new", "skip"):
            return "guided"
        if result in ("incorrect", "retry"):
            return "practice" if index else "guided"
        if result == "met" or attempt["hint"] or attempt["confidence"] in ("guessing", "unsure"):
            return "practice"
    if len(attempts) == len(lesson["diagnostic"]["probes"]):
        return "challenge"
    return None


def resolved_steps(lesson, entry):
    """Read the same activities as the learner, without the later-lesson opening."""
    route = (entry or {}).get("diagnostic", {}).get("route")
    if route in ("practice", "challenge"):
        return lesson["diagnostic"][route]["steps"]
    return lesson["steps"]


# Use the same spaces as JavaScript trim() and \s in the offline workbook.
SPACE = ("\t\n\v\f\r \xa0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff"
         + "".join(chr(code) for code in range(0x2000, 0x200B)))
SPACES = re.compile(f"[{SPACE}]+")
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def practice_answered(task, attempt):
    """Count written work only if it came before the corresponding reveal."""
    fields = ("initialDecision", "beforeCriteria") if "caseUpdate" in task else ("beforeCriteria",)
    return all(isinstance(attempt.get(k), str) and attempt[k].strip(SPACE) for k in fields)


def _normalize(text, task):
    if task.get("spacing") == "expression":
        return "".join(part.strip(SPACE) for part in re.split(r"([()+])", text))
    return text.strip(SPACE)


def _answer_key(value, task):
    """Mirror normalizeAnswer in workbook.html. None means outside the selected grammar."""
    text = _normalize(value, task)
    mode = task.get("match")
    if mode == "words":
        return SPACES.sub(" ", unicodedata.normalize("NFC", text)).translate(ASCII_LOWER)
    if mode == "unordered":
        items = [unicodedata.normalize("NFC", part.strip(SPACE)) for part in text.split(",")]
        return sorted(items) if all(items) else None
    if mode == "number":
        # Restrict syntax and cost before parsing. No floating point or expression evaluation.
        if len(text) > 128:
            return None
        if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", text):
            return Fraction(text)
        parts = [part.strip(SPACE) for part in text.split("/")]
        if len(parts) == 2 and all(re.fullmatch(r"[+-]?[0-9]+", part) for part in parts):
            top, bottom = map(int, parts)
            if bottom:
                return Fraction(top, bottom)
        return None
    return text


def matches_answer(task, value):
    """Match a prepared answer or a choice's zero-based index as text."""
    if not isinstance(value, str):
        return False
    if task["kind"] == "choice":
        return value == str(task["correct"])
    if task["kind"] != "answer":
        return False
    answer = _answer_key(value, task)
    return answer is not None and any(_answer_key(key, task) == answer for key in task["answers"])


def validate_match(task):
    """Reject malformed opt-in keys even on routes the learner may never see."""
    require(task["match"] in ("words", "number", "unordered"),
            "Use words, number or unordered for answer match")
    require("spacing" not in task, "Use match or spacing on an answer, not both")
    for key in task["answers"]:
        parsed = _answer_key(key, task)
        require(visible(key) and "\n" not in key and "\r" not in key and parsed is not None and
                (task["match"] != "unordered" or all(visible(part) for part in parsed)),
                f"Give a valid single-line answer for match {task['match']}")
    _check_error_keys(task)


def _check_error_keys(task):
    for wrong, _ in task.get("errors", []):
        require(not matches_answer(task, wrong), "An error example matches an accepted answer")


def _check_answer_field(task, location):
    check_display(location, task)
    if task["kind"] == "choice":
        # Choices preserve indentation and case, including in code examples.
        choices = task["choices"]
        shown = {unicodedata.normalize("NFC", value.replace("\u200b", "").replace("\ufeff", "").rstrip(SPACE))
                 for value in choices}
        require(len(shown) == len(choices),
                f"{location} needs distinct choices. Check the labels and correct index.")
    elif task["kind"] == "answer":
        for key in task["answers"]:
            # The input strips CR and LF. Match the workbook's treatment of
            # surrounding space and optional expression spacing first.
            value = _normalize(key, task)
            require(value and "\n" not in value and "\r" not in value,
                    f"{location} needs a single line per answer. Use practice for multiline work.")
        if "match" not in task:
            # For legacy keys only check new or revised tasks, so saved attempts still open.
            _check_error_keys(task)


def validate_lesson_answers(lesson, number, previous=None, *, preview=()):
    """Preserve an existing task carried over unchanged from an older workbook."""
    prefix = f"Lesson {number}"
    old = dict(lesson_items(previous, prefix)) if previous else {}
    entries = list(lesson_items(lesson, prefix))
    for location, task in entries:
        if old.get(location) != task:
            _check_answer_field(task, location)
    show_advisories(findings(entries, previews={prefix: preview}))


def validate_answer_fields(course):
    """Check a structurally valid new course without blocking older saved work."""
    for location, task in items(course):
        _check_answer_field(task, location)


def _validate_attempt(task, attempt):
    keys = {"input", "hint", "confidence", "result", "criteria"}
    require(isinstance(attempt, dict) and set(attempt) == keys, "Invalid diagnostic attempt")
    answer, result, flags = attempt["input"], attempt["result"], attempt["criteria"]
    require(isinstance(answer, str) and type(attempt["hint"]) is bool
            and (not attempt["hint"] or "hint" in task), "Invalid diagnostic response or hint")
    require(attempt["confidence"] in (None, "guessing", "unsure", "confident"),
            "Invalid diagnostic confidence")
    submitted = result not in (None, "new", "skip")
    if task["kind"] == "practice":
        if flags is not None or submitted:
            require(isinstance(flags, list) and len(flags) == len(task["criteria"])
                    and all(type(flag) is bool for flag in flags), "Invalid diagnostic self-check")
        if submitted:
            require(result == ("met" if all(flags) else "retry"), "Inconsistent diagnostic self-check")
        return

    require(flags is None, "Only practical diagnostics have checklists")
    if task["kind"] == "choice" and (submitted or answer):
        require(answer in map(str, range(len(task["choices"]))), "Invalid diagnostic selection")
    if submitted:
        require(answer.strip(SPACE), "Missing diagnostic answer")
        expected = "correct" if matches_answer(task, answer) else "incorrect"
        require(result == expected, "Inconsistent diagnostic result")


def validate_diagnostic(lesson, entry):
    """Accept a partial opening but never trust a saved route without its evidence."""
    if entry is None:
        return
    require(isinstance(entry, dict), "Invalid lesson record")
    if "diagnostic" not in lesson:
        require("diagnostic" not in entry, "Unexpected diagnostic record")
        return
    state = entry.get("diagnostic")
    require(isinstance(state, dict) and set(state) == {"route", "attempts"},
            "Missing or invalid diagnostic record")
    attempts = state["attempts"]
    probes = lesson["diagnostic"]["probes"]
    require(isinstance(attempts, list) and len(attempts) <= len(probes),
            "Invalid diagnostic attempt count")
    for index, attempt in enumerate(attempts):
        if index:
            require(attempts[0]["result"] == "correct"
                    and diagnostic_route(lesson, attempts[:index]) is None,
                    "Unexpected second diagnostic check")
        _validate_attempt(probes[index], attempt)
    route = diagnostic_route(lesson, attempts)
    require(state["route"] == route, "Diagnostic route does not match opening evidence")
    if route is None:
        require(not entry.get("finished") and not entry.get("step") and not entry.get("unlocked"),
                "Finish or skip the diagnostic before continuing the lesson")
        work = entry.get("attempts", [])
        require(isinstance(work, list), "Invalid lesson attempts")
        keys = ("tries", "input", "hint", "shown", "ok", "criteria", "response", "compared")
        for attempt in work:
            require(isinstance(attempt, dict) and not any(attempt.get(key) for key in keys),
                    "Lesson work recorded before diagnostic decision")
