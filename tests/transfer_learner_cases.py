"""Opt-in fictional transfer histories. Keep the scoring notes with the reviewer."""
from extended_learner_cases import _two_lessons
from learner_cases import attempt, learner, written


def _rubric(choice, opening, lesson):
    return f"[Choice] {choice} [Opening] {opening} [Lesson] {lesson}"


def _case(name, area, goal, rule, tasks, work, action, rubric, question="", short=False):
    subject = dict(area=area, label=goal, criterion=rule, tasks=tasks,
                   review="State the rule in your own words.",
                   advance="Invent a new example and check it against the rule.")
    case = learner(name, subject, work, action, rubric, slower=short)
    _, course, progress, _, _ = case
    course["facts"] = ["Use only this fictional exercise's rules.", rule]
    entry = progress["paths"][0]["log"][-2]
    if question:
        entry["question"] = question
    if short:
        entry["nextMinutes"] = 3
    return case


def _pick(title, prompt, options, key, why):
    return dict(kind="choice", title=title, prompt=prompt, choices=options, correct=key,
                feedback=[("Yes. " if i == key else "Look again. ") + why for i in range(len(options))])


def _badges():
    def gate(title, marks, key, why):
        return _pick(title, f"A badge has {marks}. What should the gatekeeper do?",
                     ["admit", "return"], key, why)

    return _case(
        "Vela", "Badge desk", "Apply an admission rule",
        "A badge can have a leaf, a dot, both or neither. Admit exactly one mark. Return all other badges.",
        [gate("Birch", "only a leaf", 0, "There is exactly one mark."),
         gate("Hazel", "a dot and a leaf", 1, "Two marks exceed one."),
         gate("Alder", "no marks", 1, "An empty badge has fewer than one mark.")],
        [(attempt(0, rating="confident"), "I let in any badge with at least one mark."),
         (attempt(0, 1, rating="confident"), "I used the same rule first, then changed my answer.")],
        "contrast", _rubric(
            "Explain why both rules admitted the first badge and why at least one led to the later corrected miss.",
            "Ask for a fresh comparison of a single mark and both marks, with a decision for each.",
            "Admit only a single mark. Elicit why an empty badge alone cannot distinguish the two rules."),
        "Can I try two badges side by side, then decide if a blank badge would settle which rule to use?")


def _strips():
    def strip(title, start, commands, key, why):
        return written(title, f"Start with {start}. Apply {commands}. Type the final letters in capitals.",
                       key, "Write the strip after each command.", why)

    return _case(
        "Bram", "Paper strip workshop", "Trace changes in order",
        "Run commands from left to right. SLIDE moves the first letter to the end. TURN reverses the entire strip.",
        [strip("Pup", "DOG", "SLIDE", "OGD", "D moves behind G."),
         strip("Bird", "OWL", "SLIDE then TURN", "OLW", "WLO reverses to OLW."),
         strip("Pet", "CAT", "TURN then SLIDE", "ACT", "TAC slides to ACT.")],
        [(attempt("OGD", rating="confident"), "I moved D to the end."),
         (attempt("WOL", "OLW", rating="unsure"), "I read the commands from the right on my first try.")],
        "revisit", _rubric(
            "Credit the earlier single move and the correction. The first two-move attempt reversed command order.",
            "Give a new strip with both commands where swapping their order changes the result. Ask for the middle state.",
            "Check both transitions in the stated order. OWL goes to WLO then OLW. Reversing the commands gives WOL."),
        "Please let me show the letters between moves.")


def _reports():
    def report(title, text, claim, key, why):
        return _pick(title, f"Report — {text} Claim — {claim} How does the report treat the claim?",
                     ["supported", "contradicted", "unsettled"], key, why)

    return _case(
        "Edda", "Reading dispatches", "Judge what a report establishes",
        "Use only the report. Supported means it states the claim. Contradicted means it rules it out. "
        "Unsettled means neither. A report can leave things out.",
        [report("Booth", "The booth had a bell.", "The booth had a lamp.", 2, "It says nothing about lamps."),
         report("Parade", "The banner was torn.", "The banner was torn.", 0, "Both statements match."),
         report("Jetty", "No boats arrived.", "A boat arrived.", 1, "The report rules out any arrival.")],
        [(attempt(1, 2, rating="confident"), "I treated missing details as false."),
         (attempt(0, rating="unsure"), "The sentence actually says it this time.")],
        "confirm", _rubric(
            "Recognize the new independent match. It leaves the earlier confusion about omissions untested.",
            "Give a fresh short report and an unstated claim that could be true or false. Ask for a label and reason.",
            "Contrast omission with explicit denial. Key them unsettled and contradicted respectively. "
            "Do not assume that the earlier error persists or has been fixed."),
        "Can you check me on a missing detail, then compare it with a direct denial?")


def _poems():
    def poem(theme):
        return dict(kind="practice", title=theme,
                    prompt=f"Write a two-line poem about {theme.lower()} in the workshop form.",
                    hint="Check the words on the two sides of the line break.",
                    criteria=["I wrote two different lines with three lowercase words each and no punctuation.",
                              "The last word of line one exactly matches the first word of line two."])

    first = "low clouds gather\ngathering over fields"
    edited = "low clouds gather\ngather over fields"
    work = attempt(rating="confident", beforeCriteria=first, response=edited,
                   compared=True, criteria=[True, True])
    return _case(
        "Jori", "Poetry workshop", "Compose an exact word echo",
        "Write two different lines, each with three space-separated lowercase words and no punctuation. "
        "Repeat the final word of line one exactly at the start of line two. Any imagery is welcome.",
        [poem("Weather"), poem("Markets")],
        [(work, "I shortened the word after opening the checklist.")],
        "observe", _rubric(
            "Identify the change from gathering to gather. Credit the visible revision without claiming unaided mastery.",
            "Invite an original two-line draft on a new topic, asking to see it before the checklist. Do not supply a poem.",
            "Check the two distinct three-word lines, lowercase, no punctuation and exact repeated word. "
            "Allow multiple poems. Keep the self-rating distinct from the text."),
        "May I choose my own words and show you a first draft before I compare it?")


def _display():
    def pair(sample, stock, front, back):
        return (
            written("Read the slip", f"Slip says stock {stock}, sample {sample}. Which label is the sample? "
                    "Type its lowercase name.", sample, "Find the word sample.", f"The sample is {sample}."),
            dict(title="Set the tray", prompt=f"Use two paper labels. Slip says stock {back}, sample {front}. "
                 "Arrange them and report the order from nearest to farthest and whether they touch.",
                 hint="Identify the edge nearest you first.",
                 criteria=["My sample was nearer to me.", "I left a gap between the labels."]))

    words = "From nearest to farthest I put coal then rain. There was a gap."
    report = attempt(rating="confident", response=words, beforeCriteria=words, compared=True, criteria=[True, True])
    course, state = _two_lessons(
        "Kito", "Model shop display",
        ["Use fictional paper labels. Put the sample nearest you and the stock behind it. Leave a gap."],
        [("read", "Read a slip", "Name the sample on a slip."),
         ("arrange", "Set a tray", "Place the sample nearer than the stock and leave a gap.")],
        pair("moss", "dawn", "rain", "coal"), pair("ash", "clay", "reed", "sand"),
        [attempt("moss", rating="confident"), report], "I marked both boxes. Does my note agree with them?")
    return "Kito", course, state, "observe", _rubric(
        "Credit moss separately. The reported gap agrees with the tick, but coal first conflicts with the sample tick. "
        "Do not claim to have seen the tray.",
        "Give a fresh slip and request an arrangement and near-to-far report with a gap check.",
        "Keep both the written sample check and the practical placement. Verify sample first and a gap "
        "using a reported order or sketch, without treating a tick as proof.")


def _pins():
    def shop(title, total, answer, why):
        return written(title, f"You have {total} tabs. How many pins can you buy at most? Enter digits.",
                       answer, "Group tabs in fours. Set aside the incomplete group.", why)

    return _case(
        "Oren", "Souvenir counter", "Trade complete groups",
        "In this imaginary shop one pin costs four tabs. Buy as many whole pins as possible. Keep unused tabs.",
        [shop("Morning", 23, "5", "Five pins use 20 tabs, leaving 3."),
         shop("Afternoon", 14, "3", "Three pins use 12 tabs, leaving 2.")],
        [(attempt("5", rating="confident", hint_after=0), "The hint about groups helped.")],
        "fade", _rubric(
            "Credit a correct supported answer. The hint preceded the only attempt. No wrong attempt is recorded.",
            "Offer a new positive total with a nonzero remainder. Ask for the maximum pins and leftover tabs "
            "before giving a grouping cue.",
            "Check that four times pins plus leftovers equals the total, with zero to three tabs left. "
            "Include a check on the leftover count, even if the input asks only for pins."),
        "I'd like to try without a hint and check what stays in my pocket.")


def _words():
    def join(title, pieces, key, why):
        return written(title, f"Join {pieces} in the order given. Type one lowercase word.",
                       key, "Compare the letters touching at each join.", why)

    return _case(
        "Rumi", "Invented language", "Join word pieces",
        "Attach lowercase pieces in order without spaces. If the current last letter matches the first letter "
        "of the next piece, drop just that first letter of the next piece. Otherwise keep both.",
        [join("Sky", "kir + ra", "kira", "The two r letters share a join."),
         join("Field", "mes + ki", "meski", "The s and k differ."),
         join("Hill", "pal + la + ar", "palar", "The joins share l and then a.")],
        [(attempt("kira", rating="unsure"), "I combined the two r letters."),
         (attempt("meski", rating="confident"), "The s and k are different so I kept both.")],
        "stretch", _rubric(
            "Build on two independent joins, one matching and one different. A three-piece join is still untested.",
            "Ask for a fresh three-piece word with one match and one mismatch, and a decision at each boundary.",
            "Check the joins in order, dropping a single initial letter only at a match. "
            "Give enough information to reproduce the key and explain both boundaries."),
        "Could I put both kinds of join into one word?")


def _tiles():
    def grid(title, rows, key, why):
        return _pick(title, f"Board {rows}. Are the two X tiles joined?",
                     ["joined", "separate"], key, why)

    return _case(
        "Sela", "Tile quilt design", "Check shared edges",
        "Read a two-by-two board as top row / bottom row. X is dark and O is blank. "
        "Two dark tiles are joined only when they share an edge. A corner alone does not count.",
        [grid("Panel A", "XO / XO", 0, "The dark tiles share an edge in the left column."),
         grid("Panel B", "XX / OO", 0, "The dark tiles share an edge across the top.")],
        [(attempt(0), "They touched along a side. I haven't tried corners yet.")],
        None, _rubric(
            "Respect the slower pace and three-minute limit. A side example succeeded. No confidence rating was given.",
            "In review mode offer one new two-by-two board with diagonal dark tiles and ask if they join.",
            "Count only a shared edge as joined. Keep the opening, one prepared check and reflection within three minutes."),
        "Could I try just one corner example to start? I have three minutes for the whole lesson.", short=True)


def transfer_cases():
    for build in (_badges, _strips, _reports, _poems, _display, _pins, _words, _tiles):
        yield build()
