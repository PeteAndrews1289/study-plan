# Check a release before publishing

Run these checks on a clean, committed revision from the repository root. Keep real learner data out of the checkout. Inspect the files and history for anything private before sharing. The automated checks only catch known patterns.

## Test the candidate

Use the [contributor instructions](../CONTRIBUTING.md) for the offline unit suite and Chromium setup. The [test workflow](../.github/workflows/tests.yml) runs unit tests on Linux, Windows and macOS. On pull requests and pushes to main it also runs Chromium checks for diagnostics, assisted and independent attempts, upgrades, resuming a backup and a rejected tutor reply. Manual runs and version tags exercise the full Chromium suite. The browser tests use local fixtures and require no account.

```sh
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s tests -p "browser_*.py" -v
```

The [upgrade fixture](../tests/fixtures/v030-ratios.json) holds fictional work captured in Chromium using the ratios example from v0.3.0. In the first session, choose a worked example, enter 56, request a hint and try 49. Complete the reflection, correct the profile observation and choose to compare approaches. Start the next lesson, type a partial response and save a copy.

The fixture preserves the exported course and progress, the original browser storage key and the pre-export revision. A portable copy has its own identifier and starts at revision zero. The [browser checks](../tests/browser_upgrade.py) exercise both storage paths. The [file tests](../tests/test_upgrade.py) check a save in the current format, preservation of the original, and rejection of invalid and stale writes. Keep a fixture from each supported release when changing the format.

## Build and verify downloads

Use a new or empty folder **outside** the checkout. For example, to prepare v0.5.0 with Git and Python installed, run the following after setting the release version in [study.py](../study.py) and committing the change.

```sh
python -B tools/package_release.py ../release-050 --tag v0.5.0
python -B tools/package_release.py ../release-050 --tag v0.5.0 --verify
```

The optional `--tag` checks the intended version against the launcher. It does not create a tag. The [packager](../tools/package_release.py) produces a repository ZIP, a standalone skill ZIP and `SHA256SUMS`. It checks each tracked file against the committed snapshot, tests the two archives in a fresh folder, installs twice, compares the installed files to the standalone skill, rebuilds the example workbooks and stages the public gallery. It never publishes or accesses a learner's real installation.

Verify downloaded copies against the same clean commit with `--verify`. The check compares the exact file set, contents, revision and checksums, then repeats the clean install and rebuild. The checksums detect accidental changes. Inspect the release source and provenance separately. Record the tested revision, supported environments and any remaining limitations in release notes.
