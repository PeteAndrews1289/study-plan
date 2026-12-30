"""Test the learner's reasoning before grading, offline and with a local reviewer."""
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import expect, sync_playwright

from engine_check import launch

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/study-plan"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import render
from revise_workbook import check_evidence, read_saved
from socratic import packet
from tutor_server import WorkbookServer


REASON = "Finch gets the light because the second arrival always wins."
PROBE = dict(focus="assumption", quote="the second arrival always wins",
             question="Which cue would make your rule about the second arrival fail?")
REPLY = "It fails if Finch leaves. A puppet that leaves is out for good."
FOLLOW = dict(focus="counterexample", quote="out for good",
              question="If a puppet came back before the bell, how would you count it?")


class SocraticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = sync_playwright().start()
        cls.addClassCleanup(api.stop)
        cls.browser = launch(api)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = Path(folder.name) / "stage.private.html"
        self.course = json.loads((SKILL / "references/starter.json").read_text(encoding="utf-8"))
        self.steps = self.course["paths"][0]["lessons"][0]["steps"]
        self.steps[0]["teaches"] = ["on-stage"]
        self.task = self.steps[1]
        self.task["learning"] = dict(purpose="apply", uses=["on-stage"])
        self.page = self.browser.new_page(offline=True, viewport={"width": 320, "height": 660})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(15000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.panel = self.page.locator(".lesson .panel")
        self.reason = self.panel.locator(".learning-reason > label textarea")
        self.box = self.panel.locator("details.socratic")
        self.prepare = self.box.get_by_role("button", name="Prepare a request")
        self.ask = self.box.get_by_role("button", name="Ask my tutor")
        self.response = self.box.locator("textarea.tutor-response")
        self.apply = self.box.get_by_role("button", name="Use this question")
        self.reply = self.box.locator("textarea.socratic-reply").last

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.locator("#saveAlert").is_hidden())
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def begin(self, reviewer=None):
        self.book.write_text(render(self.course), encoding="utf-8")
        url = self.book.as_uri()
        if reviewer:
            server = WorkbookServer(self.book, reviewer, provider="Stage reviewer")
            self.addCleanup(server.server_close)
            thread = threading.Thread(target=server.serve_forever, args=(0.02,))
            thread.start()
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            url = server.origin + server.route
            # Leave the local save/ask requests on the browser's normal network path.
            self.page.route(re.compile("^(?!" + re.escape(url) + ")"), lambda route: route.abort())
            self.page.context.set_offline(False)
        self.page.goto(url)
        self.page.locator("#lesson").press("Enter")
        self.assertEqual(self.box.count(), 0)
        for action in ("Next step", "Next step", "Continue"):
            self.panel.get_by_role("button", name=action).first.press("Enter")

    def open_dialogue(self):
        self.box.wait_for()
        if not self.box.evaluate("el=>el.open"):
            self.box.get_by_text("Test my reasoning", exact=True).press("Enter")

    def wait_for_saved_question(self):
        # A second edit can queue behind an in-flight save. Fail on a visible
        # sync error, and check the button separately from the save receipt.
        status = self.page.locator("#saveStatus")
        status.filter(has_text="Saved to your private workbook").or_(
            self.page.locator("#saveAlert:visible")
        ).first.wait_for(timeout=32000)
        self.assertEqual(status.inner_text(), "Saved to your private workbook")
        expect(self.ask).to_be_enabled()

    def manual_request(self):
        self.open_dialogue()
        self.prepare.click()
        request = self.box.locator("textarea.tutor-request")
        expect(request).to_be_visible()
        self.assertTrue(request.evaluate("el=>el.readOnly"))
        return request.input_value()

    def import_question(self, prompt):
        self.response.fill(json.dumps(prompt, ensure_ascii=False))
        self.apply.click()

    def attempt(self):
        return self.page.evaluate("log()[0].attempts[1]")

    def saved(self, file):
        _, progress = read_saved(file.read_text(encoding="utf-8"))
        return progress["paths"][0]["log"][0]["attempts"][1]

    def assert_portable(self, dialogue):
        with self.page.expect_download() as download:
            self.page.locator("#backup").click()
        exported = self.book.with_name("export.private.html")
        download.value.save_as(exported)
        self.assertEqual(self.saved(exported)["dialogue"], dialogue)
        self.page.goto(exported.as_uri())
        self.assertEqual(self.attempt()["dialogue"], dialogue)

    def test_right_choice_for_the_wrong_reason_can_be_challenged_before_feedback(self):
        self.begin()
        self.panel.locator("button.choice").nth(1).press("Space")
        self.reason.fill(REASON)
        request = self.manual_request()
        visible = dict(prompt=self.task["prompt"], choices=self.task["choices"], reasoning=REASON, previous=[])
        self.assertEqual(json.loads(request), packet(visible))
        self.assertFalse(self.attempt()["hint"])
        self.import_question(PROBE)
        expect(self.box).to_contain_text(PROBE["question"])
        expect(self.box.locator(".socratic-question")).to_be_focused()
        expect(self.box.locator(".socratic-question")).to_be_in_viewport()
        self.assertNotIn(self.task["feedback"][1], self.panel.inner_text())
        self.assertEqual(self.attempt()["tries"], [])
        self.assertFalse(self.attempt()["ok"])
        self.reply.fill(REPLY)
        self.reason.fill("I should track exits too.")
        self.assertEqual(self.box.locator(".socratic-source").input_value(), "reply")
        request = self.manual_request()
        self.assertEqual(json.loads(request)["evidence"]["reasoning"], REPLY)
        self.assertIn(PROBE["question"], request)
        self.import_question(FOLLOW)
        expect(self.box).to_contain_text(FOLLOW["question"])
        revision = "Track all entrances, exits and returns up to the bell."
        self.reply.fill(revision)
        dialogue = [dict(PROBE, reasoning=REASON, reply=REPLY),
                    dict(FOLLOW, reasoning=REPLY, reply=revision)]
        self.assertEqual(self.attempt()["dialogue"], dialogue)
        self.assertFalse(self.prepare.is_visible())
        self.panel.get_by_role("button", name="Check my answer").press("Enter")
        saved = self.attempt()
        self.assertTrue(saved["ok"] and saved["hint"])
        self.assertEqual(saved["hintAfter"], 0)
        self.assertEqual(saved["tries"], [1])
        self.assertEqual(check_evidence(self.task, saved, {})["status"], "supported")
        self.assertEqual(self.reply.count(), 0)
        self.assert_portable(dialogue)
        self.page.emulate_media(media="print")
        self.assertNotIn(PROBE["question"], self.panel.inner_text())
        self.assertNotIn(revision, self.panel.inner_text())

    def test_legacy_choice_offers_a_reasoning_field_only_on_request(self):
        del self.task["learning"]
        self.begin()
        self.assertEqual(self.panel.locator("textarea").count(), 0)
        self.open_dialogue()
        field = self.box.get_by_label("What do you think, and why?")
        field.fill(REASON)
        self.assertIn(REASON, self.manual_request())
        self.import_question(PROBE)
        self.reply.fill("An exit could reverse my prediction.")
        self.panel.locator("button.choice").nth(1).click()
        self.panel.get_by_role("button", name="Check my answer").click()
        self.assertEqual(check_evidence(self.task, self.attempt(), {})["beforeFeedback"], REASON)
        self.assert_portable(self.attempt()["dialogue"])

    def test_revising_the_main_explanation_can_replace_a_follow_up_reply(self):
        self.steps[1] = dict(kind="answer", objectiveId="cast", label="Decide", minutes=2,
                             title="At the bell", prompt=self.task["prompt"], learning=self.task["learning"],
                             answers=["Finch"], hint="Check each departure against the entrances.",
                             success="Only Finch remains.", retry="Look again at the two exits.")
        self.begin()
        self.reason.fill(REASON)
        self.manual_request()
        self.import_question(PROBE)
        self.assertEqual(self.reply.input_value(), "")
        self.reason.fill(REPLY)
        evidence = json.loads(self.manual_request())["evidence"]
        original = dict(PROBE, reasoning=REASON, reply="")
        self.assertEqual(evidence["previous"], [original])
        self.assertTrue(evidence["revised"])
        self.assertEqual(evidence["reasoning"], REPLY)
        self.import_question(FOLLOW)
        self.reply.fill("An entrance after an exit adds that puppet again.")
        dialogue = [original, dict(FOLLOW, reasoning=REPLY, reply=self.reply.input_value(), revised=True)]
        self.page.reload()
        self.assertEqual(self.attempt()["dialogue"], dialogue)
        self.assertEqual(self.reason.input_value(), REPLY)
        self.assert_portable(dialogue)

    def test_a_tutor_can_stop_questioning_without_grading_or_marking_help(self):
        self.begin()
        self.reason.fill("Both Doe and Hare exit. Finch has no exit before the bell.")
        self.manual_request()
        self.import_question(dict(focus="done", quote="", question=""))
        saved = self.attempt()
        self.assertNotIn("dialogue", saved)
        self.assertFalse(saved["ok"] or saved["hint"] or saved["tries"])
        self.assertEqual(self.box.locator(".socratic-question").count(), 0)
        self.assertNotIn(self.task["feedback"][1], self.panel.inner_text())
        self.panel.locator("button.choice").nth(1).click()
        self.panel.get_by_role("button", name="Check my answer").click()
        self.assertEqual(check_evidence(self.task, self.attempt(), {})["status"], "independent")

    def test_hidden_choices_stay_private_and_an_imported_question_can_use_another_language(self):
        self.task["coach"] = dict(commitFirst=True)
        self.begin()
        self.assertEqual(self.box.count(), 0)
        self.panel.locator(".coach-commit textarea").fill("I think Finch is still on the stage.")
        self.panel.get_by_role("button", name="Show choices").click()
        self.reason.fill("第二位登場的角色一定會留下。")
        request = self.manual_request()
        self.assertNotIn("I think Finch is still on the stage.", request)
        question = "哪一個動作可能讓第二位登場的角色不在場？"
        self.import_question(dict(focus="assumption", quote="一定會留下", question=question))
        self.reply.fill("離場")
        self.page.reload()
        self.assertEqual(self.attempt()["dialogue"][0]["question"], question)
        self.assertEqual(self.attempt()["dialogue"][0]["reply"], "離場")

    def test_bad_question_or_edit_after_export_does_not_consume_a_turn(self):
        self.begin()
        self.reason.fill(REASON)
        self.manual_request()
        self.response.fill(" ")
        self.apply.click()
        self.assertNotIn("dialogue", self.attempt())
        self.assertFalse(self.attempt()["hint"])
        self.response.fill('{"focus":"transfer",' + json.dumps(PROBE)[1:])
        self.apply.click()
        self.assertNotIn("dialogue", self.attempt())
        for bad in (dict(PROBE, quote="a made-up claim"), dict(PROBE, question="Why? What else?"),
                    dict(PROBE, question="Go to https://invalid.example/ for help?"),
                    dict(PROBE, grade="independent")):
            self.import_question(bad)
            self.assertNotIn("dialogue", self.attempt())
            self.assertFalse(self.attempt()["hint"])
        self.response.fill(json.dumps(PROBE))
        self.reason.fill(REASON + " Unless there is an exit.")
        self.assertEqual(self.apply.count(), 0)
        self.assertNotIn("dialogue", self.attempt())
        self.panel.locator("button.choice").nth(1).click()
        self.panel.get_by_role("button", name="Check my answer").click()
        self.assertEqual(check_evidence(self.task, self.attempt(), {})["status"], "independent")
        self.assertFalse(self.prepare.is_visible())

    def test_manual_import_accepts_a_single_fenced_object_with_escaped_quotes(self):
        self.begin()
        self.reason.fill(REASON)
        self.manual_request()
        probe = dict(PROBE, question='What happens to your "second arrival" rule if the cast changes?')
        fenced = "```json\n" + json.dumps(probe) + "\n```"
        for invalid in ("A tip\n" + fenced, fenced + "\n" + fenced):
            self.response.fill(invalid)
            self.apply.click()
            self.assertNotIn("dialogue", self.attempt())
        self.response.fill(fenced)
        self.apply.click()
        self.assertEqual(self.attempt()["dialogue"][0]["question"], probe["question"])

    def test_case_waits_for_reveal_and_closes_dialogue_at_comparison(self):
        self.steps[1] = dict(kind="practice", objectiveId="cast", label="Decide", minutes=2,
                             title="At the bell", prompt="Who is present at the bell?",
                             code="Doe enters. Finch enters. Doe exits. Bell!",
                             hint="Cross off each departure.",
                             caseUpdate=dict(title="A late cue", evidence="Doe returns after the bell.",
                                             prompt="Who gets the light now, and why?"),
                             criteria=["I lit Finch.", "I ignored the late return."])
        task = self.steps[1]
        self.begin()
        initial = "Finch remains."
        self.panel.locator(".case-initial textarea").fill(initial)
        self.assertEqual(self.box.count(), 0)
        self.panel.get_by_role("button", name="Reveal update").click()
        response = self.panel.locator(".case-update + label textarea")
        response.fill("Doe returns, so everyone gets the light.")
        request = self.manual_request()
        for text in [initial, task["code"], *task["caseUpdate"].values()]:
            self.assertIn(text, request)
        for text in [task["hint"], *task["criteria"]]:
            self.assertNotIn(text, request)
        self.import_question(dict(focus="evidence", quote="Doe returns",
                                  question="When is Doe back relative to the bell?"))
        self.reply.fill("After the bell.")
        response.fill("Finch alone at the bell.")
        self.page.reload()
        self.open_dialogue()
        self.assertEqual(self.reply.input_value(), "After the bell.")
        self.assertNotIn(task["hint"], self.panel.inner_text())
        self.assertEqual(self.attempt()["dialogue"][0]["reply"], "After the bell.")
        self.panel.get_by_text("Compare with the criteria", exact=True).click()
        self.assertEqual(self.attempt()["beforeCriteria"], response.input_value())
        self.assertEqual(self.attempt()["initialDecision"], initial)
        self.assertEqual(self.reply.count(), 0)
        self.assertFalse(self.prepare.is_visible())

    def test_connected_tutor_only_receives_the_saved_question_and_explanation(self):
        calls = []

        def reviewer(info):
            calls.append(info)
            return PROBE if len(calls) == 1 else FOLLOW

        self.begin(reviewer)
        self.open_dialogue()
        self.reason.fill("   ")
        expect(self.ask).to_be_disabled()
        self.reason.fill(REASON)
        self.wait_for_saved_question()
        self.assertEqual(calls, [])
        self.ask.click()
        expect(self.box).to_contain_text(PROBE["question"], timeout=12000)
        self.assertEqual(calls, [dict(socratic=dict(prompt=self.task["prompt"], choices=self.task["choices"],
                                                     reasoning=REASON, previous=[]))])
        response = "An exit by the second puppet would make that rule fail."
        self.reply.fill(response)
        self.reason.fill(REPLY)
        self.box.locator("select.socratic-source").select_option("revision")
        self.wait_for_saved_question()
        self.ask.click()
        expect(self.box).to_contain_text(FOLLOW["question"], timeout=12000)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[-1]["socratic"]["reasoning"], REPLY)
        self.assertTrue(calls[-1]["socratic"]["revised"])
        self.assertEqual(calls[-1]["socratic"]["previous"], [dict(PROBE, reasoning=REASON, reply=response)])
        expect(self.page.locator("#saveStatus")).to_contain_text("Saved to your private workbook", timeout=16000)
        self.assertEqual(self.saved(self.book)["dialogue"], self.attempt()["dialogue"])
        self.page.reload()
        self.page.locator("#lesson").press("Enter")
        self.assertEqual(len(self.attempt()["dialogue"]), 2)
        self.assertEqual(len(calls), 2)

    def test_delayed_reply_cannot_be_attached_to_a_new_draft(self):
        self.begin(lambda _: PROBE)
        self.reason.fill(REASON)
        self.open_dialogue()
        self.wait_for_saved_question()
        # The same short quote still appears, but the complete thought has changed.
        revision = REASON + " Unless there is an exit."

        def delayed(route):
            self.reason.fill(revision)
            route.fulfill(json=PROBE)

        self.page.route("**/socratic", delayed, times=1)
        with self.page.expect_response("**/socratic"):
            self.ask.click()
        self.wait_for_saved_question()
        self.assertEqual(self.attempt()["reasoning"], revision)
        self.assertNotIn("dialogue", self.attempt())
        self.assertFalse(self.attempt()["hint"])
        self.assertNotIn(PROBE["question"], self.panel.inner_text())


if __name__ == "__main__":
    unittest.main()
