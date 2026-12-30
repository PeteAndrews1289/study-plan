# Check a release before publishing

Review the [open v1.0 decisions](release-readiness.md) before tagging. Run these checks on a clean, committed revision from the repository root. Keep real learner data out of the checkout. Inspect the files and history for anything private before sharing. The automated checks only catch known patterns.

## Test the candidate

Use the [contributor instructions](../CONTRIBUTING.md) for the offline unit suite and Chromium setup. The [test workflow](../.github/workflows/tests.yml) runs unit tests on Linux, Windows and macOS. On pull requests and pushes to main it also runs Chromium checks for diagnostics, assisted and independent attempts, upgrades, resuming a backup and a rejected tutor reply. Manual runs and version tags exercise the full Chromium suite. The browser tests use local fixtures and require no account.

Before creating a release tag, run the **Tests** workflow manually on the candidate branch and check the exact commit. A branch push can pass while a narrow layout fails with the fonts on Linux. Tag the same revision after the full run passes and check the tag run before publishing downloads.

```sh
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s tests -p "browser_*.py" -v
```

The [upgrade fixture](../tests/fixtures/v030-ratios.json) holds fictional work captured in Chromium using the ratios example from v0.3.0. In the first session, choose a worked example, enter 56, request a hint and try 49. Complete the reflection, correct the profile observation and choose to compare approaches. Start the next lesson, type a partial response and save a copy.

The fixture preserves the exported course and progress, the original browser storage key and the pre-export revision. A portable copy has its own identifier and starts at revision zero. The [browser checks](../tests/browser_upgrade.py) exercise both storage paths. The [file tests](../tests/test_upgrade.py) check a save in the current format, preservation of the original, and rejection of invalid and stale writes. Keep a fixture from each supported release when changing the format.

## Rehearse interrupted saves and long courses

[Rebuild older exports on duplicates](workbook-recovery.md) and [measure a large workbook](workbook-limits.md). Confirm the last good file survives an interrupted write, a stale browser tab, an invalid response and a cancelled or blocked save. Check [review privacy](privacy.md) before using any model. Cross-platform transfer tests must use synthetic copies only.

### Repeat a browser check

The [engine checks](../tests/engine_check.py) exercise the course request, editing a starter, supported layouts, printed answers, keyboard controls and recovery from a private copy. They also try interrupted writes, competing edits, missing save receipts, denied storage, damaged exports, upgrades and a tutor reply that fails validation. Run `python -m playwright install firefox` after installing the test tools, then `python -B tests/engine_check.py firefox`. Use `chromium` or `webkit` in both commands for another engine. Each run prints the engine and browser version. Manual and tag runs repeat these checks on Linux. An engine run cannot establish support for a physical phone or screen reader.

## Check access on a real device

These checks need a person. Record the exact build, operating system, browser, input method, assistive technology and observed result. Mark untested combinations as pending. Use fictional answers.

- With only the keyboard, open the market demo, ask for a hint and type an answer. In the museum lesson, try a wrong caption, retry and compare a reflection. Check that focus stays visible and that Tab after feedback reaches the next action.
- Repeat with a screen reader, for example NVDA on Windows or VoiceOver on iPhone. Listen for distinct gallery links, the selected answer, hint, feedback and next heading. Flag missing or repeated announcements. Use the atlas place list to reach the same decision as on the map.
- Try narrow portrait mode, 400% desktop zoom and forced colors. Check the menu, selected options, focus ring, hint and save warning. The on-screen keyboard should leave the answer reachable.
- In print preview, check that prompts, source notes and diagrams remain readable and answers, feedback and private notes stay hidden. Save a private copy, disconnect and reopen it. Check that your place and draft survived.

## Build and verify downloads

Use a new or empty folder **outside** the checkout. For a rehearsal, set the version in [study.py](../study.py), commit the change and run the following with Git and Python installed.

```sh
python -B tools/package_release.py ../candidate
python -B tools/package_release.py ../candidate --verify
```

The optional `--tag` checks the intended version against the launcher. It does not create a tag. The [packager](../tools/package_release.py) produces a repository ZIP, a standalone skill ZIP and `SHA256SUMS`. It checks each tracked file against the committed snapshot, tests the two archives in a fresh folder, installs twice, compares the installed files to the standalone skill, rebuilds the example workbooks and stages the public gallery. It never publishes or accesses a learner's real installation.

Verify downloaded copies against the same clean commit with `--verify`. The check compares the exact file set, contents, revision and checksums, then repeats the clean install and rebuild. The checksums detect accidental changes. Inspect the release source and provenance separately. Record the tested revision, supported environments and any remaining limitations in release notes.

## Rehearse the packaged workbook

The rehearsal edits a private copy of the starter, checks its records and opens the first exercise offline using each archive. It then tests separate saved work and a tutor exchange.

Start in a clean checkout of the exact commit used to build the release. Follow the [Chromium setup](../CONTRIBUTING.md) or set `CHROMIUM_PATH` to a local Chromium executable with Playwright installed. Put both ZIPs and `SHA256SUMS` in a folder outside the checkout.

```sh
python -B tools/rehearse_release.py ../candidate
```

The command verifies copies against the commit before running them. It installs the skill twice in a temporary home and project, completes a fictional drawing lesson in Chromium, edits a backup offline, upgrades it into a new copy and resumes that draft through the launcher. It also applies a simulated tutor reply to the original and checks the revised lesson. No model or account is required. Record [physical device transfers](device-transfer.md) and real learner feedback separately.
