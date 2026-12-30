# Recover or upgrade a private workbook

Keep the working tab open if it has an answer you cannot find in a file. Choose **Save a copy with progress**, wait for the download, then open that new file in a separate browser profile to check the answer and the last finished lesson. A cancelled download leaves no backup. Keep both copies if they differ. [Compare saved histories](device-transfer.md).

## Upgrade on a duplicate

Start with a trusted workbook saved with progress. If your newest answer is only in a browser, choose **Save a copy with progress** first. If you use the launcher, wait for the save to finish and stop it before upgrading. The command reads the selected file only. It cannot recover browser storage.

Extract the [current project](setup.md). Run this beside `study.py` with the actual names of your saved file and a **new** file in an existing private folder. Use local paths without shortcuts or symbolic links. On macOS and Linux, the destination must support hard links. If it does not, use a different local folder or resume a manual duplicate.

```sh
python study.py upgrade "my course.private.html" --output "new copy.private.html"
```

The command reads saved course and progress data, rebuilds the workbook with the current controls and checks the result before creating the new file. It leaves the original alone. The course edition and lesson history stay the same. The copy gets a fresh storage identity and starts at revision zero. Keep both files private. If you want a tutor to review the new copy, generate a fresh request.

Open the new file offline and check your latest answer, hints and corrections. To continue with the launcher, run the following instead.

```sh
python study.py resume "new copy.private.html"
```

You can also use `resume` on a manual duplicate. Opening alone leaves it unchanged. After your next edit, wait for **Saved to your private workbook**, stop the session and reopen the duplicate. Verify that edit and the earlier work. Adding new activities still requires an author to prepare them.

| Symptom | Recovery |
| --- | --- |
| Browser storage is blocked, full or incompatible | Keep working in the tab only while it remains open. Download a fresh copy after every change you need to keep. Check that file before clearing any browser data. |
| The connected session stopped saving | Save a separate copy immediately. After 15 seconds without a complete save reply, the tab stops writing and disables reviews. The original file may already include the last edit. Compare both copies before resuming one. Check disk space, write access and the launcher. |
| Another tab saved first | Export the stale tab before reloading. Compare the saved answers, then continue one history. Keep the other for reference. There is no automatic merge. |
| The tutor response was rejected | Check the saved work, then retry with a fresh request. A changed schedule, new answer or different file can invalidate an old reply. |
| The file cannot open or shows an empty lesson unexpectedly | Preserve the file. Try a compatible release on a duplicate or return to the last verified backup. Older pages may show no warning. Do not change the version number, clear storage or replace the original to force an import. |

The local writer stages changes in the same folder, flushes the file and replaces the destination in one operation. The tests interrupt the flush and replacement separately. They do not simulate a power failure. Avoid editing a file while another program is replacing or synchronizing it.

[Large files and review limits](workbook-limits.md) · [Who can see my work?](privacy.md)

## Format 2

A workbook contains two JSON script elements, exactly one `data` and one `progress`. A new course has `null` progress. [Course structure](../.agents/skills/study-plan/references/workbook.md) and [saved history validation](../.agents/skills/study-plan/scripts/revise_workbook.py) govern the contents.

| Field | Meaning |
| --- | --- |
| Course | `id`, `title`, `request`, `question`, `rhythm`, positive minute `limit`, `facts` and `paths`. The optional positive edition `version` defaults to 1. |
| Progress identity | `format` is 2. `id` and `version` must match the course. These numbers are independent of the application release. |
| Path state | `active` selects a zero-based path. `paths` has one state per course path. Each state has a valid `week` and a `log` slot per lesson. An unstarted slot is `null`. |
| Evidence | Retain `step`, `unlocked`, ordered `attempts` with `tries` and `criteria`, and any recorded timing, assistance, corrections and activity-specific fields. Preserve both self-reports and independent results as recorded. |
| Save identity | `revision` counts writes to one working file. Missing legacy values start at zero. Every explicit backup gets a new `copy` identifier and starts at revision zero. Two revision-zero downloads may contain different work. |

Optional additions must preserve existing meanings and remain readable without the new fields. Unknown metadata surviving one round trip does not guarantee older readers can interpret a new activity. Reject unknown progress formats or mismatched editions. Use a migration on a duplicate for incompatible changes. These checks detect specific inconsistencies and cannot authenticate files or reconstruct lost work.

## Rehearsal record

These fictional browser captures use Windows with Python 3.14.8 and Chromium 159.0.8154.113. The tests replay the exported JSON through the current renderer on disposable copies. Every capture uses format 2. It requires no data conversion. The tests check the original history, then save the next revision and compare the exact stored state.

| Origin | What survived |
| --- | --- |
| [v0.1.0 drawing](../tests/fixtures/v010-drawing.json) | An observed shape and the explanation after the first correct choice. |
| [v0.2.0 market](../tests/fixtures/v020-market.json) | An unsubmitted answer on the first diagnostic. A new attempt can be submitted after resuming. |
| [v0.3.0 ratios](../tests/fixtures/v030-ratios.json) | First miss, later hint, corrected profile and an unfinished warm-up. |
| [v0.5.0 rehearsal](../tests/fixtures/portable-rehearsal.json) | A written Spanish draft and a hint before the first self-check. |
| [v0.6.0 build f0f59e7](../tests/fixtures/portable-rehearsal.json) | The resumed draft, two self-reported checks and a reflection. No recording. |
| [v0.7.0 museum](../tests/fixtures/portable-archive.json) | An unfinished return task. A selected answer stays ungraded until submission. |
| [v0.7.1 museum](../tests/fixtures/portable-archive.json) | Submitted the restored selection and saved the independent result. |
| [v0.8.0-beta.1 museum](../tests/fixtures/portable-archive.json) | Reopened the result and saved another copy without changing the previous log or the recorded gap. |

The museum captures use a controlled clock. The recorded week tests date handling only. There was no separate v0.4 release. Other versions, physical devices and independent accessibility checks require separate evidence. Re-run the [release checks](release-testing.md) after any format change. The focused [file tests](../tests/test_recovery.py) and [browser tests](../tests/browser_recovery.py) use temporary copies only.
