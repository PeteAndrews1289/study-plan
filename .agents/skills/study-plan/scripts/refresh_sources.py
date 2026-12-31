"""Inspect a saved book or apply an explicitly researched source update offline.

No fetching, automatic date changes or regrading. Inspect before writing a patch.
Use --apply PATCH with --output NEW for a copy, or --backup NEW to update in place.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import uuid

from build_workbook import activity_groups, array, positive, require, required_checks, strings, validate
from diagnostics import validate_lesson_answers
from measurement_design import preserve_measurements
from revise_workbook import public_objectives, read_json_element, read_saved
from tutor_server import _render, atomic_write, book_lock


def basis(course, progress):
    data = json.dumps([course, progress], sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def read_book(page):
    if read_json_element(page, "progress") is None:
        # A private book initialized by the launcher may have no saved activity yet.
        course, progress = read_json_element(page, "data"), None
        validate(course)
    else:
        course, progress = read_saved(page)
    require("claims" in course, "This workbook has no source verification record")
    return course, progress


def inspect(page):
    """Return just the edit context. Never include responses, feedback or the profile."""
    course, progress = read_book(page)
    available = []
    for p, path in enumerate(course["paths"], 1):
        slots = [s for group in path["groups"] for s in group["sessions"]]
        for n, lesson in enumerate(path["lessons"], 1):
            # Mocks have no linked claims. Keep their prompts and answer keys private.
            if "mock" in lesson:
                continue
            if progress is None or progress["paths"][p-1]["log"][n-1] is None:
                content = {key: value for key, value in lesson.items() if key != "tutor"}
                available.append(dict(path=p, number=n, minutes=slots[n-1][2], lesson=content))
    return dict(basis=basis(course, progress), sources=course.get("sources", []),
                claims=course["claims"], sourceNote=course.get("sourceNote", ""),
                objectives=public_objectives(course), available=available)


def bindings(lesson):
    """Keep claim links distinct even for repeated checks of one objective."""
    result = {}
    counts = defaultdict(int)
    for group, steps in activity_groups(lesson):
        for step in steps:
            kind = step["kind"]
            method = "prepared" if kind in ("choice", "answer") else kind
            key = (group, step.get("objectiveId"), method)
            result[key + (counts[key],)] = set(step["claimIds"])
            counts[key] += 1
    return result


def check_replacement(course, original, replacement):
    require(required_checks(original) <= required_checks(replacement),
            "Keep every required objective and evidence type")
    preserve_measurements(original, replacement)
    old, new = bindings(original), bindings(replacement)
    claims = {c["id"]: c for c in course["claims"]}
    retired = {key for key, item in claims.items() if item["status"] == "superseded"}
    linked = {key[:3] for key, refs in old.items() if refs}
    for key, refs in new.items():
        if key[1] and not refs and key[:3] in linked:
            require(key in old and not old[key],
                    "Do not bypass a source-dependent check with a self-contained duplicate")
    for key, refs in old.items():
        if key[1] is None and not refs:
            continue
        require(key in new and bool(new[key]) == bool(refs), "Keep the assessed routes and probes")
        require(refs - retired <= new[key], "Retain unrelated claim links on the same checks")
        old_roles = {claims[c]["role"] for c in refs}
        require(old_roles <= {claims[c]["role"] for c in new[key]},
                "Keep each source-dependent task linked to a claim of the same role")
    withdrawn = {s for refs in old.values() for key in refs & retired for s in claims[key]["sourceIds"]}
    require(set(original.get("readings", [])) - withdrawn <= set(replacement.get("readings", [])),
            "Keep unrelated readings in the new lesson")
    # Objective links are course-wide. Retain older links for history and add new ones.
    objectives = {o["id"]: o for o in course["objectives"]}
    for (_, objective, _, _), refs in new.items():
        if objective is not None:
            for key in sorted(refs):
                for source in claims[key]["sourceIds"]:
                    ids = objectives[objective].setdefault("readings", [])
                    if source not in ids:
                        ids.append(source)


def refresh(page, patch, *, in_place=False):
    course, progress = read_book(page)
    strings(patch, "basis", "sourceNote")
    require(patch["basis"] == basis(course, progress), "Stale refresh. Inspect the latest workbook")
    allowed = {"basis", "sources", "claims", "retire", "lessons", "sourceNote"}
    require(len(patch) > 1 and set(patch) <= allowed, "Empty or unknown refresh fields")
    for field in ("sources", "claims", "retire", "lessons"):
        if field in patch:
            array(patch, field)
    if "sourceNote" in patch:
        course["sourceNote"] = patch["sourceNote"]

    existing = {c["id"]: c for c in course["claims"]}
    for item in patch.get("retire", []):
        strings(item, "id issue")
        require(set(item) == {"id", "issue"}, "Retire using only id and issue")
        claim = existing.get(item["id"])
        require(claim and claim["status"] != "superseded", "Choose a known, active claim to retire")
        course.setdefault("claimHistory", []).append(claim.copy())
        claim.update(status="superseded", issue=item["issue"])
    for field in ("sources", "claims"):
        if field in patch:
            # validate() rejects duplicate IDs. Existing source records are immutable.
            course.setdefault(field, []).extend(deepcopy(patch[field]))

    edits = {}
    for change in patch.get("lessons", []):
        require(isinstance(change, dict) and set(change) == {"path", "number", "lesson"},
                "Provide path, number and a complete lesson")
        p, n = change["path"], change["number"]
        require(positive(p) and p <= len(course["paths"]), "Use a one-based path number")
        units = course["paths"][p-1]["lessons"]
        require(positive(n) and n <= len(units), "Use a one-based lesson number")
        require((p, n) not in edits, "Specify each lesson only once")
        require(progress is None or progress["paths"][p-1]["log"][n-1] is None,
                "Keep started lessons intact")
        unit = change["lesson"]
        require(isinstance(unit, dict) and "tutor" not in unit, "Do not pre-grade a future lesson")
        require("mock" not in units[n-1] and "mock" not in unit,
                "Keep mock lessons separate from source updates")
        replacement = dict(unit, revised=True)
        edits[p, n] = units[n-1], replacement
        units[n-1] = replacement

    validate(course)
    for (p, n), (original, replacement) in edits.items():
        require(original.get("deferredActivity") == replacement.get("deferredActivity")
                and original.get("flex") == replacement.get("flex"),
                "Keep deferral options and recorded tradeoffs unchanged during source updates")
        # Matching positions alone would allow two tasks to trade places under
        # an existing choice. Omitted tasks never carry source claims.
        if progress and n in progress["paths"][p-1].get("scope", {}).get("deferred", []):
            require(all(original["steps"][i-1] == replacement["steps"][i-1]
                        for i in original["flex"]["steps"]),
                    "Keep each deferred activity and its duration unchanged")
        check_replacement(course, original, replacement)
        validate_lesson_answers(replacement, n, previous=original)
    course["version"] = course.get("version", 1) + 1
    if progress is not None:
        progress["version"] = course["version"]
        if in_place:
            progress["revision"] = progress.get("revision", 0) + 1
        else:
            progress.update(copy=uuid.uuid4().hex, revision=0)
    updated = _render(course, progress)
    read_book(updated)
    return updated


def private_file(path):
    require(path.name.endswith(".private.html") and not path.is_symlink(),
            "Choose a regular file ending in .private.html")


def apply(book, patch, target, *, in_place=False):
    """Never overwrite the target. Write the byte-for-byte backup before replacing a book."""
    private_file(book)
    private_file(target)
    with book_lock(book):
        raw = book.read_bytes()
        updated = refresh(raw.decode("utf-8-sig"), patch, in_place=in_place)
        with open(target, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as handle:
            handle.write(raw if in_place else updated.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        if in_place:
            atomic_write(book, updated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path)
    parser.add_argument("--apply", type=Path, help="Reviewed refresh JSON")
    dest = parser.add_mutually_exclusive_group()
    dest.add_argument("--output", type=Path, help="Save a new private workbook")
    dest.add_argument("--backup", type=Path, help="Back up the book here and update it in place")
    args = parser.parse_args()
    try:
        private_file(args.book)
        target = args.output or args.backup
        if args.apply is None and target is None:
            print(json.dumps(inspect(args.book.read_text(encoding="utf-8-sig")), indent=2))
            return
        require(args.apply and target, "Use --apply with --output or --backup")
        patch = json.loads(args.apply.read_text(encoding="utf-8-sig"))
        apply(args.book, patch, target, in_place=args.backup is not None)
        print("Source update saved. Inspect the resulting workbook with source_check.py.")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
