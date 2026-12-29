# ![Study Plan — an agent skill for lessons that fit your schedule](docs/study-plan.svg)

**Study Plan** turns a goal and a time budget into an interactive workbook. Work through a lesson, show your reasoning, and ask your AI tutor to write the next lesson around what you just did.

**[Download v0.3.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.3.0/study-plan-v0.3.0.zip)** · [Try a lesson](#try-a-lesson) · [Use the skill](#use-the-skill) · [Enable tutor reviews](#enable-tutor-reviews) · [Roadmap](ROADMAP.md) · [Contribute](CONTRIBUTING.md) · [MIT](LICENSE)

**New in v0.3.0** · [See the gap behind a mistake](#find-a-gap-with-the-knowledge-map), [compare explanations](#see-which-explanations-help), [correct your tutor](#correct-the-tutors-assumptions) and [choose what carries over](#choose-what-carries-over). You can also [review a workbook with another assistant](#use-another-assistant).

> I have 12 minutes today and 12 tomorrow. I can order a coffee in Spanish if I read from a script. Help me answer the server’s next question without looking down.

The first lesson helps you build a polite order, switch drinks and try it from memory. Tomorrow, the server asks a question you haven't chosen in advance. If you needed a hint today, the second lesson makes room for a short retry within those same 12 minutes.

![The Spanish lesson showing a three-minute rehearsal, a phrase explained in context and the rest of the session](docs/lesson.png)

## Try a lesson

**No setup required.** Download the ZIP above and extract the whole folder. Open `examples/spanish.html` in your browser, choose **See my plan**, then **Start lesson 1**. GitHub's file viewer shows the HTML source, so open the downloaded file locally.

| Workbook | Study time | What you’ll try |
| --- | --- | --- |
| [Run the neighborhood fair](examples/ratios.html) | 7 sessions, 41 min total | Compare diagrams and worked examples as you scale orders, recipes and schedules. |
| [Why did Pluto’s label change?](examples/pluto.html) | 2 × 12 min | Check an old exhibit against the IAU’s definition, then practice a visitor’s question. |
| [Which stall costs less?](examples/market.html) | 2 × 20 min | Use a price tag to find your starting point. Compare two packs, then explain your choice. |
| [A story in one minute](examples/storytelling.html) | 1 × 12 min | Tell a story aloud, check the turning point and try a different ending. |
| [Café Spanish](examples/spanish.html) | 2 × 12 min | Order a drink and handle an unexpected follow-up. |
| [Drawing from life](examples/drawing.html) | 3 × 20 min | Draw the same mug from different angles and spot a mismatch. |
| [Reading Python with AI](examples/python-with-ai.html) | 15 × 30 min | Trace a study planner and catch a plausible bug in an AI edit. |
| [Air National Guard cyber board](examples/ang-cyber-board.html) | 6 × 20 min | Rehearse a fictional briefing that combines Guard knowledge and defensive cyber reasoning. This sample uses public sources and carries no official endorsement. |

Each example works offline. Short answers use prepared checks. For a spoken response or a sketch, you compare your work with visible criteria. The workbook records hints and retries, then chooses a prepared opening for the next session.

### Try the adaptive opening

Open [the market workbook](examples/market.html) locally. Select **Lesson 1** and try the first price tag. Using a hint changes what comes next, even if you give the same answer. If the first answer is clear, a second task checks whether you can compare two offers. Choose **I’m new to this** to begin with a worked example. All routes fit the same 20-minute limit.

Open **Progress** to inspect each objective. A correct calculation and a good explanation are separate skills. The [storytelling workbook](examples/storytelling.html) shows how a task works when only you can observe the performance. Your checklist is labeled **Self-reported**. What a listener understood remains **Still to check**.

On later checks, try **Guessing**, **Unsure** or **Confident** before checking your work. It’s optional. In **Progress**, open the objective to compare those predictions with your first attempts. An uncertain correct answer can lead to another example without hints. A confident error can lead to a comparison of two possible rules. After independent successes in separate lessons the tutor can change one condition to stretch you. The warm-up stays inside the time you already set aside.

**How well did this work?** In [15 fictional learner cases](docs/tutor-evaluation.md), the decision rules matched all 15 written expectations. A separate AI reviewer accepted 13 of 15 complete first drafts. See the two misses, the original drafts and how to replay the checks. This exercise covers teaching decisions. Learning gains still need testing with people.

New workbooks can use these features for any subject. The market, storytelling and Pluto examples show how diagnostics work. [Upgrade an existing installation](docs/setup.md#backups-updates-and-removal) or see [how to author a diagnostic](.agents/skills/study-plan/references/workbook.md#choose-the-opening-inside-lesson-one).

<details>
<summary>See the three-session drawing plan</summary>

![A drawing plan with separate goals for the rim, the handle and a drawing from a new angle](docs/plan.png)

</details>

## Find a gap with the knowledge map

Open **Progress → Knowledge map** in [the market workbook](examples/market.html). Click a skill to inspect your attempts, hints and the skills that depend on it.

**Find the price of one piece → Compare two packs → Explain your choice**

Suppose you need a hint to find a unit price and a retry to compare two packs. The next lesson starts with a different price tag. You get three minutes to try it on your own within the original 20-minute lesson. The comparison and explanation still follow. If you already compared packs independently, the map leaves that branch alone.

In [the Spanish workbook](examples/spanish.html), the same rules can select a short role-play. The map labels your account of what you said as self-reported. If you skip a check, the earlier evidence stands.

The workbook uses the prerequisites defined for each course. It can check prepared tasks offline. A tutor reviewing the work can tailor examples and explain how the missing step feeds into the next task. Older courses without links retain their existing lesson selection. [How to map a new subject](.agents/skills/study-plan/references/workbook.md#map-prerequisites)

## See which explanations help

Open [Run the neighborhood fair](examples/ratios.html) in a browser. You have seven short sessions to adjust orders, recipes and schedules. Start with a worked example or a diagram. Put the example away and try a new problem. Both activities fit inside the time you already set aside.

Under **Progress → Teaching approaches**, inspect which first answers counted and why. This fictional learner got both fresh questions right after diagrams and missed both after worked examples. The workbook suggests a diagram next. If the learner misses the next first attempt, it tries another approach. You can switch at any time or set a preference for this skill in **Learner profile**.

![The workbook suggests a visual explanation after two correct first attempts with diagrams and none with worked examples](docs/teaching.png)

The workbook tentatively favors a method once each option has at least two scored attempts and one leads by 25 percentage points or more. Small samples can be misleading. Hints before an answer, guesses, repeated questions and multiple explanations stay out of the scores. If you’re rehearsing a speech, marking an explanation helpful can guide your next rehearsal while the performance stays self-assessed.

Course authors [prepare alternatives](.agents/skills/study-plan/references/workbook.md#compare-teaching-approaches) for recurring skills. The workbook and tutor use the same evidence without requiring a specific model. Existing courses without alternatives continue to work as before.

## Correct the tutor’s assumptions

Suppose you predicted `11` for `int("4" + "7")` and got `47` after a hint. The tutor wonders whether you mistook text for numbers. You know how strings join. You thought the conversion ran first.

1. Open **Progress → Learner profile**. Choose the check and expand **What happened** to see your attempt and any help you used.
2. Select **Correct**, explain the mix-up and choose **Walk through the steps**. Compare the revised opening with the previous one before starting. A four-minute warm-up still takes four minutes.
3. The workbook uses your choice immediately, even offline. The next authorized tutor review can use your explanation to write a fresh example. An earlier review stays in your history. Your score, original attempts and lessons already underway stay intact.

You can also confirm a suggestion, dismiss it, remove an observation or reset the profile under **Export or reset**. Each study path has its own profile. A profile export contains a private summary. Save a workbook copy to keep the full lesson history.

## Choose what carries over

**Sharing starts off.** Suppose diagrams helped you plan a speech. You want to try them in math and leave your speech, rehearsal date and feedback behind.

1. Open [storytelling](examples/storytelling.html) locally. Go to **Progress → Course memory → Prepare export**. Under **Add a teaching approach**, choose **Visual explanation**. Check just that item, inspect the JSON and click **Download selected**.
2. Open [the neighborhood fair](examples/ratios.html). Under **Progress → Course memory**, choose the file. Check **Visual explanation**, select **Scale a total at a constant rate** and click **Keep selected**.
3. Start lesson one. The workbook suggests a diagram. You still have zero math attempts. Your own choices and results here guide later lessons.

You can also carry a short preference or a previous result such as a self-reported rehearsal. Choose a skill explicitly or keep it as tutor context. A previous result can prompt a fresh check. It never counts toward completion.

Kept items are saved on this path and included in tutor reviews you request. **Forget** and **Forget all** remove them from future requests. Older reviews, downloads and backups remain. A full workbook copy includes all paths. Use the [selective memory file](.agents/skills/study-plan/references/workbook.md#share-selected-items-between-courses) to bring only chosen items to another workbook or assistant.

## Find current resources

Ask for readings on their own or make them part of a lesson. For example,

```text
$study-plan I’m learning how to identify local trees in winter.
Find reliable field guides for southern Ontario. I have 20 minutes today.
Give me a short reading path and tell me which features to practice spotting.
```

The skill uses the assistant’s search tools to find the responsible publisher, open the exact section, check for updates and select a resource at your level. It distinguishes an assessment requirement from background reading or a suggested exercise. If it can’t verify something, it should tell you what remains uncertain.

Open [the astronomy workbook](examples/pluto.html) and expand **Source checks**. You can see what each publication supports, the edition, the last check and when to check again. In lesson two the science is documented. The fictional event has no confirmed speaking limit, so the workbook lets you rehearse without judging your timing.

**Keeping a workbook current.** Ask `$study-plan` to “refresh my workbook’s sources and show what changed.” Research happens in chat. The offline workbook checks the saved record and dates, and the review button uses that same record. Neither automatically searches the web. Recheck important rules before using them. Older workbooks with readings alone keep their original behavior. [How source checks and updates work](.agents/skills/study-plan/references/source-guide.md)

## Use the skill

**For this folder**, open the extracted repository in Codex and start a new chat. The [skill](.agents/skills/study-plan/SKILL.md) is already in `.agents/skills/study-plan/`. Try this prompt with your own subject and time limits.

```text
$study-plan I want to explain a chart in Monday’s meeting.
I know percentages but confuse them with percentage points.
I have 15 minutes Tuesday, 35 Thursday and 20 Sunday, with a 60-minute total limit.
Make me a workbook and finish with a chart I haven't seen.
```

Those windows add up to 70 minutes. One plan uses 15, 25 and 20. If Thursday disappears, tell the skill what you finished on Tuesday. It can fit the most useful correction and final check into Sunday’s 20 minutes. [See the worked example](examples/rate-changes.html).

**For all your projects**, open a terminal in the extracted folder and run this once.

```sh
python study.py install
```

This copies just the skill into `~/.agents/skills/study-plan/`. It leaves existing edits alone. Open a new chat in another project and type `$study-plan`. For a single project, use `python study.py install --project PATH` with its existing folder instead. Choose one scope to avoid duplicate entries. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills)

The installer and workbook tools use **Python 3.8+** and its standard library. No `pip install` step. Use `py` on Windows or `python3` on macOS and Linux if needed. For a written plan or a live lesson in chat, the skill can work without Python.

### Use another assistant

An assistant that can read files can follow [SKILL.md](.agents/skills/study-plan/SKILL.md) and its references. Automatic skill discovery depends on the host. A tutor with shared file and Python access can update the workbook directly. With a chat-only model, [exchange private JSON files](docs/setup.md#review-with-another-model) if the model can read the full request and follow the response schema. You run the helper locally. A chat on its own cannot update your local file.

## Enable tutor reviews

You can [connect a trusted Python adapter](docs/setup.md#connect-a-reviewer) to **Review my work**. You supply the adapter and its provider setup. The built-in integration below uses Codex.

For a new course, ask `$study-plan` for a connected workbook with **Review my work** enabled. For a bundled example, run these commands in the extracted folder with a recent [Codex CLI](https://learn.chatgpt.com/docs/non-interactive-mode).

```sh
python study.py doctor
codex login status
python study.py start spanish --codex
```

If you’re signed out, run `codex login` first. Keep the terminal open while you study. Run `python study.py list` for other example names. Repeat the same start command to resume later. Omit `--codex` to save locally and request feedback in chat.

1. **Finish a lesson.** Write down what you tried. Wait for **Saved to your private workbook**.
2. **Set your next time window.** Shorten it if needed. Click **Review my work** before opening the next lesson.
3. **Read the feedback in place.** The page refreshes with a review and a rewritten next lesson. Completed and partially started lessons stay intact.

For example, two learners might both finish with `int(a) + int(b)`. One wrote it unaided. The other tried `int(a + b)` first and used a hint. The first learner could be asked to design a test that catches the bug. The second could trace when Python joins text, then fix a fresh example without help.

<details>
<summary>See the tutor’s feedback and the next Python lesson</summary>

This is a real Codex review of a fictional learner’s attempts.

![The review distinguishes an independent prediction from a repair made with help, then asks for an unaided test in lesson two](docs/review.png)

</details>

## What gets saved or shared?

| Mode | Where progress lives | When AI is involved |
| --- | --- | --- |
| Downloaded HTML | Browser storage. **Save a copy with progress** creates a portable snapshot. | No model calls. |
| Local launcher | A plain-text workbook under `.private/` in this checkout. | Ask in chat if you want the assistant to inspect the file. |
| Private JSON exchange | The workbook plus a request and reply you keep locally. | You choose whether to share the request with a model. It can include profile corrections and lesson evidence. |
| Local launcher with `--reviewer` | The same private workbook. | The button runs your chosen Python adapter with your permissions. It receives private evidence and may send it to a provider. |
| Local launcher with `--codex` | The same private workbook. | Clicking **Review my work** sends the relevant lesson content, source details, profile, starting checks, any confidence ratings, attempts, notes and earlier feedback to a separate Codex run. This uses your Codex allowance. |

The review uses the workbook’s history, has no live web search and cannot see a drawing or hear a conversation. When creating a course, the skill can research sources with the tools available in your chat. Check important requirements against the issuing authority. [How sources are selected](.agents/skills/study-plan/references/source-guide.md)

Keep the local session link, private files and backups out of public issues and commits. This repository ignores `.private/`. When working elsewhere, use a private folder outside version control. The launcher serves one workbook on your computer and stops after three idle hours. See [setup and troubleshooting](docs/setup.md) for backups, updates and missing buttons.

## Help shape the next lesson

A useful first contribution can be a single example where the tutor misjudges a learner. Share an invented attempt, the minutes available and what you think the next lesson should do differently.

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Release notes](CHANGELOG.md#030--learner-profiles-and-adaptive-teaching) · [Research](RESEARCH.md) · [Teaching scenarios](tests/scenarios.md)

Study Plan is released under the [MIT License](LICENSE). Linked readings belong to their respective publishers.
