"""Exercise the two offline labs, including a saved draft and a delayed transfer task."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import unittest

from playwright.sync_api import sync_playwright


LABS = Path(__file__).resolve().parents[1] / "docs/labs"


class TechnicalLabs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = sync_playwright().start()
        cls.browser = cls.tool.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tool.stop()

    def test_first_session_and_four_day_return_on_a_phone(self):
        for name, draft in (
            ("defensive-cyber", "V went out twice. R1 cannot tell us who read it."),
            ("ai-engineering", "Hold the trial until we test a request without permission."),
        ):
            with self.subTest(name=name):
                self.exercise(name, draft)

    def exercise(self, name, draft):
        course = json.loads((LABS / (name + ".json")).read_text(encoding="utf-8"))
        path = course["paths"][0]
        page = self.browser.new_page(viewport={"width": 375, "height": 812})
        self.addCleanup(page.close)
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        start = datetime(2026, 1, 8, tzinfo=timezone.utc)
        page.clock.set_fixed_time(start)
        page.goto((LABS / (name + ".html")).as_uri())
        page.locator("#lesson").click()
        panel = page.locator(".panel")

        def click(label):
            page.get_by_role("button", name=label).first.click()

        for step in path["lessons"][0]["steps"]:
            self.assertIn(step["title"], panel.inner_text())
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            if step["kind"] == "trace":
                if "visual" in step:
                    before = page.evaluate("log()")
                    click("Whole desk")
                    self.assertIn("Twenty guests wait.", panel.inner_text())
                    click("Ready")
                    self.assertIn("Both lists stay. Everyone enters.", panel.inner_text())
                    self.assertEqual(page.evaluate("log()"), before)
                for _ in step["lines"][:-1]:
                    click("Next step")
                click("Continue")
            elif step["kind"] == "choice":
                if panel.get_by_text("Show choices", exact=True).is_visible():
                    click("Show choices")
                click(step["choices"][step["correct"]])
                click("Check my answer")
                self.assertIn(step["feedback"][step["correct"]], panel.inner_text())
                click("Continue")
            elif step["kind"] == "answer":
                panel.locator("input").fill("75")
                click("Check answer")
                click("Continue")
            elif step["kind"] == "practice":
                field = panel.locator("textarea").first
                field.fill(draft)
                before = page.evaluate("log()")
                page.reload()
                page.locator("#lesson").click()
                self.assertEqual(field.input_value(), draft)
                self.assertEqual(page.evaluate("log()"), before)
                panel.get_by_text("Compare with the criteria", exact=True).click()
                panel.locator("input[type=checkbox]").first.check()
                click("Record my self-check")
            else:
                self.assertEqual(step["kind"], "reflect")
                panel.locator("textarea").first.fill("Revise the claim and verify what remains uncertain.")
                click("Compare my reasoning")
                click("I can explain it")

        later = path["followUp"]["task"]["title"]
        self.assertEqual(page.evaluate("followUpReport().status"), "waiting")
        self.assertNotIn(later, page.inner_text("main"))
        page.clock.set_fixed_time(start + timedelta(days=4))
        page.reload()
        page.locator("#lesson").click()
        click("View check details")
        click("Open return check")
        self.assertIn(later, page.inner_text("main"))
        self.assertEqual(page.evaluate("followUpReport().status"), "open")
        self.assertFalse(errors)
        page.close()


if __name__ == "__main__":
    unittest.main()
