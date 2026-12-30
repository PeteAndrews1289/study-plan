# Can the next exercise reveal what the learner understands?

**30 December 2026 UTC · 20 fictional histories · two assistant setups**

The first Codex run produced a usable lesson or review for **16 of 20** cases under the rubric below. A local model produced **one passing response out of 20**. The workbook rejected 11 of its drafts before a reviewer read them. The gap matters when choosing an assistant. A successful save is only the first check.

[Run the evaluation](evaluating-tutors.md) · [Subsequent comparison of two local formats](local-format-trial.md) · [See the original 15-case study](tutor-evaluation.md) · [Switch assistants](assistant-handoff.md)

## What we counted

A separate AI reviewer saw the learner’s work, proposed feedback, the actual opening and the rubric. The model name was withheld. The three criteria were the **choice of intervention**, the **opening task** and the **whole lesson**. One failure prevents a pass. Rejected replies never reach that judgment. All drafts in each planned run arrived, and every accepted draft was rated. No human rated these lessons.

| Run | Cases | Accepted and rated | Rejected | Failed choice | Failed opening | Failed lesson | Passed all three |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex, first drafts | 20 | 20 | 0 | 1 | 1 | 2 | 16/20 rated |
| Local, first drafts | 20 | 9 | 11 | 1 | 3 | 8 | 1/9 rated |
| Local, revised adapter | 20 | 9 | 11 | 2 | 3 | 8 | 1/9 rated |
| Codex, six targeted checks | 6 | 6 | 0 | 0 | 2 | 1 | 4/6 rated |

A single lesson can fail several criteria. On the original 15 cases alone, the new first Codex run scored 14/15. The [13/15 result](tutor-evaluation.md) belongs to the much earlier v0.2 drafts. Differences between these small runs cannot establish an improvement in learning.

## What went wrong

- **Mo** needed a brief cue and a separate opportunity to work without it. The first proposal held back the cue until the last task. The revised guidance puts support before the independent check.
- **Pavi** needed to call a signal sequence aloud. Repeating an old sequence failed to test transfer. On the targeted run, identical flags made it impossible to tell if the order was reversed.
- **Remy** had seven minutes for ten minutes of work. The proposal protected the final check but never asked which optional work to move. The second proposal asked.
- **Tali** asked to leave an old mistake behind. The lesson moved forward, yet a learner-facing evidence field still repeated it. The new instruction covers that field too.
- **Cleo** corrected an error. A targeted reply avoided inventing the method but gave the same 180 g total in feedback just before a new task. A new story can still reveal the answer.

The local model often chose a reasonable action and then wrote a second copy of the opening as the graded check. Its first run also had mismatches between a required probe and the opening. A revised adapter asks for that question once and supplies it in both required locations. That removed the mismatches. The overall acceptance and teaching totals did not improve. Keep this route experimental.

## Case record

**Pass** means all three criteria passed. **C**, **O** and **L** identify failures of choice, opening and whole lesson. **Rejected** means the workbook refused the draft. A dash means the case was outside the targeted run.

| Fictional case | Codex first | Local first | Local revised | Codex targeted |
| --- | --- | --- | --- | --- |
| Ada | Pass | L | Pass | — |
| Ben | Pass | Rejected | Rejected | — |
| Cleo | Pass | L | Rejected | O |
| Drew | Pass | L | O + L | — |
| Eli | Pass | Rejected | L | — |
| Fay | Pass | Rejected | Rejected | — |
| Gus | Pass | Rejected | L | — |
| Hana | Pass | Rejected | L | — |
| Ivo | Pass | O + L | L | — |
| June | Pass | Rejected | Rejected | Pass |
| Kai | Pass | L | C + O + L | — |
| Luz | Pass | Pass | Rejected | — |
| Mo | C | O + L | Rejected | Pass |
| Nia | Pass | Rejected | Rejected | — |
| Omar | Pass | L | Rejected | — |
| Pavi | L | Rejected | Rejected | O + L |
| Quinn | Pass | Rejected | L | — |
| Remy | O | C + O + L | C + O + L | Pass |
| Sai | Pass | Rejected | Rejected | — |
| Tali | L | Rejected | Rejected | Pass |

## How the runs were separated

1. The [v0.6.0 protocol](https://github.com/PeteAndrews1289/study-plan/tree/v0.6.0/.agents/skills/study-plan/scripts) matches the evaluation packets used for the first runs. Use the [v0.7 evaluation tool](../tools/evaluate_tutor.py) with `--repo` pointing to a v0.6 checkout for that protocol. Export the original and extended suites separately. The 20 formatted request files ranged from 33,336 to 95,129 bytes. They omitted the answer keys, hidden expectations, previous submissions by assistants and scheduled questions.
2. Codex CLI 0.180.0-alpha.5.1 used the signed-in default model, an ephemeral read-only session, tools and search disabled, and the output schema. The exact backend model was not recorded. A third-party 27B Qwen derivative ran through a local Ollama installation with structured output, 16,384 tokens of context and temperature zero. Its initial development adapter included reminders to avoid attaching unsupported reasoning and to keep the assessed task distinct. This was a comparison of two setups, with different instructions and transport.
3. The [v0.6 local adapter](https://github.com/PeteAndrews1289/study-plan/blob/v0.6.0/tools/ollama_reviewer.py) retried all 20 fresh from the same requests, without the previous answers or ratings. The first results remain in the report alongside the new attempts. Two checks per local run were rejected for a status inconsistent with the latest evidence. The other rejections involved repeated or mismatched prompts.
4. The v0.7 prompt changes addressed the four Codex misses plus two historical regressions. Only these six cases were rerun. Each evaluation batch used a fresh AI reviewer with a common rubric. The reviewers may share training or preferences with a tutor. This development record cannot establish how another model would perform or what a person learned.

For the next round, try solving each task with the learner’s **mistaken** rule. If it would still produce the right answer, change the example. Check whether feedback or a nearby solved task already discloses the result. The [equal-time study](../RESEARCH.md#how-to-test-the-promise) is the separate test of what real learners retain.
