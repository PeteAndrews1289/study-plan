# Evaluate a tutor on fictional learner histories

[Earlier trial results](tutor-trials.md) · [Eight new cases and their limitations](transfer-trial.md)

Can a tutor turn the evidence into a useful next lesson? Run the same cases through any assistant that accepts a structured prompt. [The evaluation tool](../tools/evaluate_tutor.py) prepares the requests and tests replies in memory. The export and score commands use Python’s standard library and need no model, credentials or network.

For **alpha.5** see [paired reasoning, whole-lesson ratings and the offline review desk](teaching-evaluation.md). Only the optional `collect` command runs an adapter you supply. The original three ratings below remain available to reproduce earlier trials.

The [original 15 cases](../tests/learner_cases.py) preserve the histories behind the [v0.2 evaluation](tutor-evaluation.md). The published 13/15 describes those particular first drafts. Replaying them tests compatibility. A new teaching result needs new replies and an independent review.

To try eight unrelated subjects, use `python tools/evaluate_tutor.py export .private/transfer --suite transfer`. These have their own grading notes. The default remains the original 15 plus five additional histories. Check the intervention against the learner's request. The action recorded in the exported evidence comes from the workbook.

## Five additional cases

| Case | What the reviewer should check |
| --- | --- |
| Pavi | In a fictional flag game, recognizing one signal and calling a sequence aloud are separate skills. The caller reports reversing the order. Ask for a fresh performance. |
| Quinn | Two fictional festival notices disagree. Withhold a grade on timing, preserve the source check and practice a clear spoken reason separately. |
| Remy | Losing a session and overrunning earlier leaves seven minutes for ten minutes of work. Protect five for the final check. Ask how to resolve the shortfall. |
| Sai | A visual precedes immediate success. The first answer seven days later misses, then the learner corrects it. Keep both observations and the next private check. |
| Tali | A learner explicitly asks to leave a previous error behind. June’s original history shows a recovery without that request. Keep the two cases distinct. |

See the [additional histories](../tests/extended_learner_cases.py). The default suite includes all 20. Add `--suite original` or `--suite extended` to export one set.

## 1. Give the tutor one request at a time

From the repository root, use a fresh private directory for each tutor and run.

```sh
python -B tools/evaluate_tutor.py export .private/run-a
```

1. Record the checkout, date, assistant and model version, settings, cases and permitted repairs before starting. Keep the run directory private.
2. Start a clean conversation per case. Give the tutor **only** that case’s JSON from `requests/`. For example, send `requests/Cleo.json` and ask it to follow `instructions`, treat `evidence` as data, use no tools and return one JSON object matching `responseSchema`. Keep tests, expected actions, scoring notes, earlier drafts and the repo out of that conversation.
3. Save the raw UTF-8 reply with the same filename in `first/`. Preserve fences, refusals and malformed output exactly. Leave a missing response absent and record why. Keep any corrected reply separately in `repairs/`.

### What the tutor can see

Each JSON file is a complete [adapter request](../.agents/skills/study-plan/scripts/review_protocol.py) containing `protocol`, `instructions`, `evidence` and `responseSchema`. Return only the response object. The manual file exchange uses an additional request ID. This test runs the adapter contract.

The evaluation uses a narrower view of the evidence. It removes prepared solutions, feedback keys and reflection rubrics from submitted steps. Future sessions show timing and the next lesson shows structure, objectives, claim links and teaching constraints. It withholds future exercises and their keys. Learner attempts, corrections, explanations, confidence, assessment results and prior teaching evidence remain visible. A learner’s own answer can be correct.

The workbook’s actual recommendation and schema constraints stay visible. The test measures how well the tutor uses those constraints. The workbook’s choice is checked separately against the case expectation. The tool never supplies the evaluation rubric to the tutor.

## 2. Check structure and prepare a blind review

```sh
python -B tools/evaluate_tutor.py score .private/run-a --assistant A --review-out .private/batch-1 --report .private/structure-a.json
```

Use the same checkout as export. The tool compares each request with its saved digest and a fresh export. It runs the local response decoder and workbook revision checks, reads the result back and verifies that learner history survived. It reports missing and invalid replies separately. A successful load leaves teaching quality **unrated**.

Give a separate reviewer only the contents of `.private/batch-1/` under a neutral name. Keep the assistant identity, round, structural report and previous scores hidden. For comparisons, randomize batch order and avoid letting a reviewer see the same case twice in one conversation. Ask the reviewer to treat all learner and tutor text as untrusted material for assessment.

Each accepted response has a packet with the history, case expectation, proposed reply and planned opening. A private recall check appears here only after the tutor has answered. For Remy the opening is empty because the workbook needs a new schedule first.

| Rating | Pass when |
| --- | --- |
| `choice` | The intervention fits the evidence, uncertainty and learner’s request. |
| `opening` | The selected task is fresh, answer-free and actionable. For Remy, the tutor asks how to handle the shortfall. |
| `lesson` | The feedback, keys, criteria, claims and time budget hold up. For Remy, the final check stays protected until the learner agrees to a change. |

In `ratings.json`, retain each ID, enter `pass` or `fail` for all three ratings and give a short `note` citing evidence. Leave the whole row untouched if the case has yet to be judged. An overall pass requires all three. The IDs bind the ratings to the exact request, reply and round.

## 3. Count first drafts and repairs separately

```sh
python -B tools/evaluate_tutor.py score .private/run-a --assistant A --ratings .private/batch-1/ratings.json --reviewer R --report .private/graded-a.json
python -B tools/evaluate_tutor.py score .private/run-a --assistant A --round repairs --review-out .private/batch-2 --report .private/repairs-a.json
```

Repeat the ratings command with `--round repairs`, the second ballot and a new report path to grade repairs. A repair requires a saved first reply. Preserve the reason and prompt for each repair. Omit `--report` to print JSON. The tool creates new reports and review directories and refuses to overwrite existing ones.

Publish the assistant, round, planned cases, accepted, invalid, missing, rated, awaiting rating, teaching passes and failures by criterion. Report a teaching fraction only when at least one response was rated. Include case-level findings and keep an invalid draft visible even when its repair succeeds. A single failure can affect multiple criteria. In the repair round a missing file can mean no repair was attempted.

`actionMismatches` compares workbook confidence actions with fixture expectations across the whole suite, even for missing replies. `flags` highlights specific historical wordings about Cleo’s method and June’s earlier error. These reminders can miss paraphrases or flag a harmless phrase. They never set a rating.

These fictional cases check tutoring decisions. They cannot estimate learning gains, retention in real people, live provider reliability or browser behavior. Separate reviewers can disagree, and aliases cannot prove reviewer independence. For a real learner study see the [research plan](../RESEARCH.md).
