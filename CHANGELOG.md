# Changelog

## Unreleased · v0.2.0 in development

- Define learning objectives with stable IDs, observable criteria and optional readings. Inspect the latest check and earlier evidence for each objective in Progress.
- Use one or two optional checks inside lesson one. Hints, confidence, results and practical self-checks can change the first exercise. The chosen route survives a reload and a portable save.
- Give the tutor the exercises the learner saw. Preserve required objectives, practical assessments, prepared checks and assigned readings when adapting a lesson.
- Try the new market and storytelling workbooks. Existing v0.1.0 courses keep their original openings and saved records.

## 0.1.0 · Initial release

Study Plan creates personal lessons from a topic, a starting point and the time available. This release includes a Codex skill, a browser workbook and four courses you can try without an account.

### For learners

- Build a timed course, practice in chat or open a standalone workbook.
- Try Spanish, drawing, reading Python with AI or an illustrative Air National Guard cyber board rehearsal.
- Record attempts, hints, self-checks, reflections and actual minutes. Export a portable progress copy.
- Use the optional **Review my work** button to request feedback and adapt the next unstarted lesson in the same local file.

### For contributors

- Install the skill per project or per user with [study.py](study.py). Check the environment with `python study.py doctor`.
- Build and validate courses with Python’s standard library. Run the automated tests without an AI account.
- Use [teaching scenarios](tests/scenarios.md) to evaluate judgment and [the roadmap](ROADMAP.md) to pick a contribution.

### Current limits

Direct review requires a compatible signed-in Codex CLI and uses Codex allowance. Offline exercises use prepared feedback. Practical work and speech rely on learner reports unless the work can be inspected. Research happens during course creation when tools are available. The review button does not refresh sources, access the original chat or sync devices.
