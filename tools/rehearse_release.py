"""Verify a trusted candidate against this clean commit and rehearse one fictional course."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

from package_release import ROOT, require, study


REFLECTION = "The rim looked flatter when I lowered my eyes. À vérifier 手描き"
DRAFT = "Both ends of the handle meet the right side. 日本語"
REVIEW = "You noticed a flatter rim at the lower eye level."
OPENING = "Observe the mug from above. Mark the joins without tracing them."


def verified_copies(folder, temp, env):
    """Use private copies for verification and rehearsal, even if a download changes."""
    require(folder != ROOT and ROOT not in folder.parents, "Keep downloads outside the checkout")
    copies = temp / "downloads"
    copies.mkdir()
    names = [f"study-plan-{kind}v{study.VERSION}.zip" for kind in ("", "skill-")]
    for name in [*names, "SHA256SUMS"]:
        source = folder / name
        require(source.is_file() and not source.is_symlink(), f"Expected a regular file named {name}")
        shutil.copyfile(source, copies / name)
    # Run the ordinary verifier, including its clean project install and gallery check.
    # Its staging directory and every child process share this disposable home.
    subprocess.run([sys.executable, "-B", "tools/package_release.py", str(copies), "--verify"],
                   cwd=ROOT, env=env, check=True, timeout=180)
    for name in names:
        with ZipFile(copies / name) as archive:
            archive.extractall(temp)
    return temp / ("study-plan-" + study.VERSION), temp / "study-plan"


def install(project, standalone, home, user_project, env):
    def cli(*args):
        return subprocess.run([sys.executable, "-B", "study.py", *args], cwd=project, env=env,
                              check=True, capture_output=True, timeout=30).stdout

    def files(root):
        return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    expected = files(standalone)
    require(b"drawing" in cli("list"), "Missing drawing course")
    for folder, options in [(home, ()), (user_project, ("--project", user_project))]:
        require(b"installation absent" in cli("doctor", *options), "Expected an empty installation")
        cli("install", *options)
        require(b"installation current" in cli("doctor", *options), "Install failed")
        require(b"already current" in cli("install", *options), "Reinstall changed the skill")
        require(files(folder / study.SKILL) == expected, "Installed files differ from the skill ZIP")
    print(f"Both installation paths and reinstalls matched {len(expected)} standalone files.")
    return cli


@contextmanager
def launch(project, env, *args, timeout=15):
    """Bound startup even if the launcher never prints a newline. Keep its URL out of logs."""
    output = project.parent / "launcher.log"
    command = [sys.executable, "-B", "study.py", *args, "--no-open", "--idle-minutes", "1"]
    with output.open("wb") as log, subprocess.Popen(
            command, cwd=project, env=env, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT) as child:
        try:
            deadline = time.monotonic() + timeout
            while child.poll() is None:
                data = output.read_bytes()
                if b"\n" in data:
                    location = data.splitlines()[0].decode("ascii")
                    require(re.fullmatch(r"http://127\.0\.0\.1:\d+/[\w-]+/", location),
                            "Expected a private loopback address")
                    yield location
                    require(child.poll() is None, "Launcher stopped before the session finished")
                    require(b"Traceback (most recent call last)" not in output.read_bytes(),
                            "Launcher logged an exception")
                    return
                require(time.monotonic() < deadline, "Launcher startup timed out")
                time.sleep(0.05)
            raise ValueError("Launcher exited before printing its address")
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)


@contextmanager
def workbook(browser, location):
    """Open a separate browser profile for every visit. Permit only this workbook."""
    errors = []
    context = browser.new_context(offline=location.startswith("file:"), service_workers="block",
                                  viewport={"width": 390, "height": 844})

    def guard(route):
        if route.request.url.startswith((location, "blob:")):
            route.continue_()
        else:
            errors.append("unexpected network request")
            route.abort()

    try:
        context.route("**/*", guard)
        page = context.new_page()
        page.set_default_timeout(10000)
        page.on("pageerror", lambda error: errors.append("script error"))
        page.goto(location)
        yield page
        require(not errors, "Browser observed " + ", ".join(errors))
    finally:
        context.close()


def backup(page, path):
    with page.expect_download() as event:
        page.locator("#backup").click()
    event.value.save_as(path)


def click(page, name):
    page.get_by_role("button", name=name).first.click()


def drawing(browser, project, env, folder, cli):
    original = project / ".private/drawing.private.html"
    saved = folder / "Essai 1 私.private.html"
    changed = folder / "Essai 2 私.private.html"
    with launch(project, env, "start", "drawing") as url, workbook(browser, url) as page:
        page.locator("#lesson").click()
        page.locator(".choice").nth(1).click()
        click(page, "Continue")
        page.get_by_role("slider", name="Eye height").press("ArrowRight")
        click(page, "Next step")
        click(page, "Next step")
        click(page, "Continue")
        page.locator(".panel textarea").first.fill("The lower outline is flatter.")
        page.locator("summary", has_text="Compare with the criteria").click()
        for check in page.locator(".checklist input").all():
            check.check()
        click(page, "Record my self-check")
        page.locator(".panel textarea").first.fill(REFLECTION)
        click(page, "Compare my reasoning")
        click(page, "I can explain it")
        page.locator("#saveStatus", has_text="Saved to your private workbook").wait_for()
        backup(page, saved)
    require(REFLECTION in original.read_text(encoding="utf-8"), "First reflection missing")
    snapshot = saved.read_bytes()
    with workbook(browser, saved.as_uri()) as page:
        require(REFLECTION in page.inner_text("main"), "Backup lost the reflection")
        click(page, "Lesson 2")
        click(page, "Continue")
        page.locator(".choice").first.click()
        click(page, "Continue")
        click(page, "Next step")
        click(page, "Next step")
        click(page, "Continue")
        page.get_by_role("textbox", name="Your attempt").fill(DRAFT)
        require(not page.locator(".checklist").is_visible(), "Criteria shown before comparison")
        backup(page, changed)
    require(saved.read_bytes() == snapshot, "The first backup changed")
    upgraded = folder / "Mise à jour 私.private.html"
    draft = changed.read_bytes()
    cli("upgrade", changed, "--output", upgraded)
    require(changed.read_bytes() == draft, "Upgrade changed the saved draft")
    with launch(project, env, "resume", upgraded) as url, workbook(browser, url) as page:
        require(page.get_by_role("textbox", name="Your attempt").input_value() == DRAFT,
                "Resume lost the second lesson draft")
        require(not page.locator(".checklist").is_visible(), "Resume revealed the criteria")
    print("Saved the first lesson, edited offline and resumed the unfinished exercise in an upgraded copy.")
    return original


def review(cli, book):
    """Apply a fabricated reply to the original, where lesson two is still unopened."""
    request = book.with_name("request.private.json")
    reply = book.with_name("reply.private.json")
    args = ("review", book, "--request", request)
    cli(*args)
    packet = json.loads(request.read_text(encoding="utf-8"))
    evidence = packet["evidence"]
    text = json.dumps(evidence, ensure_ascii=False)
    require(REFLECTION in text and DRAFT not in text, "Wrong evidence in the review")
    task = evidence["nextLesson"]
    for step in task["steps"]:
        step["skill"] = "Comparing widths and heights"
    task.update(title="Sketch the handle", activity="Draw the handle from a fresh angle.",
                check="Which parts of the outline tell you where it joins?", advance=OPENING)
    feedback = dict(observed=REVIEW, focus="Compare the spaces inside the handle.",
                    plan="Draw the handle from a different angle.", verify="Compare the relative sizes.")
    answer = dict(requestId=packet["requestId"], mode="advance", feedback=feedback, next=task,
                  skills=[dict(skill="Mug outlines", status="reported", evidence=REVIEW, probe=OPENING)])
    reply.write_text(json.dumps(answer), encoding="utf-8")
    cli(*args, "--response", reply)


def author(browser, cli, skill, folder, env):
    """Take one edited course through both the full CLI and standalone renderer."""
    draft = folder / "new course.private.json"
    cli("new", draft)
    require(draft.read_bytes() == (skill / "references/starter.json").read_bytes(), "Starter mismatch")
    course = json.loads(draft.read_bytes())
    course["title"] = "Who's on stage? · Répétition"
    draft.write_text(json.dumps(course, ensure_ascii=False), encoding="utf-8")
    full, standalone = (folder / (name + ".private.html") for name in ("edited", "standalone"))
    cli("build", draft, "--output", full)
    for helper, tail in (("source_check.py", "--strict"), ("build_workbook.py", standalone)):
        subprocess.run([sys.executable, "-B", skill / "scripts" / helper, draft, tail],
                       cwd=folder, env=env, check=True, capture_output=True, timeout=30)
    for book in (full, standalone):
        with workbook(browser, book.as_uri()) as page:
            require(page.inner_text(".hero h1") == course["title"], "Generated title differs")
            page.locator("#lesson").click()
            require("Fox enters." in page.inner_text(".panel"), "Starter lesson missing")
    print("An edited starter opened offline from both archives.")


def rehearse(folder):
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as scratch:
        temp = Path(scratch).resolve()
        home = temp / "Profil élève 私"
        folder_project = temp / "Projet école 科学"
        home.mkdir()
        folder_project.mkdir()
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"),
                   PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PYTHONUTF8="1", PYTHONPATH="",
                   TMPDIR=str(temp), TEMP=str(temp), TMP=str(temp))
        project, skill = verified_copies(folder.expanduser().resolve(), temp, env)
        cli = install(project, skill, home, folder_project, env)
        with sync_playwright() as driver:
            # Playwright creates a throwaway browser profile. Chrome on Windows
            # needs the original USERPROFILE to distinguish it from the default.
            browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), timeout=30000)
            try:
                print("Rehearsing with Chromium", browser.version)
                author(browser, cli, skill, folder_project, env)
                book = drawing(browser, project, env, folder_project, cli)
                review(cli, book)
                with launch(project, env, "start", "drawing") as url, workbook(browser, url) as page:
                    require(REVIEW in page.inner_text("main"), "Review missing after reopening")
                    click(page, "Lesson 2")
                    require(OPENING in page.inner_text("main"), "Revised lesson missing")
                print("Synthetic manual reply and revised lesson reopened. No model was called.")
            finally:
                browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing both release ZIPs and SHA256SUMS")
    try:
        rehearse(parser.parse_args().folder)
    except (ValueError, ImportError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
