"""Advisory checks for authors. Never grade a learner or echo a question or key."""

import re
import unicodedata


def _display(value):
    return " ".join(unicodedata.normalize("NFC", value).split()) if isinstance(value, str) else ""


def _prose(value):
    # Exclude numeric labels, formulas and common code delimiters. No word boundaries
    # or language-specific dictionary are needed for the remaining comparisons.
    return any(c.isalpha() for c in value) and all(
        c.isalnum() or c.isspace() or unicodedata.category(c).startswith("M")
        or unicodedata.category(c) in ("Pi", "Pf", "Po", "Pd") for c in value
    )


def _previews(task):
    # Keep mutually exclusive methods separate. Do not count later comparisons
    # or feedback as words a learner could have seen before choosing.
    coach = task.get("coach", {})
    yield coach.get("reading", {}).get("example")
    yield coach.get("rephrase")
    for option in task.get("teaching", {}).get("options", ()):
        yield option["example"]


def _unique_repeat(bodies, passages):
    """One whole option appears repeatedly in a passage that names alternatives."""
    patterns = [re.compile(r"(?<!\w)" + re.escape(body) + r"(?!\w)") for body in bodies]
    for passage in passages:
        if not passage:
            continue
        text = _display(passage).casefold()
        found, repeated = 0, []
        for index, pattern in enumerate(patterns):
            first = pattern.search(text)
            if first:
                found += 1
                if pattern.search(text, first.end()):
                    repeated.append(index)
        if len(repeated) != 1:
            continue
        index = repeated[0]
        # Avoid short labels, overlapping alternatives and a lone generic noun.
        letters = sum(c.isalpha() for c in bodies[index])
        if letters < 4 or (found < 2 and letters < 8):
            continue
        if not any(patterns[index].search(other) for j, other in enumerate(bodies) if j != index):
            return True
    return False


def _options(choices, prompt, hint, examples):
    visible = [_display(c) for c in choices]
    # Preserve case, meaningful indentation and mathematical distinctions.
    # Existing answer validation handles identical choices separately.
    if len(set(visible)) < len({c.rstrip() for c in choices}):
        yield "options-look-alike", (
            "Some choices look alike after normalizing spacing or Unicode. "
            "Check that the distinction is intentional and visible."
        )
    if len(visible) < 3 or not all(map(_prose, visible)):
        return
    # Require a substantial absolute gap too, so short labels can vary freely.
    longest, runner_up = sorted(map(len, visible), reverse=True)[:2]
    if longest >= 2 * runner_up and longest - runner_up >= 32:
        yield "option-length", (
            "One choice is much longer. Check whether extra detail gives it away "
            "and move shared context into the question."
        )
    # A whole phrase copied into just one option can cue a response. Ignore
    # short labels, repeated shared premises and punctuation at sentence ends.
    bodies = [c.casefold().rstrip(".!?。！？؟") for c in visible]
    stem = prompt if hint in {c.casefold() for c in visible} else prompt + "\n" + hint
    matches = [c for c in bodies if c and c in stem]
    if _unique_repeat(bodies, (prompt, *examples)):
        yield "option-repeat", (
            "One option recurs in the question or an example. Check whether counting mentions "
            "can replace reasoning. Change the conditions and ask what still follows."
        )
    elif len(matches) == 1 and sum(c.isalpha() for c in matches[0]) >= 12:
        yield "option-echo", (
            "Only one choice repeats a passage from the prompt or hint. "
            "Check whether matching words can replace reasoning."
        )


def signals(task, *, earlier_example=None):
    """Return (code, message) pairs about visible patterns, never correctness."""
    notes = []
    prompt = _display(task["prompt"]).casefold()
    hint = _display(task.get("hint") or "").casefold()
    if task["kind"] == "choice":
        choices = task["choices"]
        if not task.get("code") and all(c == c.lstrip() and "\n" not in c for c in choices):
            notes.extend(_options(choices, prompt, hint, (earlier_example, *_previews(task))))
        answers = choices
        feedback = task["feedback"]
    else:
        answers = task.get("answers") if task["kind"] == "answer" else None
        feedback = [task.get("success"), task.get("retry")] if task["kind"] == "answer" else ()
    responses = [_display(f).casefold() for f in feedback if isinstance(f, str) and f.strip()]
    if len(set(responses)) < len(responses):
        notes.append(("feedback-shared", "Different outcomes share feedback. "
                      "Explain the specific reasoning behind each outcome."))
    elif task["kind"] == "choice" and len(responses) == len(choices):
        # Quoting an option before the same explanation can mask shared feedback.
        # Ignore the quoted text only, preserving genuine option-specific reasoning.
        normalized = []
        for option, response in zip(choices, responses):
            selected = _display(option).casefold()
            body = response.replace(selected, "", 1) if selected else response
            normalized.append(body.strip())
        if len(set(normalized)) < len(normalized):
            notes.append(("feedback-template", "Feedback differs only by the selected option. "
                          "Explain what each mistake overlooks and how to reconsider it."))
    copied = {_display(a).casefold() for a in answers} if isinstance(answers, list) else set()
    copied.add(prompt)
    if copied.intersection(responses):
        notes.append(("feedback-echo", "Feedback repeats a question or response. "
                      "Explain the deciding evidence or the next step."))
    if hint and hint in copied:
        notes.append(("hint-echo", "The hint repeats a question or response. "
                      "Give a useful cue without supplying an answer."))
    return notes
