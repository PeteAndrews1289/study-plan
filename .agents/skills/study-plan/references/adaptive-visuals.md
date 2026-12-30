# Decide whether a visual helps

Start with a single skill the learner needs to use independently. Ask what was hard about the last attempt. Identify a relationship the learner could inspect or manipulate, and what a fresh answer would look like if they understood it. A single difficulty is a reason to try an explanation, never proof of a learning style.

| Observed obstacle | Useful visual trial | Transfer check without it |
|---|---|---|
| The learner confuses a total with a rate | Compare slopes at the same time on a graph | Explain a new pair of readings |
| The learner mixes up two stages | Inspect an ordered timeline, even if intervals are unknown | Put a different set of events in order |
| The learner cannot predict a tradeoff | Change one factor in a scenario and hold the rest fixed | Choose and defend an action in a new situation |
| The learner mistakes a map edge for a large distance | Compare two places across the edge on a [map](maps.md) | Explain a new pair of longitudes in words |
| The learner loses track of shared parts | Vary a distance, grouping or overlap in a diagram | Reconstruct or compute a different arrangement |

The examples describe reasoning across subjects. If the obstacle is missing vocabulary, lack of rehearsal, a disputed fact, a prerequisite gap or an inaccessible display, address that need first. Skip a visual that adds decoration, repeats a successful explanation without a useful question, needs an unverified model or crowds out practice. Respect access needs and explicit preferences.

## Prepare a fair check

Use a `teaching` block on the first independent check of the target skill. The [workbook rules](workbook.md#compare-teaching-approaches) still apply. Prepare a nonvisual option and an interactive `visual` option. In the latter, `purpose` explains the relationship in at most 240 characters without mentioning the transfer answer. `explanation` invites one prediction and one action. `example` gives an equivalent worked account in words. Supply a [diagram](visuals.md), [map](maps.md) or [graph, timeline or scenario](explorers.md) with just one stage. Verify the inputs, all outputs and the text alternative. Keep every example and answer different from the check. Inspect labels and diagrams for accidental clues.

This is a complete four-minute check for a fictional archive lesson. Declare an objective with id `date-window` in the course. The two minutes for teaching are included in the four.

```json
{
  "kind":"answer", "objectiveId":"date-window", "label":"Compare", "minutes":4,
  "title":"Date the fair", "prompt":"A tent opened at the start of day 7 and stayed open. A banner hung there until the start of day 10. A photo shows both. How many whole days fit?",
  "answers":["3","three"], "hint":"List the possible days.",
  "success":"Days 7, 8 and 9 fit.", "retry":"Exclude the day of removal.",
  "teaching":{
    "level":"core", "minutes":2,
    "options":[
      {"method":"worked","title":"List the days",
       "explanation":"A sign was put up at the start of day 2 and removed at the start of day 6.",
       "example":"The sign was present on days 2, 3, 4 and 5. Four days fit."},
      {"method":"visual","title":"Follow the sign",
       "purpose":"Use the event order to distinguish the final possible day from the removal date.",
       "explanation":"Predict the last day the sign could appear. Select the removal record to check.",
       "example":"The sign was present on days 2 through 5. The removal record rules out day 6.",
       "visual":{
         "version":2, "type":"timeline", "title":"Shopfront records",
         "description":"Two fictional records bound the time a sign was visible.", "unit":"days",
         "events":[
           {"at":2,"label":"Day 2","title":"Installation","detail":"The sign is in place before opening."},
           {"at":6,"label":"Day 6","title":"Removal","detail":"The sign is gone before opening."}
         ]
       }}
    ]
  }
}
```

Repeat the objective in later sessions with new equivalent questions and examples at the same level and time split. Keep the same interactive format when testing it. Include a genuinely fresh [delayed check](workbook.md#prepare-spaced-review) when time permits. Keep a separate reflection. A normal `trace.visual` introduces an idea without making a teaching comparison.

## Interpret the record

- Check `teachingPlan` for the current suggestion. The workbook starts with a nonvisual comparison unless recent difficulty or preference suggests otherwise. A relevant missed, uncertain or assisted answer can trigger a visual trial. A learner can change or skip it. A newly answered diagnostic or recall question can update the suggestion before the explanation opens.
- Read `teachingHistory` for the actual method seen. `visualFormat` distinguishes each interactive format from plain text. Only the first unassisted answer on a fresh question after one explanation can establish an independent result or a miss. Ignore clicks, time at the controls, planned methods, helpfulness ratings and corrected retries as evidence of improvement. A text fallback, mixed explanations, self-reports and uncertain responses stay out of the scores.
- `visualComparisons` and `teachingPlan.visualTrial` show observations matched by objective, path, level, question kind and time split. The comparator is the most frequently tested alternative offered, with ties broken in course order. `lastPair` is a before-and-after observation on different questions. Describe it plainly. Differences in practice, difficulty, order and chance can explain changes.
- Until both methods have two scored attempts the pattern is `early`. A difference of at least 25 percentage points marks `ahead` or `behind`. Smaller differences are `similar`. These are practice heuristics. The general [selection policy](tutoring.md#choose-an-explanation) considers every offered approach and can reconsider a leader after a setback. If a visual is behind, a single slip with the alternative does not automatically bring it back. Never claim a causal effect from these counts.
- A `delayed` result links a separate fresh recall check to the latest eligible session for the same objective, after at least one measured day. A session with another check of the same skill cannot support this link. Read the actual gap and account for unequal delays. A quick success alone never establishes retention.

## Adapt with any tutor

Follow the supplied review schema. When an unprotected, self-contained answer or choice permits a teaching trial, a tutor may introduce one worked example and one interactive option for a scheduled objective. Keep within the existing lesson budget. With a protected `teachingPlan`, preserve the hidden check using `keep`. Only when the schema permits `visualOption` may the tutor refresh that example with the same visual format. Keep assessment, timing and other options unchanged. Never send grades, learner attempts or suggested scores as part of a visual.

In chat, keep an equivalent short record. Offer a text table or an ordered example if controls are unavailable. Record what the learner actually saw. Put it away, ask a new question and wait for an unaided answer. Treat missing history as unknown. Share the evidence and the next choice with the learner.
