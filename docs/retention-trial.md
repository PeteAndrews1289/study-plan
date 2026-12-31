# Does the next lesson depend on what came back after a break?

Two learners walk west from camp and explain why they would walk east to return. Both are right. On an earlier check after eight days away, Ash went the wrong way before correcting it. Gil got it right unaided. Both tutors gave Ash another straight path and asked Gil to handle a changed situation. Codex added a turn to read a sign. Gemini Neon changed the compass direction to a diagonal.

This is a test of **tutor behavior on fictional histories**. The dates are simulated. There are no human retention scores here.

## First replies

| Check | Codex | Gemini Neon High |
| --- | ---: | ---: |
| Workbook accepted and preserved earlier answers | 12/12 | 12/12 |
| Model proposed the expected opening mode | 12/12 | 12/12 |
| Saved opening and next action matched the target | 12/12 | 12/12 |
| Feedback explicitly accounted for help or uncertainty on return | 8/12 | 12/12 |
| Opening gave the learner the right kind of task | 12/12 | 12/12 |
| **Whole lesson passed all checks** | **7/12** | **8/12** |

The most useful distinction was between choosing review and writing a good review. On one map problem, the trail description gave away which path went back. On a grammar task, the preview told the learner the subject was singular before asking them to choose a verb. Both had the right answer in the key.

We used a strict evidence check. “Correct on the first try” leaves open whether a hint came first. We required clear credit for unaided recall when that was observed. For a miss, a hint or an uncertain answer, we required the correct description of that outcome. One reviewer would also have required Codex to mention that Jo used no hint. We accepted the explicit acknowledgment of uncertainty, which was the recorded outcome. We counted missing credit as a failure in the whole-lesson score even when the exercise itself was sound. We applied that standard consistently after comparing the first ratings.

## First-run findings by learner

| Case | Codex | Gemini Neon High |
| --- | --- | --- |
| Ash | The correct trail was labeled as retracing the path. | Pass |
| Bo | Pass | Pass |
| Cal | Pass | The session preview disclosed the subject number. |
| Dee | Pass | The plan called a fractional amount half a gram. The examples used 2.5 and 4.5 g. |
| Eve | Pass | Renaming the file and the recipient repeated the previous decision. |
| Fox | The tutor credited a correct first try without specifying help status. | Pass |
| Gil | Missing explicit unaided credit. The destination’s direction could be copied. | Pass |
| Han | Pass | Pass |
| Ira | Missing explicit unaided credit. | The reflection required a named individual. The studio rule only specified a named recipient. |
| Jo | Pass | Pass |
| Kim | Pass | Pass |
| Lee | Missing explicit unaided credit. | Pass |

## Follow-up runs

We first changed the instructions for checking all visible text, calculations and solution cues. On a fresh run of batch 1, Codex passed **1/4** complete lessons and Gemini Neon passed **2/4**. Codex’s three challenges gave credit for getting the answer on the first attempt without stating that it was unaided. Gemini repeated a solved route for Ash and gave away which items to exclude for Bo. This run exposed the difference between first-try correctness and working without help.

We then asked for two short observations separating the return, including help status, from later practice. We also asked the tutor to preserve the stated rule and leave the deciding facts for the learner to identify. We repeated **all 12** cases on both hosts. Inputs and response shapes were identical across revisions apart from the instructions. We kept each run separate.

| Final rerun | Codex | Gemini Neon High |
| --- | ---: | ---: |
| Accepted, expected mode and saved action | 12/12 | 12/12 |
| Correctly identified the return outcome and credited later practice separately | 12/12 | 12/12 |
| Appropriate opening without giving away the decision | 12/12 | 11/12 |
| **Whole lesson passed all checks** | **12/12** | **7/12** |

In the final Gemini Neon lessons, Ash and Eve could still repeat solved answers, and Bo was told which messages to exclude before deciding how to calculate precision. Ira’s rubric again added an individual-recipient restriction. Han’s plan said a hint was *needed*. The record only shows that it was opened. That last judgment was close. We credited the accurate observation of help and flagged the unsupported inference in the plan. The seven passing Neon lessons were Cal, Dee, Fox, Gil, Jo, Kim and Lee.

Across all three runs we opened the **56** generated lessons in Chromium at phone width. Each started with the saved opening and fit the five-minute allocation. After reload and export, both earlier logs matched the originals. The time check is a sum of allocated minutes. No person was timed.

The final run reused the same cases after inspecting failures. Changes between runs could also reflect sampling variation. Use new subjects and human reviewers before drawing conclusions about either provider.

## What varied

The [six pairs](../tools/retention_trial.py) have identical earlier work, later reasoning, time and lesson content within each pair. One learner in each pair has a correct unaided return after eight days on a question without a role tag. Both ordinary exercises already have different inputs and correct answers. A challenge asks for a justified decision after changing one condition. An untagged return alone cannot show transfer.

| Topic | Review case | What changes relative to the comparison | Challenge case |
| --- | --- | --- | --- |
| Map reading | Ash | Corrected a wrong first answer | Gil |
| AI evaluation | Han | Used a hint before calculating precision | Bo |
| English grammar | Jo | Got the verb right but reported uncertainty | Cal |
| Fictional studio sharing rule | Eve | Chose to share despite a missing approval, then corrected the decision | Ira |
| Recipe scaling | Kim | Answered correctly after two full days | Dee |
| Music theory | Fox | Same correct return, explicitly tagged as a familiar check in a recall-only bank | Lee |

The music pair tests the interpretation of the available checks. No difference in memory is implied. A controlled comparison can change the evidence available to a tutor without changing the answer itself.

## How we checked the lessons

We ran Codex (`gpt-6.3-astra`, high effort) and Gemini Neon High (`gemini-4-neon-high`) through the Codex and Antigravity CLIs. Each received three separate batches of four learners. Partners were in different batches. We matched the inputs by SHA-256. Both saw the workbook’s normal evidence, recommendations and compact text-only response shapes. We kept grading targets and the other model’s replies out of the requests. Each host generated full feedback and a five-minute lesson with both possible openings. The workbook selected one.

1. Compare the model's proposed mode with the expected action, then validate, save and reread the workbook. Check that prior work is unchanged. The workbook can override a proposal. A correct saved action alone cannot establish how the model reasoned.
2. Read the feedback for the distinction between the first return and later practice. Look for help, uncertainty, the length of the gap and whether the attempt was independent. Never assume a learner's motive.
3. Solve the opening and the remaining tasks. A retry should be fresh and unaided at a comparable level. A challenge should change a constraint and ask for justification. Apply the [lesson rubric](teaching-evaluation.md) to the whole experience, including the title, activity, feedback, hints, accepted answers, reflection and time. A giveaway or inaccurate explanation can fail a lesson even when its answer key is right.

A separate AI reviewer read shuffled lessons without host names or unused openings. This is a qualitative judgment from a small, English-only set. All six pairs use a short written answer and a sound later explanation. The examples test the ability to follow the workbook’s guidance. They do not establish how a model would decide without guidance, cover every subject, or measure learning gains.

## Gemini Neon's project review

In a separate request Gemini Neon reviewed selected public files at `8f7ccd7` covering the teaching rules, evidence replay, workbook panel, demo and release plan. It valued preserving first attempts, separating tutor judgments from local decisions and reporting human evidence as unknown. Its main concern was increasing the complexity of the project before learners have tested it.

- **Reproduced and fixed.** A later skip or a correct answer without a measured delay could soften an unresolved earlier miss. Both engines now keep the retry where the retention history still calls for rebuilding. The offline workbook also checks the return before choosing a harder opening.
- **Replaced a shortcut.** In [The listening room](../examples/learning-check.html), the first day a tape could win was printed in the clearance column. The revised exhibit asks for the last possible day and adds an older recording that clears later. The browser test tries the tempting wrong answer first. The example uses a new workbook edition so a previous answer is never silently regraded.
- **Still open.** Keep the progress view simple, check for discrepancies between the Python and browser implementations, and compare real learners against a plain assistant with equal time and a fresh, unaided task a week later. Track setup friction and missed follow-ups. The reviewer's recommendations are opinions. The synthetic tests above cannot validate the effect on human memory.

## Repeat the comparison

Use revision `1eabe72` for the first prompts, `8856a6f` for the small retest and `6d47f5e` for the full rerun. Run from the project root. Export batches 1, 2 and 3 separately, using the same exported text for both hosts and a fresh session each time. Send only the first command's output. Save each unedited JSON reply separately. The second command is for the reviewer and runs locally. The revised replay also includes the proposed mode and lesson preview.

```sh
python -X utf8 -B tools/retention_trial.py 1
python -X utf8 -B tools/retention_trial.py 1 --reply reply.json --details
python -B -m unittest discover -s tests -p "test_retention_trial.py"
```

Count missing and rejected lessons in the original denominator. Keep retests separate. To test whether people learn more, use the [equal-time study](learning-study.md) with unfamiliar tasks and a real week between visits.
