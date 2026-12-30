# Can we call this v1.0?

**The v1.0 release is on hold.** The software has been exercised with invented answers. We still need observations from people using it. See the [release criteria](delivery-plan.md#v10--publish-the-supported-version).

## What we have checked

- [Two assistants continued a course](assistant-handoff.md) in a controlled trial. The [20 fictional cases](tutor-trials.md) show how often a draft still failed the teaching review. A [40-draft local experiment](local-format-trial.md) found no reason to switch formats.
- The [study rehearsal](learning-study.md) exercises the timer, blind scoring and missing follow-ups. Learner retention remains unmeasured.
- [Older exports](workbook-recovery.md), [long courses](workbook-limits.md) and a [Windows to Linux transfer](device-transfer.md) survived specific automated tests. The linked records identify the revisions tested. Linux WebKit does not establish iPhone support.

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
