# Can we call this v1.0?

**The v1.0 release is on hold.** The software has been exercised with invented answers. We still need observations from people using it. See the [release criteria](delivery-plan.md#v10--publish-the-supported-version).

## What we have checked

- The [question review](question-quality-trial.md) followed 32 first lessons and 16 targeted retests through the workbook. Both tutors still repeated decisions after the changes. The [personal pilot](personal-review.md) can identify problems in ordinary use. It cannot clear the independent learning and device checks.

- The [44-case comparison](teaching-reliability.md) and [12-case reasoning check](right-answer-wrong-reason.md) cover correct answers reached through different methods. The tutor still needs to judge when a new situation really tests a different decision.
- The [alpha.5 evaluation](teaching-evaluation.md) adds paired reasoning and a detailed lesson review. The [reasoning trial](live-reasoning-trial.md) exposed unnecessary follow-ups. In the [complete lesson trial](live-lesson-trial.md), both tutors sometimes gave away the reasoning they later asked the learner to explain. The revised guidance helped on selected retests.
- In a [first-submission check](answer-review-trial.md), Codex and Claude each identified the intended result and reasoning status on eight fictional responses in a single lesson. Independent human review and new cases are still needed.

- [Two assistants continued a course](assistant-handoff.md) in a controlled trial. The [20 fictional cases](tutor-trials.md) show how often a draft still failed the teaching review. A [40-draft local experiment](local-format-trial.md) found no reason to switch formats.
- An [eight-case transfer trial](transfer-trial.md) found that a two-stage writer still repeated exercises and made mistakes in its keys. Review the teaching independently.
- The [study rehearsal](learning-study.md) exercises the timer, blind scoring and missing follow-ups. Learner retention remains unmeasured.
- [Older exports](workbook-recovery.md), [long courses](workbook-limits.md) and a [Windows to Linux transfer](device-transfer.md) survived specific automated tests. The linked records identify the revisions tested. Linux WebKit does not establish iPhone support.

## What you can try

| Route | What has been exercised | What still needs a person |
| --- | --- | --- |
| [Offline lesson](workbook-guide.md#try-a-lesson) | Chromium opens prepared lessons, records answers and restores downloaded copies. | Start without help, explain the next step and compare the printed lesson. |
| [Move an export](device-transfer.md) | A Windows Chromium export continued on three Linux browser engines using one fictional exercise. | Finish a desktop to phone to desktop transfer. Local file handling and download support vary by device. |
| [Upgrade a saved workbook](workbook-recovery.md#upgrade-on-a-duplicate) | The new command checks a rebuilt copy before publishing it to a new filename. Only work saved in the original file is included. | Verify real workflows on the intended filesystems with a backup. |
| [Review with a tutor](assistant-handoff.md) | Two specific assistants completed handoffs. A simulated reply also exercises the packaged command. | Check the generated teaching and every claim. Each provider, model and adapter can behave differently. |
| [Voice practice](workbook-guide.md#rehearse-aloud) | Rehearsals work with a text route. Browser checks use simulated input. | Use a physical microphone, decline access, play a clip and delete it. |
| [Keyboard and screen reader](release-testing.md#check-access-on-a-real-device) | Browser tests check focus, names and layout. | Listen to the announcements and complete the tasks with assistive technology. |

**For everyday use**, choose the [stable download](https://github.com/PeteAndrews1289/study-plan/releases/latest). To check this preview, use the [matching project](setup.md) and its own offline examples. The public gallery follows the stable branch. Never run a study or file recovery test with someone else's workbook.

## Open decisions

| Check | State | Public record |
| --- | --- | --- |
| First use | UNKNOWN | — |
| Equal time | UNKNOWN | — |
| Devices and access | UNKNOWN | — |
| New installation | UNKNOWN | — |
| Supported release | UNKNOWN | — |

**First use.** Follow the [ten-minute script](learner-pilot.md). Record how many first-time volunteers started unaided by minute seven and could explain the choice. Include unfinished sessions. Retest an observed fix with fresh volunteers.

**Equal time.** Run the [comparison](study-session.md) separately. Use the same model and budget. Have a scorer who cannot see the condition assess fresh, unaided tasks immediately and about a week later. Include actual time, assistance, missed checks, denominators and limitations. A tie or an unfavorable result counts as evidence.

**Devices and access.** Have independent testers [check the claimed combinations](release-testing.md#check-access-on-a-real-device) with fictional work. Include a long course, keyboard, screen reader, narrow screens, microphone choice, print and an [offline desktop and phone round trip](device-transfer.md). Record exact versions and failures.

**New installation.** Watch a new user follow [setup](setup.md) from the candidate ZIP, finish a lesson, save, recover a copy, resume and [change tutors](assistant-handoff.md). Check earlier answers, credit and minutes after the change.

**Supported release.** Match the archives, gallery, support table, format and recovery instructions to the tested revision. Fix or withdraw paths that expose private data, lose work, block essential access or grant unsupported credit. Label experimental paths. After publication verify downloads and live examples and keep the previous version available.

## Update this record

Keep **UNKNOWN** until observed. Use **BLOCKED** for an unresolved problem. Choose **CLEAR** only after review and link the public record in that row. Link to a Markdown file in this folder, for example `[First sessions](field-report.md)`. Include the tested build, scope and limitations. Reopen affected checks when behavior changes.

Keep all session files, private notes, answers and identifiers outside Git. Ask separately for participation and publication. Follow each protocol’s [reporting limits](learning-study.md#interpret-the-results). If results cannot be shared safely, record the limitation without disclosing counts or identifying details.

Prepare test archives [without a tag](release-testing.md#build-and-verify-downloads). Before creating a Git tag, run `python -B tools/package_release.py ../release-100 --tag v1.0.0` on the clean final revision using an empty output folder. For that explicit tag the packager checks all five decisions and their linked records. It cannot confirm consent, assess findings, prevent someone from creating a tag directly or publish anything.
