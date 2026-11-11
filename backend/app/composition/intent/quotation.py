"""The pull quote's rule: which sentence may be lifted, and which one is chosen.

One job, in one module, because three callers want it and none of them may own a second copy of
it: the profile (`intent/profile.py`, which is the only author of "quotable" for the paper), the
slice, and the workbench study. A rule that lives twice gets fixed once and is wrong once.

The rule, in full:

* **Eligibility** is the window in characters and being a whole sentence. A whole sentence starts
  like a sentence — a capital, a digit or an opening mark — ends on terminal punctuation,
  balances its brackets and its quotation marks, and holds no second sentence inside it. The
  splitter is `quotation.SENTENCE_END`, and it lives here because a sentence is this module's job.
* **Refused outright:** the item's own first sentence (the standfirst — pulling it prints the same
  words twice) and any fragment (`never` in `QUOTATION`).
* **Ordered** inside the window by `QUOTE_PREFERENCE`, first rule first: a declarative opening, no
  colon or semicolon, nothing that reads as navigation, and nothing the deck already says.
* **Never trimmed.** A sentence that misses the window by one character is refused and the device
  is refused with it: `{kind: "device", code: "no-quotable-sentence"}`. Widening a bar to make a
  sentence fit is the same move as relaxing a budget to pass a gate.

Every offset a caller receives indexes the text it handed in, so `text[start:end] == text` is a
test rather than a promise.

"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.terms import Reason

__all__ = [
    "CONJUNCTIONS",
    "NAVIGATION_WORDS",
    "QUOTATION",
    "QUOTE_NEVER",
    "QUOTE_PREFERENCE",
    "QUOTE_WINDOW",
    "SENTENCE_END",
    "Cut",
    "Quotation",
    "quotable_sentence",
    "quotation_of",
    "ranked",
    "sentence_spans",
    "squash",
]

# Splitting on these is the whole of the "understanding": a full stop inside a
# sentence is not read, and the contract does not claim otherwise.
SENTENCE_END: Final[re.Pattern[str]] = re.compile(r"(?<=[.!?])\s+")


#: The pull quote's whole rule, one row per fact, so a test asserts the bar instead of asserting
#: a number that also sits in the code (`harness-local/answers.md`, Q79.2).
#:
#: * `window` — eligibility, in characters. A candidate is a sentence whose slice runs inside it.
#: * `never` — refused outright. `first-sentence`: the item's opening sentence is its standfirst,
#:   and pulling it gives the reader the same words twice. `fragment`: a slice that begins
#:   mid-sentence or leaves a bracket open is not a sentence anybody wrote. Whether a *selected*
#:   statistic shares the block is not decided here: a figure candidate is not a figure the page
#:   printed, and refusing the quote for one would remove an editorial gesture for a claim nobody
#:   made (`harness-local/answers.md`, Q87.2). `devices.quote` refuses for the figure it selected.
#: * `preference` — the order of what is left, first rule first. `declarative` is the checkable
#:   half of "subject and verb": the slice must not open on a conjunction or a transition, because
#:   that makes it read as the middle of someone else's sentence. `no-list-or-colon`: a colon or a
#:   semicolon in the slice is an enumeration cut in half. `not-navigation`: the slice must not be
#:   a signpost. `not-the-deck`: the reader has already read it under the headline.
QUOTE_WINDOW: Final[tuple[int, int]] = (90, 190)
QUOTE_NEVER: Final[tuple[str, ...]] = ("first-sentence", "fragment")
QUOTE_PREFERENCE: Final[tuple[str, ...]] = (
    "declarative",
    "no-list-or-colon",
    "not-navigation",
    "not-the-deck",
)
QUOTATION: Final[Mapping[str, Any]] = {
    "window": QUOTE_WINDOW,
    "never": QUOTE_NEVER,
    "preference": QUOTE_PREFERENCE,
}

#: Words that open a continuation rather than a statement. The list is closed and short on
#: purpose: this is an ordering rule inside the window, never an exclusion.
CONJUNCTIONS: Final[tuple[str, ...]] = (
    "and",
    "but",
    "or",
    "so",
    "yet",
    "because",
    "while",
    "although",
    "though",
    "if",
    "when",
    "which",
    "that",
    "who",
    "whom",
    "whose",
    "as",
    "then",
    "than",
    "however",
    "meanwhile",
    "still",
    "also",
    "instead",
    "rather",
    "plus",
    "thus",
    "hence",
)

#: A sentence that points somewhere instead of stating something. A link, an invitation, a
#: sign-off: none of them survive being set at display size across a measure.
NAVIGATION_WORDS: Final[tuple[str, ...]] = (
    "click",
    "subscribe",
    "sign up",
    "read more",
    "follow us",
    "http",
    "www.",
    "→",
    "»",
    "are here.",
    "is here.",
)

#: A deck shorter than this cannot be "already read" by one sentence; matching on it would let a
#: two-word deck demote every candidate.
DECK_MATCH_MIN_CHARS: Final[int] = 20

#: A sentence ends on one of these, possibly followed by the marks that close it.
TERMINAL: Final[re.Pattern[str]] = re.compile(r"[.!?][\"'\u201d\u2019)\]]*$")

#: A sentence ends, and the next one begins, after a closing quote or bracket as well: the
#: splitter in `SENTENCE_END` looks only behind `[.!?]`, so a question that closes on
#: a quote mark and the sentence after it arrive as one span. A slice that holds two sentences
#: is not a sentence, and this is the rule that refuses it.
SECOND_SENTENCE: Final[re.Pattern[str]] = re.compile(r"[.!?][\"'\u201d\u2019)\]]\s+")

#: A sentence starts with these. `SENTENCE_END` splits after `e.g.` and after a date, and the
#: tail it leaves behind starts lowercase or on a comma, which is how a fragment is caught.
OPENING: Final[re.Pattern[str]] = re.compile(r"^[\"'\u201c\u2018(\[\u2014\u2013]?[A-Z0-9]")


@dataclass(frozen=True)
class Quotation:
    """A sentence the item states, chosen to be pulled, with the offsets it came from.

    `start` and `end` index `MaterialProfile.prose`, so `profile.prose[start:end] == text` is a
    test and not a promise. `block` is a second, independent statement of the same fact: the
    slice also occurs in that block's own text.
    """

    text: str
    block: int
    start: int
    end: int

    def as_dict(self) -> dict[str, Any]:
        return {"text": self.text, "block": self.block, "start": self.start, "end": self.end}


@dataclass(frozen=True)
class Cut:
    """One paragraph of the prose: the block it came from, its offset there, and its text."""

    block: int
    offset: int
    text: str


def sentence_spans(text: str) -> tuple[tuple[int, int], ...]:
    """Where each sentence in `text` starts and ends.

    The split is `SENTENCE_END`'s — a full stop inside a sentence is not read — with
    the offsets kept, because a quotation has to be a slice and a split returns words.
    """
    spans: list[tuple[int, int]] = []
    start = 0
    for match in SENTENCE_END.finditer(text):
        spans.append((start, match.start()))
        start = match.end()
    spans.append((start, len(text)))

    trimmed: list[tuple[int, int]] = []
    for begin, end in spans:
        while begin < end and text[begin].isspace():
            begin += 1
        while end > begin and text[end - 1].isspace():
            end -= 1
        if end > begin:
            trimmed.append((begin, end))
    return tuple(trimmed)


def _fragment(sentence: str) -> str | None:
    """Why this sentence cannot be pulled whole, or None when it can.

    Pulling a sentence is a claim that the paper prints a sentence the source wrote. A slice
    that begins mid-sentence — the splitter fires on `e.g.` and on dates — or that leaves a
    bracket or a quotation mark open is a fragment, and printing it at display size would be a
    sentence nobody wrote.
    """
    if sentence.count("(") != sentence.count(")"):
        return "open-bracket"
    if sentence.count("\u201c") != sentence.count("\u201d") or sentence.count('"') % 2:
        return "open-quote"
    if SECOND_SENTENCE.search(sentence[1:]):
        return "two-sentences"
    if TERMINAL.search(sentence) is None:
        return "no-terminal-stop"
    if OPENING.match(sentence) is None:
        return "not-a-sentence-start"
    return None


def _opens_declarative(sentence: str) -> bool:
    """Does the slice open on a statement rather than on a continuation?"""
    first = sentence.lstrip("\"'\u201c\u2018([\u2014\u2013 ")
    word = first.split(" ", 1)[0].rstrip(",;:!?.").lower()
    return word not in CONJUNCTIONS


def _is_navigation(sentence: str) -> bool:
    """Is this sentence a signpost — a link, an invitation, a sign-off — rather than statement?

    A substring test, not a word test: `subscribing` and `subscribed` point at a form just as
    plainly as `subscribe` does, and a demotion costs the candidate nothing but a place in the
    order.
    """
    squashed = squash(sentence)
    return any(word in squashed for word in NAVIGATION_WORDS)


def _says_deck(sentence: str, deck: str) -> bool:
    """Has the reader already read this sentence under the headline?"""
    said = squash(deck)
    if len(said) < DECK_MATCH_MIN_CHARS:
        return False
    slice_ = squash(sentence)
    return slice_ in said or said in slice_


_QUOTE_RULES: Final[Mapping[str, Callable[[str, str], bool]]] = {
    "declarative": lambda sentence, _deck: _opens_declarative(sentence),
    "no-list-or-colon": lambda sentence, _deck: not any(
        mark in sentence for mark in (":", ";")
    ),
    "not-navigation": lambda sentence, _deck: not _is_navigation(sentence),
    "not-the-deck": lambda sentence, deck: not _says_deck(sentence, deck),
}


def ranked(
    prose: str,
    cuts: tuple[Cut, ...],
    deck: str,
    *,
    window: tuple[int, int] | None = None,
) -> tuple[tuple[Quotation, ...], dict[str, Any]]:
    """Every sentence this item may pull, best first, and the tally of the ones it may not.

    A list, because a chooser may have to take the second: the best sentence can share its block
    with the statistic the page selected, and the answer to that is the next candidate, not a
    page with no pull quote (`harness-local/answers.md`, Q87.2). The tally travels with it so the
    refusal, when there is one, is a count and not a shrug.
    """
    lowest, highest = QUOTE_WINDOW if window is None else window
    considered = 0
    refused: dict[str, int] = {}
    eligible: list[tuple[tuple[int, ...], int, Quotation]] = []

    for position, cut in enumerate(cuts):
        for offset, (begin, end) in enumerate(sentence_spans(cut.text)):
            sentence = cut.text[begin:end]
            considered += 1
            why = _fragment(sentence)
            if why is None and position == 0 and offset == 0:
                why = "first-sentence"
            if why is None and not lowest <= len(sentence) <= highest:
                why = "short" if len(sentence) < lowest else "long"
            if why is not None:
                refused[why] = refused.get(why, 0) + 1
                continue
            penalties = tuple(
                0 if _QUOTE_RULES[name](sentence, deck) else 1 for name in QUOTE_PREFERENCE
            )
            eligible.append(
                (
                    penalties,
                    len(eligible),
                    Quotation(sentence, cut.block, cut.offset + begin, cut.offset + end),
                )
            )

    ranked_rows = tuple(row[2] for row in sorted(eligible, key=lambda row: (row[0], row[1])))
    tally: dict[str, Any] = {
        "sentences": considered,
        "refused": dict(sorted(refused.items())),
        "window": [lowest, highest],
        "never": list(QUOTE_NEVER),
    }
    return ranked_rows, tally


def quotation_of(
    prose: str,
    cuts: tuple[Cut, ...],
    deck: str,
    *,
    window: tuple[int, int] | None = None,
) -> tuple[Quotation | None, Reason | None]:
    """The best sentence this item may pull, or the reason nothing may be pulled.

    No fallback and no trimming: a sentence is eligible on the window and on being whole, and the
    preference order picks among eligible ones. When nothing is eligible the device is refused by
    name and the page takes another device or ends short — a sentence widened or trimmed to fit
    the bar is the same move as a budget relaxed to pass a gate.
    """
    candidates, tally = ranked(prose, cuts, deck, window=window)
    if candidates:
        return candidates[0], None
    return None, Reason("device", "no-quotable-sentence", tally)


def quotable_sentence(
    text: str,
    *,
    window: tuple[int, int] | None = None,
    deck: str = "",
) -> Quotation | None:
    """The sentence to pull from one paragraph of prose, or None when nothing qualifies.

    The public door to the pull quote's rule, for a caller that has text and no item — a study
    that tunes the bars passes `window`, and never a copy of the rule. Offsets index `text`, so
    a caller can prove the slice the same way the profile's own test does.
    """
    quotation, _ = quotation_of(text, (Cut(0, 0, text),), deck, window=window)
    return quotation


def squash(value: object) -> str:
    """A string as one line of lowercase words, for comparing two statements of one fact."""
    return " ".join(str(value or "").split()).casefold()
