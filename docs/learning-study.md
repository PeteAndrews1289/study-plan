# Can learners do more on their own in the same time?

**Protocol and fictional rehearsal. No participant findings yet.** The [first-use pilot](learner-pilot.md) checks whether people can start a lesson. This [equal-time comparison](../RESEARCH.md#how-to-test-the-promise) needs different tasks, new permission and a scorer who cannot see the teaching condition.

Each person studies two comparable skills with the same model, once with Study Plan and once with an ordinary assistant. Both get the same time limit. The primary result is the difference in scores on fresh, unaided tasks for people with two eligible attempts. A second check a week later measures performance on new examples.

[Facilitator script and consent questions](study-session.md)

## Try two lesson designs

For a small formative pilot, recruit four to six consenting beginners. Keep this separate from the assistant comparison below. Choose two similarly difficult skills with the same sort of evidence. Check starting knowledge and use the same tutor, time budget and permitted aids throughout. Alternate which skill gets the revised teaching and which lesson comes first. Keep private records outside the repository.

1. Prepare an original lesson and a revised lesson for each skill. Set the criteria before teaching. Decide what a credible mistake would look like and which other answers would be equally valid.
2. Give each person one original and one revised lesson, on different skills. After each, ask for an unaided attempt with familiar structure and a fresh task that requires applying the idea. Reserve enough time for both.
3. Return after 3–7 days if possible with unseen tasks. Record the actual gap since the last practice, time used, help, where the learner got stuck and any missing opportunity. Use retrieval for memory goals and observed work for performance goals.
4. Have a reviewer who cannot see the lesson version score the first responses. For application, compare delayed success on the changed case first. Review the reasoning separately from the answer. Look closely at anyone who passed the familiar check but missed the changed case.

| Anonymous ID | Skill and version | Check and actual gap | First response or work | Evidence and help used | Time | Confusion to address |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

Keep the version column away from the scorer. Use the results to choose the next revision. A missing return is unknown. A small pilot cannot establish general effectiveness. The study tool below uses its own protocol and reporting requirements.

## Rehearse in a few minutes

Run these commands from the repository root with Python 3.8+. Use a new, private folder outside the checkout. The [local tool](../tools/learning_study.py) uses the standard library. It makes no network calls.

```sh
python tools/learning_study.py init ../practice-study --demo
python tools/learning_study.py blind ../practice-study ../practice-study/scores.private.json
```

In `scores.private.json`, replace each `"points": null` with the score. For this **fictional** fixture only, the “9 km in 3” responses get 1 point because the second speed is faster. The other responses earn 2. Leave everything else in place.

```sh
python tools/learning_study.py report ../practice-study ../practice-study/scores.private.json --scope internal
```

Four invented participants fill the four possible orders. One assisted check and one overrun leave two immediate pairs. A missed check and the earlier overrun leave two week pairs. In this rehearsal both planners score 2 immediately and 1.5 a week later among those pairs. Only one person has eligible results in all four slots. Subtracting the two group means would mix different people. A rehearsal cannot enroll people or produce a public report.

## Prepare the real comparison

```sh
python tools/learning_study.py init ../comparison
```

Edit `protocol.private.json` **before** enrollment. Use one folder per subject, model and build. Record the precise model, settings and tools in `model` and the Study Plan commit in `build`. Keep the seed and fictional flag unchanged.

- Write the same learner instruction for both planners. Insert only the assigned goal. Give each a fresh chat with identical source material, memory settings, accommodations and allowed tools. Enable the skill in the Study Plan condition only. Keep the independent checks and rubric out of both chats.
- Replace the example tasks with two matched goals that have comparable prerequisites and difficulty. Check for transfer between the lessons. The rehearsal uses two unit-rate problems to make scoring quick. In a real study, the first could teach the second. Have a subject reviewer try both tasks before recruiting.
- Write four different prompts in advance, one immediate and one week check per goal. List one concrete criterion per point in a shared rubric. Agree in advance on acceptable answers and how to handle ambiguity. Use a new folder if the protocol changes after enrollment.
- Reserve the same minutes per task. Set `immediateMinutes` for the complete first session, `checkMinutes` for the independent check within it, and `weekMinutes` for the later check. Adjust the instruction to match the time available for teaching. For example, allow 15 minutes of teaching and 5 minutes for the immediate check, then 5 minutes a week later. One person would need 50 minutes plus consent and scheduling. Keep the instruction and limits consistent. Set a stop time for each part.
- Decide the number of participants, stopping rule and analysis before looking at scores. Four consecutive enrollments cover all combinations of starting task and starting planner in shuffled order. Each person then switches both. An unfinished block, withdrawals or missing results can unbalance the comparison. Record that limitation.

Before enrolling, run `python tools/learning_study.py validate ../comparison`. Teaching, the independent check and the week check each take 1 to 1,440 whole minutes. The first session is the sum of its two parts. If an older study exceeds these limits, keep its protocol unchanged. You can still use `blind` and `report` with its original times.

## Ask separately before collecting anything

Explain the tasks, time, tutor provider, scorer access, storage location, deletion date and withdrawal process first. Use only a provider and storage method the person accepts. Make it easy to stop. The tool records a facilitator’s confirmation. It cannot obtain or independently verify consent.

> May I record your time, help used and edited answers for this comparison and let a separate scorer read those answers without your name or the tutor’s identity? You can skip any task or stop at any time.

> May I include your measurements in public group summaries? You can take part even if you decline this.

If the first answer is no, stop without creating a record. After agreement, run once per person. Use `new`, `some` or `experienced` for a broad starting level, determined the same way for everyone before teaching.

```sh
python tools/learning_study.py enroll ../comparison --consented --baseline new
```

The command prints the assigned filename. Give the person its number privately so they can withdraw. Each assignment also creates an empty `slot-000001.reserved` file with the corresponding number. Keep these markers in place until the study ends. They prevent issuing a withdrawn participant’s number to someone else. Never rename or duplicate session files. Each record belongs to its assigned number.

Change `publishAggregate` to `true` only with separate permission. To revoke public use, restore `false` and rebuild the summary. If participation is withdrawn, remove that person's `session-*.private.json` file, retire existing scorer sheets and draft reports, have the scorer delete copies and rebuild from remaining records. Keep the empty number marker. Do this before publication and explain any limits on withdrawing published summaries in advance.

Keep these files in a restricted local folder, outside version control, cloud sync and public sites. Keep scheduling details separate. Never enter names, contact information, raw chats, workbook exports, recordings or screenshots. Delete study files on the agreed date.

## Time a session offline

Open the downloaded [session timer](../tools/study_timer.html) in a browser. Use **First session** for each assigned lesson. Set teaching minutes to `immediateMinutes` minus `checkMinutes` and reserve `checkMinutes` for the fresh task. Start with setup, mark the first submitted practice attempt and count practice hints. Watch for the reminder in the final 15 seconds of each part. Click **Start independent check** as you give the fresh task, before the teaching allowance expires. Any extra time still counts. If teaching ends without a check, choose **End without check**. Use **Week check** separately with `weekMinutes` at follow-up.

The clock keeps running across tab switches and past each limit. Stop each part yourself. It rounds each part up to whole seconds and adds them for `seconds`. A short lesson never extends the check. Copy the displayed fields into the corresponding private record, add the remaining observations separately, then clear the timer. Nothing is saved or sent. Reloading or closing loses the readings. If the device clock changes, verify times independently. **Print blank sheet** gives you a paper alternative without any live observations.

## Record both sessions in the assigned order

Follow the two `sessions` in that person's file. Change observation fields only. Time from setup through submission, including reading, waiting for the model, hints, retries, breaks and feedback. Stop teaching at the reserved check time. Present the check separately without the assistant, notes or answer key. Withhold feedback on both checks until the follow-up ends.

| Field | What to record |
| --- | --- |
| `sameSetup` | `true` if the assigned model, planner and protocol were used, `false` for a deviation. Leave null for a missing lesson. |
| `seconds` | Positive elapsed seconds for the entire session, including the immediate check. The week check has its own elapsed seconds. Keep actual overruns. |
| `teachingSeconds` | Total setup and instruction time, including practice and feedback, until the separate check begins. Subtract this from `seconds` to get check time. For an interrupted session with no check, use the whole elapsed time. |
| `firstAttemptSeconds` | Elapsed time to the first submitted practice attempt, or null if none. |
| `hints` | Number of practice hints, including zero. A practice hint can coexist with a later unaided check. |
| `errorsAfterFeedback` | Number of errors on a practice retry after feedback. Use null if no such attempt was observed. |
| `resumed` | After a missed session, did the learner resume? Use null when unobserved or inapplicable. |
| `answer` and `helped` | Enter a redacted response to the **check**, and `true` for any check help or `false` for none. Leave both null for an unfinished check. Never replace a wrong answer with missing data. |
| `gapHours` and `practiced` | At follow-up, record elapsed hours since that lesson ended, rounded to the nearest hour. Mark intervening practice true, false or null if unknown. |

Spare time cannot move between teaching and the check. Reports show `teachingOver` and `checkOver` alongside the overall overrun count. Either stage exceeding its cap excludes that session from both paired comparisons. The time fields come from facilitator observation.

Leave **all fields of a missing check session** null, including the timer. A timed session without a submitted check counts as incomplete. If help is uncertain, mark the check assisted. The tool supports redacted text that a scorer can assess directly. A self-report of a performance cannot establish that the learner performed it correctly.

Each prompt, rubric item and redacted answer can contain up to 5,000 Unicode code points. The limit excludes leading and trailing whitespace. The scoring desk preserves the entire text, including those spaces, when saving a draft or returning scores.

## Check the records after each entry

Run `python tools/learning_study.py validate ../comparison` to read the protocol and session files without changing them or creating a scoring sheet. A mistyped observation identifies the numbered file, assignment and phase. Check the original notes before correcting a value. The command checks the record format and consistency. Only the facilitator can verify consent and what happened.

## Score once the follow-up window closes

```sh
python tools/learning_study.py blind ../comparison ../comparison/scores.private.json
```

Review every prompt, rubric and answer for identifying details, teaching cues and names of planners. Correct the private source and create a new sheet if needed. Give only the scorer file to the agreed independent scorer through a private channel. It contains shuffled, coded, unaided responses, prompts and the rubric. It omits order, planner, timing and participant numbers. Writing style can still give clues. Record suspected loss of blinding.

Ask the scorer to replace every `points` with the number of criteria met, an integer from zero to the rubric length, or `"skip"` for genuinely unscorable evidence. Preserve row order and all other fields. Keep the original. Use the returned filename below. Changed responses, missing rows and stale assignments require a new sheet. Never send the study folder or the protocol seed.

**Score in a browser.** Open [the scoring desk](../tools/score_sheet.html) from the downloaded project in a local browser. Choose **Open scoring sheet** and select the organizer’s redacted `.private.json`. Award one point per criterion met. Zero means none were met. Use **Skip** only if you cannot judge the response.

Edits stay in the tab until you download a copy. **Save draft** lets you reopen that copy at the first undecided response. Once every response has a decision, use **Save completed sheet**. Check the download before closing. Return only the completed file through the agreed private channel. Keep copies outside the repository and follow the agreed deletion schedule. The organizer should pass the returned filename to `report`, which checks the original codes, content and order.

```sh
python tools/learning_study.py report ../comparison ../comparison/scored.private.json --scope internal
python tools/learning_study.py report ../comparison ../comparison/scored.private.json --scope public
```

## Interpret the results

- **Immediate.** Read `immediate.paired.studyMinusPlain` first. A negative value favors the ordinary assistant, zero is a tie. Both checks must be unaided, scored, within the same cap and under the prescribed setup. The denominator counts people with both eligible checks. Report missing, assisted, skipped, late and unfinished results too.
- **Week.** Aim for 168 hours. This protocol includes follow-ups from 144 through 192 hours with no intervening practice, within the follow-up cap and following an on-budget lesson. An assisted immediate check can precede a valid unaided week check. The internal `weekMinusImmediate` uses only people eligible in both conditions at both times.
- **Timing.** The internal immediate report averages `minutes` and `teachingMinutes` over all timed sessions. For `checkMinutes`, `n` counts only sessions with recorded check time (`seconds > teachingSeconds`), including unfinished checks. **End without check** counts toward `incomplete` and retains the full session time.
- **Coverage.** Counts refer to all included people per planner. Reasons can overlap. Means have their own `n` and omit unavailable measurements. `allUnaidedPoints` includes scored unaided checks even after an overrun. `eligiblePoints` applies the time and protocol rules before pairing. Inspect both privately to see who the comparison drops. Review each subject separately. Private baseline comparisons appear only when every represented level has at least five eligible pairs.
- **Privacy.** The internal report includes everyone who agreed to the study. A public draft requires at least five people with current, separate publication permission. It contains only the total participant count, limits, maximum points and eligible paired results. Counts of specific exclusions, hints and minutes stay private. Subtracting two averages or combining counts could otherwise disclose one person’s check time or reason for missing a task.
- **Small groups.** A paired count and its means are withheld when one to four participants would fall inside or outside the comparison. The week result also withholds small groups that enter, leave or remain in the comparison. Even with a visible count, all three means stay hidden if fewer than five participants share any observed combination of the two scores. A null value means unavailable. Never enter zero in its place.

These defaults cannot guarantee anonymity. Review for reidentification, distinctive patterns and overlapping releases before sharing. Withhold risky breakdowns or the entire summary.

Record the build, model, limits, rubric, denominators, actual minutes, time to first attempt, assistance, missing data and deviations privately. Include ties and unfavorable findings. Publish only consented summaries you can safely share and explain what you withheld. Never fill a suppressed field from the internal report. Explain possible task differences, carryover, selection bias and loss to follow-up. Small descriptive comparisons can guide revisions. They cannot establish a general learning-speed advantage.
