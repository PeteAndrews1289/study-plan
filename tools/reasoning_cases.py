"""Validate paired, fictional Socratic requests without reading learner workbooks."""
import re
import unicodedata


def _fields(row, required, optional=()):
    if not isinstance(row, dict) or not set(required) <= row.keys() <= set(required).union(optional):
        raise ValueError(f"Expected fields {', '.join(required)}"
                         + (f" with optional {', '.join(optional)}" if optional else ""))


def _identifier(value, seen):
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value)
            or re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", value.lower())):
        raise ValueError("Choose a portable ID of up to 64 letters, digits, hyphens or underscores")
    if value.lower() in seen:
        raise ValueError(f"Duplicate ID {value}")
    seen.add(value.lower())


def _text(value, name, limit):
    from question_review import visible
    from socratic import browser_text
    if (not browser_text(value, limit) or not visible(value)
            or any(unicodedata.category(c) == "Cc" and c not in "\n\r\t" for c in value)):
        raise ValueError(f"Expected visible {name} within {limit} UTF-16 units")


def _distinct(values, *, preserve_indent=False):
    # Choices can be indented snippets, including in whitespace-sensitive languages.
    trim = str.rstrip if preserve_indent else str.strip
    return len({unicodedata.normalize("NFC", trim(v.replace("\u200b", "").replace("\ufeff", "")))
                for v in values}) == len(values)


def _context(evidence):
    """Check one real packet shape and return what the paired learners must share."""
    import socratic
    from build_workbook import validate_case_update
    _fields(evidence, ("prompt", "reasoning", "previous"),
            ("code", "choices", "caseUpdate", "initialDecision", "revised"))
    _text(evidence["prompt"], "prompt", 14000)
    _text(evidence["reasoning"], "reasoning", 14000)
    if "code" in evidence:
        _text(evidence["code"], "code", 14000)

    # Answer and practice look identical on the wire. Choice has a shorter
    # reasoning field. Never add a solution or scoring guidance to the evidence.
    task = {k: evidence[k] for k in ("prompt", "code", "choices", "caseUpdate") if k in evidence}
    task["kind"] = "choice" if "choices" in task else "practice"
    if "choices" in task:
        choices = task["choices"]
        if not isinstance(choices, list) or not 2 <= len(choices) <= 32:
            raise ValueError("Supply between two and 32 choices")
        for option in choices:
            _text(option, "choice", 2000)
        if not _distinct(choices, preserve_indent=True):
            raise ValueError("Supply distinct choices")
    if "caseUpdate" in task:
        # Supply only the scaffolding needed by the workbook's authoring check.
        validate_case_update(dict(task, minutes=2, criteria=["Initial decision", "Reassessment"]))
        for key, value in task["caseUpdate"].items():
            _text(value, key, 4000)
    if "initialDecision" in evidence:
        _text(evidence["initialDecision"], "initialDecision", 2000)

    previous = evidence["previous"]
    if not isinstance(previous, list) or len(previous) > 1:
        raise ValueError("Use zero or one previous turn")
    revised = evidence.get("revised") is True
    if "revised" in evidence and not revised:
        raise ValueError("Only use revised: true for an edited answer")
    attempt = dict(initialDecision=evidence.get("initialDecision", ""), decisionLocked=True)
    if previous:
        # Includes production quote, question, focus, length and field checks.
        socratic.validate_dialogue(task, dict(attempt, dialogue=previous, hint=True, hintAfter=0))
        turn = previous[0]
        _text(turn["reasoning"], "previous reasoning", 14000)
        if turn["reply"]:
            _text(turn["reply"], "previous reply", 2000)
        if not revised and evidence["reasoning"] != turn["reply"]:
            raise ValueError("Use the latest reply as reasoning or mark a revision")
    packet = socratic._context(task, attempt, evidence["reasoning"], previous, revised=revised)
    if packet != evidence:
        raise ValueError("Use only visible evidence for the current exercise")
    # For a follow-up the prior reply is the very text being contrasted.
    del packet["reasoning"]
    if previous and not revised:
        packet["previous"] = [dict(previous[0], reply="")]
    return packet


def validate_cases(data):
    """Return the original parsed suite. Callers must reject duplicate JSON keys."""
    _fields(data, ("version", "pairs"))
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError("Expected version 1")
    if not isinstance(data["pairs"], list) or not data["pairs"]:
        raise ValueError("Supply at least one pair")
    seen = set()
    for index, pair in enumerate(data["pairs"], 1):
        location = f"Pair {index}"
        try:
            _fields(pair, ("id", "subject", "contrast", "cases"))
            _identifier(pair["id"], seen)
            _text(pair["subject"], "subject", 200)
            _text(pair["contrast"], "contrast", 4000)
            cases = pair["cases"]
            if not isinstance(cases, list) or len(cases) != 2:
                raise ValueError("Each pair needs exactly two cases")
            contexts = []
            for position, case in enumerate(cases, 1):
                location = f"Pair {index}, case {position}"
                _fields(case, ("id", "evidence", "expect", "rationale"))
                _identifier(case["id"], seen)
                if case["expect"] not in ("probe", "stop", "either"):
                    raise ValueError("Use probe, stop or either for expect")
                _text(case["rationale"], "rationale", 4000)
                contexts.append(_context(case["evidence"]))
            if contexts[0] != contexts[1] or not _distinct([c["evidence"]["reasoning"] for c in cases]):
                raise ValueError("Pair the same visible context with different reasoning")
        except ValueError as exc:
            raise ValueError(f"{location}: {exc}") from exc
    return data
