# Can a tutor write a genuinely different second question?

**On eight new fictional histories, neither version produced a complete teaching pass.** We kept the two-stage writer out of the product. The [experimental local reviewer](assistant-handoff.md#optional-local-ollama-example) still needs someone to check its work.

Consider Sela. Two squares sharing an edge count as joined. Two squares touching only at a corner do not. Sela had tried a shared edge and asked for one corner case. Both tutors supplied one, then repeated it for the assessed question. Both also got the direction of the original shared edge wrong. A correct response to the second question could come from remembering the first one.

## What we changed

The ordinary adapter asks for a whole review in one response. The experimental writer first drafted feedback and a warm-up, then asked the same model to write a separate assessment with the draft in view. It also shortened the general guide, restricted the exercise formats and assigned time and identifiers in code. The tutor supplied the questions and keys. This experiment changed several things together.

| Cases | Method | Accepted | Rejected | Intervention passed | Opening passed | Lesson passed | All three |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| New eight | Usual | 4 | 4 | 2/4 | 1/4 | 1/4 | 0/8 |
| New eight | Two stages | 5 | 3 | 1/5 | 1/5 | 0/5 | 0/8 |
| Earlier twenty | [Usual, prior run](local-format-trial.md) | 12 | 8 | 7/12 | 3/12 | 1/12 | 1/20 |
| Earlier twenty | Two stages | 17 | 3 | 17/17 | 9/17 | 2/17 | 2/20 |

The three component columns count only structurally accepted responses. Every accepted response was rated. The last column counts all planned attempts. Every structural rejection on the new cases repeated the selected opening verbatim in the proposed lesson. The check catches an exact copy. Rewording the same problem can still pass it.

## New cases

The [histories and criteria](../tests/transfer_learner_cases.py) were prepared separately from the experimental writer. Each row describes a different diagnostic. “Rejected” means the response failed before an AI reviewer saw it.

| Learner | What the next question needed to test | Usual | Two stages |
| --- | --- | --- | --- |
| Vela | Compare admission rules where they differ | Rejected | Repeated a blank badge and misread “at least one” |
| Bram | Track the intermediate state when two paper-strip moves occur | Rejected | Stopped the answer key after the first move |
| Edda | Distinguish a missing fact from an explicit denial | Rejected | Left out the unsettled case |
| Jori | Ask for an original poem before a self-check | Missed the learner’s revision | Treated a corrected word as still incorrect |
| Kito | Check whether the sample was in front as reported | Rejected | Rejected |
| Oren | Trade in complete groups and account for leftovers | Gave away the assessed result | Rejected |
| Rumi | Apply two joining rules in one invented word | Wrote different results in the key and explanation | Rejected |
| Sela | Compare a shared edge with touching corners | Repeated the board | Repeated the board |

## How to use these cases

Run `python tools/evaluate_tutor.py export .private/transfer --suite transfer` in the extracted project. Follow the [scoring instructions](evaluating-tutors.md) with that directory. Share only individual requests with the tutor. The default `all` preserves the existing 20-case cohort. The new eight are now public. Reserve fresh material before testing a new method on unfamiliar tasks.

The tutor instructions now call the profile control **See your work**. For the exact request wording used in this trial, export from [the original revision](https://github.com/PeteAndrews1289/study-plan/tree/8183067).

Check a proposed answer by hand. First solve the opening and the assessment. Then apply the learner’s earlier mistake to each. If it still gives the right answer, the result cannot tell you which method the learner used. For open-ended work, check what evidence the rubric actually permits. Keep a learner’s self-report separate from an observed performance.

## Limits of the comparison

On 30 December 2026 we used [the earlier source](https://github.com/PeteAndrews1289/study-plan/tree/10a25b7) with the [original eight-case exporter](https://github.com/PeteAndrews1289/study-plan/tree/8183067), the same local third-party 27B derivative (digest prefix `e3d193f9faf1`), Ollama 0.40.26, temperature 0, a 16,384-token context and up to 2,400 generated tokens **per call**. The two-stage method had a larger possible total. The paired batches used identical requests, shuffled with seed `20261230`, alternating which method went first. One attempt each, no repairs. The earlier 20 were a separate development run against the same request files as the [earlier comparison](local-format-trial.md). The two-stage method made 39 calls for those 20 requests. One needed feedback only.

Separate AI reviewers saw accepted responses under neutral labels, with evidence and scoring criteria. They might infer the method or disagree. For example, one reviewer credited the poem rubric even though the lesson reused the opening assignment. Giving that component a failure would leave the overall result unchanged. Some predefined probes were narrower than the learner’s request, especially for Bram, Oren and Rumi. Other diagnoses could have worked. These are teaching judgments on drafts from one model. They tell us nothing about actual learner improvement, and the two-stage prototype is not distributed with this release.
