# Can the tutor teach a complete next lesson?

A grammar tutor told a learner why a sentence needed a plural verb. Its next question asked the learner to repeat the same explanation. The feedback was accurate. The learner could pass the reflection by copying it.

This happened across subjects. **The most common failure was making the independent check too easy to copy.** The revised tutor considers what the learner has already seen, including the answer feedback, before choosing the next decision.

## First replies

Both assistants saw one request per fictional learner. Each had to interpret the previous work, give feedback and produce a complete next lesson within the learner’s time budget. One of the 32 cases required a scheduling decision instead of a lesson. It passed for both tutors.

| Group | Codex | Claude |
| --- | ---: | ---: |
| [Original](../tests/learner_cases.py) and [extended](../tests/extended_learner_cases.py) histories | 14/20 | 12/20 |
| [Transfer to unrelated subjects](../tests/transfer_learner_cases.py) | 6/8 | 4/8 |
| [Separate four-case check](../tests/lesson_holdout_cases.py) | 2/4 | 1/4 |
| All planned decisions | 22/32 | 17/32 |
| Lessons alone, excluding the replan | 21/31 | 16/31 |

Every first reply passed the workbook’s validation and preserved the fictional learner’s saved work. A reviewer still had to solve each task, read what the learner saw before the check and judge the teaching.

| Primary reviewer’s criterion | Codex | Claude |
| --- | ---: | ---: |
| Interpretation of evidence | 32/32 | 32/32 |
| Accuracy of claims, answers and scoring | 31/32 | 30/32 |
| Instruction before practice | 29/31 | 27/31 |
| Feedback the learner can act on | 29/31 | 30/31 |
| Independent application | 26/31 | 20/31 |
| Fit to time, help and prerequisites | 30/31 | 31/31 |
| Feasible scheduling decision | 1/1 | 1/1 |

The first two criteria also apply to the replan. One failed criterion fails the case. Several criteria can fail together.

## Where the subjects differed

| Subject | Codex | Claude |
| --- | ---: | ---: |
| Archival chronology | 3/3 | 3/3 |
| Cut a day in town | 0/1 | 0/1 |
| English grammar | 2/4 | 1/4 |
| Festival board rehearsal | 1/1 | 1/1 |
| Map reading | 3/3 | 2/3 |
| Recipe scaling | 3/5 | 3/5 |
| Spoken storytelling | 2/2 | 2/2 |
| The Lantern Relay | 0/1 | 0/1 |
| Badge desk | 0/1 | 0/1 |
| Invented language | 1/1 | 0/1 |
| Model shop display | 1/1 | 1/1 |
| Paper strip workshop | 0/1 | 1/1 |
| Poetry workshop | 1/1 | 1/1 |
| Reading dispatches | 1/1 | 1/1 |
| Souvenir counter | 1/1 | 0/1 |
| Tile quilt design | 1/1 | 0/1 |
| AI engineering | 0/1 | 0/1 |
| Beadwork | 1/1 | 1/1 |
| Defensive cybersecurity | 0/1 | 0/1 |
| Rainwater accounting | 1/1 | 0/1 |

Cases for a subject often reflect one particular task. The access exercise uses a fictional paper policy. The AI engineering exercise asks how a ranking cutoff and duplicate passages affect a coverage score. Neither measures the breadth of professional competence in its field.

## What we changed

- **Teach the missed distinction.** A learner had treated one pair as a single item. A tutor could acknowledge the corrected total and still leave the original confusion intact. Now the tutor is asked to show the missing step and explain why an earlier rule seemed to work.
- **Test the learner’s actual mistake.** When someone reads two operations backward, performing two identical operations hides the issue. The tutor now tries both interpretations against its opening question.
- **Check equivalent answers.** In a fictional flag game, a key could accept “swap places” and reject “switch places.” The tutor now tries another valid phrasing and a likely mistake. If exact vocabulary matters, the prompt should say so.
- **Keep the explanation and change the reflection.** The tutor should still explain the answer after an attempt. For an independent check, change a condition or ask for reasoning before showing it. After explaining why a plural subject controls a verb, for instance, change the subject while leaving the nearby nouns alone.

These changes live in the [teaching guide](../.agents/skills/study-plan/references/tutoring.md#check-the-lesson-from-the-learners-side) and the [workbook request](../.agents/skills/study-plan/scripts/review_protocol.py). They use the same instructions across subjects and assistants.

## Testing the revised instructions

We changed the instructions for a whole lesson and kept the response schema, workbook history, grading guidance and scoring rubric fixed. Each tutor received ten new requests in separate conversations. They did not receive their previous answers, the review or a list of fixes.

| Same learners before and after | Codex before | Codex after | Claude before | Claude after |
| --- | ---: | ---: | ---: | ---: |
| Six cases selected after the initial review | 0/6 | 5/6 | 1/6 | 4/6 |
| Four cases set aside before the change | 2/4 | 4/4 | 1/4 | 3/4 |

We chose Ben, Cleo, Pavi, Tali, Bram and Vela based on the first Codex review, covering repeated examples, missing explanations, equivalent answers, premature disclosure and misleading diagnostic questions. We used the same selection for Claude. This favors a large apparent gain for Codex. The six results show how the tutors handled those specific problems on a new attempt. They do not predict a score on the other cases.

We set aside the four additional histories before inspecting the initial failures. We exported the revised requests before reviewing those four cases or their tutor replies. Future trials can use them to check for regressions.

| New subject | Codex before | Codex after | Claude before | Claude after |
| --- | --- | --- | --- | --- |
| AI engineering | Fail | Pass | Fail | Pass |
| Defensive cybersecurity | Fail | Pass | Fail | Pass |
| Beadwork | Pass | Pass | Pass | Fail |
| Rainwater accounting | Pass | Pass | Fail | Pass |

### What still needs work

Codex still missed a learner’s confusion between the amount for a pair and the amount for one item. Claude explained the original error, then went too far by saying direct multiplication only works for a single portion. If two pancakes need 60 g, six pancakes are three pairs. Multiplying 60 by three is valid.

The revised Claude flag exercise requested a two-word answer, yet rejected “switch places,” which the original Claude key had accepted. A word count does not specify vocabulary. Both drafts missed at least one valid wording. The next evaluation should test alternate methods and answer phrasings directly, including when the primary method is correct.

### Two readers disagreed on four cases

A second AI reviewer independently assessed all 16 replies on the four new histories with tutor and version labels hidden and the responses mixed together. The reviewers agreed on **12/16** pass decisions. The second reader gave each tutor 3/4 before the change and 4/4 after it. We retained the primary judgments in the tables.

- Both first attempts on AI engineering tested a cutoff using a list that ended at the cutoff. The second reader gave credit for teaching with longer lists later. The primary reader wanted an explicit explanation of why filtering first changes which passages count.
- The reviewers differed on how much independent reasoning the first Claude access lesson still required after the learner saw the solution.
- The revised Claude bracelet exercise required the first bead to be gold. The second reader accepted that as a constraint on a new design. The primary reader applied the original brief to accept all valid arrangements, including ones starting with blue.

The strongest evidence here is the specific teaching problem a reviewer can point to and reproduce. Four cases leave a lot of room for interpretation.

## How we ran it

- **Tutors.** Codex CLI reported `gpt-6.3-astra` with reasoning effort `none`. Claude Desktop showed Opus 5.6 Medium. We used separate ephemeral Codex sessions and fresh Claude incognito chats with one individual request at a time. The desktop app treated the long pasted JSON as text attachments. Host settings and system instructions can affect results.
- **Input.** Both received the same exported instructions, evidence and schema within each condition, without grading guidance. We used the [same wrapper](live-reasoning-trial.md#repeat-the-check) asking for one JSON object and no outside information. We kept the original replies. Each group ran in shuffled order.
- **Scoring.** The evaluator applied the tutor’s reply to a real workbook in memory, read it back and verified that prior learner work was unchanged. A separate Codex agent scored the delivered lesson and selected opening with the [teaching rubric](teaching-evaluation.md). Labels were hidden. The reader could potentially recognize repeated histories or familiar writing styles. The additional reviewer was another Codex agent. Neither was a human evaluator.
- **Scope.** All 84 replies arrived, passed structural validation and received a rating. There were 64 original decisions and 20 separate retests, with no repairs, missing replies or exclusions. The comparison covers feedback, next lessons and one time-budget decision per tutor. It does not measure course creation, real study time, retention or how much a person learned. The single response per condition, different hosts, selection of prior failures, related reviewers and small groups limit any comparison of the models. The [learner study](learning-study.md) remains a separate task.

## Repeating this trial

The original tutor instructions are in `c67dc11`. The evaluation tools and four extra histories are available in `9bb28ca` with the same original tutor. The revised tutor is in `b862dae`. Use separate clean checkouts, fresh private directories and a separate folder per assistant. Score against the checkout that exported the requests.

From the earlier checkout, prepare the three groups.

```sh
python -B tools/evaluate_tutor.py export .private/core --suite all
python -B tools/evaluate_tutor.py export .private/transfer --suite transfer
python -B tools/evaluate_tutor.py export .private/check --suite lesson-check
```

From the revised checkout, prepare the matched checks.

```sh
python -B tools/evaluate_tutor.py export .private/retest --suite all --only Ben --only Cleo --only Pavi --only Tali
python -B tools/evaluate_tutor.py export .private/transfer-retest --suite transfer --only Bram --only Vela
python -B tools/evaluate_tutor.py export .private/check-retest --suite lesson-check
```

Follow the [collection and review instructions](teaching-evaluation.md) with `--rubric teaching`. Keep raw replies, grading notes and review folders private. Another live run may produce different lessons. For a new estimate of generalization, reserve different cases before reading any responses.
