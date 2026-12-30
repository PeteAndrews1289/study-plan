"""Transfer a browser-exported fictional workbook between two offline runners."""
import argparse
import os
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright
from test_upgrade import legacy
from revise_workbook import read_saved, report
from tutor_server import _render

DRAFT = "Find the price per item, then multiply by the new count."


def require(value, message):
    if not value:
        raise ValueError(message)


def transfer(mode, handoff, engine="chromium"):
    data = legacy()
    errors = []
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as api:
        temp = Path(tmp)
        options = {"executable_path": os.environ.get("CHROMIUM_PATH")} if engine == "chromium" else {}
        browser = getattr(api, engine).launch(**options)
        print("Testing", engine, browser.version)
        context = browser.new_context(offline=True, viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.set_default_timeout(10000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append("Unexpected network request")
                if r.url.startswith(("http:", "https:")) else None)

        def click(name):
            page.get_by_role("button", name=name).first.click()

        def backup(path):
            with page.expect_download() as result:
                page.locator("#backup").click()
            result.value.save_as(path)
            course, progress = read_saved(path.read_text(encoding="utf-8"))
            require(course == data["course"], "Wrong workbook")
            log = progress["paths"][0]["log"]
            require(log[0] == data["progress"]["paths"][0]["log"][0], "Prior work changed")
            require(progress["revision"] == 0, "Expected a new copy")
            return report(course, progress)

        if mode == "export":
            require(not handoff.exists(), "Choose a new destination for the synthetic fixture")
            original = temp / "original.private.html"
            original.write_text(_render(data["course"], data["progress"]), encoding="utf-8")
            page.goto(original.as_uri())
            page.locator(".panel textarea").fill(DRAFT)
            backup(handoff)
        else:
            # Only the download from the preceding CI job is used as input.
            page.goto(handoff.as_uri())
            require(page.locator(".panel textarea").input_value() == DRAFT, "Missing draft")
            click("Continue")
            click("Show me")
            click("Try it on my own")
            page.fill(".panel input", "40")
            click("Check answer")
            click("Continue")
            page.fill(".panel textarea", "I used one item as my unit.")
            click("Compare my reasoning")
            click("I can explain it")
            saved = temp / "finished.private.html"
            result = backup(saved)
            require([r["outcome"] for r in result["teachingHistory"]] == ["miss", "independent"],
                    "The second machine did not preserve and extend the first history")
            page.goto(saved.as_uri())
            require(page.locator("#saveAlert").is_hidden(), "Export did not reopen cleanly")
        require(not errors, "Browser or network error")
        browser.close()
        print(mode, "passed offline with", engine)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("export", "resume"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--engine", choices=("chromium", "firefox", "webkit"), default="chromium")
    args = parser.parse_args()
    transfer(args.mode, args.file.resolve(), args.engine)
