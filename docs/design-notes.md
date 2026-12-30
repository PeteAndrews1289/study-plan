# The workbook as a field guide

An art student should recognize the same course when they leave the drawing exercise to adjust tomorrow's practice. A student using a different workbook should still know how to find the next lesson.

## What stays familiar

Brief puts the next task, its duration and the start or resume control together. Plan lists the work in a timetable. Progress leads with time and completed lessons, then the next action and the evidence behind it. A single underlined navigation item marks the current view. The workbook keeps its ink color and type choices across those views.

Use the course's existing [lesson presentation](../.agents/skills/study-plan/references/workbook.md#lesson-presentation) setting. The code and interview layouts have sans-serif headings. The art, language, math, story and general reading layouts use a book face. Each has a small, original cover illustration. An unfamiliar subject gets an open book. The artwork carries no instructions, question content, personal information or assessment evidence. On narrow screens with several starting choices, those choices take precedence over the illustration.

## Print and access

Use **Plan → Print full plan** to include every group. The schedule omits the check column because it can contain answers. Printing a lesson leaves room for a fresh response. The print layout suppresses typed answers, profile controls, the feedback panel and the private Progress view. Review the preview before sharing. Custom course titles, prompts and schedules can still include personal details.

## Checks for contributors

Run `python -B tests/browser_themes.py` with the [browser test setup](../CONTRIBUTING.md). It exercises all seven layouts in Chromium, changes the viewport width, uses the keyboard to leave and resume an exercise, and checks the print layout. For a visual check, compare [drawing](../examples/drawing.html) with [Python](../examples/python-with-ai.html), then open a [map lesson](../examples/visuals/atlas.html) on a narrow screen.

The automated checks use simulated screen widths and print media. Actual phone use, assistive technology, physical prints and sessions with independent learners still need observation. Record where a learner hesitates, whether they find their next task without help and whether they can explain the choice.
