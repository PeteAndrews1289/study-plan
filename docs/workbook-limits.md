# When a long workbook outgrows the review button

**Keep both copies until you’ve checked the new one.** If a save stalls or a review fails, leave the tab open. Choose **Save a copy with progress**, wait for the download, and open the new `.private.html` in a second browser profile. Check a completed lesson and your most recent answer. If the download failed, preserve any unsaved writing in a private note and try again before closing the original tab. A backup includes personal details and executable HTML. Only open copies you trust.

## Recover a lesson

- **The button says the history is too long.** Continue the prepared lesson offline or ask your tutor in chat for feedback on a short summary. Include the objective, your first answer, any hint or retry, corrections, and the time remaining. Leave out private details. Chat advice by itself leaves the workbook unchanged.
- **You want feedback recorded in this workbook.** If the next lesson is still unopened, try [manual exchange](setup.md#review-with-another-model) with an authorized assistant that can handle the full request. Inspect the request before sharing it. Keep its original contents and request ID intact. A manual exchange can be larger than the button input. If the request still will not fit, keep the existing course as your record and start a shorter continuation based on selected goals and an independent check.
- **A reply was truncated or refused.** Ask for concise JSON without extra formatting. Keep every required field, the requested duration and the complete assessment. Refresh the request after any change to your saved workbook. Never cut a reply in the middle or discard earlier answers to fit a limit.
- **The workbook stopped saving.** After verifying the downloaded backup, work from that copy offline. Browser storage varies by device. If storage is unavailable, download and verify a fresh copy after each session. Keep large project files outside the workbook and include only the excerpts you want reviewed. [Backup guide](setup.md#backups-updates-and-removal).

## Rehearse the boundaries

These are distinct checks. An HTML file can be larger than the limit for the review evidence alone. A provider may impose smaller context or output limits.

| Operation | Largest accepted input at this check | First rejected case |
| --- | ---: | ---: |
| Codex button evidence, JSON encoded as UTF-8 | 320,000 bytes | 320,001 bytes |
| Raw portable review reply, including whitespace | 1,048,576 bytes | 1,048,577 bytes |
| Local launcher save request body | 8,388,608 bytes | 8,388,609 bytes |
| Local launcher review trigger, identifiers only | 512 bytes | 513 bytes |
| Distinct visuals in a workbook | 64 | 65 |
| Combinations of slider positions in a version 1 diagram | 256 | 257 |
| Total compiled visual plans in the renderer’s serialization | 3,000,000 bytes | 3,000,001 bytes |

The tests simulate the Codex process and feed requests through the local handler in memory. At the save limit, an oversized request leaves the previous file intact, and a valid retry saves the new draft. The handler test uses whitespace padding to reach exact sizes. The visual budget test sets the preceding byte count and compiles the last diagram. Exact duplicates of a diagram with the same stage count share one plan.

## Reproduce the measurements

Run from the project root. The unit tests and default timing command use only the Python standard library. No learner file, network service or model account is needed.

```sh
python -B -m unittest discover -s tests -p "test_workbook_stress.py" -v
python -B tools/workbook_stress.py --lessons 192 --rounds 5
```

For the browser measurements, use the [browser test setup](release-testing.md) with Playwright and Chromium. Set `CHROMIUM_PATH` if you use an existing Chromium executable. Run each command on the same machine and record the release tag or commit alongside the JSON output.

```sh
python -B tools/workbook_stress.py --lessons 8 --rounds 5 --browser
python -B tools/workbook_stress.py --lessons 192 --rounds 5 --browser
python -B tools/workbook_stress.py --lessons 256 --rounds 5 --browser
```

The tool builds a fictional seating exercise with eight lessons per block, up to 64 objectives, and up to 64 distinct diagrams. Later exercises reuse the diagrams. The final lesson has an unfinished answer. All earlier lessons are complete and all except the last completed lesson have simulated tutor feedback. No tutor generated these records. The rehearsal accepts 3 to 512 lessons and 1 to 10 rounds. These bounds apply to the tool.

The browser runs offline in fresh profiles. Each round verifies the generated course, saves a draft, exports a workbook and opens that export in a new profile. It checks the entire course, every completed lesson and the new draft, and fails on browser errors or HTTP requests. Timings include Playwright interaction overhead. The JSON reports individual samples and medians in milliseconds. The tests use data integrity assertions and no timing thresholds.

## Recovery preview results

The [v0.9.0-beta.1 rehearsal build](https://github.com/PeteAndrews1289/study-plan/tree/c7b4bcb) used Windows, Python 3.14.8 and Chromium 159.0.8154.113 on 30 December 2026. We also ran the command above with `--lessons 512`. All 20 offline round trips preserved the fictional history and the unfinished answer. The figures below are medians of five rounds per size. File sizes use the last round.

| Lessons | HTML bytes | Last backup bytes | Evidence bytes | Open ms | Autosave ms | Export ms | Reopen ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 349,852 | 350,233 | 12,754 | 76.65 | 17.67 | 83.02 | 76.91 |
| 192 | 832,056 | 816,427 | 261,962 | 84.73 | 16.89 | 88.09 | 84.59 |
| 256 | 976,852 | 955,655 | 340,149 | 82.66 | 17.25 | 74.44 | 80.75 |
| 512 | 1,556,316 | 1,512,847 | 652,995 | 91.15 | 17.51 | 91.27 | 88.16 |

The 256 and 512 lesson examples exceed the 320,000-byte Codex button limit. The browser can still save, export and resume the work. One long essay can bring a shorter course to the same limit. The numbers describe this test machine and this task only. The rehearsal never sends the evidence to a provider.

## Recorded baseline

On 30 December 2026 the [v0.5.0 project archive](https://github.com/PeteAndrews1289/study-plan/releases/tag/v0.5.0) at `ccf6df8` ran on Windows with Python 3.14.8 and headless Chromium 159.0.8154.113. To repeat that historical run, extract the full project into a separate directory and copy only [the measurement tool](../tools/workbook_stress.py) and [its tests](../tests/test_workbook_stress.py) into the corresponding directories. Leave the archived skill and launcher intact. All 15 browser round trips and all seven boundary and integrity tests passed.

| Lessons | HTML bytes | Last backup bytes | Evidence bytes | Open ms | Autosave ms | Export ms | Reopen ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 321,823 | 321,790 | 13,239 | 90.66 | 8.72 | 108.04 | 96.09 |
| 192 | 804,027 | 787,984 | 262,455 | 115.21 | 9.19 | 103.58 | 109.90 |
| 256 | 948,823 | 927,212 | 340,642 | 107.79 | 10.29 | 106.57 | 116.74 |

Open runs from navigation through locating the editable answer. Autosave includes filling it and reading it back from browser storage. Export runs through writing the download. Reopen checks the downloaded answer in another profile. Times are medians of five rounds. Backup size can vary with copy IDs and timestamps.

The longest history exceeded the Codex button allowance by 20,642 bytes while the offline workbook remained usable. Actual size depends on the course and learner’s writing. This single-machine rehearsal covers simple diagrams and short responses. It does not establish a maximum course length, timing guarantees, mobile behavior, or provider support.
