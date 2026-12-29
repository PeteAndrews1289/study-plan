# Study Plan

**[Try it now](https://peteandrews1289.github.io/study-plan/examples/market.html)** · [All lessons](https://peteandrews1289.github.io/study-plan/) · [Download v0.3.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.3.0/study-plan-v0.3.0.zip) · [Setup](docs/setup.md)

Turn a goal and a time budget into an interactive workbook. Try **Lesson 1** in the market demo. Answer the first question on your own or ask for a hint. Even with the same correct answer, you’ll get different practice.

**13 of 15** complete first drafts passed a separate AI review for 15 fictional learners. [See the two misses and replay the evaluation](docs/tutor-evaluation.md). The evaluation tested teaching decisions. Learning outcomes with real people remain unmeasured.

![A fictional learner’s first attempts after two kinds of explanation, with a suggestion to try a diagram next](docs/teaching.png)

## Make your own course

Open the extracted folder in Codex and start a new chat, or give a compatible assistant [the skill instructions](.agents/skills/study-plan/SKILL.md).

```text
$study-plan I have 12 minutes today and 12 tomorrow.
I can order coffee in Spanish from a script.
Help me answer the server’s next question without looking down.
```

The examples use prepared feedback and save progress in your browser. To have an AI tutor review your answers and write the next lesson in the same workbook, [choose a review setup](docs/setup.md#choose-a-setup). You decide [what carries between courses](docs/workbook-guide.md#choose-what-carries-over).

## How it was built

I wanted a tutor that could teach different subjects, fit a learner’s actual schedule and keep their work in one place. I chose to support multiple assistants and let learners control what carries over. Codex helped design and implement the skill, write tests and run checks. Claude provided feedback. [See how hint timing affects a lesson and how the Windows server fix was tested](docs/build-notes.md).

[Workbook guide](docs/workbook-guide.md) · [Learner pilot](docs/learner-pilot.md) · [Roadmap](ROADMAP.md) · [Research](RESEARCH.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)
