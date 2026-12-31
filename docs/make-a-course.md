# Make a course on your own subject

[Editable example](../.agents/skills/study-plan/references/starter.json) · [Full course format](../.agents/skills/study-plan/references/workbook.md) · [Review options](setup.md#choose-a-setup)

## Prepare a request

Open [Make my own course](https://peteandrews1289.github.io/study-plan/plan.html) or open `site/plan.html` locally from the project. Give a goal and the time you can spend. For three 25-minute mornings and one 20-minute evening, add two rows. The page should show 95 minutes in four sessions. If you are still deciding, select **I don’t know my schedule yet**.

Choose **In a chat** to start with any assistant that can follow the request. Choose **In a Study Plan workbook** when the assistant can use the skill and run Python. Select **Prepare my request**. Check the text and share it only with the assistant you intended. You can copy it manually if the browser blocks clipboard access. The form has no connection to the assistant.

## Start with what you want to do

Give an assistant the [skill folder](../.agents/skills/study-plan) and a realistic task. For example, a first-time facilitator could ask this.

> I have two four-minute breaks before my first meeting. I tend to write down a suggestion as though we agreed to it. Help me tell the difference. Give me a fresh meeting excerpt at the end and have me write the decision in my own words.

A useful first question might be “If someone says ‘Friday could work’ and nobody replies, what would you put in the minutes?” A learner who records a decision needs practice distinguishing a suggestion from agreement. Someone who spots the gap could try extracting several decisions from a longer exchange. A local convention should be supplied or checked before scoring it.

If the assistant can create files and run Python, it can handle the following steps for you. If it can only chat, ask for the first exercise in chat or give it the starter and request a complete edited JSON file. The model needs access to the relevant instructions and any source material. The workbook works offline once built.

## Give the learner a way in

Before a new task, teach one idea and work through an example with different facts. Offer one missing prerequisite at the point where it matters. Someone who knows the material can try the exercise straight away. A learner who misunderstood the wording can ask for a rephrase without affecting the result.

The [workbook format](../.agents/skills/study-plan/references/workbook.md#teach-inside-an-exercise) includes a complete example of the optional `coach` block. Try [Spanish](../examples/spanish.json), [Python](../examples/python-with-ai.json) or [board preparation](../examples/ang-cyber-board.json) for different uses. A browser can compare a selection or a short answer with a key. It can also show a worked comparison for an explanation. Ask a tutor to review the reasoning itself.

## Choose what counts as evidence

A lesson on meeting minutes might teach how a proposal becomes an agreement. A suggestion can sound confident even when everyone else is silent. Show a conversation where someone says “Friday works for me” and the group leaves the date open. In the next example, the group explicitly settles on Friday but leaves the venue undecided. Ask the learner to record the agreement and identify the open issue. Then ask what they would remove from their notes if the group had only agreed to check availability.

Use a [teaching link](../.agents/skills/study-plan/references/workbook.md#link-practice-to-teaching) so each new task points to a specific earlier explanation or demonstration. Choose the check that fits the goal.

- For **recall**, test the convention again from memory after a delay. A fresh prompt can ask for the same fact.
- For **application**, change a deciding detail. A tempting shortcut should fail. Give the learner a chance to explain before feedback.
- For **performance**, have the learner do the work and show how they checked it. Allow multiple successful approaches. Someone who got it right the first time should be able to explain what they verified.

The offline workbook records answers, returns to linked examples and self-checks. Ask a tutor to inspect the original explanation or work. If someone gets a familiar question right and misses a changed one, teach the distinction that mattered. See [the small pilot](learning-study.md#try-two-lesson-designs) for a way to test that change.

## Make a working copy

Use the [full project ZIP](setup.md), extract it, and run these commands beside `study.py`. A browser and Python 3.8 or later are enough. The starter is a short fictional puppet show with one skill, two four-minute lessons and a different second opening after a retry.

```sh
python study.py new
```

This writes `course.private.json`. Edit this copy or ask your assistant to do it. For a text-only version, remove `revealParts` from the first trace **and** the final `illustration` object. Remove any trailing commas. Leave the installed starter alone. The project checks for links and junctions along private paths. If a temporary or linked folder is rejected, work in an ordinary folder and use relative filenames. Keep private work off public sites and out of commits. The filename helps the repository ignore the file. Anyone with the file can read it.

| Change | Check |
| --- | --- |
| Course ID | Use a new ID for a new topic. Keep the ID for the same course. |
| Goal, request and facts | What can the learner do without help by the end? |
| Study limits | Update the course `limit` and each path’s `maxWindowMinutes`. The starter caps each session at four minutes. |
| Sessions and lessons | Keep one lesson per schedule row in the same order. Each minute counts once. |
| Optional cover | Replace or remove the final `illustration` object. [Draw a cover](../.agents/skills/study-plan/references/workbook.md#draw-a-cover) or use the default. Remove `revealParts` from the trace when you change the scene. |
| First demonstration | Show a short case. Give the learner time to predict before showing the explanation. |
| First check | Give each choice a useful reason. The first option is index zero. |
| Next opening | Offer one smaller case after difficulty and one harder application after success. Both use the same reserved minute. |
| Final task | Change what matters. Verify the key. For a performance, use `practice` with observable criteria instead of one fixed wording. |

The first starter session spends one minute on the example, two on the choice and one on reflection. The second reserves one for the opening, two for the new task and one for reflection. For a one-session course remove the second row and its lesson together. Revise the goal, schedule and limit too.

For example, 30 minutes each weekday for three weeks is one row on the request form. In the course JSON it becomes 15 session rows and 15 lessons. Set `limit` to 450 and, if adapting the starter, `maxWindowMinutes` to 30. Each row begins with the day, the available minutes and the planned minutes. For a full session both numbers are 30. The [Python course](../examples/python-with-ai.json) shows the three weekly groups.

## Review the questions

Before sharing the course, ask your tutor to review each question as a learner would see it. Include the paths a first-time learner might skip. For multiple choice, a reviewer should be able to name a plausible mistake behind every alternative and explain which detail rules it out. For a performance, check that the criteria allow different good responses.

```sh
python study.py questions course.private.json --worksheet questions.private.json
```

Have the reviewer fill in [the private worksheet](../.agents/skills/study-plan/references/question-review.md) before looking at the key, then compare and resolve differences. For each short answer, try [another valid input and a plausible mistake](../.agents/skills/study-plan/references/question-review.md#try-another-answer). The worksheet leaves out keys and learner attempts. It can still contain private lesson text. Keep it out of public repositories.

```sh
python study.py questions course.private.json --review questions.private.json
python study.py build --question-review questions.private.json
```

The checked build stops if any prompt lacks a review, an answer disagrees with the key or the draft changed. It cannot judge a reviewer's reasoning. For an existing workbook use `python study.py questions course.private.html` for read-only checks. No command here edits your original.

## Build and try it

For a quick preview with automated checks alone, run the following in place of the checked build.

```sh
python study.py build
```

Open `course.private.html` in a browser. Answer the first question incorrectly, try again, reflect and check the next opening. Reopen to check the draft. To compare an unaided run with the same draft, build a second copy.

```sh
python study.py build course.private.json --output second.private.html
```

Each build creates an independent workbook and refuses to replace an existing file. Editing the JSON leaves existing workbooks unchanged. To continue the same course in a local session use `python study.py resume course.private.html`. If you already answered questions offline, **save a copy with progress** first and resume the downloaded filename. A browser save alone does not update the original file. For work in progress, [review the existing workbook](assistant-handoff.md) instead of rebuilding it.

[Try a second subject](../examples/press.html). In the fictional print shop, predict the next position of the ink mark. The [source file](../examples/press.json) uses the same picture controls as the theatre. Notice how the new card changes both the direction and the distances.

## Check the lesson before sharing

The builder checks the structure, time and saved source records. A valid file can still teach the wrong thing. Solve the last task twice, once correctly and once using the learner's likely mistake. If the two answers match, revise the task. Check that feedback and hints leave that question for the learner.

For facts, current requirements or an official rubric, [verify the applicable sources](../.agents/skills/study-plan/references/source-guide.md). Check the records without generating HTML using `python .agents/skills/study-plan/scripts/source_check.py course.private.json --strict`. This checks local data only. A disputed claim can stay available for discussion without a current score.

With only the standalone skill, copy `references/starter.json` to a private working folder. From the skill folder, substitute your actual paths in `python scripts/build_workbook.py path/to/course.private.json path/to/course.private.html`. Use a fresh filename. Both builders keep new workbooks separate. To keep a draft when changing devices, download a copy with progress. The convenience commands in `study.py` come with the full project.
