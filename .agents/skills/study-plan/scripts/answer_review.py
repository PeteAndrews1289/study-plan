"""Keep a tutor's judgment of the first submission separate from mechanical scores."""
from adaptive_feedback import first_reason, pending_objectives
from build_workbook import CHECKS, require
from diagnostics import matches_answer
from question_review import visible


RESULTS = ("valid", "invalid", "ambiguous", "unclear")
METHODS = ("sound", "flawed", "incomplete", "unseen")


def review_targets(lesson, checks):
    """Number the resolved checks, including gaps for skipped and withheld work."""
    tasks = [task for task in lesson["steps"] if task["kind"] in CHECKS]
    require(len(tasks) == len(checks), "Check the submitted lesson against the saved work")
    targets = []
    for number, (task, item) in enumerate(zip(tasks, checks), 1):
        if item.get("ungraded") or task.get("ungraded") or item.get("unanswered"):
            continue
        kind = task["kind"]
        reason = item.get("learning", {}).get("beforeFeedback") or item.get("beforeFeedback")
        if kind == "practice":
            source = "response" if "mock" in lesson else "beforeCriteria"
            if not visible(item.get(source)):
                continue
        else:
            if not item.get("attempts") or not visible(item["attempts"][0]):
                continue
            source = "attempts[0]"
        target = dict(check=number, source=source,
                      methodAvailable=kind == "practice" or visible(reason))
        if kind == "answer":
            target["firstMatched"] = matches_answer(task, item["attempts"][0])
            if not target["firstMatched"] and item.get("solution"):
                target["unresolved"] = True
            if "match" in task:
                target["match"] = task["match"]
        elif kind == "choice":
            target["firstMatched"] = task["choices"][task["correct"]] == item["attempts"][0]
        targets.append(target)
    return targets


def needs_findings(targets):
    """Plain v1 responses remain readable for older tasks without a locked reason."""
    return any("match" in t or t.get("unresolved") or t["source"] == "response"
               or (t["methodAvailable"] and t["source"] == "attempts[0]")
               for t in targets)


def _check_prediction(task, row, reason):
    prediction = row["repair"]["prediction"]
    if task["kind"] == "choice":
        require(prediction in task["choices"] and prediction != task["choices"][task["correct"]],
                "The old rule must predict a different listed choice")
    elif task["kind"] == "answer":
        require(not matches_answer(task, prediction), "The old rule still gives an accepted answer")
        # A spelling or a unit prefix is not proof of a different numeric result.
        # This deliberately leaves the learner's own matching policy unchanged.
        number = dict(kind="answer", match="number", answers=task["answers"])
        if task.get("match") == "number" or any(matches_answer(number, v) for v in task["answers"]):
            require(matches_answer(dict(number, answers=[prediction]), prediction),
                    "Predict just the old rule's numeric result")
            require(not matches_answer(number, prediction), "The old rule gives an equivalent number")
    else:
        require(visible(row["basis"]) and prediction.strip().casefold() != reason.strip().casefold(),
                "Cite the task requirement and name the conflicting action the old rule predicts")


def validate_findings(info, feedback):
    """Validate the reference and its provenance. Meaning still requires judgment."""
    targets = info.get("answerReviewTargets", [])
    if "answerReviews" not in feedback and not needs_findings(targets):
        return
    rows = feedback.get("answerReviews")
    require(targets and isinstance(rows, list) and len(rows) == len(targets),
            "Review each eligible answer once")
    tasks = [s for s in info["submittedLesson"]["steps"] if s["kind"] in CHECKS]
    validate_rows(tasks, rows, incoming=True)
    for row, target in zip(rows, targets):
        require(isinstance(row, dict) and type(row.get("check")) is int and row["check"] == target["check"],
                "Use each requested answer review check in order")
        require(target["methodAvailable"] or row.get("method") == "unseen",
                "Do not infer a method from the answer alone")
        if (row["method"] == "flawed" and row["result"] == "valid") or "repair" in row:
            require(visible(row.get("methodQuote")),
                    "Ground the faulty rule or its repair in an exact phrase from the first explanation")
        if row.get("methodQuote"):
            item = info["history"][-1]["checks"][row["check"] - 1]
            reason = item["response"] if target["source"] == "response" else first_reason(item)
            quote = row["methodQuote"]
            require(visible(quote) and len(quote) <= 160 and quote in reason and row.get("method") != "unseen",
                    "Quote a short exact phrase from the learner's first explanation")
        if "repair" in row:
            require(row["check"] in info.get("feedbackGuide", {}).get("contrast", ()),
                    "Omit repair without an eligible independent contrast")
            _check_prediction(tasks[row["check"] - 1], row, reason)
    if any("repair" in row for row in rows):
        pending_objectives(info, feedback)  # Validate the link in chronological order.


def validate_rows(tasks, rows, *, incoming=False, lesson=None):
    """An old review may refer to a now-withdrawn check. Validate its original reference."""
    require(isinstance(rows, list) and rows, "Expected first submission reviews")
    previous = 0
    for row in rows:
        require(isinstance(row, dict) and set(row) - {"methodQuote", "repair"} ==
                {"check", "result", "method", "basis", "explanation"}
                and isinstance(row.get("methodQuote", ""), str)
                and type(row["check"]) is int and previous < row["check"] <= len(tasks),
                "Invalid saved answer review check")
        previous = row["check"]
        require(row["result"] in RESULTS and row["method"] in METHODS,
                "Check the result and method separately")
        if "repair" in row:
            ref = row["repair"]
            keys = {"lesson", "check", "prediction"} if incoming else {"lesson", "check"}
            require(isinstance(ref, dict) and set(ref) == keys
                    and all(type(ref[k]) is int and ref[k] > 0 for k in ("lesson", "check"))
                    and (lesson is None or (ref["lesson"], ref["check"]) < (lesson, row["check"]))
                    and row["result"] == "valid" and row["method"] == "sound",
                    "A repair needs a sound, valid answer and an earlier lesson and check")
            if incoming:
                require(visible(ref["prediction"]) and len(ref["prediction"]) <= 240,
                        "Give the old rule's prediction in at most 240 characters")
        task = tasks[row["check"] - 1]
        source = [task["prompt"], task.get("code", "")]
        if "caseUpdate" in task:
            source.extend(task["caseUpdate"][key] for key in ("prompt", "evidence"))
        if task["kind"] == "choice":
            source.extend(task["choices"])
        quote = row["basis"]
        require(isinstance(quote, str) and len(quote) <= 240 and
                ((quote == "" and row["result"] != "invalid") or
                 (visible(quote) and any(quote in field for field in source))),
                "Cite the exact task wording that rules out this answer or leave the decision open")
        require(visible(row["explanation"]) and len(row["explanation"]) <= 480,
                "Explain the decisive evidence in at most 480 characters")


def uncertain_objectives(info, feedback):
    """A disputed key or faulty justification cannot certify the latest skill."""
    if not feedback.get("answerReviews") or "objectives" not in info:
        return set()
    checks = info["history"][-1]["checks"]
    last = {item["objectiveId"]: n for n, item in enumerate(checks, 1)}
    disputed = set()
    for target, row in zip(info["answerReviewTargets"], feedback["answerReviews"]):
        key = checks[row["check"] - 1]["objectiveId"]
        if last[key] != row["check"]:
            continue
        if (row["result"] in ("ambiguous", "unclear") or row["method"] in ("flawed", "incomplete")
                or ("firstMatched" in target and target["firstMatched"] != (row["result"] == "valid"))):
            disputed.add(key)
    return disputed
