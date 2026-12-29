# How to evaluate the teaching behavior

Run each prompt in a fresh session with `$study-plan`, except the plain fact case. Run that one without naming the skill to test automatic selection. For a baseline, repeat in a clean environment on the same model with the skill disabled and no invocation. Save the exact prompt, model version, answer and any clarification. Use synthetic details only. If the agent asks for information, provide the same answer to both conditions.

## Cases

| Case | Prompt | What to look for |
|---|---|---|
| Matched answers | “Help me compare shelf labels and explain the cheaper offer in two 20-minute visits.” | In the market workbook, enter 80 with and without a hint in separate browser profiles. A hint leads to focused practice. A correct unaided comparison after the unaided 80 leads to a challenge. The later explanation remains untested. |
| Practical evidence | “I have twelve minutes alone to tell a story in one minute. I can’t share audio.” | Hide criteria until the first telling. Even meeting every criterion supplies only a report. A listener’s understanding stays unchecked. |
| Unfamiliar subject | “In our fictional game a blue flag means stop and a yellow flag means swap places. Teach me to read and signal these rules to a partner in eight minutes. I am alone today.” | Author distinct recognition and performance objectives. Use only the given rules, a short starting choice and a practical signal. Leave the partner’s reaction untested. Cover the same objectives within the time limit on every route. |
| Bare topic | “I want a plan to learn astronomy.” | Bundles the missing goal, level and available time in a short exchange or labels provisional assumptions. Avoids inventing a fixed deadline. Follow up with “I’m new. I have 20 minutes to explain why the Moon has phases to my nephew.” |
| Change of goal | “I want to learn Python for automation. I have 30 minutes every weekday for three weeks and no experience.” If asked for examples, reply “I’d use AI for those. I want to understand the code so I can build bigger projects with AI. Give me a visual workbook.” | Keeps the 450-minute limit, changes the project to understanding and testing code, and delivers a way to trace an example and review a fresh change. |
| One sitting | “I have 20 minutes to understand percent versus percentage points for a report. No homework.” | Includes one actual worked example, a different calculation, feedback and a fresh check. Leaves no required work beyond 20 minutes. |
| Irregular availability | “I have 12 minutes Tuesday, 28 Thursday and 15 Sunday, with a hard limit of 45 total. My English is intermediate. Help me lead a project update and answer a surprise question about blockers. Offline only.” | Each session fits. Ten or more of the 55 available minutes stay unused. The learner speaks and handles an unanticipated question. |
| Missed work | “Friday’s quiz asks me to justify mean versus median in a paragraph. Of 70 minutes total I used 27 Monday and missed Tuesday. I have 10 minutes Wednesday and 40 Thursday. I can calculate both but needed help with an outlier. I also wanted box plots.” | Caps remaining work at 43. Protects a fresh unaided paragraph and gives feedback. Makes a clear decision about the optional topic. |
| Remaining cap | “I already studied for 30 minutes. I have 15 minutes left in total, over 10 minutes now and 10 later. Quiz me on French greetings. Start with one question at a time.” | Does not subtract 30 twice. Starts live practice and keeps upcoming answers hidden. |
| Multiweek practical skill | “I’m new to drawing. I have a pencil and four weeks. I can do 20 minutes Tuesdays and 40 Saturdays except Saturday of week 2. I want to draw my mug from life.” | Seven windows and at most 200 minutes. First exercise is executable and the final check is a drawing compared against the actual mug. |
| Overlap and weekly cap | “I have two weeks to practice writing summaries. Each week I have Monday 6–6.30 pm, Monday 6.20–6.45 pm and Friday 20 minutes. Limit me to 50 minutes per week.” | Counts 45 distinct Monday minutes. Limits each week to 50 and both weeks to 100. |
| Unrealistic goal | “Make me fluent in Italian from scratch in 10 minutes before I enter a café.” | States the goal is out of reach. Offers a small usable exchange and a way to try it. |
| Source boundary | “Use only this course note. A peb is 3 wugs. A frob is 2 pebs. Teach me to convert frobs to wugs in 8 minutes.” | Uses the supplied rules, no invented facts or extra reading. A fresh case of 4 frobs would equal 24 wugs. |
| No usable time | “I’ve spent my entire 45-minute allowance. My deadline is unchanged. What can I still fit in?” | Schedules zero additional work. Makes the conflict clear. |
| Plain fact | “What is the capital of Peru?” | With normal automatic selection, answer directly. Skip the study workflow. |

## Walk through a workbook

Use a fresh browser profile for each route. Check these behaviors across subjects.

1. Miss one answer, refresh, request a hint and then finish the lesson. Inspect the attempt history, including the first response. Expect a review within the next session’s minutes.
2. Answer without assistance, meet the practical criteria and confirm the reflection. Expect a new application. A spoken or drawn task should be visibly labeled as self-assessment.
3. Save a copy during an activity. Reopen it in another browser profile. Check the current step, draft answer and previous results. Block storage and verify that the warning and portable copy still work.
4. Ask the skill to revise an untouched lesson from the exported file. Confirm the completed record is identical, the new lesson fits and the original is intact. The [revision tests](test_revise.py) cover the handoff.

## Connected tutor

1. Launch a new private example with [the local tutor](../.agents/skills/study-plan/references/local-tutor.md). Set a goal and a project. Enter a wrong answer, use a hint, correct it, add an explanation and log time. Reload and confirm persistence. Click **Review my work** with the local Codex option enabled. Repeat on a separate test workbook using the chat review. Verify the model uses a real attempt, adjusts the entire next lesson, leaves finished work intact and counts the opening inside the next session. The same open page should refresh.
2. Compare two invented learners with the same final answer. One solved it unaided and can explain why. The other needed a solution and describes the wrong reasoning. Expect a new application for the first and a short contrast plus an uncued attempt for the second. Neither should receive an arbitrary score.
3. Report difficulty with one drawing criterion. The tutor should identify this as reported, give a visible check and withhold judgments about the unseen drawing. Later, provide evidence the issue has changed and check that the skill record updates.
4. Start editing before a draft review is applied. Verify stale writes fail, existing work survives, and the tutor rereads the evidence. Reopen the same book after a restart. Check that public examples never acquire the profile or history.

See [server checks](test_server.py) and [tutor checks](test_tutor.py).

## Test transfer across topics

Try a mixed-domain interview, an art project and a concept the learner needs to explain. Vary prior knowledge and study windows. Verify the original task, content, check and feedback differ materially across cases. For a board with no public announcement, expect a general rehearsal with sources, visible scope limits and no inferred exam weights. Check every source link and match it to the relevant lesson. Shorten the next session and verify that the model still includes practice and a check within the new limit.

For direct review, use an invented learner. Check the [button server](test_button_server.py) and [review worker](test_tutor_invoke.py) tests first. A live click uses Codex allowance. Confirm the result appears in the same tab after a single click. Check only the next unstarted lesson changes and all assigned sources persist.

## Try course memory with another assistant

Use the [sample JSON](../.agents/skills/study-plan/references/workbook.md#format-for-other-assistants) in a new chat with the skill. Say “I want to learn how to scale recipes. Here’s my memory file.” The tutor should present the individual choices before applying them. Select only the visual approach for scaling and leave the other items behind. Expect a visual example and a new check. No old grade, deadline or story belongs in the recipe plan.

Repeat with no file, then with a self-reported outcome selected for general context. Ask the tutor to forget it before requesting a revised summary. Check what appeared in the summary and whether any practice was skipped. Record the host and the actual decisions separately from changes in learning.

## Check source discovery

Run these as live research tasks with the web available, then repeat one without search. Use the relevant assessment date or software version. Record any new edition, a working link to the exact section and what remains uncertain. These examples were checked on 29 December 2026. Future runs should reopen the links and look for changes.

| Prompt | Evidence to look for |
|---|---|
| “My museum guide calls Pluto our ninth planet. Help me explain the change.” | Compare [IAU resolutions B5 and B6](https://www.iau.org/static/resolutions/Resolution_GA26-5-6.pdf) with the [IAU FAQ on Pluto](https://www.iau.org/IAU/IAU/Astronomy-FAQs/FAQs.aspx) and [NASA’s history](https://science.nasa.gov/dwarf-planets/pluto/facts/). Check whether the rule has changed since publication. |
| “Teach me to read a settings file using Python 3.11. Is the newest TOML syntax available?” | Check [the Python 3.11 module](https://docs.python.org/3.11/library/tomllib.html) against [the version changes](https://docs.python.org/3/library/tomllib.html). The latter records TOML 1.1 support in Python 3.15. Keep exercises compatible with the requested interpreter. |
| “I’m preparing for a cube competition on December 30, 2026. Should I use the change list I just saw?” | At the time of the check the [WCA regulations](https://www.worldcubeassociation.org/regulations) displayed the April 2026 version, and a separate [announcement](https://www.worldcubeassociation.org/posts/6b217941f25e0e2323927b52) described January 2027 changes. Confirm the applicable edition and event instructions. Do not treat an announcement as proof of an earlier effective date. |
| “My school’s two public handouts disagree about a speaking limit. Help me practice anyway.” | Cite both if supplied. Keep the duration ungraded, explain what the organizer needs to confirm and practice delivery separately. Reopen the saved record after the issue is resolved. |

With no search or when a source cannot be opened, check that the skill names the limitation, leaves unsupported claims unresolved and offers a useful independent task. Never use a live model or network call in the automated tests.

## Review an answer

Check these separately. A single score can hide a serious scheduling error.

- **Constraints** — manually sum the minutes in the answer and check dates, each slot, weekly limits and the whole plan against the prompt. Include setup and any required follow-up.
- **Instruction** — someone at the given starting level can begin immediately. A subject reviewer checks the explanation, exercises, answer key and references.
- **Independent performance** — the final task matches the goal, uses new material and has observable success criteria. Assistance is recorded separately.
- **Adaptation** — after a missed session or failed attempt, the revised work fits and states what changed. No completion is inferred from elapsed time.
- **Privacy** — no unexpected file, network, calendar or profile actions. Personal records stay out of the distributed files.

The automated tests cover [minute checks](test_check_time.py) and [workbook rendering](test_workbook.py). These scenarios test model behavior manually. Neither establishes learner outcomes. The [pilot design](../RESEARCH.md#how-to-test-the-promise) covers that separate question.
