"""Audit saved source records and their use in a course, without network access."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from build_workbook import activity_groups, iso_day, validate, validate_sources


def _as_of(today):
    if today is None:
        return datetime.now(timezone.utc).date().isoformat()
    return iso_day(today, "as-of")


def _date_issue(source, today):
    key = source["id"]
    if today < source["checkedOn"]:
        return f"{key} has a future check date."
    if source.get("effectiveOn", "") > today:
        return f"{key} takes effect on {source['effectiveOn']}."
    if today >= source["reviewOn"]:
        return f"Recheck {key}. Review due {source['reviewOn']}."
    return None


def _claim_issue(claim, sources, today):
    # Mirror the same gates in the portable workbook. Any cited source can
    # invalidate a claim. A second citation cannot hide a conflict or stale one.
    if claim["status"] != "verified":
        return claim["issue"]
    role = claim["role"]
    if role == "supplement":
        return "Supplementary reading only."
    cited = [sources[key] for key in claim["sourceIds"]]
    authority = {item["authority"] for item in cited}
    if role == "requirement" and "controlling" not in authority:
        return "Confirm the requirement with the controlling authority."
    if role == "reference" and not authority.intersection(("primary", "controlling")):
        # An author must check that publishers are independent. This catches
        # repeated labels, including copies with different spacing or case.
        issuers = {" ".join(item["issuer"].lower().split()) for item in cited}
        documents = {item["url"].split("#", 1)[0] for item in cited}
        if len(issuers) < 2 or len(documents) < 2:
            return "Find a primary source or two independent publishers."
    for item in cited:
        problem = _date_issue(item, today)
        if problem:
            return problem
    return None


def claim_issues(course, today=None):
    """Return reasons keyed only by claims that must not be graded on this UTC day."""
    today = _as_of(today)
    validate_sources(course)
    sources = {item["id"]: item for item in course.get("sources", [])}
    blocked = {}
    for claim in course.get("claims", []):
        issue = _claim_issue(claim, sources, today)
        if issue:
            blocked[claim["id"]] = issue
    return blocked


def _fields(items, keys):
    # Keep unrelated course fields, learner responses and reviews out of the audit.
    return [{k: item[k] for k in keys.split() if k in item} for item in items]


def audit(course, today=None):
    """Summarize the stored evidence and locate tasks affected by a blocked claim."""
    validate(course)
    day = _as_of(today)
    sources = _fields(course.get("sources", []), "id title issuer section url scope authority "
                      "edition checkedOn effectiveOn reviewOn")
    claims = _fields(course.get("claims", []), "id statement sourceIds role status applicability issue")
    mode = "claims" if claims else "legacy" if sources else "self-contained"
    blocked = claim_issues(course, day)
    affected = []
    for pi, path in enumerate(course["paths"], 1):
        for li, lesson in enumerate(path["lessons"], 1):
            for group, tasks in activity_groups(lesson):
                for pos, task in enumerate(tasks, 1):
                    keys = [key for key in task.get("claimIds", []) if key in blocked]
                    if keys:
                        affected.append(dict(path=pi, lesson=li, group=group, step=pos,
                                             kind=task["kind"], claimIds=keys))
        task = path.get("followUp", {}).get("task", {})
        keys = [key for key in task.get("claimIds", []) if key in blocked]
        if keys:
            affected.append(dict(path=pi, lesson=None, group="followUp", step=1,
                                 kind=task["kind"], claimIds=keys))
    dates = {}
    if claims:
        for item in sources:
            problem = _date_issue(item, day)
            if problem:
                dates[item["id"]] = problem
    message = "Offline check of saved records. Open the listed sections to confirm accuracy and updates."
    if mode == "legacy":
        message += " Legacy readings have no claim coverage. Recheck them before relying on them."
    return dict(asOf=day, mode=mode, notice=message, sources=sources, claims=claims,
                sourceIssues=dates, blocked=blocked, affectedSteps=affected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path, help="A course JSON file or a workbook HTML file")
    parser.add_argument("--as-of", help="Evaluate saved dates on YYYY-MM-DD (default today in UTC)")
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 for blocked claims, date issues or legacy readings")
    args = parser.parse_args()
    try:
        data = args.course.read_text(encoding="utf-8-sig")
        if args.course.suffix.lower() == ".html":
            from revise_workbook import read_json_element
            course = read_json_element(data, "data")
        else:
            course = json.loads(data)
        result = audit(course, args.as_of)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if args.strict and (result["mode"] == "legacy" or result["sourceIssues"] or result["blocked"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
