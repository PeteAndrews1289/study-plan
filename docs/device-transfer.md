# Move a workbook to another device

A private copy is a complete HTML workbook frozen at the moment you save it. It carries the course, answers, notes, corrections and progress. Temporary voice recordings stay out of the file. You can open it offline in a browser that runs JavaScript in local files. No account, model or server is needed to resume a prepared lesson. Links to external readings may still need an internet connection.

## From one device to the next

1. On the device with the work you want, choose **Save a copy with progress** at the bottom of the workbook. Wait for the download to finish.
2. Transfer that `.private.html` file privately. Use a trusted method such as a direct file transfer. The file contains readable personal details and executable code. Only open workbooks you trust.
3. On the receiving device, open the file in a browser. If the file manager only shows a preview, try **Open with** and select a browser. Some mobile viewers cannot run local HTML or save downloads. Keep your original until you have checked that the lesson opens, your latest answer is there and you can download another copy.
4. To switch back, repeat these steps from the device you most recently used. Each export gets a distinct filename and its own browser history.

A newer workbook keeps partially written practice answers visible offline. In the reflection, choose **Edit saved notes for a later review** to find work, questions and pace preferences saved in the launcher. If an older offline file hides those fields, [upgrade a duplicate](workbook-recovery.md) before you edit it.

If **Autosave paused** appears, choose **Save this tab separately** beside the warning. Check the file in your downloads before confirming. A cancelled download leaves no backup. Save again after any further edits.

Browser autosave belongs to that browser and copy. It does not update the downloaded file. Sending the same file again, reopening the public demo or signing into another browser will not transfer later answers. There is no automatic sync or merging. If you use the local tutor, let it finish saving before exporting. Opening the download by itself resumes offline practice.

In a connected session, the launcher may write an edit before its reply reaches your tab. If the tab gets no complete reply within 15 seconds of active use, it stops sending edits and disables reviews. Save a separate copy. Compare the last answer in each file before choosing which to resume. A slow status check can recover on its own.

## When two copies differ

- **The browser and the file have different progress.** The workbook shows a summary of each and resumes the browser version. Choose **Keep browser progress** to continue. To recover the original snapshot, choose **Restore file separately** and open the new download. Both histories stay available. The displayed dates are clues only, since device clocks can differ.
- **Both devices have new work.** Export from each one before deciding which to continue. Preserve the other file for reference. An answer or attempt from one history will never be silently added to the other.
- **Another tab changed the workbook.** Autosave stops in the stale tab. Choose **Save this tab separately**, verify the download, then choose **I have my copy** and **Reload browser progress**. Use one editing tab at a time. Browser storage cannot lock out exactly simultaneous writes.
- **Storage is unavailable or full.** You can keep working in the tab. Save a private copy and verify it before closing. A blocked or cancelled download gives you no backup. A later edit needs another download.

If you see **This copy could not be opened**, keep the affected file. Use a separate backup with the version that created it. An unsupported or damaged progress record blocks editing before browser storage is read or written. A missing revision in an older export defaults to zero.

Keep a recent copy somewhere private. Browser storage can disappear when you clear site data, use private browsing or move a file.

## Verification

`python tests/browser_transfer.py` exercises offline handoff in isolated Chromium profiles, divergent edits, restoration, competing tabs and unavailable storage. It uses fictional learner data and checks that no HTTP requests are attempted.

The [cross-platform check](../.github/workflows/tests.yml) uses a synthetic v0.3 history with a partial answer. Windows Chromium edits and downloads the workbook. Separate Linux jobs open that exact file in Chromium, Firefox and WebKit. They finish the exercise offline, save a new copy and check the original result and new independent attempt. This is a transfer check. Linux WebKit does not establish compatibility with Safari or iOS. Only that generated fictional file goes into a one-day CI artifact. Never put a real workbook into the public workflow.

### Recorded transfers

[Automated run on 30 December 2026](https://github.com/PeteAndrews1289/study-plan/actions/runs/52701379021) at `00db69b`. Each Linux job received the same fictional file. All three completed the exercise and reopened the new export.

| Export on Windows | Resume on Ubuntu 24.04 | Result |
| --- | --- | --- |
| Chromium 161.0.8219.4 | Chromium 161.0.8219.4 | Passed |
| Chromium 161.0.8219.4 | Firefox 162.0.1 | Passed |
| Chromium 161.0.8219.4 | WebKit 27.2 | Passed |

On a separate Windows installation with Python 3.14.8 and Chrome 159.0.8154.113, an automated rehearsal at the same revision extracted both archives in folders with spaces, accented letters and Chinese characters. It installed twice, compared the 59 standalone files, completed the first drawing lesson with the launcher, saved an offline copy, edited the second lesson, reconnected and found the draft. A simulated manual tutor reply revised the next lesson in the original. Nobody was asked to study. This checks the software on one machine.

### Physical device check · pending

This test still needs two real devices. Use synthetic answers only.

1. Record the date, OS, browser version, device types and workbook version. Try a desktop and a phone.
2. Complete a lesson, type a distinctive unfinished answer in the next one and export. Transfer it, disconnect the receiving device from the network and open the file. Check the completed lesson and unfinished answer.
3. On the second device change that answer and export again. Reopen the previous file in the same browser and try both recovery choices. Confirm each answer survives in its own copy.
4. Transfer the second export back to the first device. Open it offline, verify the changed answer and confirm the first history is still accessible.
5. Record whether local files opened interactively, browser saving survived a reload, downloads completed and each history matched. Report any preview-only viewer, blocked download or missing answer with the exact step and browser.

Do not mark a device combination verified until the round trip succeeds on that hardware.
