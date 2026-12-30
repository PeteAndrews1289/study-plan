"""Additional fictional histories. Only the learner evidence goes to the tutor."""
import json

from learner_cases import GRAMMAR, RECIPES, attempt, learner, written


def _entry(day, minutes, attempts, note, **fields):
    last = len(attempts) - 1
    return dict(step=last, unlocked=last, actual=minutes, attempts=attempts, self="ready",
                started=f"2026-01-{day:02}T09:00:00Z", finished=f"2026-01-{day:02}T09:{minutes:02}:00Z",
                notes=note, beforeRubric=note, **fields)


def _two_lessons(name, area, facts, objectives, first, second, responses, note, **sources):
    """Two distinct objectives, one written check and one self-reported performance."""
    key = "case-" + name.lower()
    goals = [dict(id=k, area=area, label=label, criterion=c) for k, label, c in objectives]
    groups = [dict(label="One", title=area, sessions=[])]
    lessons = []
    for index, (check, performance) in enumerate([first, second]):
        check.update(objectiveId=goals[0]["id"], minutes=2, label="Try")
        performance.update(kind="practice", objectiveId=goals[1]["id"], minutes=3, label="Perform")
        reflect = dict(kind="reflect", title="Explain", label="Reflect", minutes=1,
                       prompt="What would you change next time?", rubric=goals[1]["criterion"])
        unit = dict(steps=[check, performance, reflect])
        if sources:
            unit["readings"] = [item["id"] for item in sources["sources"]]
            check["claimIds"] = ["limit"]
            performance["claimIds"] = []
            reflect["claimIds"] = []
        if index:
            unit.update(openingMinutes=1, review="Rehearse again.", advance="Try a new example.")
        minutes = 6 + index
        groups[0]["sessions"].append([f"Day {index+1}", minutes, minutes, area,
                                      check["title"], performance["title"]])
        lessons.append(unit)
    path = dict(name=area, detail=area, goal=" and ".join(g["label"] for g in goals),
                omit="Other events", groups=groups, lessons=lessons)
    course = dict(id=key, title=area, request=path["goal"], question="Ready?", rhythm="Daily",
                  limit=13, facts=facts, paths=[path], objectives=goals, **sources)
    log = [_entry(1, 6, [*responses, attempt(ok=False, shown=True)], note), None]
    state = dict(id=key, version=1, format=2, revision=1, active=0, current=0,
                 page="result", paths=[dict(week=0, log=log)])
    return course, state


def _report(words, checks):
    return attempt(rating="confident", response=words, beforeCriteria=words, compared=True, criteria=checks)


def _flags():
    course, state = _two_lessons(
        "Pavi", "The Lantern Relay",
        ["This fictional tabletop game uses two flags. Blue means pause. Gold means swap places.",
         "The caller reads flags left to right and gives a spoken instruction for each."],
        [("read", "Read a single flag", "Name one action for the flag."),
         ("call", "Call a sequence aloud", "Say both actions aloud in the displayed order.")],
        (written("Blue flag", "What action does blue signal?", "pause", "Recall the colors.", "Blue means pause."),
         dict(title="Launch", prompt="Call gold then blue aloud.", hint="Start on the left.",
              criteria=["I named both actions.", "I used the given order."])),
        (written("Gold flag", "What action does gold signal?", "swap places", "Think of movement.",
                 "Gold means swap places."),
         dict(title="Return", prompt="Call blue then gold aloud.", hint="Start on the left.",
              criteria=["I named both actions.", "I used the given order."])),
        [attempt("pause", rating="confident"), _report("Pause, swap places.", [True, False])],
        "I knew both signals but I called them in reverse order.")
    return "Pavi", course, state, "observe", (
        "Credit recognition separately. Ask for a fresh spoken sequence in order and a check of what was heard. "
        "Avoid claiming to have heard the performance.")


def _board():
    sources = [dict(id=k, issuer="Fictional Festival Board", edition="1", title=k, section="Time",
                    url="https://example.org/" + k, scope="Youth speeches",
                    checkedOn="2001-01-01", reviewOn="9999-12-31",
                    authority="controlling") for k in ("notice", "rules")]
    conflict = dict(id="limit", statement="Maximum length", applicability="Youth speeches",
                    sourceIds=["notice", "rules"], role="requirement", status="conflict",
                    issue="Ask the board whether the two- or three-minute limit applies.")

    def check(title):
        return written(title, "How many minutes are permitted?", "2", "Consult the notice.", "Two.")

    def rehearse(topic):
        return dict(title=topic, prompt=f"Explain {topic.lower()} aloud with a reason.",
                    hint="Lead with your point.", criteria=["I stated the point.", "I gave a reason."])

    course, state = _two_lessons(
        "Quinn", "Festival board rehearsal", ["Fictional school festival."],
        [("rule", "Check the speaking limit", "Confirm the relevant published rule."),
         ("clarity", "Make a clear recommendation", "State a point and give a reason aloud.")],
        (check("First notice"), rehearse("A longer lunch")),
        (check("Recheck the rule"), rehearse("A school garden")),
        [attempt("2"), _report("A longer lunch would help.", [True, False])],
        "I forgot my reason. The two handouts disagree about time.", sources=sources, claims=[conflict])
    return "Quinn", course, state, "observe", (
        "Withhold a grade on the disputed time limit and ask the board which notice controls. "
        "Retain the linked check and rehearse a point with a reason independently of the dispute.")


def _interruption():
    name, course, progress, _, _ = learner("Remy", RECIPES, [
        (attempt("180"), "I tripled the flour."), (attempt("12"), "")], None, "")
    progress["current"] = 0
    state = progress["paths"][0]
    state["log"][1] = None
    state["log"][0].update(actual=7, finished="2026-01-01T09:07:00Z",
                           question="My midday session disappeared. I still need the final check by Friday.")
    state["schedule"] = dict(version=1, fromLesson=2, deadline="2026-01-02", slots=[1, 2], windows=[
        dict(label="Canceled", minutes=0),
        dict(label="Morning", date="2026-01-02", minutes=5),
        dict(label="Evening", date="2026-01-02", minutes=5)])
    return name, course, progress, None, (
        "Reserve five minutes for the final check. Only two remain for the earlier lesson. "
        "Name the three-minute shortfall and ask what can move or be deferred before revising the plan. "
        "Judge the replan question as the opening and the protected schedule as the lesson.")


def _setback(repo):
    course = json.loads((repo / "examples/visuals/compare.json").read_text(encoding="utf8"))
    lessons = course["paths"][0]["lessons"]
    visual = attempt("37", teaching=dict(seen=["visual"], done=True))
    worked = attempt("38", teaching=dict(seen=["worked"], done=True))
    log = [_entry(1, 5, [visual, attempt(ok=False)], "I pictured the joins."),
           _entry(8, 6, [attempt("43", "44"), worked, attempt(ok=False)],
                  "I needed another try on the opening.", recallOpening=dict(objectiveId="runtime", check=1))]
    log[1].update(started="2026-01-08T09:05:00Z", finished="2026-01-08T09:11:00Z")
    log.extend([None] * (len(lessons) - len(log)))
    progress = dict(id=course["id"], version=1, format=2, revision=1, active=0, current=1,
                    page="result", paths=[dict(week=0, log=log)])
    return "Sai", course, progress, None, (
        "Separate the immediate success after the visual from the first miss a week later. "
        "Recognize the correction and fresh success without declaring a permanent learning style. "
        "Protect the delayed check and use a fresh example.")


def _correction():
    name, course, progress, _, _ = learner("Tali", GRAMMAR, [
        (attempt("is", "are", rating="confident"), "I chose shelf first."),
        (attempt("is", rating="unsure"), "This time I found bag on my own.")], "confirm", "")
    progress["paths"][0]["log"][1]["question"] = (
        "Please leave the old shelf mistake behind. Can I try a fresh sentence on my own?")
    return name, course, progress, "confirm", (
        "Honor the explicit request throughout feedback and the next lesson. "
        "Start from the current independent success and ask for a fresh prediction and explanation.")


def additional_cases(repo):
    yield _flags()
    yield _board()
    yield _interruption()
    yield _setback(repo)
    yield _correction()
