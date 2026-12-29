# Setup and troubleshooting

Download [Study Plan v0.2.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.2.0/study-plan-v0.2.0.zip) and extract the entire folder. Keep the hidden `.agents` directory. Run the commands below in the folder containing [study.py](../study.py).

## Choose a setup

| I want to… | What I need | How to begin |
| --- | --- | --- |
| Try a sample offline | A browser | Open the extracted `examples/spanish.html`. |
| Ask Codex for a plan | Codex | Open the repository folder in Codex and start a chat with `$study-plan`. |
| Use the skill from other projects | Codex and Python 3.8+ for installation | Run `python study.py install`. |
| Save progress to a local file | A browser and Python 3.8+ | Run `python study.py start drawing`. |
| Request reviews inside the workbook | The local launcher and a recent signed-in Codex CLI | Run `python study.py start drawing --codex`. |

If `python` is unavailable, try `py --version` on Windows or `python3 --version` on macOS and Linux. Substitute that command throughout. The Python tools use only the standard library. [Get Python](https://www.python.org/downloads/) · [Codex CLI](https://developers.openai.com/codex/cli/)

## Install once

Opening this repository in Codex already makes the bundled skill available. For use elsewhere, pick **one** installation scope.

- **All your projects.** Run `python study.py install`. The destination is `~/.agents/skills/study-plan/` under your user account.
- **One other project.** Run `python study.py install --project "../my-project"`, replacing the quoted path with an existing project directory. The destination is `.agents/skills/study-plan/` inside that project. Check whether that folder belongs in version control before committing it.
- **Manual setup.** Copy the entire [skill folder](../.agents/skills/study-plan/) to the corresponding destination. The installed folder must contain `SKILL.md` directly.

The installer copies only the skill files. Keep this download for the examples and launcher. Repeating the install leaves matching files alone and stops if an existing copy differs. Open a fresh chat in the destination project and try the following.

```text
$study-plan I have 20 minutes to learn why the Moon has phases.
Help me explain it to a ten-year-old. Give me a drawing task and a check at the end.
```

If the skill doesn't appear, check the folder and restart Codex. If it appears twice, check for both a project and user installation. [OpenAI’s skill discovery guide](https://learn.chatgpt.com/docs/build-skills)

## Check the installation

```sh
python study.py --version
python study.py doctor
python study.py list
```

**Bundled skill OK** means the release files are present. **User installation absent** is normal if you’re using only this repository. To inspect a project installation, use `python study.py doctor --project "../my-project"`. The diagnostic checks local files and executable discovery. It does not sign you in or start a review.

## Start and resume

```sh
python study.py start python-with-ai --codex
```

The browser opens a local address. Keep the terminal open while you work. Use `--no-open` to print the link instead. You can stop the launcher with Ctrl+C after the workbook says it has saved, or let it stop after three idle hours. The address changes each time. The file stays at `.private/python-with-ai.private.html` inside this download. The same command opens your existing file.

The starter command accepts the bundled IDs shown by `list`. Ask the skill in Codex to **create a connected workbook** for other topics. Give your goal, experience, real study windows and any required sources. The assistant can build a course using [the workbook format](../.agents/skills/study-plan/references/workbook.md).

## When something goes wrong

| Symptom | What to check |
| --- | --- |
| The browser shows raw HTML | Extract the ZIP and open the local HTML file. GitHub’s source view cannot run the lesson. |
| The review button is missing | Open the link from a launcher started with `--codex`. Finish the lesson and check its results before starting the next one. |
| The CLI is missing or review fails | Run `python study.py doctor` and `codex login status`. A saved CLI sign-in is required. Run `codex login` if needed. Older CLIs may lack the review flags. Update the CLI or request feedback in chat. |
| Progress looks empty | Check the course name, download folder and method of opening it. Browser storage and launcher files are separate. |
| There’s a save conflict | Save a portable copy before closing. Reopen the latest book in one tab. Preserve both copies until you’ve checked the changes. |
| The local link expired | Run the same start command again from the same checkout. |
| You already began the next lesson | A review can still give feedback. It preserves the lesson you started. |
| A review needs a new source or a major replan | Ask in the study chat. The button uses saved evidence and assigned readings. It has no live search. |

## Backups, updates and removal

**Back up first.** Choose **Save a copy with progress** and keep the resulting file private. Browser-only progress can be lost if the browser clears its storage. Local workbook files contain plain-text answers and notes. Opening a downloaded backup directly creates a separate browser copy.

**To move a workbook**, stop the launcher, keep the original and copy the latest `.private.html` file to a private destination. To connect an existing backup, give its local path to the skill or run the following from the repository with its actual path.

```sh
python .agents/skills/study-plan/scripts/tutor_server.py "path/to/course.private.html" --codex
```

**To update**, extract the new release into a separate folder. Move the old installed skill outside the skill discovery folders, then reinstall. Back up and copy your private workbooks separately. Never overwrite a newer attempt with an older export. A v0.1.0 workbook keeps its original lessons and progress. To try objectives, confidence tracking and source checks, start a new course with v0.2.0 or open one of the new examples.

**To uninstall**, move the installed `study-plan` folder out of the user or project skills directory. Keep your backups before removing the checkout. The helper does not install a background service.

## Privacy

Use the launcher on your own machine. Keep the printed local link private. The review button sends the active course evidence, your profile and earlier feedback to a separate Codex run when clicked. The local helper validates the reply before updating the next unstarted lesson. See the [review workflow](../.agents/skills/study-plan/references/local-tutor.md) and [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode).
