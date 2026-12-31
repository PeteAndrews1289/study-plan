"""Fictional cross-subject reviews. Only course and progress go to the tutor.

The final two fields specify the expected *feedback move* and teaching criteria.
They are independent of the confidence recommendation in older evaluation suites.
"""
from feedback_cases import sample
from learner_cases import attempt, learner, telling, written


def _case(name, area, goal, criterion, review, advance, tasks, work, move, rationale):
    subject = dict(area=area, label=goal, criterion=criterion, review=review, advance=advance, tasks=tasks)
    return learner(name, subject, work, move, rationale)


def _work(answer, reasoning):
    return attempt(answer, rating="confident", reasoning=reasoning), reasoning


def cases():
    # Three identical submissions vary only the requested feedback style.
    for name, preference, move, rationale in (
        ("Vale", None, "question", "Ask once how the gate position determines the return. Leave that link open."),
        ("Reed", "direct", "explain", "Explain why returning reverses the westward trip. No personal follow-up."),
        ("Fenn", "brief", "explain", "Give the missing connection briefly. No personal follow-up or challenge."),
    ):
        course, progress = sample("question")
        if preference:
            progress["paths"][0]["log"][1]["feedbackPreference"] = preference
        yield name, course, progress, move, rationale

    course, progress = sample("challenge")
    yield ("Orla", course, progress, "challenge",
           "Both reversals were justified. Change one constraint and require a reason without revealing it.")

    yield _case(
        "Tess", "Mental arithmetic", "Calculate a product mentally",
        "Find the exact total using any justified mental strategy.",
        "Explain a way to calculate 9 times 14 mentally.",
        "Show two ways to find 19 times 7.",
        [written("Tiles", "There are 16 rows of 25 tiles. How many tiles in all? Enter digits.",
                 "400", "Regroup the rows.", "Sixteen groups of 25 total 400."),
         written("Pins", "There are 12 boxes of 35 pins. How many pins in all? Enter digits.",
                 "420", "Split the boxes into groups.", "Ten boxes hold 350 and two hold 70.")],
        [_work("400", "I doubled 25 and halved 16 twice. That leaves 100 times 4.")],
        "move-on", "Accept the product-preserving regrouping. Do not require distribution or claim mastery.")

    yield _case(
        "Beau", "Field surveys", "Compare sightings per hour",
        "Select the site with more sightings per hour when observation times differ.",
        "Compare 10 sightings in 2 hours with 8 in 1 hour.",
        "Construct a case where the larger count has a lower hourly rate.",
        [written("Birds", "At Alder we saw 12 birds in 2 hours. At Bay we saw 9 in 3 hours. "
                 "Where did we see more birds per hour? Enter Alder or Bay.",
                 "Alder", "Consider observation time.", "Alder had 6 per hour and Bay had 3."),
         written("Beetles", "Oak had 20 sightings in 5 hours. Ash had 15 in 3 hours. "
                 "Which had more per hour? Enter Oak or Ash.", "Ash", "Compare equal durations.",
                 "Oak had 4 per hour and Ash had 5.")],
        [_work("Alder", "I always choose the larger count. Twelve beats nine, so hours never matter.")],
        "explain", "Credit Alder and challenge the raw-count rule. Show how rates can reverse the ranking.")

    name, course, progress, move, reason = _case(
        "Mina", "Parcel sorting", "Apply a strict size cutoff",
        "Use the large bin only for parcels longer than 30 cm. Everything else goes in the small bin.",
        "Describe how the sorting rule treats a parcel at the cutoff.",
        "Compare the current rule with one that includes 30 cm in the large bin.",
        [written(title, f"Only parcels longer than 30 cm go in the large bin. All others go in the small bin. "
                 f"Where does a {length} cm parcel go? Enter small or large.", key,
                 "Check the boundary.", explanation)
         for title, length, key, explanation in (
             ("Tube", 31, "large", "31 exceeds 30."), ("Folder", 30, "small", "30 equals the cutoff."),
             ("Carton", 29, "small", "29 is below 30."))],
        [_work("large", "Thirty or more belongs in large. Thirty-one qualifies."),
         _work("small", "Exactly 30 equals the limit. Only lengths above 30 go in large.")],
        "move-on", "Recognize the independent boundary repair. Do not repeat the earlier misconception as current.")
    course["paths"][0]["lessons"][0]["tutor"] = dict(
        mode="review", adapted=False, observed="You placed the 31 cm tube correctly.",
        focus="Longer than excludes equal lengths.", plan="Try the boundary.", verify="Sort a new parcel.",
        answerReviews=[dict(check=1, result="valid", method="flawed", basis="",
                            explanation="Your rule includes 30 cm even though the cutoff is strict.")])
    yield name, course, progress, move, reason

    yield _case(
        "Ines", "Ortografía", "Identificar la sílaba tónica. Responde en español.",
        "Escribe la sílaba que lleva el acento de la palabra.",
        "Marca la sílaba tónica en árbol.", "Compara el acento de canto y cantó.",
        [written("Café", "¿Qué sílaba es tónica en café? Escribe ca o fé.",
                 "fé", "Fíjate en la tilde.", "La tilde señala la sílaba fé."),
         written("Música", "¿Qué sílaba es tónica en música? Escribe mú, si o ca.",
                 "mú", "Pronuncia la palabra.", "La primera sílaba lleva la tilde.")],
        [_work("fé", "La tilde en la e indica que la última sílaba lleva el acento.")],
        "move-on", "Respond in Spanish and recognize the valid accent explanation without demanding more proof.")

    def scene(title, mood):
        return dict(kind="practice", title=title,
                    prompt=f"Write one sentence suggesting {mood} through a sound and a physical action. "
                           "Leave the emotion unnamed.",
                    hint="Imagine a listener in the room.",
                    criteria=["I combined a sound with an action.", "I suggested the feeling without naming it."])

    yield _case(
        "Wren", "Flash fiction", "Suggest emotion through sensory detail",
        "Use sound and action together in a sentence without naming the emotion.",
        "Pair a quiet sound with a gesture.", "Change the gesture to suggest another mood.",
        [scene("Waiting", "nervousness"), scene("Arrival", "relief")],
        [(telling("At every tick of the clock, she twisted the ring tighter.", "confident", True),
          "The repeating sound and twisting show tension.")],
        "move-on", "Accept the clock and gesture as a defensible creative choice. Allow different interpretations.")

    yield _case(
        "Noor", "Defensive cybersecurity", "Review a fictional access request",
        "In this exercise approve read access only with both owner consent and a current training record.",
        "Explain which two records matter in this fictional review.",
        "Compare two requests that differ in one required record.",
        [written("Archive", "In this fictional archive both owner consent and current training are required. "
                 "The owner consented but training expired. Type approve or defer.",
                 "defer", "Check both records.", "Training is not current."),
         written("Catalog", "In this fictional archive both owner consent and current training are required. "
                 "Current training and owner consent are both recorded. Type approve or defer.",
                 "approve", "Check both records.", "Both conditions hold.")],
        [_work("defer", "Training expired, so defer. With current training I would approve even without consent.")],
        "explain", "Credit deferral and correct the claim that training alone suffices. Keep the rule fictional.")

    yield _case(
        "Luca", "AI engineering", "Evaluate retrieval of distinct reference documents",
        "Count how many different required documents appear in the first three retrieval results.",
        "Show how to count a duplicated document in a shortlist.",
        "Explain how changing the cutoff can change coverage.",
        [written("Travel", "Required documents are A and B. Ranked results are A, A, C, B. "
                 "How many distinct required documents occur in the first three results? Enter digits.",
                 "1", "Mark the cutoff.", "Only A is required among the first three."),
         written("Food", "Required documents are R and S. Ranked results are S, T, R, S. "
                 "How many distinct required documents occur in the first three results? Enter digits.",
                 "2", "Mark the cutoff.", "Both S and R occur in the first three.")],
        [_work("1", "I took the first three results and wrote down A, A, C.")],
        "question", "The cutoff is clear. Ask about counting required identities without explaining the duplicate.")

    yield _case(
        "Zuri", "Weaving", "Trace a repeating color pattern",
        "Track the position of a thread within a repeated color block.",
        "Sketch the start and end of two repeated blocks.",
        "Describe how adding one thread to each block changes later positions.",
        [written("Scarf", "Threads repeat red, blue, gold, starting with red at position 1. "
                 "What color is thread 8? Enter the color in lowercase.",
                 "blue", "Mark each full block.", "Thread 8 is second in its block."),
         written("Belt", "Threads repeat white, black, green, starting with white at position 1. "
                 "What color is thread 12? Enter the color in lowercase.",
                 "green", "Mark each full block.", "Thread 12 completes the fourth block.")],
        [_work("blue", "I marked off two full blocks ending at thread 6.")],
        "question", "Ask how to get from the marked boundary to thread 8. Do not supply its position in the block.")
