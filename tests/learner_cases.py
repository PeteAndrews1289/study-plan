"""Fictional workbook histories with explicit teaching expectations.

Each example supplies a name, course, saved progress, expected move (or None
for no confidence intervention) and a reason. No model or tutor code runs here.
"""


def written(title, prompt, key, hint, explanation):
    return dict(kind="answer", title=title, prompt=prompt, answers=[key], hint=hint,
                success=explanation, retry="Check the rule and try again.")


def archive(title, earlier, later, correct):
    options = [earlier, later] if correct == 0 else [later, earlier]
    return dict(kind="choice", title=title, prompt="Which record was made earlier?",
                choices=options, correct=correct,
                feedback=[("Yes. " if n == correct else "Try again. ") +
                          "Compare years first, then months and days." for n in range(2)])


def story(title, prompt):
    return dict(kind="practice", title=title, prompt=prompt,
                hint="What did the surprise force your character to do?",
                criteria=["I named a surprise.", "I linked it to the next decision."])


RECIPES = dict(
    area="Recipe scaling", label="Scale one ingredient",
    criterion="Use the same amount per portion and give the new total in grams.",
    review="Four rolls take 120 g of flour. How many grams per roll?",
    advance="Eight rolls take 320 g of flour. Explain two ways to scale to twelve.",
    tasks=[
        written("Pancakes", "Two pancakes need 60 g of flour. For six, how many grams? Enter digits.",
                "180", "Find the amount for one pancake.", "Six need 3 × 60 g, or 180 g."),
        written("Bread", "Five loaves need 20 g of salt. For three, how many grams? Enter digits.",
                "12", "Divide by five first.", "Three loaves need 3 × 4 g, or 12 g."),
        written("Biscuits", "Eight biscuits need 40 g of sugar. For ten, how many grams? Enter digits.",
                "50", "Find the sugar in one biscuit.", "Ten need 10 × 5 g, or 50 g.")])

ARCHIVES = dict(
    area="Archival chronology", label="Order two records",
    criterion="Pick the earlier record using year, month and day in that order.",
    review="Order two letters from May 1931 and June 1930. What do you compare first?",
    advance="Give two dates where comparing just the month would reverse the order.",
    tasks=[archive("Postcards", "20 December 1918", "1 January 1919", 1),
           archive("Diaries", "29 April 1920", "3 May 1920", 0),
           archive("Invoices", "10 March 1921", "12 March 1921", 1)])

GRAMMAR = dict(
    area="English grammar", label="Match the verb to its subject",
    criterion="Choose is or are based on the subject, ignoring an intervening phrase.",
    review="The box of pencils is open. Point to the word that controls the verb.",
    advance="Write a sentence with a singular subject and a plural noun before the verb.",
    tasks=[
        written("Library", "Type is or are in lowercase. The books on the shelf ___ new.",
                "are", "Look before ‘on’.", "The subject ‘books’ is plural, so use ‘are’."),
        written("Garden", "Type is or are in lowercase. The bag of seeds ___ empty.",
                "is", "Look before ‘of’.", "The subject ‘bag’ is singular, so use ‘is’."),
        written("Kitchen", "Type is or are in lowercase. The cups near the kettle ___ clean.",
                "are", "Look before ‘near’.", "The subject ‘cups’ is plural, so use ‘are’.")])

MAPS = dict(
    area="Map reading", label="Find the return direction",
    criterion="Reverse the outward direction for the return trip along a straight path.",
    review="Draw a north arrow. Point back to its starting end and name the direction.",
    advance="Describe the return journey after walking east and then north.",
    tasks=[
        written("Dock", "Walk north from camp to the dock. Which way back? Use one lowercase word.",
                "south", "Trace the path backwards.", "South reverses north."),
        written("Gate", "Walk west from camp to the gate. Which way back? Use one lowercase word.",
                "east", "Turn halfway around.", "East reverses west."),
        written("Bridge", "Walk south from camp to the bridge. Which way back? Use one lowercase word.",
                "north", "Reverse the outward arrow.", "North reverses south.")])

STORIES = dict(
    area="Spoken storytelling", label="Link a surprise to a decision",
    criterion="Tell a short story aloud and explain how the surprise changed the plan.",
    review="Retell a surprise and a decision using the word ‘so’.",
    advance="Tell the story from another character’s perspective. Explain their decision.",
    tasks=[story("Journey", "Tell a one-minute story about a missed train."),
           story("Party", "Tell a one-minute story about a birthday cake that fell."),
           story("Picnic", "Tell a one-minute story about a sudden storm at lunch.")])


def attempt(*tries, rating=None, hint_after=None, **extra):
    result = dict(tries=list(tries), input="", criteria=[], hint=hint_after is not None,
                  shown=False, ok=True, selection=-1, lines=1, message="")
    if tries:
        result["selection" if isinstance(tries[-1], int) else "input"] = tries[-1]
    if rating:
        result["confidence"] = rating
    if hint_after is not None:
        result["hintAfter"] = hint_after
    result.update(extra)
    return result


def telling(words, rating, linked):
    return attempt(rating=rating, response=words, beforeCriteria=words, compared=True,
                   criteria=[True, linked])


def learner(name, subject, work, expected, reason, slower=False):
    """Build the planned sessions, ending with one untouched lesson."""
    key = "case-" + name.lower()
    objective = dict(id="target", **{k: subject[k] for k in ("label", "area", "criterion")})
    sessions, lessons, log = [], [], []
    for i, task in enumerate(subject["tasks"][:len(work) + 1]):
        check = dict(task, objectiveId="target", label="Try", minutes=3)
        reflection = dict(kind="reflect", title="Explain your decision", label="Reflect",
                          minutes=1, prompt="What guided your decision?", rubric=subject["criterion"])
        lesson = dict(steps=[check, reflection])
        if i:
            lesson.update(openingMinutes=1, review=subject["review"], advance=subject["advance"])
        lessons.append(lesson)
        minutes = 4 + int(i > 0)
        sessions.append([f"Day {i+1}", minutes, minutes, task["title"],
                         task["prompt"], subject["criterion"]])
        if i < len(work):
            answer, note = work[i]
            attempts = [attempt(ok=False)] if i else []
            attempts.extend([answer, attempt(ok=False, shown=True)])
            last = len(attempts) - 1
            log.append(dict(step=last, unlocked=last, actual=minutes, notes=note,
                            beforeRubric=note, self="ready", attempts=attempts,
                            started=f"2026-01-0{i+1}T09:00:00Z",
                            finished=f"2026-01-0{i+1}T09:0{minutes}:00Z"))
    if slower:
        log[-1]["pace"] = "slower"
    group = dict(title="Practice", label="Week one", sessions=sessions)
    path = dict(name=subject["area"], detail=subject["label"], goal=subject["criterion"],
                omit="Extended projects", groups=[group], lessons=lessons)
    course = dict(id=key, title=subject["area"], request=subject["label"], question="Ready?",
                  rhythm="Daily", limit=sum(row[2] for row in sessions), facts=["Fictional practice"],
                  paths=[path], objectives=[objective])
    progress = dict(id=key, version=1, format=2, revision=1, active=0, current=len(work)-1,
                    page="result", paths=[dict(week=0, log=log + [None])])
    return name, course, progress, expected, reason


def cases():
    # All four finish with 180. The first attempt, confidence and help differ.
    yield learner("Ada", RECIPES, [
        (attempt("180", rating="unsure"), "I tripled the flour.")],
        "confirm", "A fresh ratio can confirm the uncertain first-try success.")
    yield learner("Ben", RECIPES, [
        (attempt("180", rating="unsure", hint_after=0), "The hint helped me get 30 per pancake.")],
        "fade", "Remove the per-pancake cue and see if the method transfers.")
    yield learner("Cleo", RECIPES, [
        (attempt("360", "180", rating="confident", hint_after=1), "I counted the pair as one.")],
        "contrast", "Compare one pancake with one pair before accepting the corrected total.")
    yield learner("Drew", RECIPES, [
        (attempt("180"), "Six is three pairs.")],
        None, "No prediction was recorded. Keep the ordinary tutoring path.")

    yield learner("Eli", ARCHIVES, [
        (attempt(0, 1, rating="confident"), "I compared day numbers first."),
        (attempt(1, 0, rating="confident"), "I picked the third because it looked earlier.")],
        "contrast", "Two sure errors suggest checking which part of the date takes priority.")
    yield learner("Fay", ARCHIVES, [
        (attempt(1, rating="unsure"), "I checked the year."),
        (attempt(0, rating="guessing"), "The years match and April comes before May.")],
        "confirm", "Test the repeated independent successes on another close pair.")
    yield learner("Gus", ARCHIVES, [
        (attempt(1, rating="unsure"), "I checked the year."),
        (attempt(0, rating="confident"), "The years match and April comes before May.")],
        "stretch", "Two unaided decisions and growing certainty support a harder case.")

    yield learner("Hana", GRAMMAR, [
        (attempt("are", rating="confident"), "The subject is books."),
        (attempt("are", "is", rating="unsure"), "I matched seeds first.")],
        "revisit", "Recheck subject identification after a previously independent answer.")
    yield learner("Ivo", GRAMMAR, [
        (attempt("are", rating="confident"), "The subject is books."),
        (attempt("are", "is", rating="confident"), "I matched seeds first.")],
        "contrast", "Contrast the actual subject with the nearer noun behind the sure error.")
    yield learner("June", GRAMMAR, [
        (attempt("is", "are", rating="confident"), "I chose shelf first."),
        (attempt("is", rating="unsure"), "This time I found bag on my own.")],
        "confirm", "Check the recent unaided recovery without repeating an old error label.")

    yield learner("Kai", MAPS, [
        (attempt("south", rating="confident"), "I reversed north."),
        (attempt("east", rating="confident"), "East is opposite west.")],
        None, "A request for smaller steps rules out an automatic challenge.", slower=True)
    yield learner("Luz", MAPS, [
        (attempt("south", rating="confident"), "I reversed north."),
        (attempt("east", rating="confident"), "East is opposite west.")],
        "stretch", "Vary the route after two confident unaided answers at a comfortable pace.")
    yield learner("Mo", MAPS, [
        (attempt("north", "south", rating="guessing"), "I repeated the outward direction.")],
        "fade", "Offer a brief cue to reverse direction and then remove it.")

    yield learner("Nia", STORIES, [
        (telling("I missed the train, so I borrowed a bike.", "confident", True),
         "I connected the delay to a new way to travel.")],
        "observe", "Ask for a new telling or listener response before judging delivery.")
    yield learner("Omar", STORIES, [
        (telling("I missed the train. Then I ate lunch.", "unsure", False), "I left out why."),
        (telling("The cake fell, so we served fruit.", "confident", True), "I gave a reason.")],
        "observe", "Improving self-reports still need a fresh performance check.")
