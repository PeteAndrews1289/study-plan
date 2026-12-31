# What should the tutor do next?

A learner walked west to a gate. Which direction takes them back? Four learners answer **east**. All four got the same earlier exercise right without help. What they say next changes the lesson.

| What the learner wrote before seeing the answer | Tutor response | Reason |
| --- | --- | --- |
| “I always go east to get home.” | **Explain.** Walking north to the dock meant coming back south. East works here because it reverses west. | The answer fits. The rule fails on the earlier trip. |
| “I marked the gate west of camp.” | **Ask.** “You wrote ‘I marked the gate west of camp.’ How did that help you choose east for the return trip?” | The learner located the gate. The connection to the return heading is missing. |
| “East reverses my westward walk.” | **Challenge.** Walk east to a lookout, then turn to face north. Which way takes you home, and why? | The learner explained two different return directions independently, in separate lessons. Now facing and travel differ. |
| Only “east” | **Move on.** Credit the correct answer. Leave the method open. | The learner can continue. Another scheduled exercise can show how they decided. |

## Try it in a workbook

During reflection, open **Tutor feedback · optional**. Leave **Let my tutor decide** selected, request a direct explanation or ask for brief feedback without an extra follow-up. This applies to one lesson. Finish and use [Review my work](workbook-guide.md#enable-tutor-reviews) before starting the next lesson. You can also [exchange a request with another assistant](setup.md#review-with-another-model). Selecting a preference by itself never sends anything.

The result shows the feedback. If the tutor chose a question or challenge, it appears once in the next scheduled warm-up. Respond there or continue. Your response stays in the workbook as ungraded evidence for later review. For a dialogue **before** seeing an answer, use [Test my reasoning](workbook-guide.md#test-my-reasoning).

**Direct** asks for the explanation now. **Brief** keeps the reply short. Either choice skips the extra reasoning question and challenge. You can still get ordinary practice on a new situation, a scheduled recall check or a question about how to fit the remaining work into your schedule.

The workbook checks for a declined question in the feedback, selected opening, plan summary and skill map. When a tutor copies the question into an ordinary warm-up, the workbook can restore the scheduled prompt and use it for the matching skill. When that would displace a required check or change the objective, the reply needs revision. The guard uses question marks and matches against the learner’s own wording. A paraphrase can escape it and a legitimate question using the same phrase can trigger it. See the [matched tutor trial](teaching-reliability.md).

## Who decides?

**What came back after a break?** If you missed a return check, used a hint or felt unsure, a correct practice answer later that day still earns credit. The tutor can ask for a fresh independent attempt on that skill before raising the difficulty. The offline workbook follows the same rule. A successful short-gap check can call for confirmation, and a bank devoted to familiar questions stays focused on recall. See the [matched Codex and Gemini Neon lessons](retention-trial.md).

See [when the answer is right and the rule is wrong](right-answer-wrong-reason.md) for a worked example and how the tutor checks for a repair. A confident correct answer can still leave a specific rule unverified.

The [tutoring guide](../.agents/skills/study-plan/references/tutoring.md#choose-the-feedback-move) works in chat. In a workbook the assistant reads the locked submission, judges result and method separately, and writes feedback and alternative openings. The [local decision rules](../.agents/skills/study-plan/scripts/adaptive_feedback.py) select the move from those findings, the learner’s request, recent work and the available time. The model cannot directly set that decision. Plain replies from older clients can still use the earlier review path. A workbook running on its own provides prepared feedback.

- **Correct the smallest problem.** Locate a slip when the reasoning is sound. Explain a faulty rule with a contrast. Clarify a disputed key without treating it as a learner deficit. Leave existing attempts and scores intact.
- **Spend a question carefully.** Ask about a specific incomplete step, using a short exact phrase from the learner’s original work. Skip it after help, a previous dialogue, a recent failed review on the same objective or a request to slow down.
- **Protect independent practice.** A question or challenge uses the existing opening. It cannot replace a correction, prerequisite check, scheduled recall or a prepared mock. A started lesson stays intact.
- **Require evidence for extra difficulty.** Earlier and current successes must be independent, explained and on the same objective. Rewording a prompt or accepting another spelling of the same answer is weak evidence. A later bare success cannot erase a previously demonstrated flaw. Use a contrasting task and look for a sound repair.
- **Separate progress from proof.** Moving on can mean that a learner has shown the skill here, or that there is too little evidence to say more. A checklist cannot verify a spoken performance. A warm-up never increases the score.

The software can check quotation, structure, time, matching rules and prior evidence. The tutor still has to judge whether a method works, whether a change really tests the learner’s rule and whether the wording gives away the answer. Passing these checks cannot establish mastery or later recall.

## Early eight-case trial

For the newer two-host comparison and the test of learner preferences, see the [44-case trial](teaching-reliability.md).

We sent eight fictional workbook histories through the connected Codex reviewer. Seven first replies produced usable reviews. One storytelling reply appended a second instruction after its question. Validation rejected the opening. We clarified that a performance question must contain the requested action and end at the question mark. One targeted retry passed.

| Request | Expected teaching decision | First run |
| --- | --- | --- |
| `map1`, `map2`, `map3`, `map4` | Four versions of the same correct answer in the order above | All four moves appeared as expected |
| `Drew` | Continue after one independent explanation of how to scale a recipe | Moved on |
| `Nia` | Ask for the line connecting a missed train to a change of plan | Rejected. The retry asked one question and left the spoken performance unverified. |
| `Ivo` | Explain why the noun nearest a verb can give the wrong agreement | Explained the controlling subject |
| `Fay` | Honor a request for a direct explanation despite a correct comparison | Explained how to order dates |

Claude reviewed the decision rules and edge cases. Its suggestions led to the distinction between continuing and verifying, the check for a prior unresolved flaw, a narrower correction for a slip and stronger checks for varied evidence. The live workbook replies in this exercise came from Codex. The four map cases share a history. The test checks behavior on these examples. Independent teaching ratings, more models and evidence from real learners are still needed.

## Repeat with a different tutor

From the full repository, run the first command with one case name from the table. Give only the printed JSON to a fresh tutor and save its raw response locally. The second command applies the reply to a temporary in-memory workbook and prints the selected move, focus and actual opening. The third runs the offline regression tests. These commands make no model calls.

```sh
python -X utf8 -B tests/feedback_cases.py map2
python -X utf8 -B tests/feedback_cases.py map2 --reply reply.json
python -B tests/test_adaptive_feedback.py
```

Keep failed first runs separate from retries. Look at whether the tutor credited the right part, left the missing step for the learner when asking a question, and used a genuinely different case when challenging. For a fuller comparison, use the [teaching evaluation](teaching-evaluation.md).
