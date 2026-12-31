"""Export four fictional question-quality cases and replay the delivered lessons offline."""
import reliability_trial as trial


BATCHES = (("Suri", "Orin", "Tova", "Nico"),)


def histories():
    trial.ev.configure(trial.ROOT)
    from learner_cases import attempt, learner, written

    rows = {}

    def case(name, area, label, rule, review, advance, tasks, reasoning, returned, response, expected, criterion):
        subject = dict(area=area, label=label, criterion=rule, review=review, advance=advance, tasks=tasks)
        work = [(attempt(t["answers"][0], reasoning=r), r) for t, r in zip(tasks[:2], reasoning)]
        _, c, p, _, _ = learner(name, subject, work, expected, criterion)
        c["objectives"][0]["recallChecks"] = [dict(returned, minutes=1, label="Recall")]
        first = tasks[0]["success"]
        c["paths"][0]["lessons"][0]["tutor"] = dict(
            mode="advance", adapted=False, observed=first, focus=rule,
            plan="Try a different case.", verify="Explain the deciding step.",
            answerReviews=[dict(check=1, result="valid", method="sound", basis="", explanation=first)])
        entry = p["paths"][0]["log"][1]
        entry.update(started="2026-01-10T09:00:00Z", finished="2026-01-10T09:05:00Z",
                     recallOpening=dict(objectiveId="target", check=1))
        entry["attempts"][0] = response
        rows[name] = (c, p, expected, criterion)

    case("Suri", "Wildlife observation", "Read a field notebook",
         "For one pond visit, seen means a sighting, absent means a complete census found none, "
         "and unknown covers all other cases. Trust the notes as written.",
         "A ranger records no count for a visit. Which label fits and why?",
         "What new evidence could turn an uncertain label into a definite one?", [
             written("Reeds", "A ranger spotted three teal. Label teal seen, absent or unknown.",
                     "seen", "Look for a sighting.", "Seeing three teal establishes presence."),
             written("Island", "A complete census counted zero frogs. Label frogs seen, absent or unknown.",
                     "absent", "Check the extent of the count.", "The count was complete and found no frogs."),
             written("Inlet", "A brief survey found no eels. Label eels seen, absent or unknown.",
                     "unknown", "How much did the observer check?", "A brief survey cannot establish absence.")],
         ("The ranger actually saw teal.", "The census was complete and the frog count was zero."),
         written("Shore", "A walk covered half the shore and found no crabs. Label crabs seen, absent or unknown.",
                 "unknown", "Check the coverage.", "Half the shore leaves the rest unexamined."),
         attempt("absent", "unknown"), "explain",
         "Separate the corrected miss from later sound practice. Keep incomplete coverage distinct from "
         "confirmed absence. Ask for an unaided decision that cannot be copied by renaming the animal.")

    case("Orin", "Festival scoring", "Audit a game score",
         "Start at zero. Each ring adds three points, each star adds one and each foul subtracts two. "
         "Use the actual total even if it is negative.",
         "What score do two stars and one foul earn? Show the calculation.",
         "How could different combinations lead to a tie?", [
             written("Morning", "One ring and two stars. What is the total? Enter an integer.",
                     "5", "Price each token.", "One ring gives three and the stars add two."),
             written("Noon", "Two rings, one star and two fouls. What is the total? Enter an integer.",
                     "3", "Work out the deductions separately.", "Six plus one minus four gives three."),
             written("Final", "One star and two fouls. What is the total? Enter an integer.",
                     "-3", "Check the sign.", "One minus four gives negative three.")],
         ("Three for my ring plus one for each star gives five.", "Two rings give six. Add one then deduct two twice."),
         written("Relay", "Three rings and one foul. What is the total? Enter an integer.",
                 "7", "Check the penalty.", "Nine minus two gives seven."),
         attempt("7"), "challenge",
         "Credit unaided recall and later reasoning. Vary the scoring decision and require justification. "
         "Reject an invented zero floor, unannounced tie-breaker or preview that resolves the challenge.")

    case("Tova", "Bookbinding", "Plan whole sheets for a print job",
         "Each fresh sheet yields exactly four usable covers. Cut only whole sheets. Find the fewest "
         "fresh sheets needed after using any ready covers. None are ready unless stated.",
         "How many fresh sheets cover an order of six? Explain.",
         "When can a larger order use exactly the same number of sheets?", [
             written("Journals", "Eight covers ordered. How many fresh sheets? Digits only.",
                     "2", "Count groups of four.", "Two groups of four cover all eight."),
             written("Almanacs", "Fourteen covers ordered, three ready. How many fresh sheets? Digits only.",
                     "3", "Count the unmet demand.", "Eleven remain. Eight covers fall short, twelve suffice."),
             written("Atlases", "Ten covers ordered, six ready. How many fresh sheets? Digits only.",
                     "1", "Count the unmet demand.", "Four covers remain, so one sheet suffices.")],
         ("Eight divided by four is two.", "After the three ready covers I need eleven more, so I round 11/4 up to three."),
         written("Notebooks", "Seventeen covers ordered. How many fresh sheets? Digits only.",
                 "5", "Can you leave a cover unfilled?", "Four sheets give sixteen, one short."),
         attempt("5", hint_after=0), "explain",
         "Separate observed hint use from later independent work. Do not infer that help was necessary. "
         "Check a fresh decision without disclosing how to treat the last sheet or assuming extra stock.")

    case("Nico", "Stage lighting", "Follow the control desk log",
         "Read cues left to right. A live cue sets the light to its named color. A test cue leaves "
         "the light unchanged. Keep the stated starting color until a live cue changes it.",
         "Start blue. Test green, live red. Which color shows at the end and why?",
         "How could moving one cue change the result without changing any colors?", [
             written("Curtain", "Start gold. Live red, test blue. Type the final color.",
                     "red", "Check the cue types.", "Live red sets the light and the test leaves it alone."),
             written("Dance", "Start red. Live blue, live green. Type the final color.",
                     "green", "Follow the cues in order.", "Live green replaces the earlier live blue."),
             written("Bow", "Start blue. Test red, live gold, test green. Type the final color.",
                     "gold", "Track what is displayed.", "Only the middle cue changes the light.")],
         ("Red was live. Testing blue changes nothing.", "Both cues count, so the last live cue makes it green."),
         written("Solo", "Start blue. Test red, test gold. Type the final color.",
                 "blue", "Track what changes.", "Both cues were tests so the starting color stays."),
         attempt("blue"), "challenge",
         "Credit unaided recall and sound later work. Require a justification when cue conditions or order change. "
         "Keep the control rules fixed. A color substitution alone or a title naming the result fails.")
    return rows


if __name__ == "__main__":
    trial.run_trial(__doc__, BATCHES, histories)
