"""Exercise the actual offline workbook without a model or network."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/study-plan/scripts"))
from build_workbook import render
from revise_workbook import read_saved


class InteractiveVisuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = Path(folder.name) / "fieldbook.html"
        self.page = self.browser.new_page(viewport={"width": 1330, "height": 900})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(3000)
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.on("request", lambda req: self.errors.append(req.url) if req.url.startswith("http") else None)
        self.course = json.loads((ROOT / "examples/visuals/fieldbook.json").read_text(encoding="utf8"))
        self.panel = self.page.locator(".panel")
        self.plate = self.panel.locator(".visual-study")
        self.readouts = self.plate.locator(".visual-readouts strong")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def start(self, index=0):
        self.book.write_text(render(self.course), encoding="utf8")
        self.page.goto(self.book.as_uri())
        if index:
            self.page.get_by_text(self.course["paths"][index]["detail"], exact=True).first.click()
        self.page.locator(".hero-start .btn").click()

    def click(self, name):
        self.panel.get_by_role("button", name=name).click()

    def fits(self):
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_preview_plays_every_compiled_frame_and_exports_only_the_current_visual(self):
        page = self.page
        page.goto((ROOT / "examples/visuals/index.html").as_uri())
        count = page.evaluate("""() => {
          const plans=JSON.parse(document.getElementById('visuals').textContent);
          let visited=0;
          plans.forEach(([stages,spec,plan],i)=>{
            document.querySelectorAll('nav button')[i].click();
            const size=plan.frames.length/(plan.staged?stages:1);
            for(let j=0;j<plan.frames.length;j++){
              if(j && j%size===0)document.getElementById('next').click();
              const sliders=[...document.querySelectorAll('input[type=range]')];
              let key=j%size;
              for(let k=sliders.length-1;k>=0;k--){
                const {min,max,step=1}=spec.controls[k];
                const span=1+(max-min)/step;
                sliders[k].value=min+(key%span)*step;
                sliders[k].dispatchEvent(new Event('input'));
                key=Math.floor(key/span);
              }
              const [marks,readings]=plan.frames[j];
              const values=[...document.querySelectorAll('.visual-readouts strong')];
              if(marks.length!==document.querySelectorAll('.visual-plot svg>*').length ||
                 !readings.every((s,n)=>values[n].textContent.startsWith(s)))throw Error([i,j]);
              visited++;
            }
          });
          return visited;
        }""")
        self.assertEqual(count, 269)
        page.locator("#source summary").click()
        with page.expect_download() as event:
            page.locator(".download").click()
        data = json.loads(event.value.path().read_text(encoding="utf8"))
        self.assertEqual(data, self.course["paths"][-1]["lessons"][0]["steps"][0]["visual"])
        page.get_by_role("link", name="Open workbook").click()
        self.assertTrue(page.locator(".hero-start").is_visible())

    def test_keyboard_updates_are_temporary_across_steps_and_backups(self):
        self.start()
        slider = self.plate.get_by_role("slider", name="Sun above the horizon")
        self.assertEqual(self.readouts.inner_text(), "2.00 m")
        before = self.page.evaluate("log()")
        slider.press("End")
        self.assertEqual(self.readouts.inner_text(), "0.35 m")
        self.assertEqual(slider.get_attribute("aria-valuetext"), "80°")
        self.assertEqual(self.page.evaluate("log()"), before)
        initial = self.plate.locator("svg line").count()
        self.click("Next step")
        self.assertEqual(self.plate.locator("svg line").count(), initial+3)
        self.assertEqual(slider.input_value(), "80")
        self.assertNotIn("3.46 m", self.panel.inner_text())
        self.panel.get_by_text("See the explanation").click()
        self.assertIn("3.46 m", self.panel.inner_text())
        with self.page.expect_download() as event:
            self.page.locator("#backup").click()
        private = self.book.with_name("saved.private.html")
        event.value.save_as(private)
        course, saved = read_saved(private.read_text(encoding="utf8"))
        self.assertEqual(course, self.course)
        self.assertEqual(saved["paths"][0]["log"], self.page.evaluate("log()"))
        self.page.goto(private.as_uri())
        self.assertEqual(self.plate.locator("svg line").count(), initial+3)
        self.assertEqual(slider.input_value(), "45")
        slider.press("Home")
        self.assertEqual(self.readouts.inner_text(), "5.49 m")
        self.click("Reset inputs")
        self.assertEqual(slider.input_value(), "45")
        self.click("Next step")
        self.click("Continue")
        self.assertEqual(self.plate.count(), 0)
        self.assertIn("Try a new post", self.panel.inner_text())

    def test_two_sliders_grid_and_reset_on_phone(self):
        self.page.set_viewport_size(dict(width=320, height=780))
        self.start(2)
        self.assertEqual(self.readouts.all_text_contents(), ["4", "4", "16"])
        margin = self.plate.get_by_role("slider", name="Minimum edge margin")
        gap = self.plate.get_by_role("slider", name="Gap between prints")
        for slider in (margin, gap):
            slider.press("ArrowRight")
            self.fits()
        self.assertEqual(self.readouts.all_text_contents(), ["3", "3", "9"])
        margin.press("ArrowRight")
        self.assertEqual(self.readouts.all_text_contents(), ["3", "2", "6"])
        self.assertEqual(self.plate.locator("polygon").count(), 12)
        self.click("Reset inputs")
        self.assertEqual(self.plate.locator("polygon").count(), 32)
        self.fits()

    def test_literal_labels_and_subject_independence(self):
        self.course["subject"] = "language"
        literal = "</text><script>throw 1</script>"
        spec = self.course["paths"][1]["lessons"][0]["steps"][0]["visual"]
        spec["layers"].append(dict(shape="text", text=literal, coords=[160, 110]))
        self.start(1)
        self.assertEqual(self.plate.locator("svg text").last.text_content(), literal)
        self.assertEqual(self.plate.locator("script").count(), 0)
        self.assertEqual(self.plate.get_by_role("img").get_attribute("aria-label"), spec["description"])
        self.plate.get_by_role("slider", name="Warp on top").press("ArrowRight")
        self.assertEqual(self.readouts.all_text_contents(), ["3", "66.7%"])
        for width in (320, 414, 800, 1330):
            self.page.set_viewport_size(dict(width=width, height=900))
            self.fits()

    def test_text_trace_survives_a_missing_table(self):
        self.book.write_text(render(self.course).replace('id="visuals"', 'id="missing"'), encoding="utf8")
        self.page.goto(self.book.as_uri())
        self.page.locator(".hero-start .btn").click()
        self.assertEqual(self.plate.count(), 0)
        self.assertIn("Start at 45°", self.panel.inner_text())
        self.click("Next step")
        self.assertIn("Compare 30°", self.panel.inner_text())


if __name__ == "__main__":
    unittest.main()
