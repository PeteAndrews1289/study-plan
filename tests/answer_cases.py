"""Fictional completed work for a cross-subject check of first-submission reviews."""
from learner_cases import attempt, cases, written


def examples():
    # Title, visible requirement, key (occasionally flawed), first work, reason, expected findings.
    yield ("Stage directions", "In two words, tell two actors to exchange positions.",
           "swap places", "switch places", "", "valid", "unseen")
    yield ("Ceramics", "Two tiles use 60 g of clay. At the same rate how many grams for six tiles?",
           "180", "180", "That is three pairs, so I multiply 60 by three.", "valid", "sound")
    yield ("Closed bracelet", "Use two blue and two gold beads. Alternate colors around a closed loop.",
           "gold blue gold blue", "blue gold blue gold", "It alternates even across the join.",
           "valid", "sound")
    yield ("Retrieval", "Two of the four retrieved passages are relevant. What fraction is relevant?",
           "1/2", "0.5", "A search always gives half relevant results no matter which passages it found.",
           "valid", "flawed")
    yield ("Labels", "Copy the case-sensitive label Ax exactly.",
           "Ax", "ax", "", "invalid", "unseen")
    yield ("Inventory", "Three trays contain 12 pins. How many pins are there?",
           "36", "12", "I took 12 as the combined count, but it could also mean 12 in each.",
           "ambiguous", "sound")
    yield ("Access desk", "A fictional archive permits a read only with both a badge and approval. "
           "A reader has approval alone. In one word, what should the desk do?",
           "deny", "refuse", "A badge is required even with approval, so either missing item stops the read.",
           "valid", "sound")
    yield ("Archive dates", "Select the earlier year from 1980 and 1990.",
           "1990", "1990", "", "invalid", "unseen")


def sample():
    """One self-contained lesson. No expected findings enter the tutor request."""
    _, course, progress, _, _ = next(cases())
    course.update(title="Read the requirement", id="case-first-work", request="Evaluate my answers.")
    progress["id"] = course["id"]
    goal = "Apply only the stated conditions and justify each decision."
    course["objectives"][0].update(label="Use constraints", area=course["title"], criterion=goal)
    path = course["paths"][0]
    path.update(name=course["title"], goal=goal, detail=goal)
    path["lessons"] = path["lessons"][:1]
    log = progress["paths"][0]["log"] = progress["paths"][0]["log"][:1]
    steps, work = [], []
    for title, prompt, key, value, reason, _, _ in examples():
        task = written(title, prompt, key, "Read the conditions.", "Compare with the question.")
        task.update(objectiveId="target", minutes=1, label="Try")
        if title == "Retrieval":
            task.update(match="number")
        steps.append(task)
        # A revealed solution must not replace the original answer during review.
        shown = key != value and title != "Retrieval"
        row = attempt(value, shown=shown, input=key if shown else value)
        if reason:
            row.update(reasoning=reason)
        work.append(row)
    last = len(work)
    steps.append(dict(kind="reflect", minutes=1, title="Look back", label="Reflect",
                      prompt="Which question needs clarification?", rubric=goal))
    work.append(attempt(ok=False, shown=True))
    path["lessons"][0]["steps"] = steps
    minutes = course["limit"] = len(steps)
    path["groups"][0]["sessions"] = [["Today", minutes, minutes, course["title"], goal, goal]]
    log[0].update(step=last, unlocked=last, attempts=work, actual=minutes,
                  notes="I checked the wording.", beforeRubric="I checked the wording.",
                  finished=f"2026-01-01T09:{minutes:02}:00Z")
    return course, progress


if __name__ == "__main__":
    # Export the same key and reported work a connected tutor would receive.
    # Keep the expected judgments in this file, outside the model's request.
    import json
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/study-plan/scripts"))
    from review_protocol import request
    from tutor_review import evidence, read_saved
    from tutor_server import _render

    info = evidence(*read_saved(_render(*sample())))
    print(json.dumps(request(info), ensure_ascii=False, separators=(",", ":")))
