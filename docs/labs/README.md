# Two decisions to practice offline

Open a downloaded HTML file in a browser. Both exercises use fictional records, work without accounts and include worked examples, feedback and a five-minute return task four days after finishing. Start with the records on the page. Save a copy with progress before moving devices. The return task uses a different case.

| Lab | First session | What you leave behind |
| --- | --- | --- |
| [Before the doors open](https://github.com/PeteAndrews1289/study-plan/releases/download/v1.0.0-alpha.5/defensive-cyber.html) | 25 minutes | A defensive incident handoff under a deadline. Read a partial log, test two ways to stop a mistaken delivery and revise your brief when a new record arrives. |
| [Can we trust the tool desk?](https://github.com/PeteAndrews1289/study-plan/releases/download/v1.0.0-alpha.5/ai-engineering.html) | 30 minutes | A test report for a document assistant. Trace an answer back to the text the system received, compare rates and decide which change deserves another trial. |

The workbook checks selections and short answers. For a written brief or report, compare your work with the criteria. A checked box records your judgment. To get a second opinion, use a [tutor review](../setup.md#choose-a-setup) and ask the reviewer to quote one supported conclusion and challenge one assumption.

## Work from the project

The alpha.5 downloads and the HTML files here include a second record during practice. Commit to an initial decision, then explain what the new evidence changes. From an extracted project, open [the incident desk](defensive-cyber.html) or [the tool desk](ai-engineering.html).

Write your first recommendation using only the records you have. Revealing the update fixes that answer in place. You can also pass on the first decision. Read the new record and explain what you would keep or change. When you compare, judge your first decision on the evidence available at the time. A tutor can help by asking which specific detail in the new record affected your reasoning.

For a local working copy with automatic saves, start one of these from the project root. Repeat the same command to continue that copy. Offline browser progress and the local server copy are separate.

```sh
python study.py start defensive-cyber
python study.py start ai-engineering
```

## Change the problem

- For [defensive cyber](../../.agents/skills/study-plan/references/defensive-cyber.md), ask for an access review or recovery decision. Keep one service running, name who can approve a change and explain what evidence would let them reverse it. Use invented records and keep the exercise separate from operational procedures.
- For [AI engineering](../../.agents/skills/study-plan/references/ai-engineering.md), ask for a coding extension. Implement a scorer in your preferred language for rows you have already labeled. Test an empty batch, a batch with no factual replies and a batch where a better percentage helps fewer people. Compare against hand counts before accepting the program.
- To combine both, have a tutor invent an incident summary with one unsupported claim. Supply the source records separately. Revise the brief, then write a test that catches the same mistake when the names, order and counts change.

Authors can adapt the [cyber](defensive-cyber.json) or [AI](ai-engineering.json) source using the [workbook guide](../../.agents/skills/study-plan/references/workbook.md). Give the new exercise its own ID and filename. Solve it from the visible material, check the distractors and [review each question](../../.agents/skills/study-plan/references/question-review.md) before sharing.
