# Graphs, timelines and cause-and-effect scenarios

Start with the reasoning the learner needs to practice. Use a graph for a quantitative comparison, a timeline to inspect sequence or intervals, and a scenario to predict what follows a choice. Use a [version 1 diagram](visuals.md) to show geometry or motion. For geographic comparisons, use a [map](maps.md) with place records from the offline atlas. Prefer a plain exercise if the interaction adds little.

## Deliver a lesson

For an ungraded demonstration, follow the trace instructions below. To [test an explanation against a fresh task](adaptive-visuals.md), put the same visual object on a visual teaching option instead.

1. Ask for a prediction. Put exactly one of the JSON objects below in the `visual` field of an ungraded `trace`. Give the step its normal `kind`, `label`, `minutes`, `title`, `prompt` and `lines`. Write 1–12 lines as [action, explanation, result] triples. Make each action specific. Each explanation and result should work in text alone. Omit `figure`. Do not expose a later answer.
2. Keep exploration inside the time limit. Follow with a separate, fresh check. Selecting a point, event or option never counts as a graded response. Selections persist through the trace rows and reset on reopening.
3. Use self-contained invented examples or verify the model, numbers, dates, assumptions and units against [reliable sources](source-guide.md). Label fictional records. Never infer a cause from a trend or sequence alone.
4. Follow the [strict JSON Schema](visual.schema.json) when generating data in a tutor reply. Every listed field for the chosen form is required. Supply one object without wrapper text. Use printable text in the learner's language with the field names shown here. Titles can have up to 96 characters, descriptions and prose fields 360, labels and options 48 and units 12. For unitless quantities use `""`. Keep labels short and distinct. No HTML, remote resources or executable code.
5. Check a standalone visual with `python scripts/visual_engine.py visual.json --stages 3` from the skill directory. Match the number of trace lines. The workbook builder runs these checks automatically, including alternate lesson routes. Fix errors and check the data by hand. Inspect the final layout. If the host cannot build a workbook, use a plain table, ordered list or choice exercise in chat.

## Graph

Ask the learner to compare readings at the same x, predict a crossing or find a change. A learner can pick a recorded point on the plot, move a slider with the arrow keys or read the table. A line between samples is a visual guide. Avoid interpreting unsampled values as observations. Use a shared y-axis only for comparable units.

```json
{
  "version": 2,
  "type": "graph",
  "title": "Two delivery routes",
  "description": "Compare two fictional riders at the same time. The west route has a constant pace. The east route uses recorded stops.",
  "x": {"label": "Time", "unit": "min", "points": ["0","5","10","20"]},
  "y": {"label": "Distance", "unit": "km", "digits": 1},
  "series": [
    {"label": "West", "expr": "0.2*x"},
    {"label": "East", "values": ["0","1.5","2","3.5"]}
  ]
}
```

- Use 2–64 strictly increasing numeric x points. Uneven intervals are allowed. Give 1–3 series with distinct labels. Each must contain either `values` with one number per point or `expr` with a [short arithmetic expression](visuals.md#expressions) whose only variable is `x`. No arbitrary functions or access to other series.
- Use decimal strings for x points, table samples and scenario metrics. Use a period, optional leading minus, magnitude at most 1,000,000, no exponent and at most four fractional digits. Direct workbook JSON also accepts numbers. Choose integer `digits` from 0–4 to preserve every table value. Formula results are rounded to this precision before plotting. Check the entire sample range for undefined operations or misleading rounding.

## Timeline

Ask what changed between two events, which dates are possible or how long a step took. The list shows events in order. When durations are known, a ruler shows the proportional gaps. Learners can select any event to read evidence and compare elapsed time to the previous event and the start.

```json
{
  "version": 2,
  "type": "timeline",
  "title": "The missing page",
  "description": "Three invented records narrow the time when a page went missing.",
  "unit": "min",
  "events": [
    {"at":0,"label":"09:10","title":"Inventory","detail":"The notebook contains twelve pages."},
    {"at":15,"label":"09:25","title":"Photograph","detail":"A photograph still shows the twelfth page."},
    {"at":50,"label":"10:00","title":"Handover","detail":"The recipient counts eleven pages."}
  ]
}
```

Use 2–24 events with strictly increasing `at` integers between −1,000,000,000 and 1,000,000,000. Use one consistent time scale for all positions. The human-readable `label` can be a date or a phase. Compute actual offsets across months or years. Never subtract date codes such as 20260131 and 20260201. If only order is known, number events in order and set `unit` to `""` to suppress duration claims.

## Scenario

Let the learner change one assumption at a time. Explain the mechanism behind each consequence. Label the model's limits. The first option in each factor defines the starting point. The viewer compares the selected outcome to that starting point and reports numeric differences where meaningful. Each bar uses its own scale across all outcomes, with a mark at the starting value.

```json
{
  "version": 2,
  "type": "scenario",
  "title": "Who knows the secret?",
  "description": "Compare how a reader learns about a hidden letter in a fictional story.",
  "assumption": "Only the narrator and the witness can reveal the letter before the final scene.",
  "factors": [{"label":"Narrator","options":["Witness","Visitor"]}],
  "metrics": [],
  "outcomes": [
    {"at":[0],"mechanism":"The witness describes hiding the letter.","effect":"Readers know the secret before the visitor arrives.","values":[]},
    {"at":[1],"mechanism":"The visitor never sees the letter being hidden and the witness stays silent.","effect":"The visitor and the reader discover the secret together.","values":[]}
  ]
}
```

Choose one or two factors with distinct names and 2–4 options each. Options must be distinct within each factor. Different factors may reuse the same options. Supply one outcome per combination. `at` lists zero-based option indices in factor order. Two factors with two options require `[0,0]`, `[0,1]`, `[1,0]` and `[1,1]` exactly once, in any order. Each factor must change an effect or value for at least one combination. Check outcomes for consistency when the other choices stay fixed.

Choose 0–3 metrics, each like `{"label":"Waste","unit":"kg"}`. Give each outcome one decimal string per metric in the same order, for example `"values":["1.5"]`. For qualitative decisions use `"metrics":[]` and `"values":[]`. State what the choice makes possible or likely without guaranteeing human behavior.
