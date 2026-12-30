# Study Plan

**[Try it now](https://peteandrews1289.github.io/study-plan/examples/market.html)** · [All lessons](https://peteandrews1289.github.io/study-plan/) · [Download v0.3.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.3.0/study-plan-v0.3.0.zip) · [Setup](docs/setup.md)

Turn a goal and time budget into an interactive workbook. In the market demo, try **Lesson 1** with and without a hint. The same correct answer leads to different practice.

**13 of 15** first drafts for fictional learners passed a separate AI review of teaching decisions. [Replay the evaluation and see the two misses](docs/tutor-evaluation.md). Learning outcomes with real people remain unmeasured.

![A fictional learner’s first attempts after two kinds of explanation, with a suggestion to try a diagram next](docs/teaching.png)

## Make your own course

Open the extracted folder in Codex and start a new chat, or give a compatible assistant [the skill instructions](.agents/skills/study-plan/SKILL.md).

```text
$study-plan I have 12 minutes today and 12 tomorrow.
I can order coffee in Spanish from a script.
Help me answer the server’s next question without looking down.
```

The examples use prepared feedback and save progress in your browser. To have an AI tutor review your answers and write the next lesson in the same workbook, [choose a review setup](docs/setup.md#choose-a-setup). You decide [what carries between courses](docs/workbook-guide.md#choose-what-carries-over).

**Local previews** · [v0.4 scheduling and retention](docs/setup.md#try-v040-locally) · [v0.5 mock practice](docs/workbook-guide.md#try-a-mock-exam-or-interview) · [Interactive lessons](docs/workbook-guide.md#try-a-graph-timeline-or-scenario) · [Adaptive visuals](docs/workbook-guide.md#try-adaptive-visual-teaching) · [Maps](docs/workbook-guide.md#try-an-interactive-map). These are unreleased.

## How it was built

I wanted a tutor that could teach different subjects, fit a learner’s actual schedule and keep their work in one place. I chose to support multiple assistants and let learners control what carries over. Codex helped design and implement the skill, write tests and run checks. Claude provided feedback. [See how hint timing affects a lesson and how the Windows server fix was tested](docs/build-notes.md).

[Workbook guide](docs/workbook-guide.md) · [Learner pilot](docs/learner-pilot.md) · [Roadmap](ROADMAP.md) · [Research](RESEARCH.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)
