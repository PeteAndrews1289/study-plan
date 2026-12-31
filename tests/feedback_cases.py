"""Export fictional tutor requests one at a time, keeping expected moves private."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/study-plan/scripts"))

from learner_cases import cases
from review_protocol import decode_response, request
from revise_workbook import read_saved
from tutor_review import evidence, revised_page
from tutor_server import _render


EXAMPLES = {
    "challenge": ("sound", "East reverses my westward walk.", "",
                  "Your return arrow points opposite the outward arrow."),
    "question": ("incomplete", "I marked the gate west of camp.", "west of camp",
                 "You placed the gate. Connect that location to the trip home."),
    "explain": ("flawed", "I always go east to get home.", "always go east",
                "East works here because it reverses west. Returning from a point north of home takes you south."),
    "move-on": ("unseen", "", "", "East works here. Your first answer did not show how you chose it."),
}


def sample(action):
    _, course, progress, _, _ = next(row for row in cases() if row[0] == "Luz")
    log = progress["paths"][0]["log"]
    log[0]["attempts"][0]["reasoning"] = "I went north, so I reverse that heading to face south."
    course["paths"][0]["lessons"][0]["tutor"] = dict(
        mode="advance", adapted=False, observed="You chose south.", focus="Reverse the trip.",
        plan="Try another heading.", verify="Explain the return.",
        answerReviews=[dict(check=1, result="valid", method="sound", basis="",
                            explanation="You reversed north to face south.")])
    _, reason, _, _ = EXAMPLES[action]
    if reason:
        log[1]["attempts"][1]["reasoning"] = reason
    log[1].update(notes="I chose east.", beforeRubric="I chose east.")
    return course, progress


def draft(action):
    path = Path(__file__).parent / "fixtures" / "first_drafts.json"
    body = json.loads(path.read_text(encoding="utf-8"))["Luz"]
    method, _, quote, explanation = EXAMPLES[action]
    row = dict(check=1, result="valid", method=method, basis="", explanation=explanation)
    if quote:
        row["methodQuote"] = quote
    body["feedback"].update(observed="You chose east.", focus=explanation, answerReviews=[row])
    if action != "challenge":
        body["feedback"]["plan"] = "Use the next opening to trace the return on a straight path."
    if action == "question":
        body["next"]["review"] = "You said west of camp. Which way would you draw an arrow from the gate to camp?"
    return body


def reviewed(action):
    page = _render(*sample(action))
    info = evidence(*read_saved(page))
    return revised_page(page, decode_response(info, json.dumps(draft(action))))


MAPS = {"map1": "explain", "map2": "question", "map3": "challenge", "map4": "move-on"}


def scenario(name):
    if name in MAPS:
        return sample(MAPS[name])
    _, course, progress, *_ = next(row for row in cases() if row[0] == name)
    entry = progress["paths"][0]["log"][-2]
    attempt = entry["attempts"][-2]
    if name == "Drew":
        attempt["reasoning"] = "Six is three pairs, so the three portions each need 60 grams."
    elif name == "Nia":
        entry.update(notes="I told the story.", beforeRubric="I told the story.")
        story = "I missed the train. I kept looking at the clock."
        attempt.update(response=story, beforeCriteria=story, criteria=[True, False])
    elif name == "Ivo":
        attempt["reasoning"] = "I match the verb to whichever noun is closest. Seeds is plural."
    elif name == "Fay":
        attempt["reasoning"] = "April comes before May and the year is the same."
        entry.update(feedbackPreference="direct", question="Can you show me how to decide what to compare first?")
    return course, progress


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[*MAPS, "Drew", "Nia", "Ivo", "Fay"])
    parser.add_argument("--reply", type=Path, help="Validate the tutor's raw JSON response locally")
    args = parser.parse_args()
    page = _render(*scenario(args.case))
    info = evidence(*read_saved(page))
    if not args.reply:
        print(json.dumps(request(info), ensure_ascii=False, separators=(",", ":")))
    else:
        proposal = decode_response(info, args.reply.read_bytes())
        course, _ = read_saved(revised_page(page, proposal))
        lessons = course["paths"][0]["lessons"]
        tutor = lessons[info["number"] - 1]["tutor"]
        print(json.dumps(tutor.get("feedbackMove"), ensure_ascii=False))
        print(tutor["focus"])
        print(lessons[info["number"]][tutor["mode"]])
