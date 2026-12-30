# Build an exercise another author can reuse

A lesson author should be able to change the subject, setting and standards by editing data. The workbook implements the behavior once. [Say it in one take](../examples/visuals/rehearsal.html) shows this with a Spanish exchange and a project board. Both come from [one course file](../examples/visuals/rehearsal.json).

## Choose the evidence first

| Learner action | Step | Evidence |
| --- | --- | --- |
| Inspect a process or manipulate an illustration | `trace` | An exploration. Ask a separate fresh question to check understanding. |
| Choose among alternatives or give a short unambiguous answer | `choice` or `answer` | The first try, hints and retries. Keep a prepared answer and feedback for mistakes. |
| Perform, create or explain | `practice` | Written work, help and reported criteria. Criteria must describe things the learner can actually observe. |
| Reconsider a decision after new evidence | [`practice` with `caseUpdate`](../.agents/skills/study-plan/references/workbook.md#reveal-new-evidence) | A first decision or pass, a second response before comparison and any later edits. |
| Compare a reason against a model | `reflect` | An explanation and the learner’s assessment. Place it last. |

Start with the smallest step that captures the goal. If a new subject fits an existing step, change the course JSON. Only add a new behavior to the runtime when existing controls cannot support the activity.

## Adapt a rehearsal without coding

Try a third topic. A museum volunteer must brief the next shift before opening. Copy the [museum practice step](../.agents/skills/study-plan/references/workbook.md#offer-a-spoken-rehearsal) into a two-minute practice slot. Add an objective named `handoff` or map the step to the corresponding existing objective. Keep the reflection and session total consistent. The same field names work on any compatible assistant.

1. Write a concrete situation and ask for a decision. A two-minute step can allow one 30-second take, 30 seconds for playback and one minute to prepare and check. Budget extra time for any required retake. A written draft can be resumed. Leaving the step discards the recording.
2. Write a short alternative prompt for a learner using text. Describe the request without supplying its solution. Offer one hint and several independent criteria. Separate spoken delivery from content.
3. Include an unfamiliar situation later. For instance, change which person has the key and how soon the room opens. Practice in private cannot establish a listener’s reaction.
4. From the repository root build a fresh file. Replace the source path with your course to test your own changes.

```sh
python -B .agents/skills/study-plan/scripts/build_workbook.py examples/visuals/rehearsal.json rehearsal-preview.html
```

Use a clean browser profile. Start a reply, request help, type a note and leave. Resume, finish and open **Save a copy with progress**. Compare the original and restored replies. Try the same steps with the microphone unavailable. Verify the lesson still fits its window.

## Where a new behavior belongs

| Responsibility | Files to check | Rehearsal example |
| --- | --- | --- |
| Define and reject malformed inputs | [Builder](../.agents/skills/study-plan/scripts/build_workbook.py) and [authoring rules](../.agents/skills/study-plan/references/workbook.md) | An optional object with a bounded duration and a required text prompt. Keep arbitrary code, destination URLs and automatic permission requests out of the interface. |
| Render and clean up | [Workbook](../.agents/skills/study-plan/assets/workbook.html), [voice controls](../.agents/skills/study-plan/assets/voice.js), [styles](../.agents/skills/study-plan/assets/voice.css) and [mock runner](../.agents/skills/study-plan/assets/mock-practice.js) | Reuse the same control in normal practice and interviews. End the recording, stop microphone tracks and revoke playback URLs when leaving. |
| Save durable work | [Saved workbook reader](../.agents/skills/study-plan/scripts/revise_workbook.py), [mock validation](../.agents/skills/study-plan/scripts/mock_practice.py) and browser state | Use the existing written response, hint and criteria fields. Never serialize a microphone stream, audio bytes, recording status or playback URL. |
| Support assistant revisions | [Review protocol](../.agents/skills/study-plan/scripts/review_protocol.py) and [tutor instructions](../.agents/skills/study-plan/references/tutoring.md) | Allow the optional exercise in a new lesson. Report a self-check as reported. Audio cannot earn a grade or justify a claim about speaking quality. |
| Install and test | [Installer](../study.py), [contract tests](../tests/test_voice.py) and [browser tests](../tests/browser_voice.py) | Ship every required asset, build from a fresh copy, check reload, denial, discard, interruption and untouched legacy courses. |

For a new step kind, also audit routing, source checks, timing, scheduling, delayed recall, teaching comparisons, profile evidence, exports and migration. Keep the browser and Python decisions consistent. Describe the upgrade path for saved work before adding fields. Rebuild public examples from their clean sources, never from a learner’s backup.

## Test the boundaries

Run these checks from the repository root with the [browser test dependencies](../CONTRIBUTING.md) installed.

```sh
python -B -m unittest discover -s tests -p "test_voice.py"
python -B -m unittest discover -s tests -p "browser_voice.py"
```

Browser tests use a synthetic Chromium microphone. Try the controls separately on the devices you intend to support. No exercise needs permission to start. During recording the learner can stop or discard. Leaving the step, hiding the page, reloading or reaching the end of a timed mock discards the take. Only written mock replies count as submitted. A missing reply stays unanswered.
