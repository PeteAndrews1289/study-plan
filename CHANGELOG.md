# Changelog

## 1.0.0-alpha.6 · What you remember after a break

- Check new assessments against earlier solutions and flag possible giveaways in previews and hints. Optional warm-ups are marked ungraded. Numeric checks accept a mathematical minus on new attempts. Read the [question review with Codex and Gemini Neon](docs/question-quality-trial.md) or try a [personal pilot](docs/personal-review.md).

- [Compare first responses in the workbook](docs/workbook-guide.md#measure-learning-in-the-workbook). See before and after checks, delayed recall, changed cases, tutor-reviewed reasoning and logged versus planned time in Progress. Older exercises keep their original meaning.
- Try [The listening room](examples/learning-check.html), an offline two-visit lesson. The local and portable tutor reports use the same evidence as the learner's view.
- Use the first attempt after a break to guide the next lesson, even when later practice goes well. The workbook and tutor now agree about short gaps, familiar checks and final returns. [Compare Codex and Gemini Neon across six subjects](docs/retention-trial.md).

## 1.0.0-alpha.5 · Check the reasoning behind the answer

This prerelease includes the guided reading and practice changes from the alpha.4 candidate. The [human learning and device checks](docs/release-readiness.md) remain open.

- [Check the reasoning behind a correct answer](docs/right-answer-wrong-reason.md). Credit the result, teach the faulty step and look for a fresh explanation that rules out that shortcut. Reviewers now need an exact supporting phrase for a valid answer marked flawed. Older workbooks keep their scores and saved reviews.

- Keep a declined reasoning question out of the next warm-up, feedback and skill map. Protect independent practice and required reviews. [Compare teaching across 44 fictional histories](docs/teaching-reliability.md) with Codex and Claude.

- [Adapt feedback to the learner’s reasoning](docs/adaptive-feedback.md). Tutors can explain a gap, ask about a specific step, offer a challenge or move on. Choose direct or brief feedback during reflection. Optional questions and challenges use the scheduled warm-up and leave scores alone.

- [Check answers and reasoning separately](docs/answer-review-trial.md). Short answers can accept equivalent numbers, word variants and unordered lists. Tutors can flag faulty keys, ambiguous prompts and correct results with unsound explanations. Existing attempts and scores stay intact. Regenerate older private question worksheets that contain short answers before verifying a new draft.

- [Review complete lessons across subjects](docs/live-lesson-trial.md). The tutor checks whether feedback gives away a later answer and whether the learner’s mistake would change the result. Evaluation reports now show subject totals, selected retests and source checks withheld from grading.

- Give feedback once a learner has justified the answer. Reserve follow-up questions for a specific unresolved step. See the [live Codex and Claude comparison](docs/live-reasoning-trial.md) and the eight new regression cases.

- [Evaluate a tutor’s teaching](docs/teaching-evaluation.md) on 18 fictional learners in matched pairs or apply the detailed rubric to 28 existing lesson histories. Try the offline review desk with four sample replies, add cases for a new subject and inspect failures alongside missing work.

- [Test your reasoning](docs/workbook-guide.md#test-my-reasoning) before checking an answer. Ask a connected tutor or bring a question back from another assistant. Keep your first explanation, up to two questions and later revisions separate. Reviewers can use them to choose the next exercise.

- [Flag a confusing step](docs/workbook-guide.md#flag-an-issue-while-you-study) and choose which comments to share with a tutor.
- [Reconsider a decision](docs/workbook-guide.md#make-a-decision-when-the-facts-change) when a new record arrives. The two [technical labs](docs/labs/README.md#work-from-the-project) keep the same study budgets. Authors can [adapt the exercise](.agents/skills/study-plan/references/workbook.md#reveal-new-evidence) to another subject and check whether different evidence would change a sound answer.

## 1.0.0-alpha.4 · From reading to independent practice

These changes were prepared as a release candidate and are included in the alpha.5 downloads.

- Read a topic in sections, see a worked decision and get help with a missing foundation. Authors can [link each check to its teaching](.agents/skills/study-plan/references/workbook.md#link-practice-to-teaching) and ask for reasoning before the learner sees the choices.
- [Audit questions and answers](.agents/skills/study-plan/references/question-review.md) on each route. Check what makes a plausible mistake tempting and which change in the evidence would change the answer. A private worksheet keeps the review separate from the workbook.
- Give feedback on the actual attempt. Distinguish assisted practice, independent decisions, open work and a later attempt in a different setting. Pace estimates can adapt after completed practice.
- Try the [defensive cybersecurity and AI engineering labs](docs/labs/README.md) offline or with `study.py start`. Both include a written deliverable, a revision and a five-minute return four days later. The standalone skill includes both teaching guides.
- Retry brief Windows file locks during a save without submitting a second attempt. [Back up existing work](docs/setup.md#backups-updates-and-removal) before upgrading. A format upgrade preserves the course content. Ask a tutor to revise upcoming lessons separately.

[Human learning and device checks](docs/release-readiness.md) remain open. This is a prerelease.

## 1.0.0-alpha.3 · A course of your own

[Authoring guide](docs/make-a-course.md) · [How to test the preview](docs/release-testing.md#rehearse-the-packaged-workbook) · [Open decisions](docs/release-readiness.md)

- [Prepare a course request](https://peteandrews1289.github.io/study-plan/plan.html) in your browser. Check the total minutes before sharing your request.
- Try all ten [experiments](examples/visuals/index.html). Keep the selected exercise when opening the workbook and keep unrelated skills out of the list of unfinished work.
- On a short phone the start button comes before the illustration. [The alpha.2 tag check](https://github.com/PeteAndrews1289/study-plan/actions/runs/52720802795) caught a partially hidden button on Linux at 320 × 568. That tag remains in the history without a published download.
- Use `python study.py new`, edit `course.private.json` and run `python study.py build`. Try an eight-minute puppet theatre exercise, then change it to a subject of your own. Each build keeps a separate history. An existing file stays intact.
- [Draw a cover](.agents/skills/study-plan/references/workbook.md#draw-a-cover) with lines, curves and a small palette. Reveal selected parts during a worked example. Keep the text answer available and check a fresh problem independently.
- Predict the next adjustment in the [five-minute print shop](examples/press.html). The same illustration format now works for a changing cast and a two-color proof.
- Try the original telescope and film projector covers in the downloaded astronomy and editing workbooks. Public demos follow the regular release.
- Rehearse an edited first lesson from both archives. Carry forward v0.7.6’s improvements to restoring work, printing exercises and correcting a tutor.
- Try the [first-use guide](docs/learner-pilot.md#use-the-facilitator-guide) with a consenting volunteer. Time the first exercise, record directions separately from hints and print a blank observation sheet.
- Keep session times and exclusion reasons private. Withhold uncommon score combinations and small changes in follow-up coverage in public drafts. If you tried a previous preview, keep any old report private and regenerate it before review.
- Check each study stage against the timer before enrolling. The offline scoring sheet and the command line now agree on which answers fit the 5,000-character limit, including answers with extra space at the end.
- Watch for a 15-second reminder before each time limit. Run `python tools/learning_study.py validate ../comparison` to check the records before preparing a scorer sheet.
- Report [immediate check time](docs/learning-study.md#interpret-the-results) only when the clock recorded a check. Preserve unfinished sessions and the full time spent.
- Run upgrade and save recovery checks in Chromium, Firefox and WebKit, including an interrupted write, a stale tab and a damaged export.
- Test [eight new fictional histories](docs/transfer-trial.md). Neither writer passed the full teaching review on any of the eight. Keep the experimental writer out of the product and verify generated lessons.

The preview includes the study and recovery tools. A supported v1.0 still needs independent installations, real-device checks and consented learning observations.

## 1.0.0-alpha.1 · Release rehearsal

[What's ready and what's pending](docs/release-readiness.md) · [Test the packages](docs/release-testing.md#rehearse-the-packaged-workbook) · [Keep your original workbook](docs/workbook-recovery.md)

This preview combines the v0.7.2 field guides and review protections with the v0.8 study and v0.9 recovery tools. The stable v1.0 decision stays open.

- Find the next lesson in a long plan without starting it. Progress explains the warm-up separately from the next spaced review.
- Use `python study.py upgrade "saved.private.html" --output "updated.private.html"` to create a new offline copy with the current controls. Review the saved work before switching. Export browser-only changes first.
- Rehearse both installation routes, an offline draft, an upgrade, resume and a simulated manual tutor reply using the release archives. Check recorded evidence when preparing a stable v1.0 tag.
- Compare [40 first drafts from one local model](docs/local-format-trial.md). Keep the original adapter and the experimental status of local model review.

## 0.9.0-beta.1 · Recovery preview

[Restore a workbook](docs/workbook-recovery.md) · [Large courses](docs/workbook-limits.md) · [Privacy](docs/privacy.md) · [Device checklist](docs/device-transfer.md)

- Use `python study.py list` and `python study.py start atlas` to launch any of the 16 workbooks, including the five visual courses.
- Replay fictional work saved by eight builds, from the v0.1 drawing exercise to the v0.8 preview. Check the next save against the original course and lesson history.
- Keep practice notes and feedback questions editable after moving a connected workbook offline. A half-written answer stays separate from the criteria until you open them.
- Exercise interrupted writes, conflicting tabs and denied storage. Avoid a second server response when someone closes a tab during a download.
- Time offline lessons, browser saves, exports and reopens on long synthetic courses. Test both sides of review and storage limits.
- Exercise the Windows download on Linux with three browser engines. Independent installations, screen readers and physical phone transfers remain open.

## 0.8.0-beta.1 · Learning study preview

[Rehearse with fictional data](docs/learning-study.md) · [Facilitator script](docs/study-session.md)

- Assign both teaching approaches and goal orders across four slots. Track consent to participate separately from permission to include combined results.
- Time each phase with a local browser timer or print a blank observation sheet. The offline scoring desk can download a draft and resume at the next undecided response.
- Give a scorer shuffled, coded answers without planner labels. Keep zero, unanswered and unscorable checks distinct.
- Measure setup and teaching separately from the independent task. Record overruns, missing checks and intervening practice. Report paired scores using the actual denominators.

This preview includes research tools in the full project. No one has been enrolled through this release. The full v0.8 milestone requires independently scored observations and follow-up after a week.
## 0.7.6 · Open the experiment you chose

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.6/study-plan-v0.7.6.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.6/study-plan-skill-v0.7.6.zip) · [Update a copy](docs/setup.md#backups-updates-and-removal)

- Browse all 21 lessons and previews from `site/index.html` after extracting the full project. Earlier versions assumed the gallery was on GitHub Pages.
- Choose [Pottery](https://peteandrews1289.github.io/study-plan/examples/visuals/fieldbook.html#path=4), the [Pacific atlas](https://peteandrews1289.github.io/study-plan/examples/visuals/atlas.html#path=3) or another experiment. **Open workbook** takes you to the exercise you were exploring. Previously seven of the ten choices led to the wrong lesson.
- Follow one [Python review](docs/setup.md#review-with-another-model) from the first lesson to the next. Keep full backups private and inspect requests before sharing them.
- Keep a draft when you arrive from a different experiment. You can stay where you are or switch. Private copies ignore path links.
- Compare the time for each path on the cover. Look for new illustrations of a train and compass, a pot and a photograph, a stopwatch and a microphone. On phones the start control comes before the picture.
- Print a blank course worksheet. Print all the records in a timeline, all the readings on a graph or a clean set of scenario choices after experimenting.
- Read Plan and Progress together. Skills outside the selected plan no longer look like unfinished work. The map still includes relevant prerequisites and keeps past evidence.

## 0.7.5 · Make your own course

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.5/study-plan-v0.7.5.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.5/study-plan-skill-v0.7.5.zip) · [Update a copy](docs/setup.md#backups-updates-and-removal)

- [Prepare a study request](https://peteandrews1289.github.io/study-plan/plan.html). Combine different session lengths or ask the tutor to help choose a schedule. Review the text before you share it. The page runs locally and makes no AI calls.
- [Edit a working course](docs/make-a-course.md). Use `python study.py new`, change the JSON and run `python study.py build`. The standalone skill includes the same editable starter and its own builder. Each new workbook gets separate browser progress.
- [Line up two inks](https://peteandrews1289.github.io/study-plan/examples/press.html) in a five-minute print shop lesson. The two-color proof and the puppet theatre use the same [drawing instructions](.agents/skills/study-plan/references/workbook.md#reveal-the-result-in-a-picture). Predict each change before opening the explanation. A separate task checks your work.
- Read both definitions in the [astronomy lesson](https://peteandrews1289.github.io/study-plan/examples/pluto.html) before drawing a conclusion. Look for original telescope and [film projector](https://peteandrews1289.github.io/study-plan/examples/visuals/compare.html) covers. On short phones the start button comes before the picture.

## 0.7.4 · Check the tutor’s suggestion

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.4/study-plan-v0.7.4.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.4/study-plan-skill-v0.7.4.zip) · [Update a copy](docs/setup.md#backups-updates-and-removal)

- [Compare four fictional learners](https://peteandrews1289.github.io/study-plan/#tutor) who reached the same answer. Switch between their original one-minute warm-ups and see an assumption the reviewer caught.
- Give each new private build a separate browser history. Older workbooks with the same ID and version could show another file’s notes and credit in the same browser. [Check older work before reviewing or sharing](docs/privacy.md#where-a-lesson-goes).
- Reject duplicate choice labels and answers that require a line break when building a course or replacing a lesson. Older saved work remains readable.
- Follow a tutor’s suggestion to the matching observation in your learner profile. Preview how a different approach would change the warm-up before saving. A written correction stays available for the next requested review.
- Keep the title and question of a graded prerequisite check out of early previews, including comparisons between profile changes. This protects the first attempt in the ordinary interface. Questions and keys are still present in the offline file.
- Preserve a draft response when a source needs rechecking. Affected warm-ups go on hold when reopened or used after the date changes. Earlier feedback is available as history.
- Print a fresh exercise. Earlier workbooks could distinguish a learner’s choice by its outline, hide a source warning, omit map pins or include a worked solution. Check older printouts before sharing. Update the workbook before printing again.

## 0.7.3 · Pick up where you left off

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.3/study-plan-v0.7.3.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.3/study-plan-skill-v0.7.3.zip) · [Update a copy](docs/setup.md#backups-updates-and-removal)

- Find the active lesson in a long plan. See why its warm-up changed without revealing the question.
- Keep the first confidence prediction attached to the original choice after a retry. Use **Choose again** to return to the options with the keyboard.
- In Results, reopen a missed or blank mock question with its explanation or criteria. Exercises stay locked and the score stays the same.
- See when an optional return check opens in local time. Results and Brief show the same status. A visit to Progress still leaves the task unopened until you start it.
- If autosave stops, [save this tab separately](docs/device-transfer.md) beside the warning. A missing or partial local save reply pauses further writes and reviews after 15 seconds of active use. A late reply can no longer hide the warning.

## 0.7.2 · Illustrated field guides

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.2/study-plan-v0.7.2.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.2/study-plan-skill-v0.7.2.zip) · [Upgrade instructions](docs/setup.md#backups-updates-and-removal)

- **Update the launcher before using connected reviews.** Earlier versions could send a replacement file’s work to the selected tutor if someone changed the file under an open tab and both exports shared a revision. The local launcher now checks the course and export before sending, saving or applying a reply. Generate a fresh manual request for an exported copy after upgrading.
- Examine a postmark, a receipt or a specimen before opening the interpretation. [Course authors and tutors](.agents/skills/study-plan/references/workbook.md#let-the-learner-predict-before-reading) can apply these formats to new subjects using plain data.
- Trace Python on a paper listing and uncover one result at a time. Rehearse a phrase at the café counter. [Browse by task and time](https://peteandrews1289.github.io/study-plan/) or use the launcher to open any of the 16 complete examples.
- Keep each price with its question for screen readers. Bring the next line into keyboard reach and preserve comparison labels in high contrast.
- Carry practice notes into a portable copy and handle a closed browser tab during a local response. Review requests still exclude unfinished work.
- [v0.8](https://github.com/PeteAndrews1289/study-plan/releases/tag/v0.8.0-beta.1) and [v0.9](https://github.com/PeteAndrews1289/study-plan/releases/tag/v0.9.0-beta.1) are separate previews for evaluation and recovery testing. Their archives predate this design update.

## 0.7.1 · Keep unfinished writing private

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.1/study-plan-v0.7.1.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.7.1/study-plan-skill-v0.7.1.zip) · [Upgrade instructions](docs/setup.md#backups-updates-and-removal)

- Exclude unfinished lesson answers, working notes and reflections from tutor requests. Earlier builds could include a draft if you started the next lesson before requesting a review of the previous one. The complete local backup still includes drafts.
- Preserve keyboard focus after a hint, a marked answer, a map zoom or a step change in a visual preview. Give answer choices distinct spoken names and underline selections in forced colors.
- See [who can see your work](docs/privacy.md) and how to remove local copies.
- To update, use the new launcher and skill. Create a fresh review request after updating. An older request file retains its contents. Updating cannot recall a request that has already been shared.

## 0.7.0 · What stayed with you?

The source tag is available for comparison. Use the v0.7.1 downloads above for the privacy fix.

- [Write a museum label](examples/archive.html) and try a different object seven days later. An optional delayed check fits inside the original time limit and records the real gap and help used. Existing courses keep their original schedules.
- See your initial and revised answers beside the next action. Progress puts the most recent work and due checks before deeper analysis. Interactive figures put the instruction before the controls.
- Choose one of nine built-in illustrations independently of subject. The market and museum covers feature new drawings.
- [Read the 20-case trial](docs/tutor-trials.md), including model failures, six targeted retests and the [offline evaluation tool](docs/evaluating-tutors.md). The examples are fictional. Learning outcomes with real participants remain unknown.

## 0.6.0 · Continue the same course

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.6.0/study-plan-v0.6.0.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.6.0/study-plan-skill-v0.6.0.zip) · [Upgrade instructions](docs/setup.md#backups-updates-and-removal)

- [Resume any existing private workbook](docs/assistant-handoff.md) with `python study.py resume`. Use saved progress with a different assistant. An experimental Ollama example is included in the project ZIP.
- [Protect divergent copies](docs/device-transfer.md). Each export gets a unique name. The workbook identifies stale tabs and can recover the original file separately from browser progress. Damaged progress records show a recovery warning before saving.
- Read the schedule before calendar settings. Unfinished tasks withhold their detailed prompts and checks in Plan and print. Map controls have larger, higher-contrast targets.
- The live handoff used fictional work. Automated tests cover Windows-to-Linux transfer. Testing a physical phone and measuring real learning remain open.

## 0.5.0 · Practice

[Download the project](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.5.0/study-plan-v0.5.0.zip) · [Standalone skill](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.5.0/study-plan-skill-v0.5.0.zip) · [Upgrade instructions](docs/setup.md#backups-updates-and-removal)

This cumulative release includes the v0.4 work listed below. Back up older workbooks before upgrading. New activities require course content that uses them.

- [Rehearse a return or a project briefing](examples/visuals/rehearsal.html) with optional recording, playback and discard controls. Takes stay in the visible exercise. Speech remains self-assessed. [Write a new exercise](docs/reusable-exercises.md) using the same format.
- Follow a subject from Brief through Progress with [illustrated covers and print layouts](docs/design-notes.md). Try the [updated lesson library](https://peteandrews1289.github.io/study-plan/) without a sign-in.
- Add [archive verification, browser checks and upgrade tests](docs/release-testing.md) using a fictional learner’s v0.3 backup. Tests use simulated devices. Real learner and physical device checks are pending.

- [Explore three map puzzles](examples/visuals/maps.html). Compare places, zoom and pan, or use the accessible list. Tutors can [write a map as JSON](.agents/skills/study-plan/references/maps.md) in lessons and reviews. The [pinned Natural Earth atlas](docs/atlas.md) supplies the geographic points and land outlines offline.

- [Test whether a diagram helps](examples/visuals/compare.html) in six short film editing lessons. The workbook recommends an explanation based on recent difficulty and comparable first attempts. See later recall separately, switch methods or skip an example. Tutors can [prepare or revise a visual comparison](.agents/skills/study-plan/references/adaptive-visuals.md) within the existing lesson time.

- [Compare runners, date a photograph or arrange a theatre](examples/visuals/explore.html). Graphs, timelines and cause-and-effect scenarios use a [shared JSON format](.agents/skills/study-plan/references/explorers.md) that works offline in new lessons and tutor revisions. Use keyboard controls, inspect table values and compare outcomes with the starting choices.

- [Explore interactive diagrams](examples/visuals/index.html) for sunlight, weaving, print layout and pottery. Author a new one with [plain JSON](.agents/skills/study-plan/references/visuals.md) in an initial lesson or a tutor revision. The compiler checks every setting and the workbook runs offline. Each diagram includes a text alternative.
- Keep long tutor reviews within the Windows command length limit by sending oversized prompts through standard input.

- [Try three lesson formats](docs/workbook-guide.md#try-three-lesson-formats). Rehearse a café order from memory, adjust the eye height of a drawing reference or compare text repetition with multiplication in a Python trace.
- Open the [Python workbook](examples/python-with-ai.html) to see the next activity, its planned time and up to three upcoming lessons on the Brief. Start or resume there, or open the full plan to adjust your schedule.
- [Try a mock exam or interview](docs/workbook-guide.md#try-a-mock-exam-or-interview). Choose a timed or untimed attempt. Answers stay editable until submission. The timer survives a reload. Practical responses are self-assessed against visible criteria after submission.
- Keep upcoming questions and unfinished replies out of tutor reviews. Preserve the original responses and track blanks separately from checked answers.

## 0.4.0 · Remember and replan

[Try these changes locally](docs/setup.md#try-v040-locally). Included in the cumulative v0.5.0 release. There was no separate v0.4.0 tag.

- [Check recall after a delay](docs/workbook-guide.md#check-what-you-remember) inside an existing warm-up. Fresh questions return sooner after help and later after independent success. Try the fair or market workbook.
- [See what lasted](docs/workbook-guide.md#see-what-lasted) across a week or a month. Compare first attempts and the actual gaps between them. A delayed miss can bring back a simpler case. Independent success after a week can unlock a new application. Self-assessments stay separate.
- [Move lessons after a missed day](docs/workbook-guide.md#move-lessons-after-a-missed-day). Preview how whole lessons fit, including time already spent and any per-window limit. Set an optional deadline and date each available window through that day.
- When the full course won’t fit, compare shorter versions prepared by the course author. See what you would give up and how many minutes you would save. You choose what to defer and when to apply the plan. Started lessons and the full final check stay intact.
- Keep answers and schedule decisions across backups and tutor reviews. The tutor reserves time for other lessons in the same window. A changed schedule or scope invalidates an earlier draft. Future recall questions stay out of review requests.
- Choose **Plan → Export to calendar**. Enter local dates and times, choose **Review events**, then **Download .ics**. You decide whether to import the private file. The workbook never connects to your calendar.

## 0.3.0 · Learner profiles and adaptive teaching

See why the tutor chose an exercise, correct an assumption and decide what to carry to another course. [Download v0.3.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.3.0/study-plan-v0.3.0.zip) or [update an existing installation](docs/setup.md#backups-updates-and-removal).

- Inspect, confirm, correct, dismiss or remove a suggestion in **Learner profile**. A correction can change the next untouched warm-up within the original time budget. Exporting or resetting a profile preserves completed work.
- Follow prerequisite links in **Knowledge map**. Try a short check inside the next lesson. Corrections take priority, and skipping earns no credit. Try the [market](examples/market.html) and [Spanish](examples/spanish.html) examples.
- Compare first attempts after different explanations in **Teaching approaches**. Choose another method, give feedback or set a preference. Try [the neighborhood fair](examples/ratios.html).
- Choose individual preferences or results in **Course memory**. Sharing starts off. Preview both the export and the import, then forget items at any time. Earlier results earn no credit in a new course.
- Review a saved workbook through [private JSON files](docs/setup.md#review-with-another-model) or an explicitly selected Python adapter. Codex remains available. A stale or mismatched reply leaves the workbook unchanged.
- Keep the same prerequisite order in connected and standalone revisions. When a source expires, keep the affected review as history and avoid using its recommendation for an untouched lesson.

## 0.2.0 · Adaptive lessons and source checks

Start with a short diagnostic, see which objectives need practice and let your next lesson respond to what you tried. [Download v0.2.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.2.0/study-plan-v0.2.0.zip) or [update an existing installation](docs/setup.md#backups-updates-and-removal).

- Rate your confidence before a check if you like. In Progress, compare predictions with first attempts by objective. See hints, retries and practical self-checks separately.
- Adapt the next warm-up within the planned time. Requests for another try or a slower pace take priority over a harder challenge. Save an optional response for the following review. [See the 15-learner evaluation](docs/tutor-evaluation.md).
- Fix a Windows connection reset when the local workbook server rejects a small request before its body arrives.
- Find readings in chat, record what each source supports and check editions, applicability and review dates. Try the new [Pluto example](examples/pluto.html).
- Keep disputed, superseded, out-of-scope and overdue material out of grading. Continue independent tasks in the same lesson.
- Audit saved evidence offline. Apply a researched refresh to untouched lessons with a backup, preserving earlier attempts and source records.
- Define learning objectives with stable IDs, observable criteria and optional readings. Inspect the latest check and earlier evidence for each objective in Progress.
- Use one or two optional checks inside lesson one. Hints, confidence, results and practical self-checks can change the first exercise. The chosen route survives a reload and a portable save.
- Give the tutor the exercises the learner saw. Preserve required objectives, practical assessments, prepared checks and assigned readings when adapting a lesson.
- Try the new market and storytelling workbooks. Existing v0.1.0 courses keep their original openings and saved records.

## 0.1.0 · Initial release

Study Plan creates personal lessons from a topic, a starting point and the time available. This release includes a Codex skill, a browser workbook and four courses you can try without an account.

### For learners

- Build a timed course, practice in chat or open a standalone workbook.
- Try Spanish, drawing, reading Python with AI or an illustrative Air National Guard cyber board rehearsal.
- Record attempts, hints, self-checks, reflections and actual minutes. Export a portable progress copy.
- Use the optional **Review my work** button to request feedback and adapt the next unstarted lesson in the same local file.

### For contributors

- Install the skill per project or per user with [study.py](study.py). Check the environment with `python study.py doctor`.
- Build and validate courses with Python’s standard library. Run the automated tests without an AI account.
- Use [teaching scenarios](tests/scenarios.md) to evaluate judgment and [the roadmap](ROADMAP.md) to pick a contribution.

### Current limits

Direct review requires a compatible signed-in Codex CLI and uses Codex allowance. Offline exercises use prepared feedback. Practical work and speech rely on learner reports unless the work can be inspected. Research happens during course creation when tools are available. The review button does not refresh sources, access the original chat or sync devices.
