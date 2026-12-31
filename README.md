# Study Plan

**v1.0.0-alpha.6 preview** · [What changed](CHANGELOG.md) · [Recovery tools](docs/workbook-recovery.md) · [Pending field tests](docs/release-readiness.md) · [Stable downloads](https://github.com/PeteAndrews1289/study-plan/releases/latest)

**[Try the museum lesson](https://peteandrews1289.github.io/study-plan/examples/archive.html)** · [Make a course](https://peteandrews1289.github.io/study-plan/plan.html) · [All lessons](https://peteandrews1289.github.io/study-plan/) · [Compare four learners](https://peteandrews1289.github.io/study-plan/#tutor) · [Download v1.0.0-alpha.6](https://github.com/PeteAndrews1289/study-plan/releases/download/v1.0.0-alpha.6/study-plan-v1.0.0-alpha.6.zip) · [Setup](docs/setup.md)

Build a workbook around your goal and schedule. **Offline**, extract the project and open `site/index.html`. In the nine-minute museum lesson, examine an envelope and a notebook. Which date can you defend on a museum label?

**What do you remember a few days later?** Try [The listening room](https://github.com/PeteAndrews1289/study-plan/releases/download/v1.0.0-alpha.6/learning-check.html) offline. Open **Progress → Learning checks** to compare your first attempts before teaching, after practice and on a different case when you return. [Try a week with your own workbook](docs/personal-review.md).

**Offline labs** · [Brief a defensive incident in 25 minutes](https://github.com/PeteAndrews1289/study-plan/releases/download/v1.0.0-alpha.6/defensive-cyber.html) · [Audit an AI assistant in 30 minutes](https://github.com/PeteAndrews1289/study-plan/releases/download/v1.0.0-alpha.6/ai-engineering.html). Open the downloaded HTML and return four days later for a fresh case. [Adapt either lesson](docs/labs/README.md).

**What if you get the right answer for the wrong reason?** Ask the tutor to [test your reasoning](docs/workbook-guide.md#test-my-reasoning) or request a direct explanation. The workbook keeps your original score. A later exercise checks whether the same shortcut would still work.

In a [44-case teaching trial](docs/teaching-reliability.md) with fictional learners, AI reviewers passed 33 Codex responses and 34 Claude responses. Both tutors also identified all 12 methods in a [focused reasoning check](docs/right-answer-wrong-reason.md). Human learning outcomes remain unmeasured.

[Try reviewing four tutor replies](docs/teaching-evaluation.md#try-the-review-desk) or compare how your assistant responds to the same answer reached in two different ways.

[![A photograph and a postmarked envelope next to a question about the museum label.](docs/museum.png)](https://peteandrews1289.github.io/study-plan/examples/archive.html)

## Make your own course

[Prepare a request](https://peteandrews1289.github.io/study-plan/plan.html), [edit a starter](docs/make-a-course.md) or open the extracted folder in a compatible assistant and try this.

```text
$study-plan I have 12 minutes today and 12 tomorrow.
I can order coffee in Spanish from a script.
Help me answer the server’s next question without looking down.
```

The examples use prepared feedback and save progress in your browser. To have an AI tutor review your answers and write the next lesson in the same workbook, [choose a review setup](docs/setup.md#choose-a-setup). You can [change tutors](docs/assistant-handoff.md), [move a copy to another device](docs/device-transfer.md) and decide [what carries between courses](docs/workbook-guide.md#choose-what-carries-over).

[Printmaking](https://peteandrews1289.github.io/study-plan/examples/press.html) · [Python with AI](https://peteandrews1289.github.io/study-plan/examples/python-with-ai.html) ([review walkthrough](docs/setup.md#review-with-another-model)) · [Private voice rehearsal](https://peteandrews1289.github.io/study-plan/examples/visuals/rehearsal.html) · [Map puzzles](https://peteandrews1289.github.io/study-plan/examples/visuals/maps.html) · [Film editing](https://peteandrews1289.github.io/study-plan/examples/visuals/compare.html)

## How it was built

I chose to support multiple assistants and keep each course in one portable file. Codex helped design and implement the skill, write tests and run checks. Claude and Gemini Neon provided feedback. [See how two tutors handled repeated questions and answer cues](docs/question-quality-trial.md). [See how hint timing affects a lesson and how the Windows server fix was tested](docs/build-notes.md).

[Workbook guide](docs/workbook-guide.md) · [Privacy](docs/privacy.md) · [Learner pilot](docs/learner-pilot.md) · [Roadmap](ROADMAP.md) · [Research](RESEARCH.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)
