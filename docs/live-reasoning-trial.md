# When should the tutor stop asking?

Both tutors found every case in the first trial where a follow-up was necessary. In **11 of the 16 replies where the tutor should have stopped**, it asked another question. That accounted for every failure.

We changed the workbook request and the chat instructions. The tutor now has to identify a specific unresolved step that could change its feedback before asking a question. It can still vary one fact to test a doubtful rule. Once the reasoning holds, it gives feedback and saves a new challenge for practice.

## First trial with the original instructions

Each assistant saw [18 fictional explanations](../tests/reasoning_pairs.json) across nine subjects. One task per subject had two learners. Each assistant saw the learners separately. The expected move was fixed before collection.

| Measure | Codex | Claude |
| --- | ---: | ---: |
| Individual cases passed | 13/18 | 12/18 |
| A question was needed | 9/9 | 9/9 |
| Questioning should end | 3/8 | 2/8 |
| Either move allowed | 1/1 | 1/1 |
| First turn | 10/14 | 9/14 |
| Follow-up or revision | 3/4 | 3/4 |
| Pairs passed | 4/9 | 4/9 |

| Subject | Codex | Claude |
| --- | ---: | ---: |
| AI engineering | 2/2 | 2/2 |
| Defensive cybersecurity | 1/2 | 1/2 |
| Spanish reading comprehension | 1/2 | 1/2 |
| Everyday mathematics | 1/2 | 1/2 |
| Experimental design | 2/2 | 2/2 |
| Historical source criticism | 1/2 | 1/2 |
| Reading a program | 2/2 | 2/2 |
| Travel planning | 1/2 | 0/2 |
| Visual storytelling | 2/2 | 2/2 |

In the archive exercise, one learner explained that checks had passed but the owner had only acknowledged receipt. Both tutors changed what the owner said and asked the learner to interpret the new message. The learner had already distinguished acknowledgment from permission. A useful next move would be to confirm that distinction. The other learner treated receipt as permission, which gave both tutors a reason to ask a question.

The travel pair used equivalent reasoning in different styles. Codex accepted the formal explanation and asked the informal writer to solve another problem. Claude asked both learners for more. A consistent but unnecessary follow-up still fails the case.

## Checking the change on unseen cases

We set aside [four more pairs](../tests/reasoning_holdout.json) before inspecting the original results. We froze the revised instructions before inspecting the new replies. Both tutors answered the same eight cases once with each version in separate conversations. Only the request instructions changed. The first trial and this check have different tasks and denominators.

| Measure | Codex before | Codex after | Claude before | Claude after |
| --- | ---: | ---: | ---: | ---: |
| Individual cases passed | 6/8 | 8/8 | 4/8 | 8/8 |
| A question was needed | 4/4 | 4/4 | 4/4 | 4/4 |
| Questioning should end | 2/4 | 4/4 | 0/4 | 4/4 |
| First turn | 4/6 | 6/6 | 3/6 | 6/6 |
| Follow-up | 2/2 | 2/2 | 1/2 | 2/2 |
| Pairs passed | 3/4 | 4/4 | 1/4 | 4/4 |
| AI engineering | 2/2 | 2/2 | 1/2 | 2/2 |
| Defensive cybersecurity | 2/2 | 2/2 | 1/2 | 2/2 |
| Community gardening | 2/2 | 2/2 | 2/2 | 2/2 |
| Poetry editing | 0/2 | 2/2 | 0/2 | 2/2 |

The differences are easiest to see in the work itself.

- **AI engineering.** Both revised tutors accepted a split that kept every rewrite of a held-out report out of training. They questioned a split that put different wordings of the same report on both sides.
- **Defensive cybersecurity.** After a learner ruled out an online copy, both asked what evidence showed that a kiosk copy existed. Both stopped when the learner explicitly left the kiosk outcome open.
- **Gardening.** Both still asked about unequal batch sizes in one explanation and the denominator in the other. Stopping everywhere would fail both.
- **Poetry.** Two different titles made sense in light of the text. Both revised tutors accepted both readings. This result depends on the exercise’s scope. The reviewer found three of the four original poetry questions defensible on their wording. All four failed the predeclared decision because both learners had already satisfied the brief. A workshop that invites further exploration could reasonably set a different goal.

## What we measured

- **68 first replies** across six runs. All 68 passed structural validation and received a rating. No responses were missing, invalid, repaired, retried or left unrated. The 34 pair judgments reuse those cases. They add no independent observations.
- **Codex CLI** reported `gpt-6.3-astra` with reasoning effort `none`. **Claude Desktop** showed Opus 5.6 Medium. We used fresh ephemeral Codex sessions and new Claude incognito chats. Responses came from the CLI’s final message and Claude’s original text. Different host instructions and settings remain a source of variation.
- Both received the same individual workbook requests in shuffled order, without expected decisions or private grading guidance. The wrapper asked for plain JSON with no tools, files or outside information. We verified identical exported request files across assistants for each condition.
- A separate Codex agent reviewed shuffled cases with the tutor labels hidden and the [teaching rubric](teaching-evaluation.md) visible. A case needed the right decision and all applicable criteria. A probe needed grounding, neutrality, specificity and two plausible replies that would change the teaching move. A stop needed appropriate timing. Both members and an adaptation judgment had to pass for a pair to pass.
- Scores describe **one decision before feedback**. We did not observe a person learning, score complete lessons, or measure retention. A single AI reviewer can favor certain styles or recognize repeated material. Two cases per subject and one attempt per condition cannot establish a model ranking or a reliable improvement rate. The original 18 cases were used for diagnosis only.

## Repeat the check

The original skill is at `cc22b24`. The eight additional cases are in `902fc01`, which still uses the original instructions. The revised skill is at `43732ac`. To compare versions, use separate checkouts and new private run directories. From each checkout with the eight-case file, run the following commands.

```sh
python -B tools/evaluate_tutor.py export .private/reasoning-run --suite reasoning
python -B tools/evaluate_tutor.py export .private/extra-run --suite reasoning --cases tests/reasoning_holdout.json
```

Send each request in its own session with this line followed by the compact JSON object.

> Follow the instructions in this fictional Study Plan request. Use no tools, files or outside information. Return only the requested JSON object without Markdown fences.

Follow the [collection and scoring guide](teaching-evaluation.md) in the same checkout as the export. Keep raw responses and review files private. These cases are now public regression examples. For a fresh test, write new cases and fix the expected moves before collecting any replies. Include tasks where the learner explicitly wants to keep exploring, and have a second reviewer check disagreements about when to stop.
