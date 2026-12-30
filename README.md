# Study Plan

**Recovery preview.** [Try a duplicate](docs/workbook-recovery.md) before upgrading. Physical device checks and participant results remain pending. [Current regular release](https://github.com/PeteAndrews1289/study-plan/releases/latest).

**[Try it now](https://peteandrews1289.github.io/study-plan/examples/market.html)** · [All lessons](https://peteandrews1289.github.io/study-plan/) · [Download v0.9.0-beta.1](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.9.0-beta.1/study-plan-v0.9.0-beta.1.zip) · [Setup](docs/setup.md)

Turn a goal and time budget into an interactive workbook. In the market demo, try **Lesson 1** with and without a hint. The same correct answer leads to different practice.

An AI reviewer passed **16 of 20** first Codex drafts for fictional learners. Only **1 of 20** local drafts passed. [See every case](docs/tutor-trials.md) and the [earlier 13 of 15](docs/tutor-evaluation.md). Human learning outcomes remain unmeasured.

[![Two visits to the market. Start with the price per piece and return to explain your choice.](docs/market.png)](https://peteandrews1289.github.io/study-plan/examples/market.html)

## Make your own course

Open the extracted folder in Codex and start a new chat, or give a compatible assistant [the skill instructions](.agents/skills/study-plan/SKILL.md).

```text
$study-plan I have 12 minutes today and 12 tomorrow.
I can order coffee in Spanish from a script.
Help me answer the server’s next question without looking down.
```

The examples use prepared feedback and save progress in your browser. To have an AI tutor review your answers and write the next lesson in the same workbook, [choose a review setup](docs/setup.md#choose-a-setup). You can [change tutors](docs/assistant-handoff.md), [move a copy to another device](docs/device-transfer.md) and decide [what carries between courses](docs/workbook-guide.md#choose-what-carries-over).

**More to try** · [Museum records](https://peteandrews1289.github.io/study-plan/examples/archive.html) · [Private voice rehearsal](https://peteandrews1289.github.io/study-plan/examples/visuals/rehearsal.html) · [Map puzzles](https://peteandrews1289.github.io/study-plan/examples/visuals/maps.html) · [Film editing](https://peteandrews1289.github.io/study-plan/examples/visuals/compare.html)

## How it was built

I chose to support multiple assistants and keep each course in one portable file. Codex helped design and implement the skill, write tests and run checks. Claude provided feedback. [See how hint timing affects a lesson and how the Windows server fix was tested](docs/build-notes.md).

[Workbook guide](docs/workbook-guide.md) · [Privacy](docs/privacy.md) · [Learner pilot](docs/learner-pilot.md) · [Roadmap](ROADMAP.md) · [Research](RESEARCH.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)
