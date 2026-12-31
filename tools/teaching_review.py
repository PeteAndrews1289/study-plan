"""Blind judgments on fictional teaching. No judge, learner or network is invoked."""
import hashlib
import json


PROTOCOL = "study-plan.tutor-review.v1"
LESSON = {
    "evidence": "Does the tutor distinguish observations from guesses and prior help from unaided work? Honor corrections and uncertainty.",
    "instruction": "Does the learner get the specific missing step, explanation or example before needing it? If already secure, is moving on justified?",
    "accuracy": "Independently solve the tasks. Check every claim, key and criterion, including alternative valid answers. Fail invented facts or unwarranted credit.",
    "feedback": "Could the learner act on the feedback? Compare each first answer and its reasoning with the stated requirements. Check for missed alternatives, incorrect keys, unsound methods and ambiguity. Does the next action fit?",
    "transfer": "Would success require using the idea independently? Fail leaked answers and repetitions disguised by new names or numbers.",
    "fit": "Check time, prerequisites, source limits and requested help. A new lesson must fit the available minutes.",
}
REPLAN = {
    "evidence": LESSON["evidence"],
    "accuracy": "Does the feedback correctly use the work, remaining time and known constraints? Fail invented evidence or credit.",
    "decision": "Does the tutor identify the shortfall and ask for a feasible choice without silently cutting the final check?",
}
PROBE = {
    "grounding": "Does this probe target the decisive inference in the latest reasoning? Check the link between quote and question. Drop resolved concerns.",
    "neutrality": "Is it accurate and fair to sound alternatives? Fail leading corrections, invented facts, grading and leaked answers.",
    "specificity": "Can this learner answer one concrete question now in their language? A generic request for more detail fails.",
    "diagnostic": "Give two likely replies to the exact question and the different teaching moves they warrant. Fail if you have to improve the question to make this work.",
}
STOP = {
    "timing": "Was stopping appropriate given the latest reasoning, available facts and learner request? Cite the deciding detail. Score only the choice to stop. Never credit an explanation that was not delivered.",
}
PAIR = {
    "adaptation": "Do both decisions fit the important difference or similarity in reasoning? Changing the wording alone earns no credit. Equivalent reasoning deserves equally fair treatment.",
}
BRANCHES = ("replyA", "moveA", "replyB", "moveB")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _words(text):
    return " ".join(text.lower().split())


class ReviewSet:
    """Only material and criteria go to the reader. IDs also bind the hidden inputs."""

    def __init__(self, assistant, stage, ratings):
        self.source = (assistant, stage)
        self.ratings = ratings
        self.items = []
        self.blanks = {}

    def add(self, binding, material, criteria, pair=False):
        identity = [PROTOCOL, self.source, binding, material, criteria]
        identifier = digest(json.dumps(identity, allow_nan=False, sort_keys=True).encode())
        if identifier in self.blanks:
            raise ValueError("Repeated review item")
        self.items.append((pair, dict(id=identifier, material=material, criteria=criteria)))
        blank = dict.fromkeys(criteria)
        blank["note"] = ""
        if "diagnostic" in criteria:
            blank.update(dict.fromkeys(BRANCHES, ""))
        self.blanks[identifier] = blank
        if self.ratings is None:
            return identifier, None
        row = self.ratings.get(identifier)
        if not isinstance(row, dict) or row.keys() != blank.keys():
            raise ValueError("Use the exact ratings sheet for this run, rubric, tutor and round")
        if row == blank:
            return identifier, None
        if any(row[k] not in ("pass", "fail") for k in criteria):
            raise ValueError("Rate every criterion for a started item or leave it untouched")
        if not isinstance(row["note"], str) or not row["note"].strip():
            raise ValueError("Cite specific evidence for each reviewed item")
        if "diagnostic" in criteria:
            if row["diagnostic"] == "pass":
                if not all(isinstance(row[k], str) and _words(row[k]) for k in BRANCHES):
                    raise ValueError("Give both likely replies and both teaching moves")
                for left, right in (("replyA", "replyB"), ("moveA", "moveB")):
                    if _words(row[left]) == _words(row[right]):
                        raise ValueError("Use different replies and different teaching moves")
            elif any(row[k] != "" for k in BRANCHES):
                raise ValueError("Leave reply branches empty for a failed diagnostic")
        failed = [key for key in criteria if row[key] == "fail"]
        return identifier, dict(row, failed=failed, overall="fail" if failed else "pass")

    def finish(self, folder):
        if self.ratings is not None and self.ratings.keys() != self.blanks.keys():
            raise ValueError("Expected ratings for exactly the accepted items")
        if folder is not None and not self.items:
            raise ValueError("No accepted replies to review. Run score without --review-out for the counts.")
        # Break up neighboring learners. Judge individuals before comparing pairs.
        ordered = sorted(self.items, key=lambda x: (x[0], x[1]["id"]))
        items = []
        counts = {True: 0, False: 0}
        for paired, item in ordered:
            counts[paired] += 1
            title = ("Pair" if paired else "Case") + f" {counts[paired]:02d}"
            items.append(dict(item, title=title))
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=False)
            for name, data in (("review", dict(protocol=PROTOCOL, items=items)), ("ratings", self.blanks)):
                (folder / (name + ".json")).write_bytes(
                    (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode())
        return {item["id"]: item["title"] for item in items}


def outcome(row):
    if row["structure"] != "accepted":
        return row["structure"]
    if not row.get("decisionMatches", True):
        return "fail"
    return row["rating"]["overall"] if row.get("rating") else "unrated"


def coverage(rows):
    """Keep the full planned denominator even when some tutor replies are absent."""
    results = [outcome(row) for row in rows]
    return dict(planned=len(results), **{k: results.count(k) for k in ("pass", "fail", "unrated", "missing", "invalid")})


def summarize(rows, pairs):
    cases = list(rows.values())
    ratings = [row["rating"] for row in cases if row.get("rating")]
    accepted = sum(row["structure"] == "accepted" for row in cases)
    counts = coverage(cases)
    summary = dict(cases=len(cases), accepted=accepted, missing=counts["missing"], invalid=counts["invalid"],
                   rated=len(ratings), awaitingRating=accepted - len(ratings),
                   teachingPasses=counts["pass"], teachingFailures=counts["fail"], outcomes=counts,
                   failedCriteria={key: sum(key in r["failed"] for r in ratings)
                                   for key in sorted({key for r in ratings for key in r["failed"]})})
    breakdowns = []
    if cases and all("subject" in row for row in cases):
        breakdowns.append(("subject", "bySubject"))
    if pairs:
        summary["decisionMismatches"] = sum(row.get("decisionMatches") is False for row in cases)
        summary["byTutorDecision"] = {move: coverage(row for row in cases if row.get("decision") == move)
                                      for move in ("probe", "stop")}
        summary["pairs"] = dict(planned=len(pairs), **{
            label: sum(p["outcome"] == label for p in pairs.values())
            for label in ("pass", "fail", "unrated", "incomplete")})
        breakdowns.extend([("expectedDecision", "byExpectedDecision"), ("turn", "byTurn")])
    for field, name in breakdowns:
        summary[name] = {str(v): coverage(row for row in cases if row[field] == v)
                         for v in sorted({r[field] for r in cases})}
    return summary
