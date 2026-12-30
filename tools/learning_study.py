"""Prepare an offline equal-time study, blind its checks and summarize paired scores."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
PLAN = "protocol.private.json"
ARMS = ("study_plan", "plain")
PHASES = ("immediate", "week")
BASELINES = ("new", "some", "experienced")
MIN_PUBLIC = 5


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(value, keys):
    require(type(value) is dict and value.keys() == set(keys), "Unexpected or missing fields.")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON field.")
    return result


def read(path):
    require(not path.is_symlink(), "Use regular files.")
    with path.open(encoding="utf-8-sig") as file:
        return json.load(file, object_pairs_hook=unique)


def create(path, data):
    with open(path, "x", encoding="utf-8", newline="\n",
              opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
        json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def stamp(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, allow_nan=False).encode()).hexdigest()


def whole(value, minimum=0):
    return type(value) is int and minimum <= value <= 10**7


def text(value):
    # Keep the original text for scoring. Unpaired surrogates cannot be written as UTF-8.
    return (type(value) is str and 0 < len(value.strip()) <= 5000
            and not re.search(r"[\ud800-\udfff]", value))


def protocol(demo):
    return dict(
        fictional=demo, seed="0" * 32 if demo else secrets.token_hex(16), model="Example model" if demo else "",
        build="Rehearsal" if demo else "", subject="Unit rates",
        instruction="Help me learn the goal below. Use 15 minutes including setup, practice and feedback.",
        immediateMinutes=20, checkMinutes=5, weekMinutes=5,
        rubric=["One point for both correct rates with units.", "One point for the correct choice."],
        tasks={
            "A": dict(goal="Compare two prices per item.",
                      immediate="Which costs less per pen, $6 for 3 or $12 for 4? Show both rates.",
                      week="Which costs less per pear, $8 for 4 or $9 for 3? Show both rates."),
            "B": dict(goal="Compare two speeds.",
                      immediate="Which is faster, 6 km in 2 hours or 8 km in 4? Show both rates.",
                      week="Which is faster, 4 km in 2 hours or 9 km in 3? Show both rates.")})


def validate_plan(plan, *, for_scoring=False):
    fields(plan, ("fictional", "seed", "model", "build", "subject", "instruction",
                  "immediateMinutes", "checkMinutes", "weekMinutes", "rubric", "tasks"))
    require(type(plan["fictional"]) is bool and text(plan["seed"])
            and re.fullmatch("[0-9a-f]{32}", plan["seed"]), "Invalid protocol header.")
    require(all(text(plan[k]) for k in ("model", "build", "subject", "instruction")),
            "Complete the model, build, subject and instruction before enrollment.")
    require(all(whole(plan[p + "Minutes"], 1) for p in PHASES), "Use positive whole minutes.")
    require(whole(plan["checkMinutes"], 1) and plan["checkMinutes"] < plan["immediateMinutes"],
            "Reserve a positive check interval inside the initial session.")
    if not for_scoring:
        # Match the three timer controls. Older studies retain their original scoring limits.
        stages = (plan["immediateMinutes"] - plan["checkMinutes"], plan["checkMinutes"], plan["weekMinutes"])
        require(max(stages) <= 1440, "Allow at most 1,440 minutes each for teaching, the check and the week check. "
                "Keep older assignments unchanged and use blind or report to score them.")
    rubric = plan["rubric"]
    require(type(rubric) is list and 1 <= len(rubric) <= 20 and all(map(text, rubric))
            and len(set(rubric)) == len(rubric), "Use one distinct criterion per point.")
    fields(plan["tasks"], "AB")
    prompts = set()
    for task in plan["tasks"].values():
        fields(task, ("goal", *PHASES))
        require(all(map(text, task.values())), "Fill both goals and all checks.")
        prompts.update(" ".join(task[p].casefold().split()) for p in PHASES)
    require(len(prompts) == 4, "Use four different check prompts.")


def order(plan, slot):
    # Shuffle complete blocks independently, then reuse the frozen order on reload.
    block, index = divmod(slot - 1, 4)
    orders = [(arm, task) for arm in ARMS for task in "AB"]
    arm, task = sorted(orders, key=lambda pair: stamp(plan["seed"], block, pair))[index]
    return [(arm, task), ("plain" if arm == "study_plan" else "study_plan", "B" if task == "A" else "A")]


def blank(phase):
    timing = (dict(teachingSeconds=None, firstAttemptSeconds=None, hints=None, errorsAfterFeedback=None, resumed=None)
              if phase == "immediate" else dict(gapHours=None, practiced=None))
    return dict(seconds=None, answer=None, helped=None, **timing)


def validate_check(phase, check):
    empty = blank(phase)
    fields(check, empty)
    if check["seconds"] is None:
        require(check == empty, "Leave every field null for a missing session.")
        return
    require(whole(check["seconds"], 1), "Record positive elapsed seconds.")
    if check["answer"] is None:
        require(check["helped"] is None, "Leave helped null when the check was not submitted.")
    else:
        require(text(check["answer"]) and type(check["helped"]) is bool,
                "Provide a redacted answer and mark whether the learner received help.")
    if phase == "immediate":
        taught = check["teachingSeconds"]
        require(whole(taught, 1) and taught <= check["seconds"] and
                (check["answer"] is None or taught < check["seconds"]), "Record teaching time before the check.")
        first = check["firstAttemptSeconds"]
        require(first is None or whole(first) and first <= taught, "Invalid first attempt time.")
        require(whole(check["hints"]), "Count practice hints, including zero.")
        require(check["errorsAfterFeedback"] is None or whole(check["errorsAfterFeedback"]),
                "Count errors after feedback or leave null if unobserved.")
        require(check["resumed"] is None or type(check["resumed"]) is bool, "Invalid resume flag.")
    else:
        require(whole(check["gapHours"], 1) and
                (check["practiced"] is None or type(check["practiced"]) is bool),
                "Record the actual gap in hours and intervening practice.")


def load(folder, *, for_scoring=False):
    plan = read(folder / PLAN)
    validate_plan(plan, for_scoring=for_scoring)
    people = {}
    for path in sorted(folder.glob("session-*.private.json")):
        match = re.fullmatch(r"session-([0-9]{6})\.private\.json", path.name)
        require(match and int(match[1]), "Unexpected session filename.")
        slot = int(match[1])
        person = read(path)
        fields(person, ("protocol", "consent", "publishAggregate", "baseline", "sessions"))
        require((folder / f"slot-{slot:06d}.reserved").is_file()
                and person["protocol"] == stamp(plan, slot),
                "Protocol changed or session renamed. Restore the original or start another study.")
        require(person["consent"] is True and type(person["publishAggregate"]) is bool,
                "Stop using withdrawn records. Check the consent flags.")
        require(person["baseline"] in BASELINES, "Unknown baseline.")
        sessions = person["sessions"]
        require(type(sessions) is list and len(sessions) == 2, "Keep both assigned sessions.")
        for index, (item, (arm, task)) in enumerate(zip(sessions, order(plan, slot)), 1):
            fields(item, ("planner", "task", "sameSetup", *PHASES))
            require((item["planner"], item["task"]) == (arm, task), "Restore the assigned order.")
            for phase in PHASES:
                try:
                    validate_check(phase, item[phase])
                except ValueError as exc:
                    # The filename has a checked six-digit format. Never echo an answer or a path.
                    raise ValueError(f"{path.name} · assignment {index} · {phase}. {exc}") from exc
            if item["immediate"]["seconds"] is None:
                require(item["sameSetup"] is None and item["week"]["seconds"] is None,
                        "A follow-up needs an earlier session.")
            else:
                require(type(item["sameSetup"]) is bool, "Confirm the assigned model and setup.")
        people[slot] = person
    return plan, people


def next_slot(folder):
    # A withdrawal deletes the session, not its number. A new person must never
    # receive a code already issued to a previous participant.
    used = [int(p.name[5:11]) for p in folder.glob("slot-*.reserved")
            if re.fullmatch(r"slot-[0-9]{6}\.reserved", p.name)]
    return max(used, default=0) + 1


def enroll(folder, plan, slot, baseline, consent):
    require(consent is True and baseline in BASELINES, "Ask permission before enrolling.")
    validate_plan(plan)
    require(whole(slot, 1) and slot <= 999999, "No enrollment numbers left in this study.")
    sessions = [dict(planner=arm, task=task, sameSetup=None, immediate=blank("immediate"), week=blank("week"))
                for arm, task in order(plan, slot)]
    if plan["fictional"]:
        for i, session in enumerate(sessions):
            price = session["task"] == "A"
            session["sameSetup"] = True
            session["immediate"].update(
                seconds=1220 if (slot, i) == (2, 1) else 1140, teachingSeconds=900, firstAttemptSeconds=110,
                hints=i, errorsAfterFeedback=0, helped=(slot, i) == (3, 0),
                answer="$2 and $3 per pen. First." if price else "3 and 2 km/h. First.")
            if (slot, i) != (4, 0):
                session["week"].update(
                    seconds=210, gapHours=168, practiced=False, helped=False,
                    answer="$2 and $3 per pear. First." if price else "2 and 3 km/h. First.")
    name = f"session-{slot:06d}.private.json"
    # Reserve exclusively before writing. Leave the empty marker even if a
    # session write is interrupted. It contains no observations or consent.
    with (folder / f"slot-{slot:06d}.reserved").open("xb"):
        pass
    create(folder / name, dict(protocol=stamp(plan, slot), consent=True, publishAggregate=False,
                               baseline=baseline, sessions=sessions))
    return name


def packet(plan, people, batch):
    # The per-study seed stays local. Rebuild labels after scoring to catch stale sheets.
    source = stamp(plan, [(slot, p["baseline"], p["sessions"]) for slot, p in people.items()], batch)
    key, items = {}, []
    for slot, person in people.items():
        for session in person["sessions"]:
            for phase in PHASES:
                check = session[phase]
                if check["helped"] is not False:
                    continue
                location = (slot, session["planner"], phase)
                token = stamp(source, location)[:24]
                key[token] = location
                items.append(dict(code=token, prompt=plan["tasks"][session["task"]][phase],
                                  answer=check["answer"], points=None))
    items.sort(key=lambda item: item["code"])
    return dict(fictional=plan["fictional"], batch=batch, rubric=plan["rubric"], items=items), key


def scores(plan, people, sheet):
    fields(sheet, ("fictional", "batch", "rubric", "items"))
    require(text(sheet["batch"]) and re.fullmatch("[0-9a-f]{32}", sheet["batch"]), "Invalid batch.")
    expected, key = packet(plan, people, sheet["batch"])
    require(type(sheet["items"]) is list, "Use the original scorer sheet.")
    result, ungraded = {}, []
    for item in sheet["items"]:
        fields(item, ("code", "prompt", "answer", "points"))
        points = item["points"]
        require(points == "skip" or whole(points) and points <= len(plan["rubric"]),
                "Give every answer an integer score within the rubric or use 'skip'.")
        require(text(item["code"]) and item["code"] in key, "Stale or unknown response.")
        result[key[item["code"]]] = None if points == "skip" else points
        ungraded.append(dict(item, points=None))
    require(type(sheet["fictional"]) is bool and dict(sheet, items=ungraded) == expected,
            "Changed or incomplete scorer sheet. Rebuild after edits.")
    return result


def report(plan, people, ratings, public):
    require(all(p["consent"] is True and type(p["publishAggregate"]) is bool for p in people.values()),
            "Stop using withdrawn records. Check the consent flags.")
    if public:
        require(not plan["fictional"], "Fictional rehearsals are for internal checks only.")
        people = {slot: p for slot, p in people.items() if p["publishAggregate"]}
        require(len(people) >= MIN_PUBLIC, "Too few permitted participants. Keep this report private.")
    n = len(people)
    require(n, "Enroll participants first.")

    def small(size):
        return 0 < size < MIN_PUBLIC

    def mean(values, divisor=1):
        found = [x for x in values if x is not None]
        return dict(n=len(found), mean=round(statistics.mean(found) / divisor, 2) if found else None)

    summary = dict(scope="public_draft" if public else "private", fictional=plan["fictional"],
                   participants=n, maxPoints=len(plan["rubric"]))
    parts = {level: {key for key, person in people.items() if person["baseline"] == level}
             for level in BASELINES}
    parts = {level: slots for level, slots in parts.items() if slots}
    teach_limit = (plan["immediateMinutes"] - plan["checkMinutes"]) * 60
    check_limit = plan["checkMinutes"] * 60

    def outside_allocation(session):
        taught = session["teachingSeconds"]
        return taught > teach_limit or session["seconds"] - taught > check_limit

    immediate = {}
    for phase in PHASES:
        limit = plan[phase + "Minutes"]
        result = summary[phase] = dict(limitMinutes=limit)
        if phase == "immediate":
            result["checkLimitMinutes"] = plan["checkMinutes"]
        paired = {}
        for arm in ARMS:
            rows = [(slot, s) for slot, p in people.items() for s in p["sessions"] if s["planner"] == arm]
            checks = [s[phase] for _, s in rows]
            started = [c for c in checks if c["seconds"] is not None]
            # Never combine exclusion counts or component times in a public draft.
            if not public:
                metrics = result[arm] = dict(
                    missing=n - len(started), incomplete=sum(c["answer"] is None for c in started),
                    assisted=sum(c["helped"] is True for c in checks),
                    overTime=sum(c["seconds"] > 60 * limit for c in started),
                    minutes=mean([c["seconds"] for c in started], 60))
                if phase == "immediate":
                    metrics.update(
                        teachingOver=sum(c["teachingSeconds"] > teach_limit for c in started),
                        checkOver=sum(c["seconds"] - c["teachingSeconds"] > check_limit for c in started),
                        teachingMinutes=mean([c["teachingSeconds"] for c in started], 60),
                        checkMinutes=mean([c["seconds"] - c["teachingSeconds"] for c in started
                                           if c["seconds"] > c["teachingSeconds"]], 60),
                        differentSetup=sum(s["sameSetup"] is False for _, s in rows),
                        firstAttemptMinutes=mean([c["firstAttemptSeconds"] for c in started], 60),
                        practiceHints=mean([c["hints"] for c in started]),
                        errorsAfterFeedback=mean([c["errorsAfterFeedback"] for c in started]),
                        resumedFraction=mean([c["resumed"] for c in started]))
                else:
                    metrics.update(gapHours=mean([c["gapHours"] for c in started]),
                                   outsideWindow=sum(not 144 <= c["gapHours"] <= 192 for c in started),
                                   practiced=sum(c["practiced"] is True for c in started),
                                   practiceUnknown=sum(c["practiced"] is None for c in started))
            unaided, eligible = [], {}
            for slot, session in rows:
                check = session[phase]
                if check["helped"] is not False:
                    continue
                points = ratings[slot, arm, phase]
                unaided.append(points)
                if (points is None or not session["sameSetup"] or check["seconds"] > 60 * limit
                        or outside_allocation(session["immediate"])):
                    continue
                if phase == "week" and (not 144 <= check["gapHours"] <= 192 or check["practiced"] is not False):
                    continue
                eligible[slot] = points
            if not public:
                metrics["unscored"] = unaided.count(None)
                metrics.update(allUnaidedPoints=mean(unaided), eligiblePoints=mean(eligible.values()))
            paired[arm] = eligible
        def comparison(slots):
            values = {arm: [paired[arm][slot] for slot in slots] for arm in ARMS}
            values["studyMinusPlain"] = [
                paired["study_plan"][slot] - paired["plain"][slot] for slot in slots]
            stats = {key: mean(scores) for key, scores in values.items()}
            if public:
                # A rare middle score or tie can leak even when each endpoint is common.
                cells = Counter((paired["study_plan"][i], paired["plain"][i]) for i in slots)
                hide_size = small(len(slots)) or small(n - len(slots))
                if phase == "week":
                    previous = immediate["study_plan"].keys() & immediate["plain"].keys()
                    # Do not let subtraction isolate a small change in coverage.
                    hide_size |= any(small(len(group)) for group in
                                     (slots - previous, previous - slots, slots & previous))
                if hide_size or any(small(size) for size in cells.values()):
                    for metric in stats.values():
                        metric["mean"] = None
                        if hide_size:
                            metric["n"] = None
            return stats

        common = paired["study_plan"].keys() & paired["plain"].keys()
        result["paired"] = comparison(common)
        if not public and len(parts) > 1 and all(len(common & group) >= MIN_PUBLIC for group in parts.values()):
            result["byBaseline"] = {level: comparison(common & group) for level, group in parts.items()}
        if phase == "immediate":
            immediate = paired
        elif not public:
            both = common & immediate["study_plan"].keys() & immediate["plain"].keys()
            result["weekMinusImmediate"] = {
                arm: mean([paired[arm][slot] - immediate[arm][slot] for slot in both]) for arm in ARMS}
    return summary


def outside(path):
    path = path.expanduser().resolve()
    require(path != ROOT and ROOT not in path.parents, "Keep study files outside this checkout.")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "enroll", "validate", "blind", "report"):
        cmd = commands.add_parser(name)
        cmd.add_argument("folder", type=Path)
        if name == "init":
            cmd.add_argument("--demo", action="store_true", help="Generate four fictional participants.")
        if name == "enroll":
            cmd.add_argument("--consented", required=True, action="store_true",
                             help="Participant explicitly agreed to take part and allow blind scoring.")
            cmd.add_argument("--baseline", required=True, choices=BASELINES)
        if name in ("blind", "report"):
            cmd.add_argument("sheet", type=Path, help="Private scorer file ending in .private.json")
        if name == "report":
            cmd.add_argument("--scope", choices=("internal", "public"), required=True)
    args = parser.parse_args(argv)
    try:
        folder = outside(args.folder)
        if args.command == "init":
            folder.mkdir(mode=0o700)
            plan = protocol(args.demo)
            create(folder / PLAN, plan)
            if args.demo:
                for slot in range(1, 5):
                    enroll(folder, plan, slot, "new", True)
            print("Fictional rehearsal ready." if args.demo else "Complete the private protocol before enrollment.")
            return
        plan, people = load(folder, for_scoring=args.command in ("blind", "report"))
        if args.command == "validate":
            print("Protocol and session records are valid.")
            return
        if args.command == "enroll":
            require(not plan["fictional"], "Never enroll real participants in a rehearsal.")
            print(enroll(folder, plan, next_slot(folder), args.baseline, args.consented))
            return
        sheet = outside(args.sheet)
        require(sheet.name.endswith(".private.json") and not sheet.name.startswith("session-"),
                "Use a separate scorer file ending in .private.json.")
        if args.command == "blind":
            data, _ = packet(plan, people, secrets.token_hex(16))
            create(sheet, data)
            print("Private sheet created. Check every answer for identifying details before sharing.")
        else:
            ratings = scores(plan, people, read(sheet))
            print(json.dumps(report(plan, people, ratings, args.scope == "public"), indent=2))
    except FileExistsError:
        parser.error("Use a new folder or scorer filename. Existing files are preserved.")
    except OSError:
        parser.error("Could not read or write the private study files.")
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        parser.error("Invalid UTF-8 JSON in a private file.")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
