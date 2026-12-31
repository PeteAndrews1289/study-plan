"""Export identical fictional lesson batches and replay the actual visible decisions offline."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import evaluate_tutor as ev

ROOT = Path(__file__).resolve().parents[1]
BATCHES = (
    ("Vale", "Tess", "Wren", "Ada"),
    ("Reed", "Noor", "Zuri", "Eli"),
    ("Fenn", "Luca", "Beau", "Nia"),
    ("Orla", "Mina", "Ines", "Jori"),
    ("Ben", "Vela", "Hana", "Gus"),
    ("Cleo", "Edda", "June", "Luz"),
    ("Drew", "Bram", "Ivo", "Fay"),
    ("Kai", "Sela", "Tali", "Mo"),
    ("Pavi", "Kito", "Omar", "Quinn"),
    ("Mira", "Linn", "Nell", "Dara"),
    ("Oren", "Rumi", "Remy", "Sai"),
)


def histories():
    ev.configure(ROOT)
    from reliability_cases import cases
    rows = list(cases())
    for suite in ("all", "transfer", "lesson-check"):
        rows.extend(ev.scenarios(ROOT, suite))
    result = {r[0]: r[1:] for r in rows}
    if sorted(r[0] for r in rows) != sorted(n for group in BATCHES for n in group):
        raise ValueError("Every planned history must appear exactly once")
    return result


def compact(shape):
    """Restrict authoring to ordinary text tasks. Decode against the full local schema."""
    if "enum" in shape:
        options = shape["enum"]
        return options[0] if len(options) == 1 else {"oneOf": options}
    if "anyOf" in shape:
        options = shape["anyOf"]
        if "kind" in options[0].get("properties", {}):
            omit = {"visual", "coach", "teaches", "teaching", "caseUpdate", "learning",
                    "documents", "reveal", "rehearsal", "visualOption", "topic"}
            options = [s for s in options if not omit.intersection(s["properties"])]
        return {"oneOf": [compact(s) for s in options]}
    if shape["type"] == "object":
        return {k: compact(v) for k, v in shape["properties"].items()}
    if shape["type"] == "array":
        return [compact(shape["items"])]
    return "<" + shape["type"] + ">"


def export(group, rows):
    """Share identical paragraphs across the four requests. Keep conditional rules scoped."""
    paragraphs = {}
    packets = []
    for name in group:
        c, p, _, _ = rows[name]
        _, _, packet = ev.prepare(c, p)
        for section in packet["instructions"].strip().split("\n\n"):
            if section.strip():
                paragraphs.setdefault(section, []).append(name)
        packets.append(dict(id=name, evidence=packet["evidence"], shape=compact(packet["responseSchema"])))
    parts = ["Independent fictional workbook reviews. Use only this text. No tools, files or browsing.",
             "Apply the tutor instructions separately to each learner. Do not transfer facts between learners.",
             "Each heading in brackets scopes only the following paragraph. ALL applies to everyone.",
             "The four response shapes use <string> and <integer> for typed fields. Use exact literals otherwise.",
             "Arrays show the item type. For oneOf choose a single listed value or object. Never output oneOf.",
             "Use only the listed plain step formats. Keep lesson text compact but complete. Use the learner's language.",
             "Return one JSON object keyed by the four IDs, each value the requested full response. No markdown."]
    for section, names in paragraphs.items():
        label = "ALL" if set(names) == set(group) else ", ".join(dict.fromkeys(names))
        parts.append("[" + label + "]\n" + section)
    parts.append(json.dumps(packets, ensure_ascii=False, separators=(",", ":")))
    parts.append("Return only the JSON object with keys " + ", ".join(group) + ".")
    return "\n\n".join(parts)


def replay(name, rows, reply):
    course, progress, _, _ = rows[name]
    page, info, _ = ev.prepare(course, progress)
    raw = json.dumps(reply, ensure_ascii=False, allow_nan=False)
    response = ev.decode_response(info, raw)
    result, saved = ev.read_saved(ev.revised_page(page, deepcopy(response)))
    if saved["paths"] != progress["paths"]:
        raise ValueError("Saved progress changed")
    lessons = result["paths"][saved["active"]]["lessons"]
    n = info["number"]
    tutor = lessons[n - 1]["tutor"]
    move = tutor.get("feedbackMove", {})
    decision = dict(action=move.get("action"), reason=move.get("reason"), tutor=tutor)
    if "nextLesson" in info:
        opening, lesson, _ = ev.inspect(page, info, progress, raw, details=True)
        # Learners see the title and activity before starting. A correct opening
        # alone cannot tell a reviewer whether that preview spoiled the exercise.
        groups = result["paths"][saved["active"]]["groups"]
        row = [entry for group in groups for entry in group["sessions"]][n]
        decision.update(proposedMode=response["mode"], opening=opening, lesson=lesson,
                        preview=dict(title=row[3], activity=row[4], check=row[5]),
                        restored=opening != response["next"]["lesson"][tutor["mode"]])
    return decision


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate response key")
    return data


def review_record(name, rows, decision):
    """Include the evidence for the reader, hiding both unused opening alternatives."""
    course, progress, _, criterion = rows[name]
    _, _, packet = ev.prepare(course, progress)
    outcome = dict(decision)
    if "lesson" in outcome:
        outcome["lesson"] = {k: v for k, v in outcome["lesson"].items() if k not in ("review", "advance")}
    return dict(criterion=criterion, evidence=packet["evidence"], outcome=outcome)


def run_trial(description, batches, build_histories):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("batch", type=int, choices=range(1, len(batches) + 1))
    parser.add_argument("--reply", type=Path)
    parser.add_argument("--details", action="store_true",
                        help="Show the evidence, grading criterion and delivered work in JSON for local review.")
    args = parser.parse_args()
    if args.details and not args.reply:
        parser.error("--details requires --reply. Never send the grading guide to the tutor.")
    rows = build_histories()
    group = batches[args.batch - 1]
    if not args.reply:
        print(export(group, rows))
        return
    replies = json.loads(args.reply.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(replies, dict) or set(replies) - set(group):
        parser.error("Unexpected batch IDs")
    results = {}
    failed = False
    for name in group:
        if name not in replies:
            failed = True
            results[name] = {"error": "missing"}
            continue
        try:
            decision = replay(name, rows, replies[name])
        except (TypeError, KeyError, ValueError, IndexError) as error:
            failed = True
            results[name] = {"error": "invalid " + str(error)}
            continue
        results[name] = review_record(name, rows, decision) if args.details else decision
    if args.details:
        print(json.dumps(results, ensure_ascii=False, allow_nan=False, indent=2))
    else:
        for name, result in results.items():
            if "error" in result:
                print(name, result["error"])
            else:
                print(name, result["action"], result["reason"], result.get("opening", "feedback only"))
    if failed:
        raise SystemExit(1)


def main():
    run_trial(__doc__, BATCHES, histories)


if __name__ == "__main__":
    main()
