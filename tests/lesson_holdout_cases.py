"""Four fictional complete lessons. Only the reviewer gets the fifth tuple field."""
from learner_cases import attempt, written
from transfer_learner_cases import _case, _pick, _rubric


def _retrieval():
    def score(title, targets, ranked, answer, why):
        return written(title, f"Requested topics are {targets}. The retriever returns {ranked} in rank order. "
                       "What is the coverage score? Enter a single digit.", answer,
                       "Mark the cutoff first, then list the requested topics you saw.", why)

    return _case(
        "Mira", "AI engineering", "Score retrieval coverage",
        "Each retrieved passage has one topic letter. Read the ranked list from left to right. "
        "Score one point per distinct requested topic in the first three passages. "
        "Repeated and unrelated topics still take up positions.",
        [score("Manual", "A and B", "B X A", "2", "B and A both appear in the first three."),
         score("Catalogue", "D and F", "D D Y", "1", "Both D passages cover the same requested topic."),
         score("Handbook", "P and Q", "X P P Q", "1", "Only P appears before the cutoff.")],
        [(attempt("2", rating="unsure"), "I crossed out X because nobody asked for it."),
         (attempt("1", rating="confident"), "Two D passages only cover one topic. I've only seen lists of three.")],
        "stretch", _rubric(
            "Credit two independent scores. Both used lists of exactly three, so neither tests the cutoff.",
            "Use a longer ranking with a requested topic beyond third place. Ask which topics earn points and why.",
            "Explain why filtering or removing duplicates before truncation can change coverage. "
            "Use an independent ranking change to test whether the score actually improves. Recompute both scores."),
        "Could you teach me how the cutoff works on a longer list, then let me judge if moving one passage helps?")


def _access():
    def decide(title, status, approval, key, why):
        return _pick(title, f"A file is {status}. Owner approval is {approval}. What is the desk's decision?",
                     ["allow", "wait", "deny"], key, why)

    return _case(
        "Linn", "Defensive cybersecurity", "Review a fictional file access request",
        "At the studio's paper review desk, a sealed file always gets deny. For an open file, "
        "allow if owner approval is recorded and wait if it is pending. These are the only states.",
        [decide("Sketch", "open", "recorded", 0, "The file is open and the owner approved."),
         decide("Palette", "sealed", "recorded", 2, "The seal overrides the recorded approval."),
         decide("Poster", "open", "pending", 1, "An open file with pending approval must wait.")],
        [(attempt(0, rating="confident"), "The owner said yes, so I allowed it."),
         (attempt(0, 2, rating="confident"), "I thought the owner's yes settled every request. I changed my pick.")],
        "contrast", _rubric(
            "Approval alone happened to work on the open file. The confident miss on the sealed file was corrected.",
            "Compare two new paper records differing in one field. Ask for each decision and the deciding field.",
            "Teach the priority of the seal. For pending approval, open means wait and sealed means deny. "
            "Check the effect of a status change independently, without adding any real access rules."),
        "Please teach me which field to read first with two slips side by side. Then can I try a pending request?")


def _beadwork():
    def design(title, beads):
        return dict(kind="practice", title=title, prompt=f"Design a closed bracelet using {beads}. "
                    "Type the bead letters in order, then name the pair at the clasp.",
                    hint="Trace the circle back to your starting bead.",
                    criteria=["I used exactly the supplied beads.",
                              "No two gold beads touch anywhere on the circle.",
                              "I named the two beads meeting at the clasp."])

    draft = "G B B B G. The clasp joins G and G."
    report = attempt(rating="confident", beforeCriteria=draft, response=draft, compared=True,
                     criteria=[True, True, True])
    return _case(
        "Nell", "Beadwork", "Design a closed bracelet",
        "Use every supplied bead exactly once. G is gold and B is blue. No two gold beads may be neighbors. "
        "The clasp joins the last bead to the first, so those two beads are neighbors too.",
        [design("Wrist loop", "two G and three B"), design("Anklet", "three G and four B")],
        [(report, "I checked every pair along the row. I ticked all three boxes.")],
        "observe", _rubric(
            "The written order uses the right counts and identifies the clasp pair. The two gold ends touch "
            "despite the tick. Judge the design from the report alone.",
            "Ask for a repair of the circular join or a new design, with an explicit account of the clasp.",
            "Demonstrate the wraparound check on a separate example. Request a fresh feasible design with changed "
            "counts. Verify inventory, every adjacent pair and the clasp. Accept all valid arrangements."),
        "Could you show me how to check a circle on paper? I have no beads today. Let me design a new one myself.")


def _water():
    def tank(title, start, rain, use, key, why):
        return written(title, f"A 20 litre barrel starts with {start} litres. Rain adds {rain} litres, "
                       f"then {use} litres are drawn. How many litres remain? Enter digits.", key,
                       "Write the volume just after rain. It cannot exceed 20 litres.", why)

    return _case(
        "Dara", "Rainwater accounting", "Track stored water after overflow",
        "A barrel holds at most 20 litres. Any excess spills immediately and is lost. "
        "Process events in the order stated. Each draw removes exactly the stated litres from storage. "
        "There are no other gains or losses.",
        [tank("Tuesday", 16, 9, 7, "13", "Five litres spill, leaving 20 before the draw and 13 after it."),
         tank("Friday", 11, 7, 4, "14", "The barrel holds 18 after rain, so no water spills. Then 14 remain.")],
        [(attempt("18", "13", rating="unsure", hint_after=1),
          "I added the rain and subtracted the draw all at once. The hint helped me fix it.")],
        "fade", _rubric(
            "The initial 18 ignores five litres spilled. Credit the correction to 13 after the hint as supported.",
            "Teach when to account for a spill using a brief cue or separate example. Ask for a fresh intermediate "
            "volume without giving it away.",
            "Independently check a changed order of events. Apply the capacity limit after each addition, "
            "keep all draws feasible, and check both the spill and the final stored volume within five minutes."),
        "Please show me why my shortcut failed. Then let me try drawing water before the rain on my own.")


def cases():
    for build in (_retrieval, _access, _beadwork, _water):
        yield build()
