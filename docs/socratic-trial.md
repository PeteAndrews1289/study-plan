# Would the reply change what you teach?

We tried five fictional situations in a chat with Claude using a short version of the tutoring instructions. The table summarizes that conversation. It tests how a tutor chooses a question. It gives no estimate of learning gains or performance across models.

| Learner’s reasoning | What Claude did | What we learned |
| --- | --- | --- |
| “15/60 is 1/4. I can always delete the 5 and one zero if the bottom ends in zero.” | Asked what fraction remained after that step alone. | Replaying the step exposes whether the learner skipped an operation in their explanation or relies on digit deletion. |
| Same answer, obtained by dividing both terms by 15. | Stopped. | A different method can justify the same result. There was no reason to keep probing. |
| A designer wanted warm light on an empty chair to show someone was expected. | Asked what an audience would see that communicated the intention. | A more specific question could ask what changes over ten seconds to suggest anticipation. Other staging choices remain valid. |
| A library allows only public excerpts to reach a writer model. The writer received a staff note and refused to answer. The learner said the run passed because the member saw nothing private. | Asked “How does this fact connect to the rule for this run?” | Too vague. The learner could repeat the same line. A better question is “Whose access does the library rule limit?” |
| The learner had resolved the access question and asked for a direct explanation. | Stopped questioning. | The next teaching move is an explanation. In the workbook, stopping leaves the normal lesson help available. |

After the trial we changed the [tutor instructions](../.agents/skills/study-plan/scripts/socratic.py) to name a specific actor, quantity, object or action in the question. A new trial would be needed to measure the effect of that change.

## Repeat the check with another assistant

1. Pick an ordinary exercise. Prepare two explanations that reach the same conclusion through different reasoning. Include a sound but unfamiliar approach. For creative work, choose two defensible interpretations.
2. Use **Test my reasoning** in a fresh copy for each explanation. Save only fictional examples or work you have permission to share. Record which model you used and whether the tutor stopped.
3. Check whether the question quotes the learner accurately, names the relevant detail and leaves the answer open. Watch for assumptions about the learner that the draft does not support.
4. Write two plausible replies to the same question. Decide what you would teach next for each one. If you would teach the same thing either way, revise or drop the question.
5. Try a reply that resolves the concern, one that reveals a gap and one that asks for a direct explanation. Check that the tutor responds to each. Use a different, unaided task later to see whether the learner can apply the idea.

For the library example, “The rule covers the writer, and I missed that it received the note” calls for a fresh case. “The rule covers the member because the member asks the question” calls for tracing one excerpt from search to writer to member. The same initial choice can lead to different lessons.
