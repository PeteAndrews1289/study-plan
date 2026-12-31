# Study Plan roadmap

**Can you do something on your own next week that you needed help with today?** That is the question we want to answer by v1.0.

[Next changes](docs/delivery-plan.md#v08--measure-learning) · [Volunteer pilot](docs/learner-pilot.md) · [Release history](CHANGELOG.md) · [Contribute](CONTRIBUTING.md)

## Where we are

**v1.0.0-alpha.6** compares [first attempts and later recall](docs/workbook-guide.md#measure-learning-in-the-workbook). Both tutors still repeated some decisions in the [question trial](docs/question-quality-trial.md). We are pausing new features for a [week of personal testing](docs/personal-review.md). See [the outstanding checks](docs/release-readiness.md). The regular download is v0.7.6. [Make an editable course](docs/make-a-course.md) or [upgrade a copy of your workbook](docs/setup.md#backups-updates-and-removal). The [changelog](CHANGELOG.md) lists the contents of the cumulative release.

**v0.9 preview.** [Recover a workbook](docs/workbook-recovery.md) or [measure a long course](docs/workbook-limits.md) on a copy. Device tests and independent installs are pending.

**v0.8 preview.** [Rehearse the comparison](docs/learning-study.md) with fictional records. The full milestone depends on actual observations and a week-later check.

| Milestone | Learner outcome | What would demonstrate it |
| --- | --- | --- |
| [v0.5 · Practice](docs/delivery-plan.md#v05--reusable-practice) | Rehearse in the format the task calls for | One new exercise works in two unrelated subjects, including after a reload. |
| [v0.6 · Portability](docs/delivery-plan.md#v06--continue-with-another-assistant) | Change assistant or device and keep the course | A second live assistant can continue a saved course with the same evidence and time left. |
| [v0.7 · Tutor decisions](docs/delivery-plan.md#v07--test-teaching-decisions) | Understand why the next lesson changed | Fresh drafts reflect actual attempts, learner corrections and source limits. |
| [v0.8 · Learning pilot](docs/delivery-plan.md#v08--measure-learning) | Try a new task today and again a week later | Equal-time results, including missed follow-ups, are scored and reported. |
| [v0.9 · Release candidate](docs/delivery-plan.md#v09--rehearse-upgrades-and-recovery) | Trust a saved workbook through upgrades and interruptions | Independent testers can install, restore and finish on the platforms we claim to support. |
| [v1.0 · Stable release](docs/delivery-plan.md#v10--publish-the-supported-version) | Know what works, what is private and what is still experimental | Published downloads, demonstrations, support table and evidence match the tested build. |

## v0.5 · Practice

- [x] [Reusable exercises](docs/reusable-exercises.md) with a data-only rehearsal, a text route and tests for saved work.
- [x] [Voice practice](docs/workbook-guide.md#rehearse-aloud) with optional local recording, playback and deletion. No audio enters progress or review requests.
- [x] [Workbook themes](docs/design-notes.md) across Brief, Plan, Lesson and Progress, with keyboard, narrow-screen and print checks.
- [x] [Release checks](docs/release-testing.md) for upgrading a v0.3 workbook, browser behavior, clean archives and public demonstrations.
- [ ] Run the [first-use pilot](docs/learner-pilot.md) with volunteers. Test physical phones, microphones and assistive technology with real users. Automated checks provide separate evidence.

<details>
<summary>More v0.5 activities</summary>

- [x] **Mock exams and interviews.** [Try the local preview](docs/workbook-guide.md#try-a-mock-exam-or-interview). Timed or untimed attempts, prepared follow-ups, withheld feedback and a debrief with practice criteria are available for self-contained exercises.
- [x] **First interactive visuals.** Compare text and numbers in the Python example and change the viewing angle on a mug.
- [x] **Reusable visual engine.** [Explore four examples](examples/visuals/index.html) or [write a new diagram](.agents/skills/study-plan/references/visuals.md) using shapes, sliders, expressions and readouts. The same workbook checks settings for initial lessons and tutor revisions.
- [x] **Graphs, timelines and cause-and-effect scenarios.** [Explore three lessons](examples/visuals/explore.html). Use calculated or measured series, inspect events with or without known intervals and change factors to compare consequences. The [shared schema](.agents/skills/study-plan/references/visual.schema.json) covers initial lessons and tutor revisions.
- [x] **Adaptive visual teaching.** [Try a film editing lesson](docs/workbook-guide.md#try-adaptive-visual-teaching). Offer a visual for a specific obstacle, compare first attempts on new questions and check later recall separately. [Guide for tutors](.agents/skills/study-plan/references/adaptive-visuals.md).
- [x] **Interactive maps.** [Try three map puzzles](examples/visuals/maps.html) or [author a new one](.agents/skills/study-plan/references/maps.md). Use the [offline atlas](docs/atlas.md) for named locations with an accessible text list. Verify lesson claims separately.
- [x] **Lesson layouts.** Choose a [format for the practice](.agents/skills/study-plan/references/workbook.md#lesson-presentation) with a reading layout for unfamiliar subjects.

</details>

## v0.6 · Continue the same course

- [x] Separate the shared teaching protocol from the host and document [manual review](docs/setup.md#review-with-another-model) and [direct adapters](docs/setup.md#connect-a-reviewer).
- [x] [Exercise two live assistants](docs/assistant-handoff.md). Keep model quality separate from a successful save.
- [x] [Move a private backup](docs/device-transfer.md) between isolated browsers, keep both versions and test stale replies and failed saves.
- [ ] Complete the physical desktop and phone round trip. Hosted machines and mobile-sized browser tests cover a narrower set of conditions.

## v0.7 · Check the tutor’s judgment

- [x] [Compare explanations behind the same decision](docs/teaching-evaluation.md) and review the lesson a tutor would actually deliver. The alpha.5 development tools support custom subjects and separate first attempts from repairs.
- [x] [Compare live Codex and Claude follow-ups](docs/live-reasoning-trial.md) across subjects and check a change to the tutor’s stopping rule on separate cases.
- [x] [Evaluate complete lessons from Codex and Claude](docs/live-lesson-trial.md) with the detailed rubric. Report missing work, failures and matched retests. Compare independent ratings on four new subjects.
- [x] [Review equivalent answers and alternate methods](docs/answer-review-trial.md). Keep the first response, its reasoning and the local score distinct. Check both missed alternatives and false credit.
- [x] [Choose when to explain, ask, challenge or move on](docs/adaptive-feedback.md). Use the learner’s reasoning, requests and previous work. Protect the time for scheduled checks.
- [x] [Compare both tutors on the same 44 histories](docs/teaching-reliability.md), including direct and brief preferences. Score the lesson the learner receives and keep targeted retests separate.
- [x] [Test identical correct answers with different reasoning](docs/right-answer-wrong-reason.md). Keep each faulty rule open until a learner independently demonstrates the distinction.
- [x] [Compare Codex and Gemini Neon on matched returns](docs/retention-trial.md). Check whether a change in delayed evidence changes the delivered lesson when later work is identical.
- [x] [Look for copied decisions, answer cues and unstated assumptions](docs/question-quality-trial.md) across ten subjects. Repeat selected cases after revising the teaching guidance.
- [ ] Run a [personal pilot](docs/personal-review.md) with one tutor, a saved copy and a delayed return. Record when a familiar decision masquerades as fresh work.
- [ ] Have a human reviewer assess new examples and repeat them with different tutors. Include non-English responses and method-specific requirements.

- [x] [Evaluate fresh replies](docs/tutor-trials.md) on 20 fictional histories. Preserve the failed lessons and score targeted retries separately.
- [x] [Reserve time for a delayed check](examples/archive.html) and distinguish help, uncertain answers, missing work and sources due for review.

## v0.8 · Test learning with people

- [x] Prepare the [facilitator script](docs/study-session.md), balanced assignments, blind scoring and consent-aware reporting. Use the [offline timer](tools/study_timer.html) and [scoring desk](tools/score_sheet.html) from the downloaded project.
- [ ] Compare a plain assistant and Study Plan under the [same time limit](RESEARCH.md#how-to-test-the-promise). Score new work independently and check again after a week.
- [ ] Report consented results, missing attempts, costs in time and limitations. If the comparison reveals a problem, fix it and repeat the affected test.

## v0.9 · Protect existing work

- [x] Document [format 2, upgrades and recovery](docs/workbook-recovery.md) and [private data flows](docs/privacy.md). Run upgrade, failure and size tests on copies.
- [ ] Have independent contributors try first installation, long courses, keyboard and screen reader use, physical phones and print. Record the combinations that work.

## v1.0 · Release what we can support

- [x] Track the [release decision and evidence](docs/release-readiness.md) separately from software checks. Flag missing records before preparing the stable tag.
- [x] [Install the packaged application](docs/release-testing.md#rehearse-the-packaged-workbook) in a disposable home and project. Exercise offline drafts and a simulated manual review in Chromium.
- [ ] Rehearse the published install and recovery instructions against the release candidate. Resolve outstanding data loss, privacy, assessment and access blockers.
- [ ] Publish matching packages, demos, migration notes, tested capabilities and pilot findings with permission. Keep unsupported modes clearly labeled.

[Expanded plan and acceptance checks](docs/delivery-plan.md) · [Ideas to revisit after v1.0](docs/delivery-plan.md#what-could-come-next)

## Earlier milestones

<details>
<summary>Completed work in v0.1 through v0.4, including the v0.4 work shipped with v0.5</summary>

## v0.1.0 · A working course from start to finish

- [x] Turn a goal, starting point and uneven study windows into lessons with a final independent task.
- [x] Research source-dependent topics when search is available and attach readings to lessons.
- [x] Offer offline exercises, local progress, portable backups and optional Codex review.
- [x] Preserve attempts, hints, reflections and evidence for individual skills within a course.
- [x] Shorten the next lesson and keep completed or started work intact.
- [x] Supply four example courses, a setup checker, a local installer and contributor tests.

## v0.2.0 · Find the right starting point

**First experiment**

Give two learners the same final answer. One got there directly. The other needed a hint and still has the wrong explanation. Ask each a short, unfamiliar question. The result should change what each learner practices.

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

[Included in v0.5.0](CHANGELOG.md#040--remember-and-replan) · [Try the new examples](docs/setup.md#try-v040-locally)

- [x] **Delayed recall and spaced repetition.** [Use fresh checks](docs/workbook-guide.md#check-what-you-remember) inside existing warm-ups. Adjust timing from first attempts, show the reason and preserve evidence across assistants.
- [x] **Replan after a missed day.** [Preview and move whole lessons](docs/workbook-guide.md#move-lessons-after-a-missed-day) within the remaining budget. Protect started work and the final check. Show a feasible extension when one window can cover the gap.
- [x] **Adapt scope to a deadline.** [Preview a shorter plan](docs/workbook-guide.md#fit-a-shorter-deadline) with an optional deadline and dated study windows. When the full course won’t fit, compare shorter lessons where the author supplied them. Let the learner choose what to defer and preserve the full final check.
- [x] **Long-term retention checks.** [Compare the first attempt with delayed work](docs/workbook-guide.md#see-what-lasted), measure gaps since the last recorded practice and use the result to choose a fresh exercise within the same time budget.
- [x] **Calendar export.** Let learners [review and export](docs/workbook-guide.md#export-a-calendar-file) selected study windows, download a private `.ics` file and decide whether to import it.

**Ready when** losing Thursday’s session triggers a feasible plan with a final check, a clear explanation of tradeoffs and no double counting of time already spent. If no plan fits, show the remaining shortfall.

</details>

## Help decide what comes next

Describe a moment when the tutor made a poor teaching decision. Include a goal, a time window, an invented attempt and the next task you would have chosen. Keep real learner records private. See [contributing](CONTRIBUTING.md).
