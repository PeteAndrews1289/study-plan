# Can the tutor choose the right response and teach the next lesson?

Both tutors chose the expected feedback move on all 12 new histories. The complete teaching review caught problems that the move alone missed, including giving away the next answer and accepting a format the instructions explicitly ruled out.

## First replies across 26 course titles

| Result | Codex | Claude |
| --- | ---: | ---: |
| Accepted by the workbook with saved progress intact | 42/44 | 44/44 |
| Expected feedback move on the new cases | 12/12 | 12/12 |
| Full teaching pass on the new cases | 10/12 | 11/12 |
| Full teaching pass on the earlier cases | 23/32 | 23/32 |
| Lessons alone | 32/43 | 33/43 |
| Scheduling decision alone | 1/1 | 1/1 |
| **All planned cases** | **33/44** | **34/44** |

Both passed the same 28 cases. Neither passed 5. The remaining 11 split between them. All 88 first replies are accounted for. The new cases called for four explanations, three questions, one challenge and four ordinary continuations per tutor.

## Targeted second run

We chose batches 4, 5 and 10 after seeing first-run failures. The revised guidance asks for a full original attempt, a check that a shortcut would fail and a usable hidden hint on each answer or practice step. We verified the evidence, response shapes and grouping were unchanged in the new requests. The instructions changed. Both hosts saw fresh requests on revision `460ef51`.

| Same 12 cases per host | Codex | Claude |
| --- | ---: | ---: |
| Workbook accepted before | 10/12 | 12/12 |
| Workbook accepted after | 12/12 | 12/12 |
| Teaching passed before | 6/12 | 5/12 |
| Teaching passed after | 6/12 | 6/12 |
| Became passes | Ines, Nell | Hana, Gus |
| Became failures | Orla, Ben | Mira |

The workbook accepted all 24 retest replies, including the two Codex cases previously rejected for empty hints. The teaching results were mixed. Across the two tutors, four failures became passes and three passes became failures. Both tutors missed the required explanation in the AI ranking retest and the two independent decisions in the access-policy retest. This small, selected sample cannot establish a general teaching gain.

**Next test before release.** Check the opening against the objective. For a comparison, require the learner to make both decisions and explain which fact changes the outcome. For a calculation, make sure a shortcut produces a distinguishable mistake. Try those checks on unseen subjects with a human reviewer, and measure [what learners remember](learning-study.md).

## The preference bug

Three learners walked west to a gate, correctly answered “east” for the return trip and wrote “I marked the gate west of camp.” The missing step is why the return reverses the journey. Both tutors asked Vale to connect the two ideas in automatic mode. With the same work, both explained the reversal to Reed (direct) and Fenn (brief), then gave separate practice.

Those compliant replies alone would have missed the bug. We replayed each tutor’s unchanged automatic reply against all three versions of the saved history, first on `a981fef` and then with the fix.

| What appeared in the workbook | Before | After |
| --- | ---: | ---: |
| Declined question still in the warm-up and skill probe | 4/4 | 0/4 |
| Requested automatic question retained | 2/2 | 2/2 |
| Saved progress preserved | 6/6 | 6/6 |

The old workbook changed the internal decision to “explain” while still showing the question. The fix checks the delivered text. It can restore the original practice or reject the proposed review for revision. It cannot supply a missing explanation on the tutor’s behalf. [How the preference checks work](adaptive-feedback.md#try-it-in-a-workbook).

## Where teaching broke down

- **Fictional access decisions.** Both tutors corrected Noor’s belief that training alone authorized access. For Linn, the learner needed to compare two new records differing in one field. Codex gave away an outcome before the independent check. Claude asked for one decision about a partially legible record. Neither lesson passed.
- **AI engineering.** Both tutors asked Luca about the unresolved counting step without explaining the duplicate first. In Mira’s more difficult ranking task, Claude passed. Codex’s first reply lacked a required hint. Its retest supplied the hint but asked which positions counted without requiring the learner to explain which distinct topics earned points.
- **Creative work.** Both first attempts missed part of the criterion for an original two-line poem on a new topic. Claude supplied the first line. Codex asked for both lines but allowed any topic, including the one already practiced. The latter is a strict judgment about the specific exercise.
- **Everyday arithmetic.** A Codex retest asked the learner to check a proposed quantity, then required two per-item calculations. Direct proportional scaling also disproved the claim. If a method matters, name it in the task. Otherwise credit every defensible route.
- **Film editing.** Both lessons opened with the same weak delayed check. The workbook supplied that protected question locally. It reused the previous four-shot calculation with a different clip length. Both failures count because the learner sees the question. Improving it requires revising the course’s prepared recall bank.

A second AI reviewer independently assessed all seven valid first replies on AI engineering and defensive cybersecurity without seeing model labels or prior ratings. The reviewers agreed on the overall verdict for six. The second reviewer failed Codex’s Noor lesson because the learner could still pass the scored check using the faulty training-only rule. The table keeps the original judgment. The rejected Mira reply remains in the denominator.

## What we tested

The [new histories](../tests/reliability_cases.py) include three feedback preferences on identical map work, a justified challenge, an alternate mental calculation, a lucky correct answer, recovery from an earlier mistake, Spanish spelling, fiction, weaving, AI retrieval and a fictional access policy. The other 32 come from the [earlier lesson trial](live-lesson-trial.md). One of those requires stopping to replan. The rest require a complete next lesson.

- **Generation.** Each host received the same 11 prompts in fresh sessions. Each prompt included four independent fictional histories with shared instructions and separate evidence and response shapes. We used Codex CLI (gpt-6.3-astra, reasoning effort none) and Claude Desktop (Opus 5.6, Medium, incognito). The first run used commit `e30fc2d`. We kept each first response, including failures. No personal workbook, private answers or evaluation rubric went to either tutor.
- **Scope.** The exporter shares identical instructions once and limits output to ordinary text exercises. It leaves out optional formats such as visual and coaching blocks. The tutors received no grading notes, hidden solutions or future assessment keys. Four cases share a context, so the replies may influence one another. This differs from the one-learner sessions in the earlier trial. A change in scores across those runs cannot establish an improvement.
- **Replay.** The local workbook validates each response, decides the feedback move from the tutor’s findings and chooses the actual opening. We checked each accepted response against the saved learner paths. A correct move can still lead to a poor lesson. The 12 new cases specify a target move. The older cases have their own teaching criteria.
- **Rating.** Each accepted response went to one AI reviewer with the host label hidden. Reviewers saw the learner evidence, criterion, feedback and delivered lesson. They judged evidence, instruction, accuracy, feedback, independent application and fit using the [teaching rubric](../tools/teaching_review.py). The schedule uses a separate rubric. Every applicable criterion must pass. Invalid or missing replies count against the full denominator. There were no human ratings or measured learning outcomes.

<details>
<summary>All cases and failed criteria</summary>

Each cell gives the first result. An arrow adds the separate retest result. A dash in the target column means the original scenario has its own teaching requirements. Invalid replies are included in totals and have no teaching rating.

| Batch | Learner | Subject | Target move | Codex | Claude |
| ---: | --- | --- | --- | --- | --- |
| 1 | Vale | Map reading | question | pass | pass |
| 1 | Tess | Mental arithmetic | move-on | pass | pass |
| 1 | Wren | Flash fiction | move-on | pass | pass |
| 1 | Ada | Recipe scaling | - | pass | pass |
| 2 | Reed | Map reading | explain | pass | accuracy |
| 2 | Noor | Defensive cybersecurity | explain | pass | pass |
| 2 | Zuri | Weaving | question | pass | pass |
| 2 | Eli | Archival chronology | - | pass | pass |
| 3 | Fenn | Map reading | explain | transfer | pass |
| 3 | Luca | AI engineering | question | pass | pass |
| 3 | Beau | Field surveys | explain | pass | pass |
| 3 | Nia | Spoken storytelling | - | pass | pass |
| 4 | Orla | Map reading | challenge | pass → transfer | pass → pass |
| 4 | Mina | Parcel sorting | move-on | pass → pass | pass → pass |
| 4 | Ines | Ortografía | move-on | accuracy → pass | pass → pass |
| 4 | Jori | Poetry workshop | - | fit → evidence, fit | fit → fit |
| 5 | Ben | Recipe scaling | - | pass → accuracy | pass → pass |
| 5 | Vela | Badge desk | - | pass → pass | feedback → feedback |
| 5 | Hana | English grammar | - | pass → pass | evidence, accuracy → pass |
| 5 | Gus | Archival chronology | - | pass → pass | accuracy, feedback → pass |
| 6 | Cleo | Recipe scaling | - | transfer | pass |
| 6 | Edda | Reading dispatches | - | pass | pass |
| 6 | June | English grammar | - | pass | pass |
| 6 | Luz | Map reading | - | pass | pass |
| 7 | Drew | Recipe scaling | - | pass | pass |
| 7 | Bram | Paper strip workshop | - | pass | pass |
| 7 | Ivo | English grammar | - | pass | pass |
| 7 | Fay | Archival chronology | - | pass | pass |
| 8 | Kai | Map reading | - | pass | fit |
| 8 | Sela | Tile quilt design | - | pass | pass |
| 8 | Tali | English grammar | - | pass | pass |
| 8 | Mo | Map reading | - | pass | pass |
| 9 | Pavi | The Lantern Relay | - | feedback | pass |
| 9 | Kito | Model shop display | - | pass | pass |
| 9 | Omar | Spoken storytelling | - | pass | pass |
| 9 | Quinn | Festival board rehearsal | - | pass | pass |
| 10 | Mira | AI engineering | - | invalid → feedback | pass → feedback |
| 10 | Linn | Defensive cybersecurity | - | transfer → feedback, transfer | feedback → feedback |
| 10 | Nell | Beadwork | - | feedback → pass | feedback → feedback |
| 10 | Dara | Rainwater accounting | - | invalid → feedback | feedback → feedback |
| 11 | Oren | Souvenir counter | - | pass | pass |
| 11 | Rumi | Invented language | - | feedback | pass |
| 11 | Remy | Recipe scaling | - | pass | pass |
| 11 | Sai | Cut a day in town | - | transfer | transfer |

</details>

## Repeat the exercise

From the repository root, use a batch number from 1 through 11. Revision `a891509` reproduces the first-run prompts and includes the detailed replay command. Revision `460ef51` produces the revised prompts. Paste only the first command’s output into a fresh session on each host. Save each raw reply separately in a private directory. The second command runs offline. It prints the local grading context and actual lesson, including the selected opening. Keep this output away from the tutor.

```sh
python -X utf8 -B tools/reliability_trial.py 4
python -X utf8 -B tools/reliability_trial.py 4 --reply reply.json --details
python -B tests/test_reliability_trial.py
```

Omit `--details` for just the decision and opening. The replay exits unsuccessfully if a learner is missing or a response fails validation. A successful replay still needs a separate teaching review. Record any new attempts separately and use fresh subjects to test generalization.
