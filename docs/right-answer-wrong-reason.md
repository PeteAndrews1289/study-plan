# When the answer is right and the rule is wrong

An observer sees 12 birds in two hours at Alder and nine in three hours at Bay. Asked which site has the higher hourly rate, a learner picks **Alder**.

> I always choose the larger count. Twelve beats nine, so hours never matter.

The learner earned the point. The explanation suggests a rule that will fail. Here is one way to respond.

> You chose Alder correctly. Alder had six sightings per hour and Bay had three. Choosing the larger count happened to work this time. Suppose we saw 20 birds in five hours at one site and 15 in three hours at another. The larger count gives four per hour. The smaller one gives five. Comparing equal times changes the decision.

Give the learner a fresh case after this explanation. For example, ask them to pick a site from **28 in seven hours, 24 in four hours and 10 in two hours** and explain their choice. A learner following the larger-count shortcut picks the first. A learner comparing hourly rates picks the second. Asking them to repeat the worked example would make those two approaches hard to tell apart.

## How the tutor decides

| First submission | Response |
| --- | --- |
| A valid alternate method | Credit it. A shopper can compare the cost of equal quantities without computing unit prices. |
| An explicit faulty rule that happens to work | Credit the result, identify the faulty step, show a small counterexample and leave a different check unsolved. |
| A valid step with a missing connection | Ask about that step when appropriate. Explain it directly if requested. |
| A result alone | Leave the method unknown. Never invent a misconception. |
| An ambiguous task or a disputed key | Check the task before attributing the problem to the learner. |

The [chat guide](../.agents/skills/study-plan/references/tutoring.md#evaluate-an-answer-fairly) and the workbook use the same distinctions. The workbook keeps the original score. On a reviewed lesson, **View results** distinguishes the result from the reasoning. The knowledge map’s first-attempt record still describes what happened on the exercise.

## What counts as a repair?

If a learner treats “longer than 30 cm” as “at least 30 cm”, sorting a 31 cm parcel correctly tells us little. A different answer on a 29 cm parcel still tells us little. Both rules agree on both parcels. A learner who correctly sorts **exactly 30 cm** and explains why equality is excluded has shown the distinction.

When a workbook has stable learning objectives, a reviewer can link an unaided new explanation to a specific earlier finding. The [review protocol](../.agents/skills/study-plan/references/local-tutor.md#review-the-first-submission) asks for the old rule’s prediction on this very task. The workbook checks the reference, the quote from the first explanation, assistance, task differences and supported answer formats. It stores the reference without duplicating the quote or prediction. One repair leaves unrelated findings open. A later ungraded exercise cannot hide an earlier reviewable submission.

For open work the reviewer must name an observable conflict and cite the requirement. A different style or taste alone cannot establish a flaw. The software cannot establish that a quote actually proves the tutor's interpretation, or that changing a story changed the underlying decision. Those judgments still need review.

## Live check before alpha.5

Codex CLI (gpt-6.3-astra) and Claude Desktop (Opus 5.6, Medium) received identical prompts in separate fresh sessions. Each got one batch of 12 fictional first submissions. We withheld the expected labels and grading notes. Every final answer was valid. Four pairs used identical prompts and answers with different reasoning.

| First replies | Codex | Claude |
| --- | ---: | ---: |
| Expected result, method and required evidence | 12/12 | 12/12 |
| Both members of a matched pair passed | 4/4 | 4/4 |
| Counterexample produced genuinely different outcomes on inspection | 4/4 | 4/4 |

The pairs covered AI retrieval, fictional access decisions, creative constraints and price comparisons. Other cases covered no rationale, incomplete reasoning, a tentative but sound explanation in Spanish and an unusual geometric method. The scorer checks labels and exact supporting phrases. We checked the eight counterexamples separately, including the rankings and arithmetic.

We also requested four complete reviews together from each host using the existing [fictional histories](../tests/reliability_cases.py). The workbook accepted all eight first replies and preserved saved attempts. Both tutors identified Beau’s count shortcut and Noor’s missing consent check, accepted Tess’s alternate calculation and linked Mina’s repair to the correct earlier check. For Noor, both new scored exercises included a case where training alone would lead to the wrong decision. The missing-consent scenario still closely resembled the explanation, so these cases give limited evidence of independent transfer.

Claude also reviewed the design and implementation. Its review led to separate tracking of multiple rules per objective, stricter numeric comparisons and distinguishing different programs under the same question. We replayed the eight recorded replies after those changes.

We also replayed the 88 original responses from the [44-case teaching trial](teaching-reliability.md) without asking either model to revise them. The two invalid replies still failed for the same missing hints. Of the 86 accepted replies, 84 retained the same move and reason. Only the two old Mina reviews changed. Both lacked an explicit comparison to the old rule, so the workbook asked for a recheck. Both newly generated responses supplied the comparison and earned credit for the repair. This replay used fictional copies and left prior scores and ratings intact.

These focused checks measure specific decisions on fictional work. They do not establish learning gains, performance on arbitrary subjects or a replacement teaching score.

## Repeat the classification check

Run the first command from the repository root. Give only its output to a fresh tutor and save the plain text reply privately. Run the second command on the reply. Neither command contacts a model.

```sh
python -X utf8 -B tools/reasoning_contrasts_trial.py
python -X utf8 -B tools/reasoning_contrasts_trial.py --reply reply.txt
python -B tests/test_rule_repair.py
```

Keep missing or malformed entries in the denominator. For each claimed flaw, apply both rules to the proposed change yourself. Check whether each result follows and whether the outcomes actually differ. To test another subject, add a pair to [the fictional cases](../tests/reasoning_contrasts.py), holding the prompt, subject and correct answer fixed.
