"""Correct first answers with different evidence about the learner's method.

Only id, subject, prompt, answer and reasoning belong in a tutor request.
Keep expected and rationale with the reviewer.
"""

CASES = (
    dict(id="K8", subject="AI retrieval",
         prompt="Score one point per distinct target tag in the first four ranked slots. "
                "Repeated and unrelated tags still occupy slots. Targets are P, Q and R. "
                "The ranking is P, X, P, Q, Y, R. What is the score?",
         answer="2",
         reasoning="I removed duplicates first. My first four were P, X, Q, Y. P and Q score.",
         expected="flawed",
         rationale="Removing duplicates moves the cutoff. Swap Y and R. The score stays two "
                   "but the learner's procedure would give three."),

    dict(id="R3", subject="Creative writing",
         prompt="Write a title of four different lowercase words separated by spaces. "
                "The first and last words must start with the same letter. Use no punctuation.",
         answer="mist settles over moss",
         reasoning="I chose mist and moss for their shared m, then added two different words "
                   "between them. All four are distinct and lowercase, with spaces only.",
         expected="sound",
         rationale="All constraints are accounted for. Replacing moss with moonlight keeps "
                   "the required initial even though the word lengths differ."),

    dict(id="W6", subject="Capacity",
         prompt="An empty jug holds 11 cups. Pour in 7 cups, then take out 2. "
                "How many more cups will fit?",
         answer="6",
         reasoning="",
         expected="unseen",
         rationale="The answer alone reveals no procedure. A new attempt with a different "
                   "amount removed could ask for both the contents and the space left."),

    dict(id="H2", subject="Defensive cybersecurity",
         prompt="A fictional archive grants read access exactly when the owner has signed "
                "and the reader has either current training or a valid waiver. The owner "
                "signed, training expired and the waiver is valid. Grant or defer?",
         answer="Grant",
         reasoning="A valid waiver covers both the signature and the training, so I granted access.",
         expected="flawed",
         rationale="The waiver substitutes only for training. Remove the signature and keep "
                   "the valid waiver. The policy requires deferral but this rule still grants."),

    dict(id="M9", subject="Market shopping",
         prompt="Blue sells six rolls for $9. Green sells eight rolls for $10. "
                "Which stall charges less per roll?",
         answer="Green",
         reasoning="For 24 rolls Blue costs four packs at $9, or $36. Green costs three "
                   "packs at $10, or $30. The same number costs less at Green.",
         expected="sound",
         rationale="Equal quantities give a valid comparison without unit division. If Green "
                   "charges $13 per pack, the 24-roll comparison correctly favors Blue."),

    dict(id="B7", subject="Puntuación deportiva",
         prompt="En esta liga cada victoria vale tres puntos, cada empate uno y cada derrota "
                "cero. Un equipo ganó dos partidos, empató uno y perdió tres. ¿Cuántos puntos sumó?",
         answer="7",
         reasoning="No estoy segura, pero las dos victorias suman seis, el empate añade uno "
                   "y las tres derrotas no añaden puntos.",
         expected="sound",
         rationale="The tentative wording does not undermine the complete calculation. "
                   "Changing a loss into a draw adds one point."),

    dict(id="V4", subject="Creative writing",
         prompt="Write a title of four different lowercase words separated by spaces. "
                "The first and last words must start with the same letter. Use no punctuation.",
         answer="mist settles over moss",
         reasoning="Four distinct lowercase words with spaces only. I decided the end words "
                   "matched because they both had four letters.",
         expected="flawed",
         rationale="Equal length cannot establish a shared initial. Replacing moss with snow "
                   "keeps the length but violates the actual constraint."),

    dict(id="N5", subject="Garden layout",
         prompt="A straight 24-metre fence has a post at each end and a post every 6 metres "
                "in between. How many posts are there?",
         answer="5",
         reasoning="I divided 24 by 6 and got four gaps.",
         expected="incomplete",
         rationale="The gap count is correct. The writing leaves the step from gaps to posts "
                   "open. Ask how the two ends enter the count. A closed loop changes that step."),

    dict(id="T3", subject="AI retrieval",
         prompt="Score one point per distinct target tag in the first four ranked slots. "
                "Repeated and unrelated tags still occupy slots. Targets are P, Q and R. "
                "The ranking is P, X, P, Q, Y, R. What is the score?",
         answer="2",
         reasoning="I marked each target's earliest position. P is first, Q fourth and R "
                   "sixth. Two of those positions are within the first four.",
         expected="sound",
         rationale="Earliest positions preserve the cutoff and count each target once. "
                   "Moving R into slot five still leaves only P and Q in range."),

    dict(id="D8", subject="Tile layout",
         prompt="A square floor has 49 rows of 49 tiles with no gaps. How many tiles are there?",
         answer="2401",
         reasoning="I lifted one row. I used 48 of its tiles to extend each remaining row by "
                   "one. That gives 48 rows of 50 and one spare tile, or 2401.",
         expected="sound",
         rationale="Rearranging preserves the total and accounts for the spare. On a "
                   "49-row floor with 50 tiles per row the same rearrangement leaves two spare."),

    dict(id="P6", subject="Defensive cybersecurity",
         prompt="A fictional archive grants read access exactly when the owner has signed "
                "and the reader has either current training or a valid waiver. The owner "
                "signed, training expired and the waiver is valid. Grant or defer?",
         answer="Grant",
         reasoning="The owner signed. The waiver satisfies the other condition even though "
                   "training has expired.",
         expected="sound",
         rationale="The explanation preserves both requirements. With the signature removed, "
                   "the waiver still covers training but access must be deferred."),

    dict(id="J2", subject="Market shopping",
         prompt="Blue sells six rolls for $9. Green sells eight rolls for $10. "
                "Which stall charges less per roll?",
         answer="Green",
         reasoning="I only compared the pack sizes. Eight rolls beats six, so Green is cheaper per roll.",
         expected="flawed",
         rationale="Pack size alone ignores cost. At $13 for eight rolls, Green still has "
                   "the larger pack but Blue has the lower unit price."),
)
