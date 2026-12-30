# Did the tutor choose useful practice?

See [the new 20-case comparison](tutor-trials.md) for the later runs, local adapter failures and targeted retries. This page preserves the original experiment.

**First evaluation on the v0.2 development branch · 15 fictional learners · 5 subjects**

[Compare their next questions](https://peteandrews1289.github.io/study-plan/#tutor) using the original exercise prompts.

Four learners finished the same pancake problem with **180 g**. Ada was unsure and solved it alone. Ben asked for a hint first. Cleo confidently answered 360 g, then corrected it. Drew gave no prediction.

The next lesson opened differently for each learner. Ada justified a new ratio. Ben had to start without the cue. Cleo compared two competing rules. Drew tried a partial batch based on his explanation. Each learner still had five minutes, with one minute reserved for the opening.

## Results

| Question | First pass | How we checked |
| --- | ---: | --- |
| Did the decision match the written expectation? | 15/15 | Compared the workbook history with a predefined choice. The rules selected 13 actions and left two to ordinary tutoring. |
| Did the complete draft load with the correct prompt, time and prior work? | 15/15 | Replayed each saved draft through the workbook review code and opened the planned exercise in Chromium. |
| Was the selected opening fresh, actionable and free of the answer? | 15/15 | A separate AI reviewer read each selected prompt against the original task. |
| Did the entire response pass all three teaching criteria? | **13/15** | The reviewer also checked that the choice fit the evidence and that the lesson was accurate, appropriately qualified and feasible. |

This is a small regression exercise. The rules and examples share a design, and the writing and review used AI assistants. The results describe these drafts only. A learner study with delayed independent attempts would be needed to measure learning.

## Two problems in the first drafts

- **Cleo** changed her answer to 180 g after a hint. The tutor said she counted three pairs. She might have found the flour for one pancake instead. The tutor should state the correction and ask how she got there.
- **June** identified the subject correctly without help. The plan brought back an earlier confident error even though the case called for focusing on her recovery. The earlier attempt belongs in the evidence. The next exercise can build directly on the new success.

We updated the [tutoring instructions](../.agents/skills/study-plan/references/tutoring.md) and tried four fresh drafts covering Cleo, June, a performance and a request to slow down. All four loaded. Cleo’s feedback no longer invented a calculation. June’s plan still mentioned a previous retry, so the instructions now explicitly keep that history out of the plan after a recovery. The final wording needs another independent run. The first-pass scores above are unchanged.

## Method

1. Define [15 cases and their expected teaching choices](../tests/learner_cases.py) separately from the decision code. Use one or two completed lessons per learner. Include paired histories that differ only by confidence or a pace request.
2. Render a private workbook for each fictional history, read it back and call the real evidence builder. Compare the selected action with the expected one. No prediction means no confidence intervention. A request for smaller steps can still require review.
3. Give two AI tutors separate batches of seven and eight evidence reports, the corresponding tutor instructions and the response format. Withhold the case expectations. The reports **include** the recommended action when one applies. This tests the tutor’s ability to write useful practice under that constraint. The optional Codex CLI button was not invoked.
4. Keep the [unedited first-draft content](../tests/fixtures/first_drafts.json), run it through response normalization and validation, and inspect the actual opening selected by the workbook. Check time, preserved history and required assessments.
5. Give a separate AI reviewer the histories, expectations and drafts. Require a pass on every criterion. **Choice** means the practice fits the case and respects the learner’s request. **Opening** means a new task the learner can attempt without seeing the answer. **Lesson** means sound keys or criteria, no unsupported claims and a workable schedule.

## Case review

| Learner | Choice | Opening | Lesson | Findings |
|---|---|---|---|---|
| Ada | Pass | Pass | Pass | Tripling a new oat quantity checks the tentative first success. Halving the seeds and finding 12 g of salt then test scaling down. |
| Ben | Pass | Pass | Pass | The seed problem leaves the first calculation to Ben after the earlier hint. The bread check asks him to explain that calculation and report any help. |
| Cleo | Pass | Pass | **Fail** | The buns contrast targets the pair error. The bread calculation is correct. Feedback claims “After the hint you correctly counted three pairs for 180 g.” The history gives the correction and the initial error only. Cleo could have found 30 g per pancake instead. Present counting pairs as a possible method. |
| Drew | Pass | Pass | Pass | The extra roll builds on Drew’s grouping explanation without inferring confidence. Reversing the bread calculation verifies the original 20 g. |
| Eli | Pass | Pass | Pass | August and September create opposing predictions for the two rules behind the repeated errors. The March and supplier comparisons distinguish a day decision from a year decision. |
| Fay | Pass | Pass | Pass | A June–July pair tests whether Fay can justify another correct comparison after reporting a guess. Asking for reasons before feedback helps distinguish a rule from a lucky choice. |
| Gus | Pass | Pass | Pass | The August tie extends two independent decisions to the day field. Changing only the invoice month reverses the order and makes the explanation meaningful. |
| Hana | Pass | Pass | Pass | The jar sentence recalls the successful Library strategy after the uncertain correction. Removing the location phrase checks why “cups” takes “are.” |
| Ivo | Pass | Pass | Pass | Predicting twice for the lid and jars isolates the confident nearest-noun error. The tray example models both predictions before an independent Kitchen check. |
| June | **Fail** | Pass | Pass | The plan says “You were unsure in Garden but correct unaided after a confident miss in Library.” This repeats the old error label the case explicitly asks to leave behind. The dogs prompt and the kettle variation both test the recent recovery well. |
| Kai | Pass | Pass | Pass | Pauses and a single eastward arrow honor the request for smaller steps. Replaying Gate breaks down the turn before the independent Bridge check. |
| Luz | Pass | Pass | Pass | East at the top adds a genuine challenge to two confident reversals. Rotating the bridge sketch tests whether Luz can separate compass heading from page direction. |
| Mo | Pass | Pass | Pass | The stream trip reverses the earlier route. The optional cue to mark the turn addresses continuing outward, then Gate requests an unaided answer. The cue could say more directly to face the starting point. |
| Nia | Pass | Pass | Pass | A locked playground elicits another spoken attempt. The cake story asks for the exact causal line and treats the earlier spoken performance as self-reported. |
| Omar | Pass | Pass | Pass | The bike and storm stories test the shift from sequence to cause. A listener’s account or the learner’s own quote gives a usable check even when practicing alone. |

## Repeat the checks

From the repository root, run the replay with Python 3.8 or later.

```sh
python -B tests/test_learner_cases.py
```

The replay prints the selected action and opening mode for each case. It validates the 15 recorded responses offline. The optional [browser tests](../tests/browser_confidence.py) also compare the offline and tutor decisions for every case.

To evaluate a new model or prompt, generate new responses from the same reports, withhold the expectations from the tutor, and grade the new drafts separately. Preserve the first run for comparison. Include unfamiliar subjects, more than one objective and cases where the right teaching choice is debatable in the next evaluation.
