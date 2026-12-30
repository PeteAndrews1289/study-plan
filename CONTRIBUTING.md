# Contributing to Study Plan

You can help by teaching us where the tutor gets stuck. A precise correction to one answer key is a useful contribution.

## Pick a first change

- **Try a lesson.** Note the first moment you had to guess what to do. Suggest clearer wording or a different time estimate.
- **Check a source.** Link to the issuing body, give the edition and section and explain which exercise needs updating.
- **Write a test case.** Give two invented learners the same score with different reasoning. Show how the tutor should respond differently.
- **Improve accessibility.** Try the workbook using only a keyboard or a narrow screen. Include the exact step that became difficult.

See [the roadmap](ROADMAP.md) for larger ideas and [the delivery plan](docs/delivery-plan.md) for specific changes and acceptance checks. For a change to the workbook format, learner data or review process, describe the use case and compatibility plan in an issue before investing in a large patch.

## Keep learner work private

Use fictional answers, notes, goals and schedules. Do not attach actual learner workbooks, calendar exports, session links, credentials, raw CLI logs, private records, restricted documents or real operational details. Reproduce a problem in a clean example first. Report a sensitive vulnerability privately through the repository’s security reporting option if available. Avoid public reports containing sensitive details.

## Where changes belong

| Change | Start here |
| --- | --- |
| How the assistant plans | [Skill instructions](.agents/skills/study-plan/SKILL.md) |
| How it evaluates a learner | [Tutor guide](.agents/skills/study-plan/references/tutoring.md) |
| Knowledge map and prerequisite checks | [Authoring guide](.agents/skills/study-plan/references/workbook.md#map-prerequisites), [Python](.agents/skills/study-plan/scripts/knowledge_map.py) and [browser](.agents/skills/study-plan/assets/knowledge-map.js) |
| How it selects readings | [Source guide](.agents/skills/study-plan/references/source-guide.md) |
| Activities, layout and progress | [Workbook template](.agents/skills/study-plan/assets/workbook.html) |
| Spaced review and retention | [Recall](.agents/skills/study-plan/scripts/recall.py) and [retention](.agents/skills/study-plan/scripts/retention.py) |
| Schedule, deadlines and shorter lessons | [Python](.agents/skills/study-plan/scripts/scheduling.py) and [browser](.agents/skills/study-plan/assets/scheduling.js) |
| Mock exams and interviews | [Authoring guide](.agents/skills/study-plan/references/workbook.md#build-a-mock-session), [validation](.agents/skills/study-plan/scripts/mock_practice.py), [browser](.agents/skills/study-plan/assets/mock-practice.js) and [tests](tests/browser_mock_practice.py) |
| Calendar downloads | [Calendar export](.agents/skills/study-plan/assets/calendar.js) and [browser tests](tests/browser_calendar.py) |
| Course structure and validation | [Workbook guide](.agents/skills/study-plan/references/workbook.md) and [renderer](.agents/skills/study-plan/scripts/build_workbook.py) |
| Installation or example launcher | [study.py](study.py) |
| Behavior that needs a human check | [Learner scenarios](tests/scenarios.md) |

## Run the checks

Work in a branch on your fork. Use Python 3.8+ and run these from the repository root. The automated tests use temporary workbooks and simulated model responses. They do not use an AI allowance.

```sh
python study.py doctor
python -B -m unittest discover -s tests -v
git diff --check
```

For workbook changes, open an example in a fresh browser profile. Try a wrong answer, request a hint, reload, finish and resume. Check keyboard navigation and a phone-sized screen. A live review uses Codex allowance and is optional for routine contributions.

See [release testing](docs/release-testing.md) for archive and browser checks in CI. The browser suite uses Playwright and Chromium. In a Python environment with the Playwright package installed, run the following. To use an existing Chromium executable, set `CHROMIUM_PATH` to its path and skip the first command.

```sh
python -m playwright install chromium
python -B -m unittest discover -s tests -p "browser_*.py" -v
```

For a focused run, use a single module such as `python -B tests/browser_diagnostics.py -v`. For recall and retention, compare a delayed first attempt with a retry or a self-assessment. For calendar changes, inspect the file locally with fictional times.

For scheduling, try an earlier deadline, an overrun and an impossible time limit. Verify the preview leaves saved work alone until the learner applies it. Check that a plan can only be applied if the full final lesson fits. Reopen a backup and confirm the selected exercises match.

For confidence or tutor changes, run `python -B tests/test_learner_cases.py` to replay the [15 fictional histories](docs/tutor-evaluation.md). Run `python -B tests/browser_confidence.py` with the same Playwright setup to compare the offline and tutor decisions. New cases should include an expected teaching choice written before looking at the result. Keep the original evaluation drafts unchanged for comparison.

For knowledge map or profile changes, run `python -B tests/browser_knowledge.py -v` and `python -B tests/browser_profile.py -v`. Keep the Python and browser decisions in sync. Include a case where the same planned exercise needs a different opening, and another where the plan must stay as it is.

For teaching approaches, run `python -B tests/browser_teaching.py -v`. Exercise [the fair workbook](examples/ratios.html) and a self-assessed performance. Keep the decisions in `assets/teaching.js` and `scripts/teaching.py` consistent. Check that the reviewer can preserve a task without seeing its answer.

For source changes also run `python -B tests/browser_sources.py -v`. Check the demo with `python .agents/skills/study-plan/scripts/source_check.py examples/pluto.json --as-of 2026-12-30`. Expect one unverified event requirement. Try the same command with `--as-of 2027-12-29` to exercise the scheduled review. These commands inspect saved evidence offline. Test actual discovery using the [research scenarios](tests/scenarios.md#check-source-discovery) in a search-enabled session.

For cross-course changes, run `python -B tests/browser_memory.py -v` and `python -B tests/test_course_memory.py -v`. Check both previews, an empty destination, two skills with the same name, removal and a stale review. Keep [the file format](.agents/skills/study-plan/references/workbook.md#format-for-other-assistants), browser and Python validation in sync. Use only invented learner records.

## Change a course

[Reuse a rehearsal exercise](docs/reusable-exercises.md) with a written alternative. Check the [workbook design notes](docs/design-notes.md) before changing navigation or print layouts.

Edit its JSON source. Keep every exercise and opening inside the session budget. Give learners a way to try a fresh case independently. For open-ended tasks, write criteria that allow more than one good answer.

Add an optional `flex` alternative only when the shorter lesson works on its own. Name the practice the learner would defer and check every remaining prompt, including the reflection. Keep prerequisite explanations, assessed objectives, readings and the final lesson intact. Compare [the Python course](examples/python-with-ai.json) with [the drawing course](examples/drawing.json), where later prompts depend on sketches made earlier.

To preview a change, choose a new output filename. The renderer refuses to overwrite files.

```sh
python .agents/skills/study-plan/scripts/build_workbook.py examples/drawing.json preview.html
```

The preview has its own private history. For the checked-in example, run the command again with a fresh output path and `--public-example`, then replace the matching generated example HTML with that clean result. This flag omits the private copy ID so examples are reproducible. Public examples need distinct course IDs and a version bump when a question or key changes. For a template change, repeat for each JSON course. Leave `rate-changes.html` alone unless its standalone lesson changes. Do not use **Save a copy with progress** to build a public example. The tests compare each checked-in workbook to the renderer output.

If you add a file the installed skill needs, update the explicit file list in `study.py` and test a clean install. Keep the license in the skill and generated workbook.

## Preview the lesson gallery

Run the following from a clean checkout. Choose a new or empty output folder.

```sh
python -B tools/build_demo.py .private/site-preview
python -m http.server 8000 --bind 127.0.0.1 --directory .private/site-preview
```

Visit `http://127.0.0.1:8000/`. Open a lesson, return with **All lessons** and try a backup offline. Stop the server with Ctrl+C. The [Pages workflow](.github/workflows/pages.yml) publishes the [gallery](site/index.html), the [local request form](site/plan.html), the clean workbooks named in [the example list](study.py), the rate-change example and the [allowlisted visual lessons and previews](tools/build_demo.py). It checks the generated pages against the public course sources. Keep personal data out of every example. Run `python -B tests/test_demo.py` to verify the publication rules.

## Open a pull request

Explain the learner’s problem, your change and how you checked it. For teaching changes, include a short before-and-after example. For UI changes, use screenshots with fictional data. Check the staged file list and diff before committing. Keep unrelated changes separate.

The repository uses the [MIT License](LICENSE). Submit original material or material you have permission to share. Link to external readings and write your own examples.
