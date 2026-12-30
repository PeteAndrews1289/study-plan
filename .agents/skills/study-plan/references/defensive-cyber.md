# Teach defensive cybersecurity through decisions

Use this guide when a learner needs to interpret a record, weigh a protective action, check a recovery claim or brief someone who owns the decision. Start with the work they want to do. An interview answer is one possible delivery format. An annotated timeline, access decision, test report or incident handoff often gives a tutor more to inspect.

## Choose a task at the learner’s level

Ask what the learner will be responsible for, which decisions they may make and how much time they have. Find out whether they need practice with the records, the judgment or the explanation. If they mention a certification, verify its current public objectives before using them. Keep an employer’s rules and an assessment’s requirements separate.

Use a fictional organization and small, inert extracts. Invent identifiers, times and counts. Explain the meaning and limits of each record in the exercise. Keep real accounts, addresses, secrets, personal details, operational systems and sensitive incident material out of examples and tutor exchanges. A learner can describe their role and a constraint in general terms. For an actual ongoing incident, direct them to their organization’s authorized response channel. A study exercise grants no authority to test, change, collect from or contact anything.

An opening check can take a minute. Give the learner a delivery receipt and a caller’s claim that a file was read. Ask what changed hands, what remains uncertain and which record would settle it.

- If they equate delivery with reading, demonstrate how to match a claim to the event a source can observe. Try another record with one missing period.
- If they defer every conclusion, show a complete log for one service and interval. Ask for a definite finding within that boundary and a question that remains open.
- If they already do both, spend the time on a harder constraint. Change who can authorize the response or when a fallback becomes available. Keep the final task and time limit intact.

## Give the learner an actual job

| Area | Material to supply | Work to inspect | Change for the next attempt |
| --- | --- | --- | --- |
| Access review | Three fictional duties, approved permissions, temporary exceptions and expiry dates | A keep, review or remove recommendation for each grant with the task, evidence and approving role | Extend one exception and transfer a different duty to a deputy |
| Monitoring and triage | A few timestamped observations, a normal activity window and a note about missing coverage | An annotated timeline, an alternative explanation and a record that would distinguish the two explanations | Move the gap from the relevant log to an unrelated one |
| Data handling | A classification rule, two intended audiences and a sample internal report | A useful summary for each audience with sensitive details omitted and a restricted reference for the owner | Change the recipient’s role while keeping the incident identical |
| Protective changes | An approved change proposal, service dependencies, a maintenance window and sample test results | A recommendation with a named approver, acceptance checks, a rollback condition and a continuity plan | Make the fallback unavailable or give it less capacity than the service needs |
| Recovery | A fictional restore receipt, content checks, an owner’s acceptance criteria and a service test | A decision on which services can resume, which must wait and what observation would change each decision | Give the restored copy a passing content check but a failing end-to-end service result |
| Governance and suppliers | A contract excerpt written for the exercise, an owner list and a vendor status report | A brief separating supplier assertions from locally confirmed effects, with one precise request to the right role | Provide two apparently independent updates that both quote the same provider |

Define technical terms as they become useful. A beginner may need to learn that a queue holds pending work before deciding whether a receipt proves completion. A more experienced learner can assess two incomplete accounts that disagree. For a longer course, revisit the same service from prevention through detection, response and recovery. Track each ability separately. A well-written note can still contain an unsupported conclusion.

## Build a case that can be solved

1. **Set the decision and the clock.** Give one role, audience, current time, timezone or shared clock, next deadline and service that must continue. State whether the action has to start or finish by that deadline. Include approval delays and whether tasks run in sequence or in parallel. The scenario clock can advance several hours during a short lesson.
2. **Define the records.** For each source give its purpose, coverage, identifiers and any gaps. Distinguish the time an event occurred from the time someone reported it. Include a duplicate or an indirect report only if it changes the reasoning. Keep the original observations visible beside the task.
3. **Make uncertainty useful.** Ask for the narrowest supported finding, a plausible competing account and a next observation that would change a decision. If the question is about people, a count of files alone cannot answer it. Specify when a record is exhaustive so that absence can sometimes answer the narrow question.
4. **Price every response.** State who may authorize, request, implement and lift each option. Include the scope of a hold, what continues and what happens to future arrivals. Have the learner test a reversible option against the deadline, then check what a broader action would interrupt. If nothing meets the constraints, accept an explicit escalation that explains the remaining exposure and service cost.
5. **Ask for a usable artifact.** Require a named recipient, a verified observation with its source, a qualified claim, the action requested and its status, who owns the next check, a release condition and an update time. Include an exercise rule for preserving originals and recording decisions in a restricted record. Keep sensitive details out of general updates. Give a second report after the first attempt and ask the learner to replace only the lines that changed.

For example, a fictional studio has four minutes before a scheduled release. An analyst can pause one waiting job in two minutes. A lead can pause the entire queue, including future arrivals, in three. A public information service shares that queue. A private job due to arrive in three minutes makes the analyst’s action too late. The lead’s pause covers it but interrupts the information service. If a spare can cover the whole service immediately, ask for a plan that uses it. If the spare can handle only half the traffic and the service must remain fully available, the learner needs a decision from the owner about the unresolved conflict. Neither the word “pause” nor “escalate” earns credit on its own.

## Give feedback on the reasoning

Have the learner commit to a finding before revealing choices. Use a prepared answer only when the stated facts exclude every alternative. Compare the learner’s explanation with the evidence even after a correct selection. For judgment calls, accept another sound approach if it meets the same conditions. Ask for the actual note, decision table or test report before showing the criteria.

| What the learner wrote | What to ask next |
| --- | --- |
| “The entire audience saw the list.” | Which entry counts viewers? Rewrite the claim using only the unit you can verify. |
| “We have no evidence.” | Which event can you establish despite the gap? Which period or source remains uncertain? |
| “We stopped it.” | Which record confirms success? If approval was only requested, what time will you check back? |
| “Pause everything.” | Which essential work stops, and when can its replacement carry the full load? |
| “The system is restored.” | What did the owner require before reopening? Which result demonstrates that requirement? |

Use a short retry that isolates the mistake. Follow it with an unseen case where the deciding fact changes. Reserve a return after 3–7 days if the learner has time. Compare the actual delay, first attempt, help used and reasoning. Keep a learner’s self-check distinct from a tutor’s inspection of their work. Never award operational competence from a tabletop.

## Build and check the workbook

The full project includes `docs/labs/defensive-cyber.json`, **Before the doors open**. It uses a 25-minute festival shift and a five-minute return four days later. Its fictional records and rules supply every graded fact. In a standalone skill installation, use the case design above and the [workbook guide](workbook.md) to create a lesson on a different service.

- Give each decision an objective. Use `teaches` on a reading or demonstration and [`learning.uses`](workbook.md#link-practice-to-teaching) on its checks. Choose `apply` for a changed decision and `perform` for a practical deliverable. Keep the delayed check independent.
- Use an [interactive scenario](explorers.md#scenario) when varying one condition makes a tradeoff visible. Check each combination by hand. Supply the same reasoning in text and use fresh evidence for the check.
- Run the [question worksheet](question-review.md). Solve with the information visible at each step. Try counting alerts, always picking the most cautious statement and copying the previous response. Revise if any shortcut consistently works. Verify every clock calculation, coverage interval, plausible alternative and release condition. Include reading, drafting, comparison and revision in the budget.
- If the learner needs a real product behavior, organizational procedure, legal deadline or public standard, follow [source research](source-guide.md). Verify the applicable edition, scope, jurisdiction and effective date. Link supported claims to their steps. Leave unresolved requirements ungraded. Never present invented thresholds or a fictional approval chain as official policy.

## Sources for authors

Checked 30 December 2026. These readings inform the exercise design. The sample’s invented times, authorities and evidence rules belong to the story.

- Allow five minutes for [NIST SP 800-61 Rev. 3, incident analysis and communication, printed pages 29–31](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf#page=37). In RS.AN-06 through RS.AN-08 and RS.CO-02, identify the evidence to preserve, the impact to validate and the audience for an update. The [publication record](https://csrc.nist.gov/pubs/sp/800/61/r3/final) identifies the April 2025 edition and its predecessor.
- Allow four minutes for [the same NIST guide, mitigation and recovery, printed pages 32–34](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf#page=40). Compare the duration of containment in RS.MI with the recovery checks in RC.RP-03 through RC.RP-05. Write separate criteria for stopping further harm and restoring a service. Check the [NIST incident response index](https://csrc.nist.gov/Projects/incident-response/publications) for revisions before teaching a standard.
- Allow three minutes for the UK National Cyber Security Centre’s [Exercise in a Box introduction](https://www.ncsc.gov.uk/section/exercise-in-a-box/getting-started). Read the sections about exercise structure, recording discussions and follow-up. Adapt one new event into a solo revision prompt. The original resource is for facilitated group exercises.
