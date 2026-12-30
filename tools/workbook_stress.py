"""Measure a generated course and export. No network, model, or learner files."""
import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / ".agents/skills/study-plan/scripts")]
from study import VERSION
from revise_workbook import read_saved
from review_protocol import request
from tutor_review import evidence
from tutor_server import _render


def diagram(n, positions=24):
    return dict(version=1, title=f"Scale {n} rows",
                description="Slide the column count to see how the total changes.",
                controls=[dict(name="cols", label="Columns", min=1, max=positions, value=1)],
                layers=[dict(shape="line", coords=[20, 90, "20+cols", 90], color="teal", width=3)],
                readouts=[dict(label="Total", expr=f"{n}*cols")])


def attempt(value=None):
    return dict(input=value or "", tries=[value] if value else [], selection=-1, ok=bool(value),
                hint=False, shown=False, lines=1, criteria=[], message="")


def fixture(count=192):
    """Prepare synthetic history with a final unanswered exercise."""
    if not 3 <= count <= 512:
        raise ValueError("Choose 3 to 512 sessions for this rehearsal")
    goals = [dict(id=f"rows-{n}", label=f"Scale {n} rows", area="Counting",
                  criterion=f"Find the number of seats in {n} equally sized rows.")
             for n in range(1, min(count, 64) + 1)]
    lessons, groups, log = [], [], []
    for i in range(count):
        n, seats = i % len(goals) + 1, i + 3
        goal = goals[n-1]
        day = (date(2020, 1, 1) + timedelta(days=i)).isoformat()
        minutes = 4 if i == 0 else 5
        if i % 8 == 0:
            groups.append(dict(title=f"Block {i//8+1}", label="Practice", sessions=[]))
        groups[-1]["sessions"].append([day, minutes, minutes, f"Venue {i+1}",
                                       "Explore a seating layout.", goal["criterion"]])
        steps = [
            dict(kind="trace", label="Explore", title="Widen the rows", minutes=1,
                 prompt="How does one extra column affect capacity?",
                 lines=[["Add a column.", "Each row gains one seat.", f"Add {n} seats."]],
                 visual=diagram(n)),
            dict(kind="answer", label="Count", title="Find capacity", minutes=2,
                 prompt=f"{n} rows each have {seats} seats. How many seats altogether?",
                 objectiveId=goal["id"], answers=[str(n*seats)], hint="Count one row first.",
                 success="The total matches the seating plan.", retry="Check both factors."),
            dict(kind="reflect", label="Explain", title="Check your reasoning", minutes=1,
                 prompt="How did you check the total?", rubric="Explain both factors.")]
        lesson = dict(steps=steps)
        if i:
            lesson.update(openingMinutes=1, review="What changes with another column?",
                          advance="How would you check a different layout?")
        if i < count - 2:
            lesson["tutor"] = dict(mode="advance", adapted=True, observed="Your total was correct.",
                                   focus="Change one factor.", plan="Try a new layout.",
                                   verify="Predict a second total.",
                                   skills=[dict(objectiveId=goal["id"], skill=goal["label"],
                                                status="independent", evidence=f"Counted {n*seats} seats.",
                                                probe="What if each row gains two seats?")])
        lessons.append(lesson)
        done = i < count - 1
        attempts = [attempt() for _ in range(3 + int(i > 0))]
        if done:
            attempts[-2] = attempt(str(n*seats))
            attempts[-1]["shown"] = True
        where = len(attempts) - (1 if done else 2)
        log.append(dict(step=where, unlocked=where, attempts=attempts, started=day+"T10:00:00Z",
                        finished=day+f"T10:0{minutes}:00Z" if done else None,
                        notes=f"I multiplied {n} rows by {seats} seats." if done else "",
                        self="ready" if done else "", actual=minutes if done else None))
    path = dict(name="Seating", detail="Arrange seats in rows.", goal="Find capacity.",
                omit="Irregular layouts", groups=groups, lessons=lessons)
    course = dict(id="stress-fiction", title="Seating plans", request="Learn to estimate capacity.",
                  question="How many seats fit?", rhythm="Daily", limit=5*count-1, objectives=goals,
                  facts=["Fictional history for a performance rehearsal."], paths=[path])
    progress = dict(id=course["id"], format=2, version=1, active=0, revision=count,
                    page="lesson", current=count-1, paths=[dict(week=len(groups)-1, log=log)])
    return course, progress


def measured(operation):
    start = perf_counter()
    result = operation()
    return result, round((perf_counter() - start) * 1000, 2)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def offline_run(browser, book, target, expected):
    errors = []
    context = browser.new_context(offline=True)
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: errors.append("Network request")
                if req.url.startswith(("http:", "https:")) else None)

        def open_book():
            page.goto(book.as_uri())
            answer = page.locator(".panel input").first
            answer.wait_for(state="visible")
            require(answer.input_value() == expected, "Draft did not survive reopening")
            require(page.locator("#saveAlert").is_hidden(), "Browser storage unavailable")
            return answer

        answer, elapsed = measured(open_book)
        if target is None:
            return dict(reopen=elapsed)

        def save():
            answer.fill("1729")
            saved = page.evaluate("""() =>
                JSON.parse(localStorage.getItem(storageKey)).paths[0].log.at(-1).attempts.at(-2).input""")
            require(saved == "1729", "Autosave lost the draft")

        def export():
            with page.expect_download() as result:
                page.locator("#backup").click()
            result.value.save_as(target)

        return dict(open=elapsed, autosave=measured(save)[1], export=measured(export)[1])
    finally:
        context.close()
        require(not errors, "Unexpected browser errors or requests")


def round_trip(browser, page, course, progress):
    with TemporaryDirectory() as tmp:
        book = Path(tmp) / "start.private.html"
        saved = Path(tmp) / "copy.private.html"
        book.write_bytes(page.encode("utf-8"))
        durations = offline_run(browser, book, saved, "")
        saved_course, state = read_saved(saved.read_text(encoding="utf-8"))
        before = progress["paths"][0]["log"]
        after = state["paths"][0]["log"]
        require(saved_course == course and before[:-1] == after[:-1], "Saved history changed")
        require(after[-1]["attempts"][-2]["input"] == "1729", "Backup lost the draft")
        durations.update(offline_run(browser, saved, None, "1729"))
        return saved.stat().st_size, durations


def benchmark(count, rounds, browser=None):
    course, progress = fixture(count)
    times = []
    for _ in range(rounds):
        page, build = measured(lambda: _render(course, progress))
        saved, parse = measured(lambda: read_saved(page))
        require(saved == (course, progress), "Generated course failed its round trip")
        info, report = measured(lambda: evidence(*saved))
        durations = dict(build=build, read=parse, evidence=report)
        if browser:
            size, timings = round_trip(browser, page, course, progress)
            durations.update(timings)
        times.append(durations)
    packet = request(info)
    payload = json.dumps(packet["evidence"], ensure_ascii=False, allow_nan=False).encode("utf-8")
    result = dict(version=VERSION, os=platform.system(), python=platform.python_version(),
                  lessons=count, objectives=len(course["objectives"]), visuals=min(count, 64),
                  completed=count-1, fictional_reviews=count-2, workbook_bytes=len(page.encode("utf-8")),
                  evidence_bytes=len(payload), rounds=rounds,
                  median_ms={key: round(median(t[key] for t in times), 2) for key in times[0]},
                  samples_ms=times)
    if browser:
        result.update(chromium=browser.version, last_backup_bytes=size)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lessons", type=int, default=192, help="Exercise 3 to 512 lessons.")
    parser.add_argument("--rounds", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--browser", action="store_true", help="Also measure offline Chromium.")
    args = parser.parse_args()
    if not 3 <= args.lessons <= 512:
        parser.error("Choose 3 to 512 sessions for this rehearsal")
    if args.browser:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            try:
                result = benchmark(args.lessons, args.rounds, browser)
            finally:
                browser.close()
    else:
        result = benchmark(args.lessons, args.rounds)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
