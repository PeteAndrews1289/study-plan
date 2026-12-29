"""Validate a saved mock without treating the learner's private drafts as evidence."""
from build_workbook import positive, require
from diagnostics import SPACE, matches_answer


def _planned_seconds(unit):
    # The ordinary warm-up and debrief have separate time in the lesson.
    return 60 * sum(task["minutes"] for task in unit["steps"][:-1])


def _question(task, attempt, started, submitted, reviewed):
    forbidden = {"hintAfter", "warmup", "ungraded", "discussion", "skipped", "beforeCriteria"}
    require(isinstance(attempt, dict) and attempt.get("hint") is False
            and attempt.get("shown") is False and not attempt.get("message")
            and forbidden.isdisjoint(attempt),
            "Mock questions cannot show help or be converted to another exercise")
    tries, flags = attempt.get("tries"), attempt.get("criteria")
    require(isinstance(tries, list) and isinstance(flags, list), "Invalid mock answer history")
    kind = task["kind"]
    selection = attempt.get("selection")
    choices = len(task["choices"]) if kind == "choice" else 0
    require(type(selection) is int and -1 <= selection < choices, "Invalid mock choice")
    require(isinstance(attempt.get("input"), str) and isinstance(attempt.get("response", ""), str),
            "Invalid mock text")
    if kind == "choice":
        value = selection
        answered = value >= 0
    else:
        value = attempt.get("response", "") if kind == "practice" else attempt["input"]
        answered = bool(value.strip(SPACE))
    require(started or not answered, "Start the mock before recording answers")
    if kind == "practice":
        count = len(task["criteria"]) if submitted and answered else 0
        require(not tries and len(flags) == count and all(type(f) is bool for f in flags)
                and attempt.get("ok") is (reviewed and answered),
                "Use the mock checklist only for a submitted response")
    else:
        scored = submitted and answered
        require(not flags and len(tries) == int(scored)
                and (not scored or type(tries[0]) is type(value) and tries[0] == value)
                and attempt.get("ok") is (scored and matches_answer(task, str(value))),
                "Keep one original response and the matching mock result")


def validate_mock_record(unit, entry, offset):
    """Check that the clock, question indices, attempts and debrief agree."""
    if "mock" not in unit:
        require("mock" not in entry, "Unexpected mock record")
        return
    last = len(entry["attempts"]) - 1
    started = "mock" in entry
    submitted = reviewed = False
    if started:
        clock = entry["mock"]
        require(isinstance(clock, dict) and set(clock) == {"timed", "startedAt", "submittedAt", "reviewed"}
                and type(clock["timed"]) is bool and type(clock["reviewed"]) is bool,
                "Invalid mock clock")
        begin, end = clock["startedAt"], clock["submittedAt"]
        submitted, reviewed = end is not None, clock["reviewed"]
        # A browser stores epoch milliseconds as JavaScript safe integers.
        require(positive(begin) and begin < 2**53, "Invalid mock start")
        if submitted:
            require(positive(end) and begin <= end < 2**53, "Invalid mock submission time")
            require(not clock["timed"] or end - begin <= 1000 * _planned_seconds(unit),
                    "Timed submission exceeds the question block")
    step, unlocked = entry["step"], entry["unlocked"]
    require(type(step) is int and type(unlocked) is int, "Invalid mock position")
    if reviewed:
        require(submitted and step == unlocked == last, "Reflect only after submitting the mock")
    else:
        require(not entry.get("finished"), "Complete the debrief before finishing")
        low, high = (offset, last - 1) if started else (0, offset)
        require(low <= step <= unlocked <= high, "Invalid mock question position")
    for index, task in enumerate(unit["steps"][:-1], offset):
        _question(task, entry["attempts"][index], started, submitted, reviewed)


def mark_unanswered(item):
    """Keep positions for the knowledge map but assign no result to an omission."""
    if not item["attempts"] and not item.get("response", "").strip(SPACE):
        item.update(unanswered=True, checked=None, status="unknown")
        item.pop("self_assessed", None)


def mock_summary(unit, record, checks):
    """Measure only the submitted question block, separating self-assessment."""
    config, clock = unit["mock"], record["mock"]
    answered = [c for c in checks if not c.get("unanswered")]
    graded = [c for c in answered if c["kind"] != "practice"]
    return dict(kind=config["kind"], timed=clock["timed"], plannedSeconds=_planned_seconds(unit),
                elapsedSeconds=(clock["submittedAt"] - clock["startedAt"]) // 1000,
                questions=len(checks), answered=len(answered), unanswered=len(checks) - len(answered),
                correct=sum(c["checked"] for c in graded), graded=len(graded),
                selfAssessed=len(answered) - len(graded), followUps=config.get("followUps", []))
