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

    def explorers(self):
        self.course = json.loads((ROOT / "examples/visuals/relations.json").read_text(encoding="utf8"))
        return self.course["paths"]

    def atlas(self):
        self.course = json.loads((ROOT / "examples/visuals/atlas.json").read_text(encoding="utf8"))
        return self.course["paths"]

    def test_forced_colors_preserve_mark_contrast_only_inside_the_plot(self):
        self.page.emulate_media(forced_colors="active", color_scheme="dark")
        self.start()
        plot = self.plate.locator(".visual-plot")
        self.assertEqual(plot.evaluate("el => getComputedStyle(el).backgroundColor"), "rgb(255, 253, 246)")
        style = "el => getComputedStyle(el).forcedColorAdjust"
        self.assertEqual(plot.locator("svg").evaluate(style), "none")
        self.assertEqual(self.plate.locator("input").first.evaluate(style), "auto")

    def test_mobile_instruction_precedes_the_instrument_and_help_stays_reachable(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.course["lessonNote"] = "Try a second example with the same measurement."
        self.start()
        prompt = self.panel.locator(".instrument-step")
        self.assertLess(prompt.bounding_box()["y"], self.plate.bounding_box()["y"])
        self.assertLess(prompt.bounding_box()["y"], 755)
        self.assertLess(self.plate.bounding_box()["y"], self.panel.locator(".instrument-note").bounding_box()["y"])
        self.assertEqual(self.page.locator(".rail h3").count(), 0)
        self.page.locator(".study-note summary").click()
        self.assertTrue(self.page.get_by_text(self.course["lessonNote"], exact=True).is_visible())
        self.fits()

    def test_map_exploration_never_scores_or_persists_but_survives_trace_steps(self):
        self.atlas()
        self.start()
        before = self.page.evaluate("log()")
        self.click("Locate Lyon")
        self.assertIn("391 km from Paris", self.panel.locator(".atlas-summary").inner_text())
        self.panel.get_by_role("combobox", name="Distance from").select_option(label="Barcelona")
        self.assertIn("532 km from Barcelona", self.panel.locator(".atlas-summary").inner_text())
        zoom = self.panel.get_by_role("button", name="Zoom in")
        self.assertTrue(zoom.evaluate("""b => {
          const style = getComputedStyle(b);
          return b.offsetWidth >= 40 && b.offsetHeight >= 40 &&
            style.color === 'rgb(24, 56, 56)' && style.backgroundColor === 'rgb(255, 254, 249)';
        }"""))
        self.click("Zoom in")
        svg = self.panel.locator(".atlas-surface svg")
        view = svg.get_attribute("viewBox")
        self.panel.locator(".atlas-surface").press("ArrowRight")
        self.assertNotEqual(view, svg.get_attribute("viewBox"))
        self.assertEqual(before, self.page.evaluate("log()"))
        self.click("Next step")
        self.assertIn("532 km from Barcelona", self.panel.locator(".atlas-summary").inner_text())
        self.assertIn("400 240", svg.get_attribute("viewBox"))
        with self.page.expect_download() as event:
            self.page.locator("#backup").click()
        saved = self.book.with_name("atlas.private.html")
        event.value.save_as(saved)
        course, state = read_saved(saved.read_text(encoding="utf8"))
        self.assertEqual(course, self.course)
        self.assertEqual(state["paths"][0]["log"], self.page.evaluate("log()"))
        self.page.goto(saved.as_uri())
        self.assertEqual(svg.get_attribute("viewBox"), "0 0 800 480")
        self.assertIn("Paris", self.panel.locator(".atlas-summary").inner_text())
        self.click("Next step")
        self.click("Continue")
        self.assertFalse(self.panel.locator(".atlas").count())
        self.assertIn("Oak depot", self.panel.inner_text())
        self.panel.locator("input").fill("70")
        self.click("Check answer")
        self.assertTrue(self.panel.get_by_role("button", name="Continue").is_visible())

    def test_atlas_text_route_is_complete_offline_and_keyboard_operable(self):
        self.atlas()
        self.page.set_viewport_size(dict(width=320, height=800))
        self.start(2)
        self.fits()
        self.panel.locator(".atlas-row").nth(1).press("Enter")
        self.assertIn("1,150 km from Suva", self.panel.locator(".atlas-summary").inner_text())
        self.click("Zoom in")
        self.click("Zoom in")
        self.panel.locator(".atlas-row").last.press("Space")
        self.assertTrue(self.panel.get_by_role("button", name="Locate Auckland").is_visible())
        self.click("Fit all places")
        self.assertEqual(self.panel.locator(".atlas-pin:visible").count(), 3)
        self.click("Reset map")
        self.assertIn("Suva", self.panel.locator(".atlas-summary").inner_text())
        self.panel.locator(".atlas-source summary").press("Enter")
        text = self.panel.locator(".atlas-source").inner_text()
        for part in ("Natural Earth", "Samoa", "NE 1159151197", "171.7686°W", "printer"):
            self.assertIn(part, text)
        self.fits()

    def test_keyboard_at_map_and_step_limits(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 600})
        p.goto((ROOT / "examples/visuals/maps.html").as_uri())
        zoom = p.get_by_role("button", name="Zoom in")
        zoom.press("Enter")
        p.keyboard.press("Enter")
        self.assertTrue(zoom.is_disabled())
        self.assertEqual(p.locator(".atlas-surface:focus").count(), 1)
        p.keyboard.press("Home")
        self.assertTrue(p.get_by_role("button", name="Fit all places").is_disabled())
        zoom.press("Enter")
        p.get_by_role("button", name="Fit all places").press("Enter")
        self.assertEqual(p.locator(".atlas-surface:focus").count(), 1)
        p.locator("#next").press("Enter")
        p.locator("#prev").press("Enter")
        self.assertEqual(p.locator("#next:focus").count(), 1)
        self.fits()

    def test_atlas_gallery_and_data_export(self):
        paths = self.atlas()
        self.page.goto((ROOT / "examples/visuals/maps.html").as_uri())
        for i, path in enumerate(paths):
            self.page.locator("nav button").nth(i).click()
            for width in (320, 390, 768, 1330):
                self.page.set_viewport_size(dict(width=width, height=900))
                self.fits()
                if i==1:
                    self.page.get_by_role("button", name="Locate Lima").click()
                    self.assertIn("Lima", self.page.locator(".atlas-summary").inner_text())
                self.assertTrue(self.page.locator(".atlas-lon span").evaluate_all(
                    "els=>els.length>0 && els.every(el=>el.getBoundingClientRect().height<24)"))
            self.page.locator("#source summary").click()
            with self.page.expect_download() as event:
                self.page.locator(".download").click()
            self.assertEqual(json.loads(event.value.path().read_text(encoding="utf8")),
                             path["lessons"][0]["steps"][0]["visual"])
            self.page.locator("#source summary").click()
        self.page.get_by_role("link", name="Open workbook").click()
        self.assertTrue(self.page.locator(".hero-start").is_visible())

    def test_graph_discrete_samples_click_keyboard_backup_and_transfer(self):
        self.explorers()
        self.start()
        slider = self.panel.get_by_role("slider", name="Elapsed time")
        before = self.page.evaluate("log()")
        legend = self.panel.locator(".graph-legend b")
        self.assertEqual(legend.all_text_contents(), ["0 m", "0 m"])
        slider.press("ArrowRight")
        self.assertEqual(legend.all_text_contents(), ["150 m", "210 m"])
        self.panel.locator(".graph-plot").click()
        self.assertEqual(legend.all_text_contents(), ["600 m", "600 m"])
        slider.press("End")
        self.assertEqual(legend.all_text_contents(), ["1200 m", "1260 m"])
        self.assertEqual(slider.get_attribute("aria-valuetext"), "8 min")
        self.panel.get_by_text("View data table").click()
        self.assertEqual(self.panel.locator(".graph-table tbody tr").count(), 9)
        self.assertEqual(self.page.evaluate("log()"), before)
        self.click("Next step")
        self.assertEqual(slider.input_value(), "8")
        with self.page.expect_download() as event:
            self.page.locator("#backup").click()
        saved = self.book.with_name("case.private.html")
        event.value.save_as(saved)
        course, state = read_saved(saved.read_text(encoding="utf8"))
        self.assertEqual(course, self.course)
        self.assertEqual(state["paths"][0]["log"], self.page.evaluate("log()"))
        self.page.goto(saved.as_uri())
        self.assertEqual(slider.input_value(), "0")
        self.assertIn("Find the tie", self.panel.inner_text())
        self.click("Next step")
        self.click("Continue")
        self.assertEqual(self.panel.locator(".explorer").count(), 0)
        self.assertIn("Lio runs", self.panel.inner_text())

    def test_archive_keyboard_and_proportional_ruler(self):
        self.explorers()
        self.page.set_viewport_size(dict(width=375, height=900))
        self.start(1)
        events = self.panel.locator(".time-event")
        self.assertEqual(events.count(), 5)
        self.assertTrue(self.panel.locator(".time-list").evaluate("el=>el.scrollHeight<=el.clientHeight"))
        before = self.page.evaluate("log()")
        events.nth(1).click()
        events.nth(1).press("ArrowDown")
        self.assertEqual(self.panel.locator(".time-intervals b").all_text_contents(), ["6 days", "9 days"])
        self.assertEqual(events.nth(2).get_attribute("aria-pressed"), "true")
        events.nth(2).press("End")
        self.assertIn("post office", self.panel.locator(".time-note").inner_text())
        self.panel.locator(".time-track").click()
        self.assertEqual(events.nth(3).get_attribute("aria-pressed"), "true")
        self.assertEqual(self.page.evaluate("log()"), before)
        self.click("Next step")
        self.assertEqual(events.nth(3).get_attribute("aria-pressed"), "true")
        self.click("Reset timeline")
        self.assertEqual(events.first.get_attribute("aria-pressed"), "true")
        self.fits()

    def test_scenario_order_and_metric_changes_never_create_evidence(self):
        self.explorers()
        self.start(2)
        before = self.page.evaluate("log()")
        metrics = self.panel.locator(".cause-metrics b")
        options = self.panel.locator(".cause-option")
        self.assertEqual(metrics.all_text_contents(), ["24 m²", "56 seats"])
        options.nth(1).press("Enter")
        self.assertEqual(metrics.all_text_contents(), ["30 m²", "48 seats"])
        options.nth(3).click()
        self.assertEqual(metrics.all_text_contents(), ["34 m²", "44 seats"])
        options.nth(0).click()
        self.assertEqual(metrics.all_text_contents(), ["28 m²", "52 seats"])
        self.assertIn("-4 seats from start", self.panel.inner_text())
        self.panel.get_by_text("Compare with starting choices").click()
        self.assertIn("56 seats", self.panel.locator(".cause-start").inner_text())
        self.assertEqual(self.page.evaluate("log()"), before)
        self.click("Next step")
        self.assertEqual(metrics.all_text_contents(), ["28 m²", "52 seats"])
        self.click("Reset scenario")
        self.assertEqual(metrics.all_text_contents(), ["24 m²", "56 seats"])
        self.assertTrue(self.panel.locator(".cause-start").is_hidden())

    def test_public_explorer_gallery_and_clean_json_download(self):
        paths = self.explorers()
        self.page.goto((ROOT / "examples/visuals/explore.html").as_uri())
        for i, path in enumerate(paths):
            self.page.locator("nav button").nth(i).click()
            for width in (320, 390, 768, 1330):
                self.page.set_viewport_size(dict(width=width, height=900))
                self.fits()
                if not i:
                    self.assertTrue(self.page.locator(".graph-grid span").evaluate_all(
                        "els=>els.length===5 && els.every(el=>el.getBoundingClientRect().height<24)"))
            self.page.locator("#source summary").click()
            with self.page.expect_download() as event:
                self.page.locator(".download").click()
            data = json.loads(event.value.path().read_text(encoding="utf8"))
            self.assertEqual(data, path["lessons"][0]["steps"][0]["visual"])
            self.page.locator("#source summary").click()
        self.page.get_by_role("link", name="Open workbook").click()
        self.assertTrue(self.page.locator(".hero-start").is_visible())

    def test_ordinal_and_qualitative_cases_do_not_invent_numbers(self):
        paths = self.explorers()
        self.course["subject"] = "unfamiliar"
        timeline = paths[1]["lessons"][0]["steps"][0]["visual"]
        timeline["unit"] = ""
        scenario = paths[2]["lessons"][0]["steps"][0]["visual"]
        scenario["metrics"] = []
        literal = "</script><img src=x onerror=alert(1)>"
        for item in scenario["outcomes"]:
            item["values"] = []
            item["mechanism"] = literal
        self.start(1)
        self.panel.locator(".time-event").last.click()
        self.assertEqual(self.panel.locator(".time-track,.time-intervals").count(), 0)
        self.page.evaluate("localStorage.clear()")
        self.start(2)
        self.panel.locator(".cause-option").last.click()
        self.assertEqual(self.panel.locator(".cause-explanation p").inner_text(), literal)
        self.assertEqual(self.panel.locator(".cause-flow img,.cause-metrics").count(), 0)

    def test_irregular_domains_constant_series_and_long_labels(self):
        paths = self.explorers()
        graph = paths[0]["lessons"][0]["steps"][0]["visual"]
        graph["x"]["points"] = [-7, -6, 3]
        graph["series"] = [dict(label="W"*48, expr="-2"), dict(label="B", expr="-2")]
        self.page.set_viewport_size(dict(width=320, height=750))
        self.start()
        box = self.panel.locator(".graph-plot")
        box.click(position={"x": int(box.bounding_box()["width"]*.12), "y": 50})
        self.assertEqual(self.panel.get_by_role("slider").get_attribute("aria-valuetext"), "-6 min")
        self.assertEqual(self.panel.locator(".graph-legend b").all_text_contents(), ["-2 m", "-2 m"])
        self.assertNotIn("NaN", box.inner_html())
        self.fits()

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
