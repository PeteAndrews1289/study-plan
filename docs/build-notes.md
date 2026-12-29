# How Study Plan was built

A learner who can answer after a hint may need a different next exercise from someone who answered unaided. Study Plan keeps both the outcome and the route to it. The workbook can make that decision offline. A connected tutor can then tailor the next example within the time left.

## Who did what

The project owner defined the problem and the constraints. Lessons should work across subjects, fit real study windows, keep the learner’s work in one file and let them decide what another course can use. Codex helped design the approach, implement the code, write documentation and tests, and run the checks. Claude provided critique. Automated runs and AI evaluations are identified separately from human feedback.

## A demo you can repeat

Open [the market workbook](https://peteandrews1289.github.io/study-plan/examples/market.html) in two separate browser profiles with no saved attempts. Choose **Lesson 1**. Leave confidence blank in both.

| First attempt | What happens | Why |
| --- | --- | --- |
| Enter `80`, then **Check my answer** | The workbook asks a second price comparison. Pick Rosa to reach a new challenge. | One unaided calculation is enough to check the next skill. |
| Choose **Hint**, enter `80`, then **Check my answer** | It goes straight to focused practice. | The hint gave a strategy. A fresh task can check whether the learner can apply it independently. |

The browser’s `nextRoute` in the [workbook](../.agents/skills/study-plan/assets/workbook.html) and Python’s `diagnostic_route` in [diagnostics.py](../.agents/skills/study-plan/scripts/diagnostics.py) implement the same starting rules. A wrong first answer or a skip can lead to a worked example. A correct answer marked as a guess still leads to practice. A spoken rehearsal remains self-reported.

Later checks allow retries. The workbook records how many attempts came before the first hint in `hintAfter`. A learner who misses, takes a hint, then answers correctly still has a first miss on record. If the hint came first, the attempt is supported. Older records with a hint and no timing get the cautious interpretation. See [first_outcome](../.agents/skills/study-plan/scripts/confidence.py) and [the regression tests](../tests/test_confidence.py).

## Why the local server sometimes dropped a rejection on Windows

A client can send request headers and body separately. The server could identify an invalid request from the headers and close the connection while the client was still sending the body. On Windows the client could see a connection reset before reading the intended error.

[The fix](https://github.com/PeteAndrews1289/study-plan/commit/fb49fb2) sends the rejection immediately and discards a small, clearly sized POST body. The server allows at most 8 KiB and one 250 ms time budget. It skips the drain for ambiguous lengths, transfer encoding or larger bodies. Rejected content never becomes learner work. [A separate startup fix](https://github.com/PeteAndrews1289/study-plan/commit/41e4d71) avoids reverse DNS lookup when binding to the numeric loopback address.

Run these checks from the repository root with Python 3.8 or later.

```sh
python -B tests/test_server.py -k header_rejections -k hostname_lookup
python -B tests/test_confidence.py
python -B tests/test_learner_cases.py
```

[The browser tests](../tests/browser_diagnostics.py) exercise both market routes with Playwright and Chromium. The [evaluation](tutor-evaluation.md) covers 15 fictional histories. It cannot tell us how quickly people learn or how often a particular device will experience a network error. The [first-use pilot](learner-pilot.md) asks where real learners get stuck.
