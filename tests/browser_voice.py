"""Exercise real MediaRecorder playback with Chromium's synthetic audio device."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import sync_playwright

from test_voice import DEMO, render, read_saved, evidence


class VoiceBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH"),
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.book = Path(temp.name) / "rehearsal.html"
        self.course = json.loads(DEMO.read_text(encoding="utf8"))
        self.book.write_text(render(self.course), encoding="utf8")
        self.page = self.browser.new_page(viewport={"width": 375, "height": 844})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5500)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda req: self.errors.append(req.url) if req.url.startswith("http") else None)
        self.page.add_init_script("""
          window.tracks=[];window.revoked=[];window.calls=0;
          const revoke=URL.revokeObjectURL.bind(URL);
          URL.revokeObjectURL=url=>{revoked.push(url);revoke(url)};
          const acquire=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
          navigator.mediaDevices.getUserMedia=async options=>{
            calls++;
            if(!options.audio||options.video)throw Error("Audio only");
            const stream=await acquire(options);
            tracks.push(stream.getTracks()[0]);return stream;
          };
        """)
        self.box = self.page.locator(".voice")
        self.player = self.box.locator("audio")

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth<=innerWidth"))

    def click(self, label):
        self.page.get_by_role("button", name=label).first.click()

    def open(self, mock=False):
        self.page.goto(self.book.as_uri())
        if mock:
            self.page.get_by_text(self.course["paths"][1]["detail"], exact=True).first.click()
        self.page.locator("#lesson").click()
        if mock:
            self.click("Start timed practice")
        self.box.wait_for()
        self.assertEqual(self.page.evaluate("calls"), 0)

    def record(self):
        self.box.get_by_role("button", name="Record", exact=True).press("Enter")
        self.page.locator(".voice[data-mode=recording]").wait_for()
        self.assertEqual(self.page.evaluate("tracks.at(-1).readyState"), "live")

    def take(self):
        self.record()
        self.page.wait_for_timeout(420)
        self.click("Stop recording")
        self.player.wait_for()
        self.assertEqual(self.page.evaluate("tracks.at(-1).readyState"), "ended")
        self.player.evaluate("e=>e.play()")
        self.assertTrue(self.player.evaluate("e=>e.currentSrc.startsWith('blob:')"))
        return self.player.get_attribute("src")

    def backup(self):
        with self.page.expect_download() as event:
            self.page.locator("#backup").click()
        return event.value.path().read_text(encoding="utf8")

    def test_takes_are_temporary_discardable_and_outside_progress(self):
        self.open()
        before = self.page.evaluate("log()")
        take = self.take()
        self.assertEqual(self.page.evaluate("log()"), before)
        self.assertNotIn(take, self.backup())
        self.assertNotIn(take, self.page.evaluate("JSON.stringify(localStorage)"))
        self.click("Discard take")
        self.assertIn(take, self.page.evaluate("revoked"))
        self.assertIsNone(self.player.get_attribute("src"))
        self.record()
        self.page.locator("#plan").click()
        self.assertTrue(self.page.evaluate("tracks.every(t=>t.readyState==='ended')"))
        self.page.locator("#lesson").click()
        self.assertTrue(self.player.is_hidden())
        self.assertEqual(self.page.evaluate("calls"), 2)

    def test_late_permission_cannot_restart_a_discarded_take(self):
        self.open()
        self.page.evaluate("""()=>{
          const acquire=navigator.mediaDevices.getUserMedia;
          navigator.mediaDevices.getUserMedia=()=>new Promise(resolve=>{
            window.complete=async()=>resolve(await acquire({audio:true}));
          });
        }""")
        self.click("Record")
        self.click("Cancel request")
        self.page.evaluate("complete()")
        self.page.wait_for_function("tracks.length===1 && tracks[0].readyState==='ended'")
        self.assertEqual(self.box.get_attribute("data-mode"), "idle")

    def test_denial_keeps_text_route_and_self_check_after_restore(self):
        self.page.set_viewport_size(dict(width=320, height=844))
        self.open()
        self.page.evaluate("()=>{navigator.mediaDevices.getUserMedia=async()=>{throw Error('denied')}}")
        self.click("Record")
        self.assertIn("unavailable", self.box.inner_text())
        for j in range(2):
            self.page.locator(".panel textarea").first.fill("Made up answer "+str(j))
            if not j:
                self.click("Hint")
                self.page.reload()
                self.assertEqual(self.page.locator(".panel textarea").first.input_value(), "Made up answer 0")
                self.assertEqual(self.page.evaluate("calls"), 0)
            self.page.get_by_text("Compare with the criteria", exact=True).click()
            self.page.locator(".checklist input").first.check()
            self.click("Record my self-check")
        self.page.locator(".panel textarea").first.fill("I used text only.")
        self.click("Compare my reasoning")
        self.click("I can explain it")
        info = evidence(*read_saved(self.backup()))
        a, b = info["history"][0]["checks"]
        self.assertTrue(a["hint"])
        self.assertEqual(a["response"], "Made up answer 0")
        self.assertEqual([a["status"], b["status"]], ["reported", "reported"])
        self.assertNotIn("blob:", json.dumps(info))

    def test_timed_mock_expires_without_ever_scoring_audio(self):
        start = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        self.page.clock.set_fixed_time(start)
        self.open(mock=True)
        self.record()
        self.page.clock.set_fixed_time(start+timedelta(minutes=5))
        self.page.locator(".mock-debrief").wait_for()
        self.assertEqual(self.page.evaluate("tracks[0].readyState"), "ended")
        self.assertTrue(self.page.evaluate("log()[0].attempts.every(a=>!a.ok&&!a.tries.length)"))
        self.assertEqual(self.page.locator("audio").count(), 0)

    def test_capture_stops_at_the_authored_limit(self):
        start = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        self.page.clock.set_fixed_time(start)
        self.open()
        self.record()
        self.page.wait_for_timeout(350)
        self.page.clock.set_fixed_time(start+timedelta(seconds=26))
        self.player.wait_for()
        self.assertEqual(self.page.evaluate("tracks[0].readyState"), "ended")
        self.assertIn("Microphone off", self.box.inner_text())

    def test_microphone_loss_recovers_without_granting_credit(self):
        self.open()
        self.record()
        self.page.evaluate("tracks[0].dispatchEvent(new Event('ended'))")
        self.assertIn("disconnected", self.box.inner_text())
        self.assertTrue(self.page.evaluate("tracks[0].readyState==='ended' && !log()[0].attempts[0].ok"))
        self.assertTrue(self.page.locator(".panel textarea").first.is_visible())
        self.assertTrue(self.player.is_hidden())

    def test_hide_and_reload_drop_all_playback(self):
        self.open()
        take = self.take()
        self.page.evaluate("window.dispatchEvent(new Event('pagehide'))")
        self.assertIn(take, self.page.evaluate("revoked"))
        self.assertTrue(self.player.is_hidden())
        self.record()
        self.page.reload()
        self.assertEqual(self.page.evaluate("calls"), 0)
        self.assertTrue(self.player.is_hidden())

    def test_no_recorder_keeps_equivalent_prompt_and_never_requests_access(self):
        self.page.add_init_script("window.MediaRecorder=undefined")
        self.open()
        self.assertIn("Recording is unavailable", self.box.inner_text())
        self.assertTrue(self.box.get_by_role("button", name="Record").count()==0)
        self.assertTrue(self.page.locator(".panel textarea").first.is_visible())


if __name__ == "__main__":
    unittest.main()
