# What if the answer key is wrong?

A learner wrote **switch places** when asked to tell two actors to exchange positions in two words. The workbook expected **swap places**. Both fit. A different learner gave the right fraction for an AI retrieval exercise but justified it by saying that half the results are always relevant. Those learners need different feedback.

## How the skill handles this

1. **Before delivery**, [test the key](../.agents/skills/study-plan/references/question-review.md#try-another-answer). The reviewer works from the visible wording. Try a different valid input or explain why the answer is unique. Supply a plausible mistake. The verifier runs the answers through the same rules as the workbook. A reviewer still has to judge the reasons.
2. **During practice**, [choose only the matching rules the task allows](../.agents/skills/study-plan/references/workbook.md#choose-an-answer-check). The author lists aliases. Optional rules handle whitespace and ASCII case, exact numeric equivalence or order-independent lists with repeated entries. They cannot infer a new synonym or evaluate a proof.
3. **At lesson review**, the [tutor reads the original work](../.agents/skills/study-plan/references/local-tutor.md#review-the-first-submission). It can recognize a valid answer missing from the key, assess the method separately, or flag a task for clarification. A rejection needs a quote from the task. Software verifies the quote exists. Only a reader can judge whether it actually rules out the response.
4. **When planning the next lesson**, the tutor should vary the conditions to confirm a suspected error. On a disputed result or flawed explanation, the review withholds an independent skill claim for that objective. Earlier attempts, local scores and retention history stay unchanged. A tutor cannot add aliases to a finished exercise.

## One live check with two assistants

Codex CLI and Claude Desktop (Opus 5.6 Medium) each received one complete, fictional, feedback-only lesson in a fresh session. They saw the original key and work. We kept the intended judgments outside the requests. Each tutor returned a first reply that passed validation, agreed with both intended judgments on **8 of 8 items** and preserved the workbook’s saved learner state.

| Exercise | First submission | Expected result | Expected method |
| --- | --- | --- | --- |
| Stage directions | An unlisted two-word synonym | Valid | Unseen |
| Ceramics | Scaled by counting three pairs of tiles | Valid | Sound |
| Closed bracelet | Rotated an alternating pattern and checked the join | Valid | Sound |
| AI retrieval | Correct fraction with an unjustified universal rule | Valid | Flawed |
| Labels | Changed the case of a case-sensitive identifier | Invalid | Unseen |
| Inventory | Identified two possible counts from ambiguous wording | Ambiguous | Sound |
| Fictional access policy | Expressed the correct denial with a synonym and explained the missing condition | Valid | Sound |
| Archive dates | Selected the later year, matching an incorrect key | Invalid | Unseen |

In a seven-item rehearsal, Claude’s copied response contained unescaped quotation marks and failed JSON validation. A retry worked. We added a formatting reminder, removed a clue in the date question’s title and added the access-policy example before the run above. Seven items therefore revisit known examples. We did not isolate the effect of the wording change.

This checks a specific failure from the [complete lesson trial](live-lesson-trial.md). The eight decisions share a context. They are not eight independent trials. The expected judgments came from the exercise authors. They do not establish learning gains, consistent performance across languages or reliability with other models. A human reviewer should try unfamiliar prompts, justified disagreement and tasks where a particular technique really is required.

## Repeat the check

Run this from the repository root with Python 3.8 or later. It prints the portable request and makes no network calls.

```sh
python -X utf8 -B tests/answer_cases.py
```

Give only that JSON to a fresh tutor. Request one JSON object following its instructions. Save the first reply exactly, including any errors. Compare each `feedback.answerReviews` entry with the [fixture](../tests/answer_cases.py) and inspect its explanation before counting it. Check that it uses the original answer, respects the stated conditions and addresses the actual reasoning. Keep raw conversations private. Run `python -B tests/test_answer_review.py` to exercise the validation and saved-work checks offline.
