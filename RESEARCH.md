# What should a study planning skill do better?

**Product research · 29 December 2026**

[Try the sample lesson](examples/rate-changes.html) · [Read the skill](.agents/skills/study-plan/SKILL.md) · [See the test prompts](tests/scenarios.md)

## Recommendation

Start with **self-directed learners who have a deadline and uneven free time**. They might need to explain a chart in a meeting, take a quiz, or sketch an object. The most useful promise is simple. *Tell me what you want to do and when you can study. Get a lesson you can start now, a way to check your work, and a shorter plan if life gets in the way.*

The closest alternatives already generate curricula, teach in chat, schedule reviews and adapt. **The opportunity to test is how well a plan survives lost time.** Can someone see exactly what fits in each window, what got cut, and what they should still be able to do alone? A published example where Thursday disappears is a better demonstration than a long list of features.

This review compares published skill instructions, repository documentation and product guides. It describes intended workflows. I did not run controlled comparisons of these products, test private features or estimate market share. A feature missing from the documentation may still exist.

## Six public skill designs worth studying

| Project | How it works | Decision for this skill |
|---|---|---|
| [Supertutor](https://github.com/sayeemabdullah/supertutor/blob/main/supertutor/SKILL.md) · [curriculum guide](https://github.com/sayeemabdullah/supertutor/blob/main/supertutor/references/curriculum-design.md) | Starts with prior knowledge, goal and time. Identifies prerequisites and keeps a record of weak areas for later quizzes. | Keep intake short. Use one representative task only when it changes what to teach first. |
| [Learn Anything](https://github.com/vesperchinn/learn-anything-skill/blob/main/SKILL.md) | Uses daily time, duration, purpose and resources to build a course repository. Its guided mode starts the first lesson in chat with a worked example. | Give the learner that immediate first exercise, even if they never create a course folder. |
| [Learning Curve Destroyer](https://github.com/sarahevansai/learning-curve-destroyer/blob/main/SKILL.md) | Assumes one engagement, counts reading time, explicitly defers topics and builds toward a useful deliverable. | Keep the explicit cuts. Also handle a learner returning for several short sessions, or seeking durable conceptual knowledge. |
| [GURU](https://github.com/anilaliaspaul/guru-ai-tutor/blob/main/skills/guru/SKILL.md) | Collects eight setup details, runs a diagnostic and revisits missed work. It treats daily minutes as a planning estimate and uses weekly cumulative tests. | Distinguish a flexible target from a hard limit. When time is fixed, show what a retry displaces. |
| [Exam Prep Learning Plan Builder](https://github.com/microsoft/cat-agent-skills/blob/main/submissions/exam-prep-learning-plan-builder/SKILL.md) · community submission | Uses exam date, subjects, weekly hours and confidence to prioritize topics. Adds practice checkpoints, cuts scope under pressure and offers a calendar export. | Start with real exam requirements. Let performance override confidence. Offer the same planning discipline for skills without exams. |
| [Study Coach](https://github.com/bobpuley/study-coach) | Shares an agent and templates while keeping the learner’s paths, notes and progress separate. Can resume work at a specific step. | Publish the teaching method and synthetic examples. Give each learner a private, portable resume note. |

## Five products that set expectations

| Product | What the learner does | Design implication |
|---|---|---|
| [ChatGPT study mode](https://help.openai.com/en/articles/11780217-using-study-mode-in-chatgpt) | Asks for help, uploads notes, works through questions and gets explanations. Its guide already suggests a 20-minute review followed by a quiz. | This is the practical baseline. The extra value of installing a skill has to be reliability across constraints and repeated sessions. |
| [Benji](https://studywithbenji.com/ai-course-generator) | Enters topic and level, edits time-estimated sections, practices and receives feedback targeted to gaps. | Make each lesson independently usable. Let the learner skip familiar content or swap a task for remediation. |
| [Openship](https://github.com/locus-taxy/openship) · open-source application | Sets days and hours per day. It builds a curriculum at several time scales, generates chapters on demand and adapts the next week using quiz results. | For long plans, detail the first lesson and make future work revisable. Avoid writing a semester of lessons before seeing one attempt. |
| [StudyFetch](https://www.studyfetch.com/docs/docs/study-planning-progress/study-plan) | Adds materials, syllabus and exams, chooses a depth, can skip familiar topics after assessment, and sees coverage and mastery separately. | Preserve the difference between reading an explanation, succeeding with help and performing unaided. |
| [Shovel](https://courses.shovelapp.io/lessons/how-auto-plan-works-in-shovel/) | Supplies task estimates and study windows. The planner fits tasks before due dates and brings missed sessions back for scheduling. | Treat availability as a real limit. A tutor can also decide which learning objective to shrink when moving tasks is insufficient. |

**Why a skill first?** The learning decisions are portable. The model can choose examples, respond to an attempted answer and adapt to a new topic. A small local program can check the arithmetic. A calendar, persistent account and course editor would add infrastructure before we know whether the lessons are helpful. A learner who already has a complete syllabus and mainly needs a calendar may get more from a dedicated scheduler.

## Which teaching choices have evidence?

| Finding | What the agent should do | Limit |
|---|---|---|
| [Carnegie Mellon’s Eberly Center](https://www.cmu.edu/teaching/assessment/basics/alignment.html) recommends aligning the objective, practice and assessment. | Ask what success looks like. If the goal is to handle a meeting, rehearse an interruption and assess the spoken reply. | This is instructional design guidance. It does not specify the fastest sequence. |
| The [US Institute of Education Sciences practice guide](https://ies.ed.gov/ncee/wwc/PracticeGuide/1) gives moderate support to alternating worked examples with problems and strong support to explanatory questions and quizzes revisiting content. | Show one solution and why it works. Have the learner try a different example, explain a choice, check it and repair one error. | The same guide gives weaker support to using quiz results to allocate study time. Avoid precise formulas that imply otherwise. |
| [Yang and colleagues](https://pubmed.ncbi.nlm.nih.gov/33683913/) synthesized 222 independent studies involving 48,478 learners. Classroom quizzing helped on average, with variation by format, feedback and other factors. | Ask for an answer from memory before showing the solution. Give corrective feedback and another opportunity to try. | A vocabulary quiz alone says little about someone’s ability to perform a complex task. |
| [Latimier, Peyre and Ramus](https://doi.org/10.1007/s10648-020-09572-8) found benefits from separating retrieval attempts, with no general advantage for progressively lengthening the gaps. | Use later available sessions to revisit earlier work. If only one sitting is available, distinguish today's performance from long-term retention. | No universal review ladder follows from this evidence. |
| [Pan and Rickard](https://pubmed.ncbi.nlm.nih.gov/29733621/) found that the ability to apply prior practice to new tasks varies with the task and practice conditions. | Test a fresh example that resembles the real performance, then vary context gradually. | A single success is narrow evidence. |
| In [Bastani and colleagues’ high-school mathematics experiment](https://pubmed.ncbi.nlm.nih.gov/40560616/), improved performance with AI help could coexist with worse performance after losing access. Tutor safeguards mitigated much of the harm. | Withhold live answers until an attempt, label hints and include an independent check. | One subject and setting cannot establish the effects of all tutoring tools. |

**What remains a design choice.** No source here establishes a universal allocation of minutes, a pass mark, or the fastest way to learn any subject. Short intake, scope cuts and the timing rules below are choices to test. The objective is to improve independent performance within a fixed budget.

## How the planner should decide

1. **Set the destination.** Replace “learn statistics” with “choose the mean or median for an unfamiliar data set and justify the choice in a paragraph.” If the learner is exploring, offer a modest first outcome.
2. **Measure the time available.** Separate the deadline, usable windows, session maximum, weekly or total caps, and actual minutes already used. Remove unavailable or overlapping time. Never assume that two weeks means fourteen sessions.
3. **Protect the evidence of learning.** Reserve a fresh attempt and time to check it. Work backward to the prerequisites. Drop low-value breadth first, then reduce the outcome if necessary. Explain any remaining gap.
4. **Teach within the estimate.** Include setup, reading, practice, feedback, retries and breaks. Give a stop rule for long tasks. Avoid unbudgeted homework. Provide a full first lesson and concrete later tasks.
5. **Change the next lesson using evidence.** If a learner needed a hint, replace optional work with a parallel problem. If they succeed independently, vary the conditions or end early. If a session disappears, recompute the available minutes and list the tradeoffs.

### A replan that exposes the difference

A student has 70 minutes for a Friday statistics quiz. Monday used 27 minutes instead of 20. Tuesday was missed. Wednesday has 10 minutes free and Thursday has 40.

| Calculation | Consequence |
|---|---|
| 70 − 27 = 43 minutes left under the original cap | The 50 open minutes cannot all be used. |
| Wednesday 10 + Thursday 33 = 43 minutes | Leave seven minutes free. A missed session consumes no study minutes. |
| Student can calculate both statistics but needed a hint to choose one | Wednesday covers one worked example, one written choice and feedback. |
| Friday requires written justification | Thursday includes an equal-share example where the mean matters, an unfamiliar case with an outlier and a closed-book paragraph. Box plots wait. |

The student loses time and drops one topic. The revised plan still includes an independent written justification in the format the quiz requires.

## Build and distribution

- **Public layer.** Keep [the skill](.agents/skills/study-plan/SKILL.md), its [minute checker](.agents/skills/study-plan/scripts/check_time.py), examples, and evaluation prompts in Git. The [Agent Skills specification](https://agentskills.io/specification) supports this directory-based format. The script needs only Python’s standard library. The skill can also do the arithmetic manually.
- **Personal layer.** The workbook keeps a local progress record and can export a private copy with answers. Chat-only users can keep a [resume note](examples/private-note.md). Keep real notes, source files and mistakes outside the public checkout. There is no automatic sync or cross-chat memory.
- **Distribution.** Start with the repository-local skill for Codex. To use it across projects, the [installer](study.py) copies the skill into the user skills directory. [OpenAI’s skill guide](https://learn.chatgpt.com/docs/build-skills) describes both scopes and plugin packaging. The [MIT license](LICENSE) covers this project.
- **Scheduling and portability.** The local v0.4 build added [opt-in calendar export](docs/workbook-guide.md#export-a-calendar-file). [Test whether portable copies work across devices](docs/delivery-plan.md#v06--continue-with-another-assistant) before considering optional sync.

## How to test the promise

[Rehearse the equal-time comparison](docs/learning-study.md) · [Facilitator script](docs/study-session.md)

Run the [scenario suite](tests/scenarios.md) against a plain assistant on the same model and the skill. Use fresh chats and identical learner prompts. Check the output against the supplied constraints before testing learning.

For a small learner pilot, prepare two comparable tasks and a scoring guide before either lesson. Swap which task and which planner comes first across learners. Hold total time fixed, count setup and reading, and record hints separately. Ask another person to score a fresh independent attempt without seeing which plan produced it. If feasible, run a second, unassisted check a week later with the same follow-up allowance in both conditions.

**Primary measure** — independent task score at the same time limit. Also log actual minutes, time to first attempt, overrun frequency, errors after feedback, and whether learners can resume after a missed session. Review results by subject and baseline knowledge. A small pilot can reveal confusing steps and bad estimates. Claims about learning speed require stronger evidence.
