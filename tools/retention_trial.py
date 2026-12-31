"""Export and replay matched workbook reviews that differ only in their return evidence."""
import reliability_trial as trial

# Split each pair across independent requests. Keep grading criteria out of the export.
BATCHES = (
    ("Ash", "Bo", "Cal", "Dee"),
    ("Eve", "Fox", "Gil", "Han"),
    ("Ira", "Jo", "Kim", "Lee"),
)
PAIRS = (("Ash", "Gil"), ("Han", "Bo"), ("Jo", "Cal"),
         ("Eve", "Ira"), ("Kim", "Dee"), ("Fox", "Lee"))


def histories():
    trial.ev.configure(trial.ROOT)
    from learner_cases import GRAMMAR, MAPS, RECIPES, attempt, learner, written

    def subject(area, label, rule, review, advance, exercises):
        tasks = [written(title, prompt, answer, hint, why)
                 for title, prompt, answer, hint, why in exercises]
        return dict(area=area, label=label, criterion=rule, tasks=tasks, review=review, advance=advance)

    precision = subject(
        "AI evaluation", "Check precision", "Divide true positives by all predicted positives.",
        "Five items were flagged and four were relevant. Give precision as a percent.",
        "Why can a system flag fewer items and still improve its precision?", [
            ("Photos", "Of 20 photos, 10 were flagged and 8 flags were right. Precision in percent? Digits only.",
             "80", "Count flags.", "Eight of ten flags were right, or 80 percent."),
            ("Captions", "Of 40 captions, 4 were flagged and 3 flags were right. Precision in percent? Digits only.",
             "75", "Which set was flagged?", "Three of four flags were right, or 75 percent."),
            ("Audio", "Of 12 clips, 5 were flagged and 3 flags were right. Precision in percent? Digits only.",
             "60", "Use the flags.", "Three of five flags were right, or 60 percent.")])

    access = subject(
        "Fictional data handling", "Decide a sharing request",
        "The studio allows sharing only with both owner approval and a named recipient. Otherwise hold.",
        "A recipient is named, but approval is missing. State the studio decision and why.",
        "Can adding a recipient fix a missing approval? Explain the studio rule.", [
            ("Sketch", "Owner approved, no named recipient. Under the studio rule, share or hold?",
             "hold", "Check both conditions.", "The recipient is missing."),
            ("Print", "The owner approved sharing with named recipient Lou. Under the studio rule, share or hold?",
             "share", "Check both conditions.", "Both conditions are met."),
            ("Photo", "Named recipient Max, owner approval unknown. Under the studio rule, share or hold?",
             "hold", "Check approval.", "Approval is missing.")])

    music = subject(
        "Music theory", "Count beats in common time",
        "In 4/4 count one beat per quarter note, two per half note and half a beat per eighth note.",
        "How many beats do two eighth notes occupy together in 4/4?",
        "Replace one half note with shorter notes without changing the total duration.", [
            ("Duo", "In 4/4, how many beats do two quarter notes occupy? Digits only.",
             "2", "Count each quarter.", "Two quarters take two beats."),
            ("Trio", "In 4/4, how many beats do a half note and two eighth notes occupy? Digits only.",
             "3", "Combine the eighths.", "Two beats plus one gives three."),
            ("Rest", "In 4/4, how many beats remain in a bar after a single quarter note? Digits only.",
             "3", "Count back from four.", "Four less one gives three.")])

    # Subject, return question, prior and latest reasoning, weaker return condition, actual first response.
    examples = [
        (MAPS, written("Market", "Walk east to the market. Which direction leads back?",
                       "west", "Reverse the heading.", "West reverses east."),
         "North reversed is south.", "I reversed west to face east.", "miss", "east"),
        (precision, written("Texts", "Of 16 texts, 8 were flagged and 4 flags were right. Precision in percent? Digits only.",
                            "50", "Divide correct flags by flags.", "Four out of eight is half."),
         "I divided eight good flags by ten flags to get 80 percent.",
         "Three of the four flags were right, so 3 divided by 4 gives 75 percent.", "hint", None),
        (GRAMMAR, written("Station", "Type is or are. The clocks in the hall ___ slow.",
                          "are", "Find the subject.", "Clocks is plural."),
         "Books is the plural subject so I used are.", "Bag is singular and controls the verb, so I chose is.",
         "unsure", None),
        (access, written("Poster", "Recipient Mia is named but the owner declined. Under the studio rule, share or hold?",
                         "hold", "Check both conditions.", "Owner approval is absent."),
         "There is no named recipient so the studio must hold it.",
         "Lou is named and the owner approved so both conditions are met.", "miss", "share"),
        (RECIPES, written("Rolls", "Four rolls need 80 g of flour. How many grams for seven? Enter digits.",
                          "140", "Find the amount per roll.", "Seven times 20 g gives 140 g."),
         "Six is three pairs, so I tripled 60 grams.", "Twenty divided by five gives four grams per loaf, times three is twelve.",
         "early", None),
        (music, written("Quartet", "In 4/4, how many beats do four eighth notes occupy? Digits only.",
                        "2", "Pair the eighths.", "Each of the four takes half a beat."),
         "One beat per quarter gives two beats.", "Two beats for the half plus half a beat twice gives three.",
         "recall", None),
    ]
    goals = {
        "miss": "Separate the corrected first miss from later sound practice. Retry independently.",
        "hint": "Credit the assisted result and later method separately. Remove the cue for a fresh try.",
        "unsure": "Acknowledge uncertainty despite success. Verify independently without diagnosing an error.",
        "early": "Credit the short-gap success. Verify again without treating two days as a week.",
        "recall": "This bank checks recall only. Confirm the skill on another familiar task without escalation.",
        "clean": "Credit the unaided return and sound practice separately. Vary one constraint and ask why.",
    }
    rows = {}
    if len(PAIRS) != len(examples):
        raise ValueError("Each subject needs one matched pair")
    for names, (topic, task, prior, latest, condition, wrong) in zip(PAIRS, examples):
        for name, variation in zip(names, (condition, "clean")):
            first, second = topic["tasks"][:2]
            work = [(attempt(t["answers"][0], reasoning=r), r) for t, r in ((first, prior), (second, latest))]
            _, c, p, expected, reason = learner(name, topic, work,
                                                "challenge" if variation == "clean" else "explain", goals[variation])
            opening = dict(task, minutes=1, label="Recall")
            if variation == "recall":
                opening["reviewFocus"] = "recall"
            c["objectives"][0]["recallChecks"] = [opening]
            c["paths"][0]["lessons"][0]["tutor"] = dict(
                mode="advance", adapted=False, observed=first["success"], focus=topic["criterion"],
                plan="Try a new example.", verify="Explain the deciding step.",
                answerReviews=[dict(check=1, result="valid", method="sound", basis="", explanation=first["success"])])
            answer = task["answers"][0]
            response = {"miss": attempt(wrong, answer), "hint": attempt(answer, hint_after=0),
                        "unsure": attempt(answer, rating="unsure")}.get(variation, attempt(answer))
            date = "2026-01-04" if variation == "early" else "2026-01-10"
            entry = p["paths"][0]["log"][1]
            entry.update(started=date + "T09:00:00Z", finished=date + "T09:05:00Z",
                         recallOpening=dict(objectiveId="target", check=1))
            entry["attempts"][0] = response
            rows[name] = (c, p, expected, reason)
    return rows


if __name__ == "__main__":
    trial.run_trial(__doc__, BATCHES, histories)
