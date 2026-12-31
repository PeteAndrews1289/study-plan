# Does the next question require fresh work?

A learner studies a made-up rule, explains it correctly, then gets another question. Could they pass by copying the last decision? Does the preview tell them which fact to ignore? Does the rubric silently add a requirement? We tested those failures in 32 generated lessons.

## First replies

Codex and Gemini Neon High received identical batches. The first three reused the [12 matched returns](retention-trial.md). The fourth introduced [four new subjects](../tools/question_trial.py) with locally held grading criteria. Each course had five scheduled minutes remaining.

| Check | Codex | Gemini Neon High |
| --- | ---: | ---: |
| Accepted, reopened and preserved earlier attempts | 16/16 | 16/16 |
| Correct return outcome and credit for later practice | 16/16 | 16/16 |
| Suitable opening without a deciding cue | 14/16 | 11/16 |
| Whole lesson on earlier cases | 11/12 | 3/12 |
| Whole lesson on new cases | 2/4 | 1/4 |
| **Whole lesson across all cases** | **13/16** | **4/16** |

A separate AI reviewer received shuffled lessons without host names or unused openings. The whole-lesson judgment includes the opening, wording, accuracy, keyed exercise, feedback, reflection and time. We kept strict calls in the totals, including both Tova openings. The learner had already seen how to treat the last partial sheet immediately before being asked to apply that same step. That can be useful guided practice. It gives weak evidence of unaided recall.

A previous run on the original twelve gave [different scores](retention-trial.md). The first replies here did worse. A small sample, different generations, changed instructions and subjective grading prevent attributing the difference to any one change. The portable workflow kept the study history and picked the expected opening mode on both hosts. The teaching was inconsistent.

| Subject and learner | Codex | Gemini Neon High |
| --- | --- | --- |
| Map reading · Ash | Pass | Repeated two solved trips in a different setting |
| Map reading · Gil | Pass | Pass |
| AI evaluation · Bo | Pass | Named the denominator inputs before asking which ones count |
| AI evaluation · Han | Pass | Explained the denominator in the plan and previewed the later conclusion |
| English · Cal | Pass | Ambiguous coordination and an inaccurate grammar label |
| English · Jo | Pass | Recycled the same sentence templates and cued one verb |
| Fictional sharing rule · Eve | Pass | Joined two earlier cases with new names |
| Fictional sharing rule · Ira | Pass | Credited a method on a return where only the answer was visible |
| Recipe scaling · Kim | Inconsistent change in the number of guests | Pass |
| Recipe scaling · Dee | Pass | Reused the exact rate and supplied amount from the warm-up |
| Music theory · Fox | Pass | Pass |
| Music theory · Lee | Pass | Credited reasoning the learner had not shown on the return |
| Wildlife observations · Suri | Replayed a solved coverage decision after explaining it | Renamed the half-survey case |
| Festival scoring · Orin | Pass | Pass |
| Bookbinding · Tova | Immediately cued the rounding decision | Immediately cued the rounding decision |
| Stage lighting · Nico | Pass | Added a control that overrides a fixed rule |

## A second review by Gemini Neon

In a separate Antigravity session, Gemini Neon High received all 32 records with the host labels removed. It read the learner history, project excerpts and text captured from Chromium at 390 pixels wide. A script skipped the optional warm-up, tried an incorrect input, requested a hint, entered an accepted key and opened the reflection. The review also included the hidden rubric. The script checked reload, export, earlier attempts and scheduled minutes. No person was timed.

Neon independently solved the main tasks and judged all 32 primary keys correct. It still found serious problems. Some automatic retry messages dictated more of the calculation than the requested hint. Some plans promised to confirm recall in a skippable warm-up. Eight Codex reflections provided criteria without a concrete outcome to compare against. One prompt required a comma and space even though grammar was the learning goal. The reviewers disagreed about some teaching judgments. For instance, Neon praised the variety of the changed lighting cue while the blind scoring penalized changing a fixed control rule.

## What changed

- New tutor proposals can be refused for exact copies of previously solved checks, reordered choices and repetition of the selected opening in the assessed work. Deliberate retrieval, preserved tasks and materially different stimuli have their own rules. Exact comparison cannot recognize every paraphrase.
- The author sees a warning when a substantial answer phrase reappears in the preview, linked teaching or hint, or when an optional hint just repeats the retry. A language lesson may deliberately teach the target phrase first. The warning leaves that judgment to the author.
- The revised guidance keeps the important decision in the assessed step, separates automatic retry feedback from optional help and asks for the result and explanation in a determinate reflection rubric. The workbook describes optional retry openings as ungraded practice.
- Authors are asked to allow harmless input variants. New submissions on numeric checks can use a mathematical minus. Historical answers keep their original interpretation. Formatting still matters on exact checks or when it is part of the skill.

## What happened on the second try

We sent both tutors the same two batches again after the changes. We chose the first and the new-subject batch because they exposed several problems. Those four new subjects were now familiar to the team. We scored fresh replies separately, using the same blind reviewer and criteria. Neither tutor received the answers, the previous draft or a request to repair a particular case.

| Check on the same eight histories | Codex | Gemini Neon High |
| --- | ---: | ---: |
| First whole lessons | 6/8 | 1/8 |
| Revised opening | 5/8 | 7/8 |
| Revised whole lessons | 5/8 | 5/8 |
| Reflection includes an outcome | 8/8 | 8/8 |
| Promises an automatic test in optional practice | 0/8 | 0/8 |

Both tutors again handled all eight return decisions correctly. We reloaded each lesson at phone width and checked the saved history. We tried a wrong answer, used the available help and submitted the key. One lesson used choice feedback instead of a hint. One contained two short answers. We checked both.

- **Both passed on Bo, Cal, Dee, Orin and Nico.** For Bo, the tutors left the learner to decide which records counted in the denominator. In Nico’s lighting problem, both changed the sequence while respecting the original controls.
- **Both missed on Ash, Tova and Suri.** For Ash, Codex repeated a direction from feedback and Neon asked for two reversals the learner had already seen. For Tova, both explained exactly what to do with a partial sheet just before asking for that operation. For Suri, Codex replayed the opening decision. Neon repeated the incomplete-survey decision in the main task, then treated coverage of a pond as a complete census without saying every animal had been counted.

The revised self-checks were easier to verify. The remaining failures matter even where the key is correct. No overall gain for Codex is established. Neon improved on this selection, but a repeat on known cases cannot tell us how the next subject will go.

## Where to pause

Try a [private pilot with one tutor](personal-review.md) for five to seven days. A useful check for Suri would ask what could still be true after an incomplete search and what extra observation would settle it. If the learner can only repeat the word “unknown,” we have learned very little. Ask for the deciding evidence on a different case after a real delay. Keep the [release decisions](release-readiness.md) open.

## Repeat the exercise

We used Codex CLI (`gpt-6.3-astra`, high effort) and Antigravity (`gemini-4-neon-high`) in fresh sessions. The blind scoring used a separate Codex reviewer. Neon’s longer assessment was independent of the score table and covered the original drafts. Both assessments are model judgments.

At `d23e1f6`, export batches 1, 2 and 3 from the retention trial and batch 1 from the question trial. At `05ab1ba`, repeat batch 1 from each. We verified the six input texts against these Git revisions and replayed all 48 replies locally. No model output is guaranteed to repeat.

```sh
python -X utf8 -B tools/retention_trial.py 1
python -X utf8 -B tools/question_trial.py 1
```

Send each output separately to both tutors. Save the first unedited responses separately. Use the corresponding command below to decode a response and inspect what the learner receives. Keep rejected replies in the denominator.

```sh
python -X utf8 -B tools/retention_trial.py 1 --reply reply.json --details
python -X utf8 -B tools/question_trial.py 1 --reply reply.json --details
```

For a blind review, shuffle the records, remove host labels and hide unused opening alternatives. Solve the questions before consulting the key. Read the title, plan and feedback in order. Score the return, opening and whole lesson separately. Withhold a whole-lesson pass for a failed opening, copied decision, giveaway, unsupported claim, incorrect explanation, missing condition or unusable key. Report borderline calls and keep the unedited first scores.
