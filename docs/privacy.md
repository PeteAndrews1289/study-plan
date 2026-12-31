# Who can see my work?

For the least sharing, open a trusted workbook from the extracted download in a browser profile only you use. Keep private copies outside shared folders. You can finish the prepared lessons without choosing a reviewer.

**A filename ending in `.private.html` or `.private.json` is a reminder.** Study Plan stores these files as readable text. Anyone with access to the files can read them, including any assistant you give access to the folder. Use invented examples in public demos, bug reports and screenshots. Leave out passwords, restricted material and other people’s details.

## Before creating a course

[Make my own course](https://peteandrews1289.github.io/study-plan/plan.html) formats your goal and study times in the open tab. It makes no AI calls and puts no answers in the address or the site’s storage. **Copy request** puts text on your clipboard. Read it before pasting it into another service. Clearing the form leaves anything you copied on the clipboard. On shared devices, use fictional information and close the tab when you finish. The page also works from `site/plan.html` in the project download.

## Where a lesson goes

| How you study | What is saved | What leaves the workbook |
| --- | --- | --- |
| Open an HTML file directly | The browser tries to keep progress in local storage. The original file stays as it was. | No automatic upload. The file includes the teaching materials and any required atlas data. |
| Try a workbook on GitHub Pages | The same browser autosave, under the site’s address. | The host receives requests for public pages you visit. The lesson code has no analytics service and sends no answers to GitHub. |
| Use `python study.py start drawing` | The launcher creates or resumes `.private/drawing.private.html` in this download. | The browser sends progress to the launcher on this computer. Opening, saving and checking for updates do not request a model review. |
| Use `python study.py resume` | The launcher updates the selected workbook in place. | The same local connection. Keep a separate backup before starting. |
| Ask for a course or help in chat | Your assistant may keep the conversation, uploads and files it creates. | The assistant receives what you give it or let it access. Its research tools may send queries to other services. |

New workbooks created by the builder or launcher have independent browser histories, even when two courses use the same ID. Renaming or duplicating an HTML file keeps its history ID. Use **Save a copy with progress** for an independent file.

Older files without a copy ID and reproducible public examples use the course ID and version. In a shared browser storage area, two such files can show the same answers. If unexpected work appears, stop before submitting, reviewing or sharing. Keep the original files. Check each one in a separate clean browser profile and verify which file and answers belong together. A new version cannot separate work already mixed.

The hosted demo and downloaded file have separate histories. Others using the same browser profile may see earlier progress. Pages on the same web origin share a storage area. Opening an external source or a link to another site contacts its host. The workbook checks recorded source dates locally.

The launcher listens on `127.0.0.1` with a new private link each time. Treat the link like a key. It can appear in terminal output, browser history or screenshots. Wait for **Saved to your private workbook**, then stop the launcher with Ctrl+C. The default idle limit is three hours. A review already underway may still finish.

## Before you ask for a review

The optional feedback preference applies to one lesson. A review request includes your choice and can include earlier choices. A follow-up question may quote a short phrase from your submitted work. The question and any warm-up response can appear in the saved workbook and later reviews. Keep private information out of practice answers.

**Test my reasoning** is optional. Opening it never calls a model. **Ask my tutor** sends the current question, visible records and choices, written reasoning, any revealed update and first decision, and any preceding exchange to the configured reviewer. A second question can use a revised answer. No answer key, private feedback, pass reason, personal profile or unrelated lesson is part of this request. **Prepare a request** lets you inspect the same material before sharing it yourself. Anyone given the full workbook can read the saved conversation. A later lesson review can include these exchanges. A trusted local adapter runs with your permissions.

For [two-stage decisions](workbook-guide.md#make-a-decision-when-the-facts-change), a review of completed work can include your first decision or pass, any reason for passing, the new evidence, your answer before comparison and the latest edit. They travel with your work even if you keep feedback comments private. Use fictional details. A saved workbook can also contain drafts.

**Feedback on this step** is optional. The workbook stores the reason, note and sharing choice with the step. It keeps them out of print and profile exports. **Include in tutor review** starts off for each step. Turning it on includes the reason, note, step number and task context in the review evidence for this course path. It does not contact a reviewer by itself. Use the lesson results to check sharing before requesting a review.

Uncheck that box to stop sharing on future reviews. **Reset profile** turns sharing off for all step feedback on the current path. **Remove feedback** clears the entry from the working copy. All three actions leave previous copies, exports and submitted reviews intact. Anyone who opens the full saved workbook can still see the notes it contains.

Stop the launcher before moving, replacing or restoring its workbook. An older launcher could send the wrong work to the selected reviewer if a different export replaced the open file. The updated launcher checks the course and export and rejects different content at a revision it already knows. Files duplicated outside the workbook can share an ID. The launcher cannot distinguish every external edit from a legitimate update. Keep one working copy.

If the page reports a replacement, save a separate copy of the tab you can still see. Stop the launcher, inspect both files offline and resume only the one you intend to use. Generate a fresh request for that copy. An update cannot recall a review already sent.

**Review my work** starts a request immediately. Read the recipient and sharing notice first. A review can include your original goal and course details, sources, study windows, profile and corrections, imported memory, completed lessons, answers, hints, confidence, reflections, questions, pace, prior feedback and upcoming lesson material. It draws on the active path and shared course content. Blank optional text boxes still leave the rest of the evidence available.

The current review helper leaves out unfinished lesson entries. It can still account for reserved time and the fact that a lesson has started. A delayed follow-up contributes a summary without its question, answer key or typed response. These limits apply to review requests. Sharing an entire workbook gives the recipient much more.

- **Private file exchange.** [Create a request](setup.md#review-with-another-model) locally and inspect it before sharing. If it contains anything you want to keep private, withhold the file. Changes to the request invalidate it. Keep requests and replies private, including copies in chats.
- **Codex.** With `--codex`, the button starts a separate signed-in run using saved evidence. The helper requests an ephemeral, read-only session with search and command tools disabled. Provider charges, usage limits and retention policies can still apply.
- **Another reviewer.** With `--reviewer`, the chosen Python script runs with your permissions, environment and network access. It can read other files, log data or forward it elsewhere. Inspect it first. The [Ollama example](assistant-handoff.md#optional-local-ollama-example) uses a local service. Check the service and model too.

A failed or rejected review may already have reached the provider. Retrying can send the evidence again. Changing tutors or closing the tab cannot recall a sent request.

## What your controls change

| Action | Scope |
| --- | --- |
| **Save a copy with progress** | Downloads a snapshot of all paths, including drafts, notes, attempts, profile, imported items, feedback and prepared answers. [Check the new copy](device-transfer.md) before replacing an old one. |
| **Export profile** | Downloads a summary for this path. It can contain your words and tutor comments. It omits raw attempts and the imported memory list. |
| **Course memory** | [Select and preview individual items](workbook-guide.md#choose-what-carries-over) both when exporting and when importing. Kept items can appear in later reviews. **Forget** or **Forget all** removes the selected imports from this path. Earlier feedback, lessons and files may still reflect them. |
| **Reset profile** | Under **Progress → Learner profile → Export or reset**, clears this path’s profile, corrections, imported memory and teaching preferences. Earlier attempts, lesson text, grades and historical reviews remain. |
| **Record** | Requests the microphone for optional rehearsal. A take stays in the tab. Discard it or leave, hide or reload the step. Audio is excluded from reviews and backups. Typed responses can be saved. Manage microphone permission in your browser. |
| **Export to calendar** | Creates a local `.ics` with event title, dates, times and durations. Keep **Study session** as the title for discretion. Check sharing settings before importing. Delete imported events separately. |

## Before printing

Review the actual print preview. Older workbooks could show which option you selected, include an expanded explanation or hide a warning about an unverified source. Updating the installed skill does not rewrite an existing HTML file. [Update a copy](setup.md#backups-updates-and-removal) before sharing any pages. A course title, prompt or schedule can contain personal details. Browser headers may also include a filename or address.

## Remove your copies

1. Back up anything you want to keep. Stop launchers and close workbook tabs.
2. Clear the relevant site data in the browser profile used for the demo. This may remove other lessons and data on the same site. For local files, storage controls vary by browser. A separate temporary browser profile makes cleanup easier.
3. Remove unwanted private workbooks, course files, exports, review packets, replies, printed pages and backups. Check Downloads, other devices, synced folders and the recycle bin. [Uninstalling the skill](setup.md#backups-updates-and-removal) only removes the instructions and tools.
4. Handle copies already shared through the relevant recipient or provider. Local deletion cannot clear another person’s files or a service’s records.

## If you volunteer for a study

Ordinary workbook use does not enroll anyone. The [first-use guide](learner-pilot.md) keeps one observation and two permissions in the current tab. Its printout is always blank. Clearing the visit cannot remove a note the facilitator copied by hand.

A [facilitated study](learning-study.md) needs separate consent, private files and an agreed deletion date. The timer keeps observations in the tab for manual transfer. The scoring desk reads a selected private sheet and saves edits only when the scorer downloads a copy. A coded answer can still identify its author. Organizers must remove identifying details before sharing with the agreed scorer.

Permission to publish combined results is a separate choice, off by default. The public report command prints a draft locally. It does not publish it. Ask the organizer how to withdraw using your private number and what happens to copies already shared. The [session script](study-session.md) covers these decisions.
