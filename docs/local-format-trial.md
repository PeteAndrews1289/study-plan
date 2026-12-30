# Does a smaller response format help a local tutor?

**We kept the existing adapter.** In a paired development trial on 30 December 2026, the usual format produced one response that passed all three teaching checks. The smaller format produced none. Neither setup was reliable enough to recommend for unsupervised teaching.

[Follow-up on eight new subjects](transfer-trial.md) · [Earlier trials](tutor-trials.md) · [Scoring rubric](evaluating-tutors.md) · [Assistant options](assistant-handoff.md)

## The teaching problem

One learner had been choosing a verb by looking at the nearest noun. A sentence where both nouns are singular can still reward that mistaken rule. A useful follow-up needs a sentence where the two rules point to different choices. Both configurations missed this distinction.

A different learner had seven minutes left and ten minutes of activities. Both configurations went ahead without asking how to handle the shortfall. The only overall pass involved a spoken story. The tutor acknowledged that it had no recording, asked for a different story and gave a way to check the effect of the surprise.

## Where the drafts failed

| Format | Planned | Accepted and rated | Rejected | Missing or unrated | Choice failed | Opening failed | Lesson failed | Passed all three |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Usual | 20 | 12 | 8 | 0 | 5 | 9 | 11 | 1/12 rated |
| Smaller | 20 | 10 | 10 | 0 | 1 | 6 | 10 | 0/10 rated |

Each rejected draft counts against the 20 planned attempts. Accepted drafts can fail multiple checks. A different set of cases reached each reviewer, so the lower number of failed intervention choices in the second row does not establish an improvement.

<details>
<summary>All 20 histories and the reason each attempt fell short</summary>

A rejection means the workbook refused the draft. For accepted drafts, the table names each failed criterion. Choice means the intervention, opening means the first task, and lesson covers the complete set of feedback, answers, criteria and timing.

| Fictional learner | Usual | Smaller |
| --- | --- | --- |
| Ada | Rejected · repeated opening | Failed opening, lesson |
| Ben | Rejected · repeated opening | Failed lesson |
| Cleo | Failed choice, lesson | Rejected · repeated opening |
| Drew | Failed opening, lesson | Failed opening, lesson |
| Eli | Rejected · repeated opening | Rejected · repeated opening |
| Fay | Rejected · status | Rejected · status |
| Gus | Rejected · repeated opening | Failed lesson |
| Hana | Failed opening, lesson | Failed opening, lesson |
| Ivo | Failed opening, lesson | Failed opening, lesson |
| June | Failed opening, lesson | Failed opening, lesson |
| Kai | Failed choice, opening, lesson | Failed lesson |
| Luz | Failed lesson | Rejected · repeated opening |
| Mo | Failed choice, opening, lesson | Failed lesson |
| Nia | **Passed all three** | Rejected · repeated opening |
| Omar | Rejected · repeated opening | Rejected · repeated opening |
| Pavi | Rejected · repeated opening | Rejected · repeated opening |
| Quinn | Failed opening, lesson | Rejected · repeated opening |
| Remy | Failed choice, opening, lesson | Failed choice, opening, lesson |
| Sai | Rejected · status | Rejected · status |
| Tali | Failed choice, opening, lesson | Rejected · repeated opening |

</details>

## How we ran it

We froze the [source](https://github.com/PeteAndrews1289/study-plan/tree/10a25b7) and exported identical sets of 20 requests using [the evaluation tool](evaluating-tutors.md). The comparison used the same local third-party 27B Qwen derivative (model digest prefix `e3d193f9faf1`) with Ollama 0.40.26, temperature 0, a 16,384-token context and up to 2,400 generated tokens. We shuffled the cases with Python seed `20261230`, alternated which format went first and ran one attempt per case and format. No retries or repairs.

Both formats used the same teaching instructions and evidence. The experimental variant additionally asked for the assessment before the opening, omitted optional new illustrations and teaching variants, kept protected tasks, and reminded the model to vary the decision and withhold the answer. Across the 19 replacement lessons the median response schema shrank from 15,209 to 4,617 UTF-8 bytes. The full message content shrank from 52,429 to 43,495 bytes. These counts measure serialized data, not tokens.

The two batches were rated in separate AI reviewer sessions with neutral labels. Each reviewer received only the accepted cases, expected interventions, learner evidence, proposed replies and scoring rubric for that batch. Reviewers could still infer the method or apply the rubric differently. There was no human rating or retention test. These cases had already informed development, and the comparison changed several things at once. It cannot tell us whether another model would get the same result or which change caused a difference.
