# Author an interactive diagram

For data series, sequences or decisions use the [version 2 graph, timeline or scenario](explorers.md). For named geographic locations, use an [atlas map](maps.md). The version 1 format below gives direct control over geometry. Both use the same [strict review schema](visual.schema.json).

Use a `trace` with a `visual` when the learner can **change something, see a consequence and explain why**. Start with the relationship they need to understand. Choose controls they can name, a visible response and a number they can check. Ask for an informal prediction before the learner moves a slider. To record one as evidence, put a separate check or diagnostic probe before the trace. Budget the exploration within this trace. Use an independent question with a new example afterward.

Use plain text, a worked example or hands-on practice when a diagram adds little. For a physical, scientific or factual model, verify the relationship, limits, units and assumptions against the course material or [source guide](source-guide.md). If uncertain, omit the visual. Never turn an illustrative quantity into a real-world recommendation.

To test whether a diagram helps with independent work, use an [adaptive visual teaching option](adaptive-visuals.md) with a single stage instead of a demonstration trace.

## A complete step

Here a reader changes the spacing of marks on a strip. The second trace row adds a measuring line. This works with any course subject or with no subject set.

```json
{
  "kind": "trace",
  "label": "Test a prediction",
  "minutes": 3,
  "title": "Space five marks evenly",
  "prompt": "Five marks are 3 cm apart. Predict the distance from first to last before you change the spacing.",
  "lines": [
    ["Count the spaces.", "There is no gap before the first mark.", "Five marks enclose four spaces."],
    ["Double the spacing.", "Each of the four gaps grows from 3 to 6 cm.", "The total span doubles from 12 to 24 cm."]
  ],
  "visual": {
    "version": 1,
    "title": "Five marks on a strip",
    "description": "The first mark stays put. The other four move apart as the spacing grows. A measuring line appears under the full span on step two.",
    "controls": [{"name":"gap","label":"Spacing","unit":"cm","min":1,"max":7,"value":3}],
    "values": [{"name":"span","expr":"4*gap"}],
    "layers": [
      {"shape":"rect","coords":[10,62,300,56],"color":"muted","fill":"paper"},
      {"shape":"line","coords":["20+10*i*gap",74,"20+10*i*gap",106],"count":"5","color":"teal","width":3},
      {"shape":"line","coords":[20,132,"20+10*span",132],"when":"stage>=2","color":"blue"}
    ],
    "readouts": [{"label":"First to last","expr":"span","unit":"cm"}]
  }
}
```

## Version 1 contract

Provide only JSON data. Use one `visual` on an ungraded trace of 1–12 rows. Omit `figure`. Keep `lines` as complete [action, explanation, result] triples that work without the graphic. No external files, markup, code, free-form paths or links. Unknown fields in the visual fail validation. Use plain printable text. Limit title to 96 characters, description to 360, labels to 48 and units to 12. Describe what changes in words and use labels or position alongside color.

- `controls` has one or two integer sliders. Give each `name`, `label`, `min`, `max` and starting `value`. Optional `unit` defaults to `""` and `step` to 1. Keep min and max between −10000 and 10000. The positive step must reach both value and max from min. Multiply the numbers of possible positions, including both endpoints. Stay within 256 total combinations. Each control must change a shape or reading somewhere in the diagram. For fractional settings use a scaled integer and a named derived value.
- `values` defaults to `[]`. Give up to 16 derived quantities as `name` and `expr` in dependency order. Control and value names must be distinct, start with a lowercase ASCII letter and contain only lowercase ASCII letters, digits and underscores. Limit to 12 characters. Reserve `stage`, `i` and function names.
- `layers` draws 1–32 shapes in order, back to front. Give each `shape` and `coords`. Use 320 × 180 units. The origin is top left, x grows right and y grows down. Keep all geometry inside the canvas. Allow extra space for label widths, strokes and touch targets.
- `readouts` has 1–3 objects with `label` and `expr`. Optional `unit` defaults to `""` and `digits` to 0 (0–3 decimal places). Choose a meaningful measure and precision.

| Shape | Coordinates in order |
|---|---|
| `line` | x1, y1, x2, y2 |
| `rect` | left, top, width, height |
| `circle` | center x, center y, radius |
| `ellipse` | center x, center y, horizontal radius, vertical radius |
| `polygon`, `polyline` | Flat list of x,y pairs, up to 32 points. Use at least 3 for a polygon or 2 for a polyline. |
| `text` | Center x, baseline y. Set the separate `text` field to a fixed label of up to 32 characters. |

Optional layer fields are `color` (stroke or text, default `ink`), `fill` (default `none`), integer `width` (1–8, default 2), `count` (default `"1"`), `when` (default `"1"`) and `text` (empty except for text layers). Palette names are `ink`, `muted`, `paper`, `blue`, `teal`, `amber`, `rose`, `violet` and `none`. Use `count` for 0–64 copies, `i` for a copy index starting at 0 in coordinates or `when`, and `when` to hide a copy at zero. Keep 1–128 marks per frame.

### Expressions

Use short arithmetic strings (120 characters maximum) for coordinates, count, when and expr. A literal JSON integer also works in a workbook. Use numbers including decimal fractions, parentheses, control names, earlier values, `stage` (trace row starting at 1), `+ - * / %`, one comparison at a time (`< <= == != > >=`), `sin cos tan` in degrees, `sqrt abs floor ceil` with one argument or `min max` with two. Comparisons yield 1 or 0. Use a positive divisor for a repeating pattern, e.g. `i%4`. Keep intermediate results within ±1 billion. Break long calculations into named values. Avoid division by zero and undefined angles at **every** setting.

For a tutor review with a strict response schema, supply every field, including defaults. Write all coordinates, count, when and expressions as strings. Use empty strings for absent units and non-text layer text.

## Check and deliver

1. Check a typical case and both extremes by hand. Check one new case independent of the explanation. Keep the graphic out of quizzes, mock sessions and grading. Slider positions last through the trace and earn no credit.
2. With file tools, save just the `visual` object to a local file and run `python scripts/visual_engine.py visual.json --stages 2` from the skill directory, matching the number of rows. Building the full workbook performs the same check, including alternate routes. It precomputes the combinations locally. Reduce repetitions, layers or positions if compilation exceeds the work budget or 1 MB of frame data. A workbook supports up to 64 different diagrams and 3 MB of diagram data.
3. Build the workbook as usual and inspect the opening, extremes and stage changes. Check label placement, keyboard access, narrow screens and agreement with the prose. Fix errors and rebuild. A successful build checks the arithmetic and geometry, never the truth of the model.
4. If the host only supports text, use the same prediction and trace in chat with concrete before/after values. Offer the JSON to a compatible workbook builder when useful. Never claim interactive controls are running in a text-only chat.
