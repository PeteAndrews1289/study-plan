"""Run the same offline workbook checks with any installed Playwright engine."""
import argparse
import os
import unittest

ENGINES = ("chromium", "firefox", "webkit")
MODULES = ("browser_course_request", "browser_author", "browser_themes", "browser_lesson_feedback",
           "browser_lesson_tools", "browser_transfer", "browser_fieldbook_links", "browser_case_update",
           "browser_socratic", "browser_tutor_review",
           "browser_recovery", "browser_embedded_recovery", "browser_upgrade", "browser_save_status")


def launch(playwright):
    engine = os.environ.get("STUDY_PLAN_CHECK_BROWSER", "chromium")
    if engine not in ENGINES:
        raise ValueError("Choose chromium, firefox or webkit.")
    options = {}
    if engine == "chromium" and os.environ.get("CHROMIUM_PATH"):
        options["executable_path"] = os.environ["CHROMIUM_PATH"]
    browser = getattr(playwright, engine).launch(**options)
    if "STUDY_PLAN_CHECK_BROWSER" in os.environ:
        print("Testing", engine, browser.version, flush=True)
    return browser


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=ENGINES)
    os.environ["STUDY_PLAN_CHECK_BROWSER"] = parser.parse_args().engine
    suite = unittest.defaultTestLoader.loadTestsFromNames(MODULES)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
