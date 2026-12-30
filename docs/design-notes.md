# The workbook as a field guide

An art student should recognize the same course when they leave the drawing exercise to adjust tomorrow's practice. A student using a different workbook should still know how to find the next lesson.

## Start with the learner’s own task

The [gallery](../site/index.html) pairs an immediate exercise with a second route for someone who already has a goal. The [request form](../site/plan.html) accepts different lengths of study session and an undecided schedule. It formats a prompt without contacting an assistant. Check that a changed time is reflected in the final request, that the learner can read and select it without clipboard permission, and that clearing the fields removes the generated text.

## What stays familiar

Brief puts the next task, its duration and the start or resume control together. Plan lists the work in a timetable. A bookmark marks the current row and a shortcut moves keyboard focus to it. Progress leads with time and completed lessons, then the next action and the evidence behind it. The warm-up explanation leaves unseen checks in the lesson. A single underlined navigation item marks the current view. The workbook keeps its ink color and type choices across those views.

Use the course's existing [lesson presentation](../.agents/skills/study-plan/references/workbook.md#lesson-presentation) setting. The code and interview layouts have sans-serif headings. The art, language, math, story and general reading layouts use a book face. Each has a small, original cover illustration. An unfamiliar subject gets an open book. The artwork carries no instructions, question content, personal information or assessment evidence. On narrow screens with several starting choices, those choices take precedence over the illustration.

## Follow an experiment into a lesson

Select **Pottery** in the [diagram fieldbook](../examples/visuals/index.html) and choose **Open workbook**. The experiment link supplies a one-based path number. A new public workbook opens the selected path. If an answer is in progress on a different path, show it first and offer the switch. A private backup or a connected workbook always opens its own saved place.

The cover names each path and shows its study time. The selected path supplies the full description. On phones the start button comes before the illustration and the general introduction. Check the atlas, the diagrams, the graph and timeline experiments and the voice rehearsal at 320 × 568. The same layout accepts longer titles and more choices by wrapping and scrolling.

## Give an unfamiliar subject a cover

A [paper theatre](../.agents/skills/study-plan/references/starter.json), [film projector](../examples/visuals/compare.json) and [telescope](../examples/pluto.json) use the same [drawing instructions](../.agents/skills/study-plan/references/workbook.md#draw-a-cover). The author supplies lines, curves and ink names. The workbook has no subject rule for these pictures. The cover disappears in print. On short phones the start button comes before the picture. The theatre [uses the drawing again](../.agents/skills/study-plan/references/workbook.md#reveal-the-result-in-a-picture) when the learner opens each explanation. The text still gives the whole result and the next problem uses a new cast.

## Show the work before the answer

In [the museum](../examples/archive.html), examine the postmark, decide what it dates, then open the note. A new record leads to the assessed caption. [Market arithmetic](../examples/market.html) and [Pluto](../examples/pluto.html) use the same [document format](../.agents/skills/study-plan/references/workbook.md#let-the-learner-predict-before-reading). The pictures use five original local illustrations. The scene is a cue. Every number needed for an answer also appears in readable text.

In the Python lesson the active line appears on a paper listing. The result waits behind **Trace this line**. In a language lesson a learner can hide a phrase while keeping the cue visible. Both controls leave the learner’s record alone. Check that copying a program preserves line breaks, and that opening a hint on an assessed task still records help.

On narrow screens a document and its label move above the question. Each new record moves keyboard focus to the heading. The next Tab reaches the explanation when no other resource comes first. Check connected and offline copies. A practice draft, an earlier comparison and any submitted answer should keep their separate roles.

## Help someone come back

A learner who returns after a week should see when a task opens, how long it takes and whether they already started it. Keep the new question behind the start control. The brief and final results use the same dates and availability as Progress. Open the [museum](../examples/archive.html), complete a caption and check that viewing the return date leaves the task closed.

For a retry, leave the prediction beside the original choice. **Choose again** puts focus on the group of answers. It leaves the draft unchanged. In the [mock exam](../examples/mock-exam.html), submit a wrong answer and leave one blank. After reflection, expand each missed question under **What you did**. The first one shows your answer, the key and the reason. The blank has no invented attempt.

If storage fails, put the private backup action beside the warning. Check that the reported filename matches the download and the copy holds the latest draft, even when an old server reply arrives after the warning.

## From feedback to a correction

Read the tutor’s observation alongside the plan for the next attempt. If a profile note is still current, **Check this suggestion** focuses the exact check. The selected practice changes the preview while you edit. Cancelling leaves an unstarted lesson alone. Previously unseen checks stay out of the comparison.

On a narrow screen the current warm-up and related notes come before optional personal details. **Edit my details** focuses the first field directly. On desktop compare the two columns. The same controls appear in the same keyboard order.

## Print and access

Use **Plan → Print full plan** to include every group. The schedule omits the check column because it can contain answers. Printing a lesson leaves room for a fresh response. The print layout suppresses typed answers, profile controls, the feedback panel and the private Progress view. Review the preview before sharing. Custom course titles, prompts and schedules can still include personal details.

## Checks for contributors

Run `python -B tests/browser_themes.py` with the [browser test setup](../CONTRIBUTING.md). It exercises all seven layouts in Chromium, changes the viewport width, uses the keyboard to leave and resume an exercise, and checks the print layout. For a visual check, compare [drawing](../examples/drawing.html) with [Python](../examples/python-with-ai.html), then open a [map lesson](../examples/visuals/atlas.html) on a narrow screen.

Chromium 159 produced 47 PDFs before these print fixes and 47 afterward using fictional work. Selected and blank choices matched in the tested mock exam and museum printouts. The atlas kept five numbered points without highlighting the last inspected place. The 15-session Python plan printed on two pages in both Letter and A4.

The automated checks use simulated screen widths and print media. Actual phone use, assistive technology, physical prints and sessions with independent learners still need observation. Record where a learner hesitates, whether they find their next task without help and whether they can explain the choice.
