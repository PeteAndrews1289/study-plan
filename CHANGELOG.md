# Changelog

## Unreleased · Learner profiles, knowledge maps, teaching approaches, course memory and portable reviews

- Choose what to carry to a new course. Preview a private memory file, keep selected items for one path and forget them individually. An imported teaching preference can guide the first explanation without adding any attempts.

- Compare teaching approaches for a recurring skill. See first attempts, request a change or set a preference in the workbook. Reviewers keep the unseen check intact. Try [the neighborhood fair](examples/ratios.html).

- Follow skill prerequisites in Progress and see the attempts behind each recommendation. A short check fits inside the next lesson. Learner corrections take priority, and a skip earns no credit. Try the market and Spanish examples.

- Inspect the evidence behind a suggestion, then confirm, correct, dismiss or remove it. Export or reset the profile for one study path. Original work and historical reviews stay in the workbook.
- Choose a different warm-up before starting the next lesson. Corrections take priority over confidence-based recommendations while preserving required checks and the time budget.
- Review a saved workbook through [private JSON files](docs/setup.md#review-with-another-model) or an explicitly selected Python adapter. Codex remains available. A stale or mismatched reply leaves the workbook unchanged.

## 0.2.0 · Adaptive lessons and source checks

Start with a short diagnostic, see which objectives need practice and let your next lesson respond to what you tried. [Download v0.2.0](https://github.com/PeteAndrews1289/study-plan/releases/download/v0.2.0/study-plan-v0.2.0.zip) or [update an existing installation](docs/setup.md#backups-updates-and-removal).

- Rate your confidence before a check if you like. In Progress, compare predictions with first attempts by objective. See hints, retries and practical self-checks separately.
- Adapt the next warm-up within the planned time. Requests for another try or a slower pace take priority over a harder challenge. Save an optional response for the following review. [See the 15-learner evaluation](docs/tutor-evaluation.md).
- Fix a Windows connection reset when the local workbook server rejects a small request before its body arrives.
- Find readings in chat, record what each source supports and check editions, applicability and review dates. Try the new [Pluto example](examples/pluto.html).
- Keep disputed, superseded, out-of-scope and overdue material out of grading. Continue independent tasks in the same lesson.
- Audit saved evidence offline. Apply a researched refresh to untouched lessons with a backup, preserving earlier attempts and source records.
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
