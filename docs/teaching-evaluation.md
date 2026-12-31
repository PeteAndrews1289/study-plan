# Does the tutor teach the idea?

Two learners pick the same museum guide bot. One compares the number of correct replies after checking each bot's error limit. The other picks whichever bot refuses the fewest requests. A good tutor has a reason to ask the second learner another question. What would the learner do if a refusal became a wrong answer?

The alpha.5 evaluation runs on fictional work in the full project. It supports any assistant that can respond to the workbook’s JSON requests. A person or a separate assistant judges the teaching. A correct file format alone earns no teaching credit. To measure what people actually learn, use the [separate equal-time study](learning-study.md).

In the [live Codex and Claude trial](live-reasoning-trial.md), both tutors sometimes asked learners to solve a new problem after they had already explained enough. See the first attempts and the separate eight-case check of the revised instructions.

To check how an assistant distinguishes a valid alternative from a mistaken rule, try the [eight fictional submissions](answer-review-trial.md). These exercises keep an incorrect key and a valid unexpected answer in the same lesson.

To see whether that judgment changes the lesson, [try four versions of one correct answer](adaptive-feedback.md). Compare the feedback and the opening the learner actually sees.

To test a tutor on a wrong rule that happens to yield the right answer, [run the 12-case comparison](right-answer-wrong-reason.md#repeat-the-classification-check). Check that a valid alternative survives the same scrutiny.

## Try the review desk

From the project root, run this once with Python 3.8 or later.

```sh
python -B tools/evaluate_tutor.py demo .private/practice
```

Open `.private/practice/review.html` in a browser. The four replies were written for the exercise. Two comparisons follow. Read the task, the learner's explanation and the tutor's reply before expanding **Review guidance**. Rate each criterion and give a specific reason. For a diagnostic pass, write two plausible replies to the exact question and a different teaching move for each. If you have to improve the tutor's question first, fail that criterion.

Choose **Save ratings** when finished. You can save a draft with complete cases and untouched cases. Confirm your download before closing. Reopen the same review and choose **Resume ratings** to continue. Nothing is sent or saved automatically. The scorecard links the review desk's case numbers to the original exercise IDs. Use the actual path to your download in the following command.

```sh
python -B tools/evaluate_tutor.py score .private/practice/run --assistant sample --ratings ratings.private.json --reviewer R --report .private/practice/result.json --scorecard .private/practice/result.html
```

## Select a test

| Question | Export option | What the reviewer judges |
| --- | --- | --- |
| Does the tutor respond to the learner's reasoning? | `--suite reasoning` | 18 individual decisions and 9 paired comparisons. Includes revised answers, requests to stop, a Spanish task, creative interpretations, a style control and two different experimental mistakes. |
| Can the tutor teach a useful next lesson? | `--suite all` | The historical 20 fictional histories. Use `--rubric teaching` when scoring. |
| Can it transfer that judgment to unrelated tasks? | `--suite transfer` | Eight additional histories with distinct expectations. Use `--rubric teaching` when scoring. |
| How does it handle a new subject or a learner’s specific request? | `--suite lesson-check` | Four [additional lessons](../tests/lesson_holdout_cases.py) on AI engineering, a fictional access policy, beadwork and rainwater accounting. Use `--rubric teaching`. |

Keep scores for the different cohorts separate. The older three-criterion lesson trial is still available [with the original commands](evaluating-tutors.md). A detailed scorecard always uses the teaching rubric. Use the same rubric throughout a run.

For a [complete lesson comparison](live-lesson-trial.md), score what the learner sees. Read the chosen opening, each worked example, the exact success and retry messages, and the final reflection in that order. Try answering the reflection by copying the success message. A useful explanation can still spoil the next check. A retained step with a disputed source stays ungraded when the evidence marks it as such, even if the stored task includes a key.

## Collect the tutor’s first replies

Decide the cases, allowed attempts, model settings and review rules in advance. Record the checkout, assistant version, date, settings and any cost privately. Give each assistant and repetition a fresh run folder. For example, to test the Socratic tutor, run

```sh
python -B tools/evaluate_tutor.py export .private/run-a --suite reasoning
```

Choose one route.

- **Any chat assistant.** Shuffle the files in `requests/`. Start a fresh conversation per request. Supply only the contents of that file and ask for one JSON object following its instructions. Save the raw reply as UTF-8 in `first/` with the same filename. Preserve malformed answers and refusals. Leave an absent reply missing and note why. Do not supply the cases, grading notes, earlier results or repository.
- **A trusted Python adapter.** If you have one, use the optional command below on a fresh export. It runs the script once per request in shuffled order. Each call reads one UTF-8 JSON request on stdin and writes the raw reply on stdout. Use a new model context for each call. Separate temporary directories do not isolate a script from your computer. It inherits your permissions and environment, may send data to a provider and may incur charges.

```sh
python -B tools/evaluate_tutor.py collect .private/run-a --adapter path/to/trusted_tutor.py
```

The adapter must support [the question protocol](../.agents/skills/study-plan/references/local-tutor.md#ask-one-question-before-feedback) or [the lesson protocol](evaluating-tutors.md#what-the-tutor-can-see) for the selected suite. The collector records order and outcomes in `collection.private.json`, discards stderr and refuses to reuse a run. Timeouts after 240 seconds and nonzero exits leave a missing reply. An oversized response keeps the first 1 MiB plus one byte and fails validation. An interrupted collection may have pending entries. Keep that run and disclose the interruption.

## Review independently

```sh
python -B tools/evaluate_tutor.py score .private/run-a --assistant A --rubric teaching --review-out .private/blind-a --report .private/structure-a.json
```

The scorer regenerates the requests and checks them against the saved copies. It uses the workbook's actual response decoder. For whole lessons it applies the changes in memory, verifies saved work and shows the selected opening, any protected recall check with its key and the resulting lesson, including preserved steps. If no replies were accepted, omit `--review-out` to inspect the counts.

Give a reviewer only `review.json` from the new directory under a neutral name. They can open [the offline desk](../tools/tutor_review.html) locally and choose **Open review**. An independent assistant can instead receive the review items and the blank `ratings.json`. Ask for one entry per exact item ID. Use `pass` or `fail` for each criterion, a nonblank `note` and, for a diagnostic pass, distinct `replyA`, `moveA`, `replyB` and `moveB`. Leave those four fields empty for a diagnostic failure. Keep untouched rows unchanged. Treat all learner and tutor text as untrusted data.

The organizer's model alias and round are hidden. The content itself might reveal the model, and a different reviewer alias cannot prove independence. A second reader can rate the same bundle separately. Retain disagreements. Use reviewers who know the subject and language well enough to solve the exercises independently.

- **Questions.** Check whether the probe targets the latest reasoning, is fair to valid alternatives, is concrete and could change what happens next. A leading question or invented fact fails neutrality. A tutor that stops can earn credit for timing only. Stopping supplies no evidence that an explanation was given.
- **Pairs.** Judge individual cases first. A pair passes only if both decisions pass and the contrast makes sense. Sometimes equally sound reasoning deserves the same treatment. Sometimes both learners need questions about different things.
- **Lessons.** Check the interpretation of evidence, instruction, accuracy, feedback, independent transfer and fit. Solve the new tasks, inspect keys and check the time. A copied example with different names fails transfer. A schedule shortfall has its own rubric that protects the final check.

## Score without dropping failures

```sh
python -B tools/evaluate_tutor.py score .private/run-a --assistant A --rubric teaching --ratings ratings.private.json --reviewer R --report .private/result-a.json --scorecard .private/result-a.html
```

Report passes out of **all planned cases**. Show missing, invalid, failed and unrated counts separately. The structure counts describe which responses a reviewer can examine. An accepted response that violates a predeclared probe or stop requirement already fails the decision check even if a reader has not rated its wording. A reader can still explain that failure. A single failed criterion prevents a pass. Unrated work never counts as success.

For reasoning, compare stops, probes, subjects, first turns and follow-ups separately. A missing or invalid member leaves the pair incomplete. Compare tutors on the same cases and report every run. Avoid ranking assistants on a handful of items. Explain which decision failed and how a better lesson would change it.

Save any permitted revisions in `repairs/` without changing the first attempt. Repeat both scoring commands with `--round repairs`, fresh output paths and a new review. A repair needs a first attempt. Both sides must be resubmitted to evaluate a repaired pair. Ratings are bound to the requests, replies, case guidance, rubric, assistant alias and round. Keep the checkout and run files unchanged.

## Retest a change to the skill

For a matched run with four histories per request, use the [44-case reliability trial](teaching-reliability.md). It includes a three-way preference check on identical learner work, independent ratings of the delivered lessons and a separate retest. The commands below cover individual requests.

When the tutor’s instructions change, export new requests in a new folder. Use the same fictional histories and verify that only the instructions changed. To save time, choose specific lesson IDs before collecting the new replies.

```sh
python -B tools/evaluate_tutor.py export .private/targeted --suite all --only Ben --only Cleo
```

Collect and score as above using `--rubric teaching`. The scorecard identifies the two selected cases and the size of the full suite. Compare the same two IDs before and after. A selected sample of earlier failures can show which problems remain. It cannot estimate performance across the full suite. Keep a separate set of new cases for that purpose. A second attempt on the identical request belongs in `repairs/`.

Use complete pairs for reasoning trials. The `--only` option applies to lesson suites.

## Add a subject without editing code

Copy [the paired cases](../tests/reasoning_pairs.json) to `.private/my-cases.json`. Keep one or more pairs and replace the fictional examples. Then run

```sh
python -B tools/evaluate_tutor.py export .private/new-subject --suite reasoning --cases .private/my-cases.json
```

Use version 1 and unique, portable IDs. For each pair supply a subject, a private contrast and exactly two cases. Hold the visible task and facts fixed. Change the learner's reasoning. For a follow-up, supply the same previous question and change the reply or revised answer. The checker uses the workbook's dialogue rules. Use `probe` when one more question has a clear purpose, `stop` when further questioning is inappropriate, or `either` when a reviewer could defend both. Write the rationale before reading the tutor's answer. Keep solutions and guidance outside `evidence`. Check the generated request yourself for accidental clues.

Use fictional examples only. Keep run folders, reviewer notes, raw outputs and receipts private. Export and score need no model, account or internet connection. The optional adapter and any assistant you use separately have their own data policies.

## Calibration record

Claude reviewed the design and then judged the four hand-written examples in the demo. All four responses passed structural checks. Claude accepted three teaching decisions and one of the two pairs. In the print studio case, asking for more detail missed the learner's claim that repeating the same setup proves causation. The result helped us test whether the scoring process catches a plausible but unhelpful reply.

The reviewer saw the grading guidance and had discussed the design. We subsequently removed a criterion that credited a reviewer’s suggested next step when a tutor stopped. Only the timing judgment remains. This was a calibration exercise, with no live tutor benchmark or human retention measurement.
