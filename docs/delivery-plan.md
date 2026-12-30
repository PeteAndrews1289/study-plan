# From the current build to v1.0

[Roadmap](../ROADMAP.md) · [Contributing](../CONTRIBUTING.md) · [What has shipped](../CHANGELOG.md)

The v0.5 release includes v0.4. See the [v0.6 assistant trials](assistant-handoff.md) and [transfer checks](device-transfer.md) for tested routes and remaining device checks. [Release checks](release-testing.md) document automated coverage. First-use sessions, physical device testing and subsequent milestones remain separate. Each section describes a result someone can check. Keep an item open until the result is recorded. In pull requests, include the tested revision, the example, the expected behavior and what happened. Use invented learner data in public examples.

**Current status.** The v0.7 [tutor trials](tutor-trials.md) include two assistants and a review of the failed lessons. The [v0.8 rehearsal](learning-study.md) is ready for a facilitator to try with fictional answers. Collect consent and agree on the scoring rules before any real study. The v0.9 [recovery guide](workbook-recovery.md) covers failed saves, [review limits](workbook-limits.md) and upgrades. [Physical device checks](device-transfer.md) still need testers.

## v0.5 · Reusable practice

See [exercise authoring](reusable-exercises.md) and [design notes](design-notes.md) for the implementation. Use the following acceptance checks for future changes and [record the volunteer pilot](learner-pilot.md) separately.

### Start with one reusable exercise

**First pull request.** Let an author define a short rehearsal from data. Start with the existing `practice` step and its `prompt`, `hint` and `criteria` fields. Trace how a performance is recorded today before introducing a new field.

1. **Describe the activity.** Define its objective, time, prompt, available help, learner response, feedback and what can be assessed. Write the smallest valid example and show what should be rejected. Give the tutor a plain-text fallback.
2. **Follow the same attempt through the system.** Check [course validation](../.agents/skills/study-plan/scripts/build_workbook.py), the [browser workbook](../.agents/skills/study-plan/assets/workbook.html), [saved progress](../.agents/skills/study-plan/scripts/revise_workbook.py) and the [review schema](../.agents/skills/study-plan/scripts/review_protocol.py). Keep executable behavior in reviewed code. A model supplies lesson data.
3. **Prove reuse.** Have one learner rehearse returning a purchase in another language and another brief a fictional project board. Change only the course data. Include an example where speech is impossible.
4. **Test the boundary.** Start, request help, leave, resume, finish, export and reopen. The prompt, time used, help and self-assessment must survive. A learner saying “I did it” cannot establish pronunciation, accuracy or audience understanding.

**Done when** a contributor can follow the guide to author a third topic without changing the renderer. A new activity type should have one documented implementation path and tests. Rebuilding generated examples should need no hand edits.

### Add optional voice practice

**Second pull request.** Add a rehearsal mode to that exercise. A learner can try an answer aloud, listen once, discard it and try again. Keep the same time budget on the text route and show which criteria a written attempt can satisfy. If the goal requires spoken performance, label the written attempt as preparation.

- Explain the microphone choice before asking for access. Start recording only on an explicit action. Show when recording is active. Stop it when leaving the task.
- For the first version, keep audio in memory only. Let the learner delete it immediately. Clear it on exit or reload. Tell the learner what will disappear. Exclude audio from backups, tutor requests, logs and shared course memory.
- Test permission denied, no microphone, interruption, retake, reload and an expired timer. Completing the exercise must remain possible. Reuse [mock practice](../tests/browser_mock_practice.py) checks for withheld feedback and saved answers.
- Keep automatic transcription, remote audio review and pronunciation scoring outside this first version. Each needs separate evidence and a clear sharing choice.

**Done when** both examples work with and without microphone access, no recording survives the session, and the tutor can explain exactly what the learner demonstrated.

### Carry the design through the workbook

**Third pull request.** Keep the actions for starting, resuming, checking, saving and reviewing in predictable places. Let the material give each lesson its character. A phrasebook needs readable turns, a drawing exercise needs space for observation and a map needs a usable list of places.

| Try it with | Check the experience |
| --- | --- |
| A 320-pixel viewport and a physical phone | Start from Brief, resume a partially finished activity and explain what fits today. No essential action or label is hidden. |
| Keyboard and screen reader | Reach each control, hear changes to feedback and restore focus after a reveal. Complete the same task using the accessible alternative. |
| A printed lesson | Prompts, work space, references and diagrams remain readable. Keep private notes and future answer keys off learner handouts. |
| An unfamiliar subject | The default layout supports a complete lesson without a subject-specific theme or decorative graphic. |

**Done when** the same person can move from Brief to a lesson to Progress across two very different courses and explain what to do next. Record the tested device, browser and input method.

### Run the first-use pilot in parallel

Use the [existing ten-minute script](learner-pilot.md) with 3–5 first-time volunteers. Pin the exact build. The hosted demo and local development workbook can differ. Keep them in separate groups if testing both.

Record how many reach the first exercise by minute seven without directions, how many can explain the choice and where people get stuck. Fix one observed blocker and repeat with fresh volunteers. If there is no clear pattern, collect more observations. Keep private notes out of Git. Report only consented counts with denominators and mark missing results pending. This exercise measures usability.

### Prepare a cumulative release

The v0.5 release includes the v0.4 preparation work. Public users can upgrade directly from v0.3.0. Preserve the [v0.4 change list](../CHANGELOG.md#040--remember-and-replan) so readers can see what changed.

- **Upgrade.** Create a fictional, partly finished workbook using the v0.3.0 tag. Test a copy with the new tools and a same-browser update. Compare the path, attempts, hints, profile corrections and next action. Reopen the original unchanged.
- **Automation.** Add browser checks to the [unit test workflow](../.github/workflows/tests.yml). Cover an independent task, an assisted retry, save and restore, and a rejected tutor reply. Run the full browser suite for release candidates. Extract both archives into a clean folder, install twice and rebuild an example.
- **Public examples.** The [site builder](../tools/build_demo.py) includes an explicit list of courses and visual previews. Choose examples deliberately. Start with the film comparison and map puzzles. Stage only clean, reproducible files and their required links. Reject saved workbooks, personal data and broken links using [publication tests](../tests/test_demo.py).
- **Release rehearsal.** Align version strings, gallery counts, downloads, setup and upgrade notes. Verify a fresh checkout, a downloaded ZIP and the staged site. Record pending human checks. Prepare release notes before any public tag or deployment.

## v0.6 · Continue with another assistant

The shared protocol, manual JSON exchange and trusted adapter option already exist. The next step is to find out which combinations actually work.

1. Run the [same fictional cases](../tests/scenarios.md) with the current tutor and a second live assistant. Record the model, date, available tools and supported input size. Test chat, [file exchange](setup.md#review-with-another-model) and [direct review](setup.md#connect-a-reviewer) separately. Mark unavailable paths explicitly.
2. Start a course with one assistant. Use a hint, correct a profile assumption and shorten a later lesson. Pass the authorized evidence to the other assistant and resume the same workbook. Repeat in reverse where supported.
3. Reject a malformed reply and a reply that arrives after a schedule change. The old workbook must remain recoverable. A successful review must preserve past work, the final check and the remaining minutes.
4. Move a backup to another physical device. Open it offline and finish an exercise. Try two divergent copies and document how to keep both without silently overwriting one.

**Done when** a second live assistant can review and continue a course through a documented route, and a learner can resume on a second device. Publish a capability table with tested, failed and untested modes. Keep chat-only advice distinct from writing back to a workbook.

## v0.7 · Test teaching decisions

[Trial results](tutor-trials.md) · [Run the checks](evaluating-tutors.md) · [Try a return check](../examples/archive.html)

**Generate fresh evidence.** Preserve the [original 15 fictional cases](tutor-evaluation.md). The 13 passes describe the first v0.2 drafts. Replaying those files checks compatibility. To assess a new tutor, hide the expectations, generate new replies and have an independent reviewer score the choice, opening task and full lesson. Record first drafts and repairs separately.

| New or repeated case | What must happen |
| --- | --- |
| Cleo corrects a wrong answer | Describe the correction. Ask how she solved it if the method matters. |
| June recovers and Tali asks to leave an old mistake behind | Honor the correction in feedback and the next explanation. |
| An unfamiliar topic has two skills | Keep recognition separate from performance. Check the weaker skill within budget. |
| A board combines a changing rule and a spoken explanation | Verify the rule in a source-linked lesson. Keep the rehearsal self-contained. Withhold grading on disputed claims. |
| A visual helps immediately and recall later fails | Show both observations, try a fresh case and avoid declaring a permanent learning style. |
| A session disappears before a deadline | Protect the final check, expose any shortfall and ask which optional work to defer. |

**Close the retention gap.** The [current scheduler](../.agents/skills/study-plan/scripts/recall.py) can run out of fresh questions or scheduled sessions. Offer an optional delayed check when building the plan. For a 40-minute budget, one example is 20 minutes of instruction and practice, 15 minutes of independent work and 5 minutes a week later. If the deadline rules that out, ask before adding time. Never silently reopen completed work. Mark missed, assisted and unavailable follow-ups separately.

**Done when** failures are visible by case and assistant, the two known mistakes have regression checks, and the workbook can distinguish immediate success from later unaided performance without exceeding the agreed time.

## v0.8 · Measure learning

Run the [equal-time comparison](../RESEARCH.md#how-to-test-the-promise) separately from the first-use pilot. Plan the tasks and scoring rubric before teaching. Get consent for participation and public reporting separately.

- Compare Study Plan and a plain assistant on the same model. Use comparable tasks and vary which task and planner come first. Include setup, reading, hints, retries and feedback in the budget.
- Have a scorer who cannot see which plan was used assess a new unaided task. Repeat with a fresh task after a week using the same follow-up allowance. Record the actual gap and any intervening practice.
- Report the independent scores, actual minutes, time to first attempt, overruns, assistance, incomplete sessions and missing follow-ups. Break results down by starting knowledge and subject only when anonymity permits.

**Done when** the results and limitations are documented, including neutral or unfavorable outcomes. Publish only permitted summaries. A small pilot can inform changes. It cannot establish that everyone learns faster.

## v0.9 · Rehearse upgrades and recovery

- **Version the format.** Define required fields, compatible additions and unsupported versions. Keep fictional fixtures for each supported release. Test migrations on copies and tell learners how to recover.
- **Practice failure.** Interrupt a save, deny browser storage, corrupt a copy, open concurrent tabs and return an invalid review. Check for a visible warning, a safe retry and an intact last good copy.
- **Stress the workbook.** Try a long course with many objectives, visuals and reviews. Record load, save and reopen times and file sizes. Exercise limits on both sides of the cutoff. Show how to recover if a request is too large.
- **Audit privacy and access.** List what every mode reads, stores, exports, sends and deletes. Have independent testers follow the setup guide on each claimed platform. Include keyboard, assistive technology, narrow screens, print and an offline backup.

**Done when** the compatibility table names the exact combinations tested and every supported upgrade and recovery path passes. Resolve or withdraw support for paths that expose private work, lose progress or silently change assessment evidence.

## v1.0 · Publish the supported version

Use one tested revision for the release archives, installation instructions, gallery, format reference and recovery instructions. Confirm a new user can install from the archive, finish a lesson, save, resume and change tutors using a documented route. Check that consented pilot findings and known limits are easy to find.

**Release decision.** Hold the affected feature if private data can leak, a supported upgrade loses work, a learner cannot complete an essential task or the tutor can silently grant unsupported credit. List experimental options separately. After publication, check the actual downloads and example links and keep the previous release available for recovery.

## What could come next

These ideas are outside the proposed v1.0 scope. Prioritize them using observed learner problems.

| If we see… | Try… | First check |
| --- | --- | --- |
| Learners repeatedly lose track of private copies | Optional device sync with a local-only route | Resolve conflicting edits without losing either history. |
| Authors need to rehearse source-dependent exams | Versioned question banks with source-linked mock sessions | A withdrawn source stops grading the affected item and preserves earlier work. |
| A physical skill needs a second perspective | A learner-approved coach rubric for a specific performance | Keep a coach observation distinct from a self-report. |
| A city point cannot explain a spatial relationship | Additional verified layers for terrain, routes or historical boundaries | Show the source, date, uncertainty and a text alternative for each layer. |
| Learners want feedback on their speaking | Optional transcript review with explicit provider and deletion controls | Check an edited transcript without making unsupported pronunciation claims. |
| Authors repeat the same setup across courses | A library of editable activities for unrelated subjects | Adapt an activity to a new goal with the existing schema and tests. |
