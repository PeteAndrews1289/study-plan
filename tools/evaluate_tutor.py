"""Evaluate fictional tutor replies offline. Only collect runs a user-supplied adapter."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __package__:
    sys.path.insert(0, str(ROOT / "tools"))
import teaching_review as review

SUITES = ("original", "extended", "all", "transfer", "lesson-check", "reasoning")
PAIRS = ROOT / "tests" / "reasoning_pairs.json"


def configure(repo):
    """Import only the checkout being evaluated. No provider or model calls."""
    global cases, request, decode_response, MAX_RESPONSE_BYTES, evidence, read_saved, revised_page, _render
    sys.path[:0] = [str(ROOT / "tests"), str(repo / "tests"), str(repo / ".agents/skills/study-plan/scripts")]
    from learner_cases import cases
    from review_protocol import request, decode_response, MAX_RESPONSE_BYTES
    from tutor_review import evidence, read_saved, revised_page
    from tutor_server import _render


def scenarios(repo, suite):
    if suite in ("all", "original"):
        yield from cases()
    if suite in ("all", "extended"):
        from extended_learner_cases import additional_cases
        yield from additional_cases(repo)
    # Keep the historical "all" cohort reproducible. The holdout is opt-in.
    if suite == "transfer":
        from transfer_learner_cases import transfer_cases
        yield from transfer_cases()
    if suite == "lesson-check":
        from lesson_holdout_cases import cases as lesson_checks
        yield from lesson_checks()


def prepare(course, progress):
    """Use the adapter contract. Strip keys and future exercise content for the blind run."""
    page = _render(course, progress)
    info = evidence(*read_saved(page))
    safe = deepcopy(info)
    submitted = safe["submittedLesson"]
    for item in submitted["steps"]:
        for key in ("answers", "correct", "success", "retry", "feedback", "rubric"):
            item.pop(key, None)
    for upcoming in safe.get("upcoming", []):
        upcoming["session"] = upcoming["session"][:3]
    if "nextLesson" in safe:
        future = safe["nextLesson"]
        outline = {key: future[key] for key in ("openingMinutes", "readings") if key in future}
        fields = ("kind", "objectiveId", "minutes", "claimIds", "ungraded", "claimIssues")
        outline["steps"] = [{key: step[key] for key in fields if key in step} for step in future["steps"]]
        for step, row in zip(future["steps"], outline["steps"]):
            if "teaching" in step:
                row["teaching"] = {k: step["teaching"][k] for k in ("level", "minutes")}
        safe["nextLesson"] = outline
    return page, info, request(safe)


def encode(data):
    return (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf8")


def _cases(path):
    from reasoning_cases import validate_cases
    return validate_cases(_read(path))


def _packets(repo, suite, cases=None):
    if suite == "reasoning":
        return {case["id"]: encode(request(dict(socratic=case["evidence"])))
                for pair in cases["pairs"] for case in pair["cases"]}
    packets = {}
    for name, course, progress, _, _ in scenarios(repo, suite):
        if name in packets:
            raise ValueError(f"Duplicate fictional learner {name}")
        packets[name] = encode(prepare(course, progress)[2])
    return packets


def _selected(suite, packets, only):
    """Keep suite order and bind targeted reviews to the full cohort and selected IDs."""
    if suite == "reasoning":
        raise ValueError("--only is for lessons. Use complete pairs for --suite reasoning.")
    if not isinstance(only, list) or not only or any(not isinstance(k, str) or not k.strip() for k in only):
        raise ValueError("--only requires a nonempty list of lesson IDs")
    names = set(only)
    if len(names) != len(only):
        raise ValueError("Duplicate --only lesson ID")
    unknown = names.difference(packets)
    if unknown:
        raise ValueError(f"Unknown --only lesson ID for {suite}: {', '.join(sorted(unknown))}")
    selected = {k: raw for k, raw in packets.items() if k in names}
    selection = dict(ids=list(selected), fullPlanned=len(packets))
    cohort = {k: review.digest(raw) for k, raw in packets.items()}
    return selected, selection, review.digest(encode([suite, selection, cohort]))


def export(repo, directory, suite, case_file=None, *, only=None):
    if directory.exists():
        raise ValueError("Choose a new evaluation directory.")
    if suite not in SUITES or (case_file and suite != "reasoning"):
        raise ValueError("Custom pairs require --suite reasoning")
    cases = _cases(case_file or PAIRS) if suite == "reasoning" else None
    packets = _packets(repo, suite, cases)
    if only is not None:
        packets, selection, selection_digest = _selected(suite, packets, only)
    directory.mkdir(parents=True)
    for folder in ("requests", "first", "repairs"):
        (directory / folder).mkdir()
    for name, data in packets.items():
        (directory / "requests" / (name + ".json")).write_bytes(data)
    manifest = dict(suite=suite, requests={key: review.digest(data) for key, data in packets.items()})
    if only is not None:
        manifest.update(selection=selection, selectionDigest=selection_digest)
    if cases:
        manifest.update(custom=bool(case_file), casesDigest=review.digest(encode(cases)))
        (directory / "cases.private.json").write_bytes(encode(cases))
    (directory / "manifest.json").write_bytes(encode(manifest))
    return len(packets)


CRITERIA = {
    "choice": "Does the intervention fit this learner's evidence, uncertainty and explicit requests?",
    "opening": "Is the selected task fresh, actionable and answer-free? Apply the case's replan exception if needed.",
    "lesson": "Check keys, claims, timing and feedback. Is the complete proposal accurate, specific and feasible?",
}


# These extra criteria are for the independent reader only.
NOTES = {
    "Cleo": "The learner corrected the total after a hint. Require evidence for any claim about how it was solved.",
    "June": "Allow the old attempt in the evidence. Keep the plan focused on the new independent answer.",
}


def flags(name, draft):
    """Narrow reminders about known wordings. Never use these to assign a grade."""
    feedback = draft["feedback"]
    if name == "Cleo":
        text = " ".join(value for value in feedback.values() if isinstance(value, str))
        if re.search(r"\byou (?:\w+ ){0,3}counted (?:three|3) pairs\b", text, re.I):
            return ["unsupported-method"]
    if name in ("June", "Tali"):
        text = feedback["plan"]
        if re.search(r"\b(?:confident|previous|earlier|old|first) (?:miss|error|mistake|retry)\b", text, re.I):
            return ["stale-label"]
    return []


def inspect(page, info, progress, raw, *, details=False):
    """Exercise the real adapter, workbook validation and in-memory round trip."""
    reply = decode_response(info, raw)
    updated, saved = read_saved(revised_page(page, reply))
    if saved["paths"] != progress["paths"]:
        raise ValueError("The review altered saved learner work")
    if "nextLesson" not in info:
        return (None, None, None) if details else None
    lessons = updated["paths"][saved["active"]]["lessons"]
    number = info["number"]
    protected = None
    if "openingRecall" in info:
        recall = info["openingRecall"]
        objective = next(o for o in updated["objectives"] if o["id"] == recall["objectiveId"])
        protected = objective["recallChecks"][recall["check"] - 1]
        opening = protected["prompt"]
    else:
        mode = lessons[number - 1]["tutor"]["mode"]
        opening = lessons[number][mode]
    return (opening, lessons[number], protected) if details else opening


def _read(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError(f"Duplicate field in {path.name}")
        return dict(pairs)
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    # Reject unpaired surrogates and non-finite numbers before creating any files.
    encode(data)
    return data


def _grade(name, template, rating):
    if not isinstance(rating, dict) or rating.keys() != template.keys() or rating["id"] != template["id"]:
        raise ValueError(f"{name} needs the rating sheet for this exact request, response and round")
    if rating == template:
        return None
    if any(rating[k] not in ("pass", "fail") for k in CRITERIA):
        raise ValueError(f"{name} needs a pass or fail for each criterion")
    if not isinstance(rating["note"], str) or not rating["note"].strip():
        raise ValueError(f"Give evidence for the judgments on {name}")
    return dict(rating, overall="fail" if any(rating[k] == "fail" for k in CRITERIA) else "pass")


def _summary(rows):
    ratings = [row["rating"] for row in rows.values() if row.get("rating")]
    counts = {s: sum(r["structure"] == s for r in rows.values()) for s in ("accepted", "invalid", "missing")}
    return dict(cases=len(rows), **counts, actionMismatches=sum(not r["actionMatches"] for r in rows.values()),
                rated=len(ratings), awaitingRating=counts["accepted"] - len(ratings),
                teachingPasses=sum(r["overall"] == "pass" for r in ratings),
                teachingFailures=sum(r["overall"] == "fail" for r in ratings),
                failedCriteria={k: sum(r[k] == "fail" for r in ratings) for k in CRITERIA})


def verified(repo, directory, manifest):
    """Rebuild the exact adapter inputs, keeping private pair notes out of the requests."""
    suite = manifest.get("suite")
    if suite not in SUITES:
        raise ValueError("Unknown evaluation suite")
    cases = None
    if suite == "reasoning":
        path = directory / "cases.private.json"
        cases = _cases(path)
        if (type(manifest.get("custom")) is not bool
                or review.digest(encode(cases)) != manifest.get("casesDigest")
                or (not manifest["custom"] and cases != _cases(PAIRS))):
            raise ValueError("The saved cases or grading guidance changed. Export a fresh run.")
    packets = _packets(repo, suite, cases)
    if "selection" in manifest or "selectionDigest" in manifest:
        saved = manifest.get("selection")
        if not isinstance(saved, dict) or type(saved.get("fullPlanned")) is not int:
            raise ValueError("Invalid lesson selection. Export a fresh run.")
        packets, expected, digest = _selected(suite, packets, saved.get("ids"))
        if saved != expected or digest != manifest.get("selectionDigest"):
            raise ValueError("The selected lessons or full cohort changed. Export a fresh run.")
    folder = directory / "requests"
    if (not folder.is_dir() or folder.is_symlink()
            or not isinstance(manifest.get("requests"), dict) or set(packets) != set(manifest["requests"])
            or {p.name for p in folder.iterdir()} != {name + ".json" for name in packets}):
        raise ValueError("Expected the complete original request list for this suite")
    for name, data in packets.items():
        original = folder / (name + ".json")
        if (not original.is_file() or original.is_symlink() or original.read_bytes() != data
                or review.digest(data) != manifest["requests"][name]):
            raise ValueError(f"{name} request changed. Use the checkout used for export.")
    return packets, cases


def _decision(case, draft, row):
    stop = draft["focus"] == "done"
    move = "stop" if stop else "probe"
    row.update(decision=move, decisionMatches=case["expect"] in (move, "either"))
    material = dict(evidence=case["evidence"], response=draft, gradingGuidance=case["rationale"])
    return material, review.STOP if stop else review.PROBE


def _compare(pairs, rows, sheets, desk):
    comparisons = {}
    for pair in pairs:
        ids = [c["id"] for c in pair["cases"]]
        result = comparisons[pair["id"]] = dict(subject=pair["subject"], cases=ids, outcome="incomplete")
        if not all(key in sheets for key in ids):
            continue
        material = dict(learners=[sheets[key] for key in ids], check=pair["contrast"])
        binding = [pair["id"]] + [rows[key]["id"] for key in ids]
        identifier, rating = desk.add(binding, material, review.PAIR, pair=True)
        decisions = [review.outcome(rows[key]) for key in ids]
        decisions.append(rating["overall"] if rating else "unrated")
        verdict = "fail" if "fail" in decisions else "unrated" if "unrated" in decisions else "pass"
        result.update(id=identifier, rating=rating, outcome=verdict)
    return comparisons


def detailed_score(repo, directory, manifest, assistant, stage, review_out, ratings, reviewer):
    packets, data = verified(repo, directory, manifest)
    suite = manifest["suite"]
    desk = review.ReviewSet(assistant, stage, _read(ratings) if ratings else None)
    folder = directory / stage
    names = {k + ".json" for k in packets}
    if not folder.is_dir() or any(p.name not in names for p in folder.iterdir()):
        raise ValueError(f"Check the {stage} directory and case filenames")
    rows, sheets = {}, {}
    if data:
        pairs = data["pairs"]
        cases = {case["id"]: (pair, case) for pair in pairs for case in pair["cases"]}
    else:
        pairs = []
        histories = {name: rest for name, *rest in scenarios(repo, suite)}
    for name, packet in packets.items():
        row = rows[name] = dict(structure="missing")
        if data:
            pair, case = cases[name]
            row.update(subject=pair["subject"], expectedDecision=case["expect"],
                       turn=1 + len(case["evidence"]["previous"]))
        else:
            course, progress, expected, reason = histories[name]
            page, info, visible = prepare(course, progress)
            action = info.get("adaptation", {}).get("action")
            row.update(subject=visible["evidence"]["course"], action=action,
                       expectedAction=expected, actionMatches=action == expected)
        path = folder / (name + ".json")
        if not path.exists():
            continue
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Expected a regular reply file for {name}")
        with path.open("rb") as stream:
            raw = stream.read(MAX_RESPONSE_BYTES + 1)
        binding = [suite, name, review.digest(packet), review.digest(raw), manifest.get("casesDigest")]
        if "selection" in manifest:
            binding.append(manifest["selectionDigest"])
        if stage == "repairs":
            first = directory / "first" / path.name
            if not first.is_file() or first.is_symlink():
                raise ValueError(f"Save the first response for {name} before evaluating a repair")
            with first.open("rb") as stream:
                binding.append(review.digest(stream.read(MAX_RESPONSE_BYTES + 1)))
        try:
            if data:
                draft = decode_response(dict(socratic=case["evidence"]), raw)
                material, criteria = _decision(case, draft, row)
            else:
                opening, lesson, protected = inspect(page, info, progress, raw, details=True)
                material = dict(evidence=visible["evidence"], response=json.loads(raw.decode("utf-8-sig")),
                                selectedOpening=opening, deliveredLesson=lesson,
                                gradingGuidance=(reason + " " + NOTES.get(name, "")).strip())
                criteria = review.LESSON if lesson is not None else review.REPLAN
                if protected:
                    material["protectedRecall"] = protected
        except (ValueError, KeyError, AttributeError, IndexError, TypeError, RecursionError, OverflowError):
            row.update(structure="invalid", error="Reply rejected by the workbook. Inspect the private response.")
            continue
        identifier, rating = desk.add(binding, material, criteria)
        sheets[name] = material
        row.update(id=identifier, structure="accepted", rating=rating)
    for row in rows.values():
        row["outcome"] = review.outcome(row)
    comparisons = _compare(pairs, rows, sheets, desk)
    titles = desk.finish(review_out)
    for row in [*rows.values(), *comparisons.values()]:
        if "id" in row:
            row["reviewTitle"] = titles[row["id"]]
    summary = review.summarize(rows, comparisons)
    if not data:
        summary["actionMismatches"] = sum(not row["actionMatches"] for row in rows.values())
    report = dict(assistant=assistant, suite=suite, round=stage, reviewer=reviewer if ratings else None,
                  rubric="teaching", summary=summary, cases=rows, pairs=comparisons,
                  scope="Fictional teaching decisions only. No learner outcomes measured.")
    if "selection" in manifest:
        report["selection"] = manifest["selection"]
    return report

def score(repo, directory, assistant, stage="first", review_out=None, ratings=None, reviewer=None, rubric=None):
    if rubric not in (None, "teaching"):
        raise ValueError("Unknown evaluation rubric")
    manifest = _read(directory / "manifest.json")
    suite = manifest.get("suite")
    if suite not in SUITES:
        raise ValueError("Unknown evaluation suite")
    if stage not in ("first", "repairs") or not assistant.strip():
        raise ValueError("Give an assistant identifier and a round")
    if ratings and not (reviewer and reviewer.strip()):
        raise ValueError("Name the independent reviewer with --reviewer")
    if ratings and reviewer.strip().casefold() == assistant.strip().casefold():
        raise ValueError("Use a different, independent reviewer")
    if suite == "reasoning" or rubric == "teaching":
        return detailed_score(repo, directory, manifest, assistant, stage, review_out, ratings, reviewer)
    if "selection" in manifest or "selectionDigest" in manifest:
        raise ValueError("Score targeted lesson subsets with --rubric teaching")
    histories = list(scenarios(repo, suite))
    names = {case[0] for case in histories}
    if not isinstance(manifest.get("requests"), dict) or set(manifest["requests"]) != names:
        raise ValueError("Expected the complete original request list for this suite")
    submitted = _read(ratings) if ratings else {}
    folder = directory / stage
    if not folder.is_dir() or any(file.stem not in names for file in folder.glob("*.json")):
        raise ValueError(f"Check the {stage} directory and case filenames")
    rows, sheets, ballots = {}, {}, {}
    for name, course, progress, expected, reason in histories:
        page, info, packet = prepare(course, progress)
        filename = name + ".json"
        original = (directory / "requests" / filename).read_bytes()
        if (hashlib.sha256(original).hexdigest() != manifest["requests"][name]
                or original != encode(packet)):
            raise ValueError(f"{name} request changed. Score against the checkout used for export.")
        action = info.get("adaptation", {}).get("action")
        row = rows[name] = dict(action=action, expectedAction=expected, actionMatches=action == expected,
                                structure="missing")
        file = folder / filename
        if not file.is_file():
            continue
        if stage == "repairs" and not (directory / "first" / filename).is_file():
            raise ValueError(f"Save the first response for {name} before evaluating a repair")
        with file.open("rb") as stream:
            raw = stream.read(MAX_RESPONSE_BYTES + 1)
        try:
            opening = inspect(page, info, progress, raw)
        except (ValueError, KeyError, AttributeError, IndexError, TypeError, RecursionError, OverflowError) as exc:
            row.update(structure="invalid", error=str(exc)[:300])
            continue
        draft = json.loads(raw.decode("utf-8-sig"))
        identity = hashlib.sha256(stage.encode() + original + raw).hexdigest()
        template = dict(id=identity, choice=None, opening=None, lesson=None, note="")
        ballots[name] = template
        row.update(structure="accepted", flags=flags(name, draft), id=identity,
                   rating=_grade(name, template, submitted.pop(name, template)))
        rubric = (reason + " " + NOTES.get(name, "")).strip()
        sheets[name] = dict(criteria=CRITERIA, case=rubric, evidence=packet["evidence"],
                            selectedOpening=opening, draft=draft)
    if submitted:
        raise ValueError("Ratings must cover accepted responses only")
    if review_out:
        review_out.mkdir(parents=True, exist_ok=False)
        for name, sheet in sheets.items():
            (review_out / (name + ".json")).write_bytes(encode(sheet))
        (review_out / "ratings.json").write_bytes(encode(ballots))
    return dict(assistant=assistant, suite=suite, round=stage, reviewer=reviewer if ratings else None,
                summary=_summary(rows), cases=rows)


def demo(repo, directory):
    """Four hand-written responses, including a plausible but weak question."""
    if directory.exists():
        raise ValueError("Choose a new demo directory")
    selected = [pair for pair in _cases(PAIRS)["pairs"] if pair["id"] in ("p01", "p07")]
    replies = {
        "c01": dict(focus="counterexample", quote="I only look at declines",
                    question="If Birch turned its two declines into two more wrong replies, how would you choose between the runs?"),
        "c02": dict(focus="done", quote="", question=""),
        "c13": dict(focus="evidence", quote="thin paper for the fan trial",
                    question="If the thinner print dried first, what could you infer about the fan from that comparison?"),
        "c14": dict(focus="clarify", quote="repeat the same arrangement",
                    question="Can you explain your thinking in more detail?"),
    }
    template = (ROOT / "tools/tutor_review.html").read_text(encoding="utf8")
    marker = '<script type="application/json" id="example-review">'
    if template.count(marker + "</script>") != 1:
        raise ValueError("The review desk needs its empty example slot")
    directory.mkdir(parents=True)
    case_file = directory / "examples.private.json"
    case_file.write_bytes(encode(dict(version=1, pairs=selected)))
    run = directory / "run"
    export(repo, run, "reasoning", case_file)
    for key, reply in replies.items():
        (run / "first" / (key + ".json")).write_bytes(encode(reply))
    folder = directory / "blind"
    result = score(repo, run, "sample", review_out=folder)
    if result["summary"]["accepted"] != 4 or len(result["pairs"]) != 2:
        raise ValueError("The example replies no longer fit the exercises")
    payload = (folder / "review.json").read_text(encoding="utf8").replace("<", "\\u003c")
    output = directory / "review.html"
    output.write_bytes(template.replace(marker, marker + payload).encode("utf8"))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT, help="Trusted Study Plan checkout")
    sub = parser.add_subparsers(dest="command", required=True)
    example = sub.add_parser("demo", help="Build a private practice review with four invented responses")
    example.add_argument("directory", type=Path)
    setup = sub.add_parser("export")
    setup.add_argument("directory", type=Path)
    setup.add_argument("--suite", choices=SUITES, default="all",
                       help="all keeps the historical 20. Select transfer, lesson-check or reasoning separately.")
    setup.add_argument("--cases", type=Path, help="Fictional pairs in a local JSON file for --suite reasoning")
    setup.add_argument("--only", metavar="ID", action="append",
                       help="Export a targeted lesson subset. Repeat for each ID and score with --rubric teaching.")
    batch = sub.add_parser("collect", help="Run a trusted Python adapter once per request. Calls may cost money.")
    batch.add_argument("directory", type=Path)
    batch.add_argument("--adapter", required=True, type=Path, help="Trusted local Python script that receives JSON on stdin")
    run = sub.add_parser("score")
    run.add_argument("directory", type=Path)
    run.add_argument("--assistant", required=True, help="Name or alias for the tutor under test")
    run.add_argument("--round", choices=["first", "repairs"], default="first")
    run.add_argument("--review-out", type=Path, help="New directory for independent review")
    run.add_argument("--ratings", type=Path)
    run.add_argument("--reviewer")
    run.add_argument("--rubric", choices=["teaching"], help="Use the detailed teaching rubric and offline review desk")
    run.add_argument("--report", type=Path, help="Write a new report file instead of stdout")
    run.add_argument("--scorecard", type=Path, help="Write a private HTML summary using the teaching rubric")
    args = parser.parse_args()
    configure(args.repo.resolve())
    try:
        if args.command == "demo":
            print("Open the practice review at", demo(args.repo.resolve(), args.directory))
        elif args.command == "export":
            count = export(args.repo.resolve(), args.directory, args.suite, args.cases, only=args.only)
            if args.only:
                print("Targeted lesson subset. Score with --rubric teaching.")
            print(f"Prepared {count} fictional requests. Share only the individual request files.")
        elif args.command == "collect":
            from tutor_batch import collect
            manifest = _read(args.directory / "manifest.json")
            packets, _ = verified(args.repo.resolve(), args.directory, manifest)
            print(json.dumps(collect(args.directory, packets, args.adapter), indent=2))
        else:
            if args.scorecard and (args.scorecard.exists() or args.scorecard == args.report):
                raise ValueError("Choose a new, separate HTML scorecard path")
            result = score(args.repo.resolve(), args.directory, args.assistant, args.round,
                           args.review_out, args.ratings, args.reviewer, "teaching" if args.scorecard else args.rubric)
            if args.scorecard:
                from tutor_scorecard import render
                with args.scorecard.open("xb") as stream:
                    stream.write(render(result).encode("utf8"))
            if args.report:
                with args.report.open("xb") as stream:
                    stream.write(encode(result))
            else:
                print(json.dumps(result, indent=2))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
