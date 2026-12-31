# A few days with your own workbook

Freeze one copy, one tutor and your usual study budget for the first three to five sessions. The question is whether you can make a decision on a fresh case after the explanation is gone. Keep notes private. You can do this on your normal subject.

## Before the first session

If you're trying a development checkout, **save a copy with progress** from your current workbook first. Close the old session. Keep the export unchanged. From the checkout root, substitute your filenames and pick a new output name.

```sh
python study.py upgrade "saved.private.html" --output "pilot.private.html"
python study.py resume "pilot.private.html" --codex
```

Check your last answer, current lesson and time remaining. Stop if they differ. The upgrade preserves the questions and feedback already written. The next review uses the checkout’s updated instructions. Use the [portable route](setup.md#review-with-another-model) if you prefer another assistant. Share only material you're allowed to send. Keep real names, workplace records and restricted information out of examples and notes.

Open **Progress → Learning checks**. Find one skill with a prepared return. Choose another skill for the intervening days. If there is no prepared check, arrange a new one with your tutor before starting, or leave that measurement unknown. Upgrading cannot recreate earlier tests. [The listening room](../examples/learning-check.html) is a separate two-visit rehearsal.

## What to do

| Visit | Study normally, with one small addition |
| --- | --- |
| First | Try a question before opening a hint. Write one sentence explaining your choice. Note the expected and actual minutes. Use **Review my work** before starting the next lesson. |
| Next one or two | Work on a different skill. Did the tutor give you a fresh decision? Mark any question you could answer from its title or a previous solution. Note if the tutor assumed a fact you never supplied. |
| After three full days away from the first skill | Return before rereading your notes. Try a different situation unaided. Explain the decisive fact and what would make you change your answer. Record any outside practice or help. If the workbook schedules another priority, record that the check is still pending. |
| A week later if practical | Try another unseen case. Count time from your latest practice on that skill. A successful day-four review restarts the clock. |

A correction after feedback is worthwhile practice. Keep it separate from your first answer. A warm-up immediately after the tutor explained the rule cannot establish delayed recall. Check the gap and first response in Progress.

## Keep notes to one minute

Copy one row per session into a private note. A short paraphrase is enough. If everything worked, record one helpful change.

```text
Day / topic / lesson    Planned vs actual minutes
First try               Correct / missed / unsure / skipped    Help before answering?
My reason               Which fact decided it?
Tutor response          What did it change? Was that justified?
One moment              Useful / repeated / spoiled / assumed / unclear / wrong key
On return               Days since practice, first answer and reason, or pending
```

For an interview, try a different constraint and state what you know, what you would verify and the next decision. For AI engineering, change one evaluation condition and predict whether the original choice still holds. Use synthetic examples.

## When to resume development

Pause for lost work, unexpected sharing, an incorrect key, invented requirements or a blocked review. Save the original and a sanitized reproduction. If a question gives away the answer, mark that check unusable as independent evidence and try a fresh one later. If a pattern recurs, fix the pattern and keep the triggering example as a regression case.

As a personal stopping rule, aim for **nine useful decisions out of the next ten**, no serious failures, a successful save and resume, and one interpretable delayed attempt. A useful decision is clear, answerable from stated facts and requires doing the work. Count flawed questions even when you get them right. A missed answer on a fair task can still count as a useful decision. This is a proposed usability threshold for one learner. It cannot establish a percentage of project completion or clear the [public release checks](release-readiness.md).
