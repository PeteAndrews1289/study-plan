# Roadmap

The question behind Study Plan is simple. **Can you do something on your own next week that you needed help with today?** A completed checklist tells us where you stopped. A new attempt tells us more about what you learned.

The versions below describe a proposed order of work. They carry no release dates. The [changelog](CHANGELOG.md) records what actually ships.

## v0.1.0 · A working course from start to finish

- [x] Turn a goal, starting point and uneven study windows into lessons with a final independent task.
- [x] Research source-dependent topics when search is available and attach readings to lessons.
- [x] Offer offline exercises, local progress, portable backups and optional Codex review.
- [x] Preserve attempts, hints, reflections and evidence for individual skills within a course.
- [x] Shorten the next lesson and keep completed or started work intact.
- [x] Supply four example courses, a setup checker, a local installer and contributor tests.

## v0.2.0 · Find the right starting point

**First experiment.** Give two learners the same final answer. One got there directly. The other needed a hint and still has the wrong explanation. Ask each a short, unfamiliar question. The result should change what each learner practices.

[Release notes](CHANGELOG.md#020--adaptive-lessons-and-source-checks) · [Tutor evaluation](docs/tutor-evaluation.md)

- [x] **Learning objectives.** Keep a stable ID, subject area, success criterion and optional readings for each skill. Preserve the difference between practical and prepared checks during a rewrite.
- [x] **Adaptive diagnostic.** Choose a small question or practical task that can change the starting lesson. End the diagnostic as soon as it stops helping. Charge it against the learner’s time.
- [x] **Opening confidence.** Let learners flag guesses and uncertainty before feedback. Offer focused practice after an uncertain correct answer.
- [x] **Confidence over time.** Compare predictions with later independent work and use them to choose the next warm-up. [See 15 fictional learner cases](docs/tutor-evaluation.md), including confident errors and independent recoveries.
- [x] **Source verification.** Track the issuing body, edition, effective date, relevant section and last check. Flag replaced or conflicting material. Keep provisional examples separate from official requirements.
- [x] **Mixed-subject coverage.** Map assessment objectives to readings and exercises. Show gaps when, for example, good technical answers hide weak oral explanations.

**Ready when** two different starting points produce different, justified first lessons within the same time cap, and a disputed source cannot silently become an answer key.

## v0.3.0 · Let the learner inspect and correct the tutor’s assumptions

[Release notes](CHANGELOG.md#030--learner-profiles-and-adaptive-teaching) · [Try the neighborhood fair](examples/ratios.html)

- [x] **Persistent learner profile** · Keep learner statements and dated attempts separate from tentative interpretations. Let learners confirm, correct, dismiss, remove, export and reset observations. Adjust the next untouched warm-up within its existing budget.
- [x] **Knowledge map** · Follow prerequisite links, inspect the attempts behind each skill and use the next opening to check a relevant gap. Prepared checks run offline. Reviewers receive the same map and the selected task.
- [x] **Teaching approaches** · Compare fresh first attempts after a worked example, visual explanation, analogy, experiment or contrasting examples. Show the evidence and let learners switch or choose a preference per skill.
- [x] **Optional cross-course memory** · Choose and preview specific preferences, approaches or outcomes in a local file. Select them again on import, link them to a skill or keep them as tutor context, and forget them at any time. Imported items earn no credit.

**Ready when** a learner can challenge an inaccurate observation, see the next plan change and start an unrelated course with a clean record.

## v0.4.0 · Remember and replan

[Local build · unreleased](CHANGELOG.md) · [Try the new examples](docs/setup.md#try-v040-locally)

- [x] **Delayed recall and spaced repetition.** [Use fresh checks](docs/workbook-guide.md#check-what-you-remember) inside existing warm-ups. Adjust timing from first attempts, show the reason and preserve evidence across assistants.
- [x] **Replan after a missed day.** [Preview and move whole lessons](docs/workbook-guide.md#move-lessons-after-a-missed-day) within the remaining budget. Protect started work and the final check. Show a feasible extension when one window can cover the gap.
- [x] **Adapt scope to a deadline.** [Preview a shorter plan](docs/workbook-guide.md#fit-a-shorter-deadline) with an optional deadline and dated study windows. When the full course won’t fit, compare shorter lessons where the author supplied them. Let the learner choose what to defer and preserve the full final check.
- [x] **Long-term retention checks.** [Compare the first attempt with delayed work](docs/workbook-guide.md#see-what-lasted), measure gaps since the last recorded practice and use the result to choose a fresh exercise within the same time budget.
- [x] **Calendar export.** Let learners [review and export](docs/workbook-guide.md#export-a-calendar-file) selected study windows, download a private `.ics` file and decide whether to import it.

**Ready when** losing Thursday’s session triggers a feasible plan with a final check, a clear explanation of tradeoffs and no double counting of time already spent. If no plan fits, show the remaining shortfall.

## v0.5 · Practice the way the skill will be used

[Local practice examples](docs/setup.md#try-v05-practice) · [Updated workbook](examples/python-with-ai.html) · [Earlier layout studies](docs/design-preview.html)

The Brief now opens with the next activity and its planned time. Ask learners to try it on their phones. Can they tell what fits today and pick up where they stopped? [Try the subject-specific lessons](docs/workbook-guide.md#try-three-lesson-formats) and check whether learners can explain what changed after experimenting. In Progress, give the next action priority and wait for actual attempts before showing comparison charts.

- [x] **Mock exams and interviews.** [Try the local preview](docs/workbook-guide.md#try-a-mock-exam-or-interview). Timed or untimed attempts, prepared follow-ups, withheld feedback and a debrief with practice criteria are available for self-contained exercises.
- [x] **First interactive visuals.** Compare text and numbers in the Python example and change the viewing angle on a mug.
- [x] **Reusable visual engine.** [Explore four examples](examples/visuals/index.html) or [write a new diagram](.agents/skills/study-plan/references/visuals.md) using shapes, sliders, expressions and readouts. The same workbook checks settings for initial lessons and tutor revisions.
- [x] **Graphs, timelines and cause-and-effect scenarios.** [Explore three lessons](examples/visuals/explore.html). Use calculated or measured series, inspect events with or without known intervals and change factors to compare consequences. The [shared schema](.agents/skills/study-plan/references/visual.schema.json) covers initial lessons and tutor revisions.
- [x] **Adaptive visual teaching.** [Try a film editing lesson](docs/workbook-guide.md#try-adaptive-visual-teaching). Offer a visual for a specific obstacle, compare first attempts on new questions and check later recall separately. [Guide for tutors](.agents/skills/study-plan/references/adaptive-visuals.md).
- [x] **Interactive maps.** [Try three map puzzles](examples/visuals/maps.html) or [author a new one](.agents/skills/study-plan/references/maps.md). Use the [offline atlas](docs/atlas.md) for named locations with an accessible text list. Verify lesson claims separately.
- [ ] **Voice practice.** Support opt-in spoken answers for conversations and boards. Explain what can be assessed, where recordings go and how to delete them. Keep a text route for every task.
- [x] **Lesson layouts.** Choose a [format for the practice](.agents/skills/study-plan/references/workbook.md#lesson-presentation) with a reading layout for unfamiliar subjects.
- [ ] **Workbook themes.** Check visual continuity from Brief to Progress across subjects and test printed layouts and keyboard navigation with learners.
- [ ] **Reusable exercises.** Document how to add an activity, score or review it, save its state and test it without modifying every workbook.

**Ready when** contributors can add a new activity with an accessible alternative, a worked example and tests that survive a save and reload.

## v0.6 · Bring the same course to more assistants

- [x] Separate the teaching protocol from host-specific launch, authentication and review code. Shipped in v0.3.0.
- [x] Document [the capabilities an assistant needs](docs/setup.md#choose-a-setup) for chat, offline handoff and direct workbook updates. Shipped in v0.3.0.
- [ ] Test an additional assistant integration against the same [learner scenarios](tests/scenarios.md). Make unsupported capabilities visible.
- [ ] Test portable backups across devices before considering optional sync. Preserve a local-only route.

**Ready when** a second supported assistant can continue a course without losing learner history or changing the meaning of a skill assessment.

## v1.0 · Make the results dependable

- [ ] Publish a stable workbook format, migration tests, recovery instructions and a supported platform matrix.
- [ ] Test first-time installation, keyboard use, small screens, printing and long courses with independent contributors.
- [ ] Run [a learning pilot](RESEARCH.md#how-to-test-the-promise) with equal time budgets and delayed, unaided tasks. Publish limitations and anonymized findings with permission.
- [ ] Review what data every integration reads, writes and shares. Make those choices clear before first use.

## Help decide what comes next

Describe a moment when the tutor made a poor teaching decision. A useful report has a goal, a time window, an invented attempt and the next task you would have chosen instead. See [contributing](CONTRIBUTING.md).
