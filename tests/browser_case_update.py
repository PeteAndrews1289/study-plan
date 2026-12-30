"""Reconsider a stage cue and keep the decisions made before and after the update."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import expect, sync_playwright

from engine_check import launch

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render
from revise_workbook import read_saved
from tutor_server import WorkbookServer


class CaseUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = launch(api)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "scene.private.html"
        self.update = dict(title="A late cue", evidence="Doe returns one beat after the bell.",
                           prompt="Who gets the spotlight at the bell now? Explain the timing.")
        self.criterion = "I checked who was on stage at the instant the bell rang."
        course = json.loads((SKILL / "references/starter.json").read_text(encoding="utf-8"))
        course["paths"][0]["lessons"][0]["steps"][1] = dict(
            kind="practice", objectiveId="cast", label="Decide", minutes=2, title="In the woods",
            prompt="Doe enters. Finch enters. Doe exits. Bell! Who gets the spotlight and why?",
            hint="Cross off each name as it leaves.", caseUpdate=self.update,
            criteria=[self.criterion, "I explained whether the extra cue changes the call."])
        self.book.write_text(render(course), encoding="utf-8")
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 640})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(4000)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.panel = self.page.locator(".lesson .panel")
        self.first = self.panel.locator(".case-initial textarea").first
        self.second = self.panel.locator("textarea:visible")
        self.compare = self.panel.get_by_text("Compare with the criteria", exact=True)
        self.reveal = self.panel.get_by_role("button", name="Reveal update")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def begin(self, url=None):
        self.page.goto(url or self.book.as_uri())
        self.page.locator("#lesson").press("Enter")
        for action in ("Next step", "Next step", "Continue"):
            self.panel.get_by_role("button", name=action).first.press("Enter")
        self.first.wait_for()

    def export(self):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        saved = self.book.with_name("saved.private.html")
        download.value.save_as(saved)
        _, progress = read_saved(saved.read_text(encoding="utf-8"))
        self.page.goto(saved.as_uri())
        return progress["paths"][0]["log"][0]["attempts"][1]

    def test_only_reveal_unlocks_the_record_and_comparison(self):
        self.begin()
        self.assertEqual(self.first.get_attribute("maxlength"), "2000")
        self.first.fill("   ")
        self.assertTrue(self.reveal.is_disabled())
        draft = "Light Finch. </textarea><b>Doe left.</b>"
        self.first.fill(draft)
        self.panel.get_by_role("button", name="Unsure").press("Enter")
        self.page.reload()
        self.assertEqual(self.first.input_value(), draft)
        for hidden in [*self.update.values(), self.criterion]:
            self.assertNotIn(hidden, self.page.locator("main").text_content())
        self.assertEqual(self.compare.count(), 0)
        self.reveal.press("Enter")
        heading = self.panel.locator(".case-update").get_by_role("heading")
        expect(heading).to_be_focused()
        expect(heading).to_be_in_viewport()
        self.assertEqual(self.first.count(), 0)
        self.assertEqual(self.panel.locator(".confidence").count(), 0)
        self.assertIn(draft, self.panel.locator(".case-original").inner_text())
        for text in self.update.values():
            self.assertIn(text, self.panel.inner_text())
        self.assertNotIn(self.criterion, self.panel.inner_text())
        decision = "Keep Finch. Doe returns too late."
        self.second.fill(decision)
        self.page.reload()
        self.assertEqual(self.reveal.count(), 0)
        self.assertEqual(self.panel.locator(".confidence").count(), 0)
        self.assertEqual(self.second.input_value(), decision)
        decision = "Keep Finch alone. The bell came before Doe's return."
        self.second.fill(decision)
        self.compare.press("Enter")
        self.panel.get_by_text(self.criterion).wait_for()
        self.page.wait_for_function("log()[0].attempts[1].compared")
        edit = "Finch alone at the bell. Doe joins one beat later."
        self.second.fill(edit)
        saved = self.export()
        self.assertTrue(saved["decisionLocked"])
        self.assertEqual(saved["initialDecision"], draft)
        self.assertEqual(saved["beforeCriteria"], decision)
        self.assertEqual(saved["response"], edit)
        self.assertEqual(saved["confidence"], "unsure")
        self.assertIn(draft, self.panel.locator(".case-original").inner_text())
        self.assertEqual(self.second.input_value(), edit)
        self.assertIn(self.criterion, self.panel.inner_text())
        self.panel.locator(".case-comparison summary").press("Enter")
        self.assertIn(decision, self.panel.locator(".case-comparison").inner_text())
        self.page.emulate_media(media="print")
        for selector in (".case-original", ".case-comparison", ".checklist", "textarea.personal"):
            self.assertTrue(self.panel.locator(selector).first.is_hidden())

    def test_a_fast_edit_cannot_replace_the_decision_at_comparison(self):
        self.begin()
        self.first.fill("Light Finch alone.")
        self.reveal.click()
        self.second.fill("No change, the return came later.")
        # A browser can open details before it delivers the asynchronous toggle event.
        self.second.evaluate("""field => {
            field.closest('article').querySelector('.checklist').closest('details').open = true;
            field.value = 'Revision after reading the criteria.';
            field.dispatchEvent(new Event('input', {bubbles:true}));
        }""")
        self.page.wait_for_function("log()[0].attempts[1].compared")
        saved = self.export()
        self.assertEqual(saved["beforeCriteria"], "No change, the return came later.")
        self.assertEqual(saved["response"], "Revision after reading the criteria.")

    def test_both_decisions_and_comparison_share_one_step_clock(self):
        self.page.add_init_script("""
            window.elapsedMs = 0;
            Object.defineProperty(performance, 'now', {value: () => elapsedMs});
        """)
        self.begin()
        self.page.evaluate("elapsedMs += 5500")
        self.first.fill("Finch. Doe has left.")
        self.reveal.press("Enter")
        expect(self.panel.locator(".case-original p")).to_be_in_viewport(ratio=1)
        expect(self.panel.locator(".case-update")).to_be_in_viewport(ratio=1)
        self.page.evaluate("elapsedMs += 9500")
        self.second.fill("Still Finch. Doe returns after the bell.")
        self.compare.press("Enter")
        self.page.evaluate("elapsedMs += 5000")
        self.panel.get_by_role("button", name="Record my self-check").click()
        self.assertEqual(self.page.evaluate("log()[0].attempts[1].activeSeconds"), 20)

    def test_recovery_rejects_impossible_case_states(self):
        self.begin()

        def accepts(unlocked, fields):
            return self.page.evaluate("""([index, fields]) => {
                const state = structuredClone(snapshot);
                const row = state.paths[0].log[0];
                row.step = row.unlocked = index;
                Object.assign(row.attempts[1], fields);
                return compatible(state);
            }""", [unlocked, fields])

        locked = dict(initialDecision="Finch.", decisionLocked=True)
        compared = dict(locked, compared=True, beforeCriteria="Still Finch.")
        for index, valid in ((0, {}), (1, locked), (2, dict(compared, ok=True))):
            self.assertTrue(accepts(index, valid))
        for index, invalid in (
            (0, dict(response="Future answer")), (0, dict(beforeCriteria="Future answer")),
            (0, dict(hint=True)), (0, dict(confidence="unsure")), (0, dict(criteria=[True])),
            (1, dict(locked, compared=False)), (1, dict(locked, shown=True)),
            (1, dict(locked, tries=["Finch"])), (2, compared),
        ):
            with self.subTest(unlocked=index, fields=invalid):
                self.assertFalse(accepts(index, invalid))

    def test_pass_reason_survives_export_without_becoming_an_answer(self):
        self.begin()
        self.panel.get_by_text("Pass this decision", exact=True).press("Enter")
        reason = self.panel.locator(".case-pass textarea")
        self.assertEqual(reason.get_attribute("maxlength"), "400")
        note = "I lost track of the entrances."
        reason.fill(note)
        self.assertTrue(self.first.is_disabled())
        self.page.reload()
        self.assertEqual(reason.input_value(), note)
        reason.fill("")
        self.assertTrue(self.first.is_enabled())
        reason.fill(note)
        self.panel.get_by_role("button", name="Reveal without an answer").press("Enter")
        self.compare.press("Enter")
        self.page.wait_for_function("log()[0].attempts[1].compared")
        saved = self.export()
        self.assertTrue(saved["decisionLocked"])
        self.assertEqual(saved["initialDecision"], "")
        self.assertEqual(saved["passReason"], note)
        self.assertEqual(saved["beforeCriteria"], "")
        self.assertEqual(self.second.input_value(), "")
        self.assertEqual(self.reveal.count(), 0)

        # Even ticking every box after seeing the criteria cannot supply a missing decision.
        self.second.fill("I understand now.")
        criteria = self.panel.locator(".checklist input").all()
        self.assertEqual(len(criteria), 2)
        for checkbox in criteria:
            checkbox.check()
        self.panel.get_by_role("button", name="Record my self-check").click()
        self.panel.get_by_label("Explain it in your own words").fill("Doe and Finch both remain.")
        self.panel.get_by_role("button", name="Compare my reasoning").click()
        self.panel.get_by_role("button", name="I can explain it").click()
        self.assertFalse(self.page.evaluate("verdict(0).advance"))
        self.assertEqual(self.page.evaluate("recallOutcome(resolvedSteps(0)[1],log()[0].attempts[1])"), "revisit")
        self.assertIn(note, self.page.locator(".report .case-original").inner_text())

    def test_pass_requires_no_reason_and_connected_saves_keep_the_lock(self):
        server = WorkbookServer(self.book)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        # The connected workbook can only contact this temporary loopback server.
        self.page.route("**/*", lambda route: route.continue_()
                        if route.request.url.startswith(server.origin + server.route) else route.abort())
        self.page.context.set_offline(False)
        self.begin(server.origin + server.route)
        self.panel.get_by_text("Pass this decision", exact=True).press("Enter")
        self.panel.get_by_role("button", name="Reveal without an answer").press("Enter")
        reply = "Finch is still there at the bell."
        self.second.fill(reply)
        self.page.locator("#saveStatus").filter(has_text="Saved to your private workbook").wait_for(timeout=16000)
        _, progress = read_saved(self.book.read_text(encoding="utf-8"))
        saved = progress["paths"][0]["log"][0]["attempts"][1]
        self.assertTrue(saved["decisionLocked"])
        self.assertEqual(saved["initialDecision"], "")
        self.assertFalse(saved.get("passReason"))
        self.assertEqual(saved["response"], reply)
        self.page.reload()
        self.page.locator("#lesson").press("Enter")
        self.assertEqual(self.second.input_value(), reply)
        self.assertEqual(self.reveal.count(), 0)


if __name__ == "__main__":
    unittest.main()
