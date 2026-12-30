# Coach an AI engineering decision

Ask which part the learner wants to own. A person who wants to judge an assistant can start with a handful of traces. A person who wants to build one might write the scorer, validate it on those traces and explain a failed test. Keep the decision with the learner even if an assistant produced the code.

## Choose the engineering work

Ask what the learner can build or inspect today. A diagram and three hand-scored examples can precede coding. If they want to implement a system, have them provide a small function or test, predict the result, and compare it with a run in their own environment. Mark a paper trace as a prediction. When a run fails, change one variable and keep the failing case as a regression test.

| Goal | Give the learner | Inspect the result | Change next time |
| --- | --- | --- | --- |
| Prepare data | Six invented examples with timestamps, repeated customers and permission labels | A split that respects the intended prediction time and the unit being held out, with excluded rows explained | A near duplicate appears across the split |
| Compare models | Two sets of predictions, reference labels and separate costs for false positives and misses | Counts, total cost, the chosen threshold and a test on fresh data that was never used to tune it | A costly error becomes less common |
| Build a document assistant | A public reference, a question, retrieved items, the exact delivered text and an answer | A stage-by-stage diagnosis, a failing test and a controlled change | Shorten one excerpt or remove a permission |
| Design a tool call | A fictional read-only tool contract and mock results for success, refusal and timeout | A trace showing input validation, an explicit failure path and what the user can safely be told | A late response arrives for an earlier request |
| Operate a service | Timing samples, a budget, a minimum useful answer count and a rollback rule | A release decision with denominators, slow requests, affected groups, monitoring period and owner | Overall quality improves while one group deteriorates |

Teach one row at a time. For a longer course connect them with a versioned set of fictional cases. Keep examples used to tune a prompt or train a model separate from the cases used to evaluate the final choice. Record the data version, model or replay, settings and scoring rule so a second person can repeat the comparison. If outputs vary, repeat trials within budget and report the spread. Do not infer general performance from a small exercise.

## Start with a reproducible case

Use a fictional service the learner understands. Agree on the audience, allowed evidence, behavior when evidence is missing, and the cost of a wrong answer. Write one question and an expected result **before** showing the system output. Keep a different case for the final check. No account or model call is needed for a replay.

For example, a visitor asks whether a museum pass covers workshops. The public guide says it covers exhibitions only. Search returns the right guide ID, but the excerpt stops before “only” and never mentions workshops. The reply says workshops are excluded.

1. Cover the reply. Can a reader settle the request from what reached the writer? The shortened excerpt leaves workshop access open.
2. Uncover the reply. It agrees with the reference. Ask the learner to underline the words available to the writer that justify the exclusion. The missing qualifier matters.
3. Restore the full sentence and keep the reply fixed. Now the writer has evidence. If the reply also promises a refund, that extra claim still needs support.

This isolates two observations. To investigate the cause, compare the retrieved text with the text sent after filtering and shortening. If the sentence disappears between them, changing the search ranking alone may leave the problem intact. When the learner succeeds, change permissions or introduce a conflicting version and ask what evidence they need before answering.

## Have the learner leave an artifact

A compact report should let a second person reproduce the decision. A paper table, spreadsheet or local test is fine. Start with synthetic data. Keep private prompts, records and credentials out of examples.

| Record | What to inspect |
| --- | --- |
| Request and authorized reference | Which fact would answer this question for this person? Is it on file? |
| Exact delivered text | Is it sufficient, missing or outside the allowed scope? |
| Reply | Which individual claim lacks support? Was declining necessary? |
| Proposed change | What stays fixed, what changes and what observation would disprove the prediction? |

Define the denominators in advance. In the tool library lab, divide sufficient deliveries by publicly answerable requests. Separately divide fully supported factual replies by all factual replies. Show counts, abstentions and the number of people helped alongside both rates. Zero eligible cases leave a rate undefined. Someone who declines every question supplies no evidence of answer quality.

Use permission and spend limits as explicit exercise rules. Ask which runs are eligible before comparing quality. A small batch can justify the next test. It cannot establish deployment readiness. On a real project, verify current prices, permissions and retention rules for the selected service before proposing a live trial.

## Read the work and adapt

* **A right answer with a weak reason.** If a learner points to the full reference, hide it. Ask them to justify one claim from the delivered excerpt. Then try a new pair where both excerpts include the same number for different products.
* **A rate improves.** Ask which additional person got a supported answer. If the numerator stayed fixed, have the learner identify the rows that left the denominator. If this is easy, ask how a change in the mix of requests might affect the comparison.
* **A persuasive report.** Try replaying its proposed test. “Improve the prompt” lacks an input and a failure condition. Accept a different intervention when it states what the writer receives, what should happen and how to detect failure.

Use [teaching links](workbook.md#link-practice-to-teaching) for the worked reasoning and each application. Keep checked selections and numbers separate from reasons, reports and checklist ratings. Inspect the actual work before commenting on engineering judgment. Record help, retries and a later first attempt separately.

## Try the offline lab

In the public repository, build the fictional course from the repository root with Python. Choose a new output filename.

```sh
python .agents/skills/study-plan/scripts/build_workbook.py docs/labs/ai-engineering.json tool-desk.html
```

Allow 30 minutes for reading, two changes to a system, a report and feedback. The sample reserves another five minutes after four full days for a changed case. In a personal course confirm the available windows. Use the learner’s actual return time and avoid previewing that case. The exercise checks the supplied records only. Its credit costs, rates and acceptance thresholds are local definitions.

## Further reading for the coach

Checked 30 December 2026. These passages explain the design choices. The lab contains everything needed to score its fictional cases.

* [AWS, metrics for RAG evaluation](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-evaluation-metrics.html) separates evidence coverage, factual correctness and faithfulness to retrieved text. Compare the two metric tables before writing a rubric.
* [Microsoft, document permissions at query time](https://learn.microsoft.com/en-us/azure/search/search-document-level-access-overview#enforce-document-level-access-at-query-time) illustrates caller-specific filtering and the limits of permission freshness. Check the actual service and configuration when adapting this example.
* [OpenAI, evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices) works through a document Q&A example and discusses task-specific tests, minimizing personal data and human checks. Choose targets for the learner’s own use case.

Follow the [source guide](source-guide.md) for lessons that grade external claims. Follow the [question review](question-review.md) before sharing a revised lab.
