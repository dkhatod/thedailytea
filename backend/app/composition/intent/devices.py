"""The device layer: which figure or sentence a page may set, and why it may not.

A device is a claim about the story, not a piece of furniture: a number set large, or a sentence
pulled out of its paragraph. The judgement lives here — is this token a quantity at all, does its
clause give it context, is the number on its own a year — and so does the choice, one function per
device. `contract.py` asks for it; `intent/profile.py` shares the token rule, because a profile
that says "the item states 412 states" and a page that refuses to print it are two answers to one
question (`harness-local/answers.md`, Q81, Q86).

Three things this module deliberately does not do: it does not charge a page (that is
`contract._with_height`, because the cost belongs to the page), it does not decide what a block
prints (the plan does), and it does not read the material (the contract does).

The records it returns are the device vocabulary, and they are re-exported by `contract.py`
because the ledger, the plan and the report import them from there.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from app.composition.intent.quotation import SENTENCE_END
from app.composition.intent.terms import Reason

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.composition.intent.profile import MaterialProfile

__all__ = [
    "FIGURE_CONTEXT_WORDS",
    "NOUN_WORDS",
    "NUMBER",
    "YEAR",
    "BlockRange",
    "Device",
    "Figure",
    "Sentence",
    "figure",
    "has_substance",
    "justify",
    "meaning",
    "quote",
    "sentences",
]


@dataclass(frozen=True)
class BlockRange:
    """Half-open block indices into one item's body."""

    start: int
    end: int

    def as_dict(self) -> dict[str, int]:
        return {"start": self.start, "end": self.end}


@dataclass(frozen=True)
class Sentence:
    """A sentence the item states, verbatim, and the block it came from."""

    text: str
    range: BlockRange

    def as_dict(self) -> dict[str, Any]:
        return {"text": self.text, "range": self.range.as_dict()}


@dataclass(frozen=True)
class Figure:
    """A number the item states, verbatim, with the clause that states it."""

    value: str
    clause: str
    range: BlockRange

    def as_dict(self) -> dict[str, Any]:
        return {"value": self.value, "clause": self.clause, "range": self.range.as_dict()}


@dataclass(frozen=True)
class Device:
    """A typographic device, its verdict, and the thing it would print.

    `repeats` says the payload is text the source already prints in the reading flow
    (a sentence lifted out of a paragraph we still print in full). Emphasis may
    repeat; it may not replace the paragraph it came from. A device that would give
    the reader less text than the source states is not a device, it is a loss.
    """

    used: bool
    reason: Reason
    payload: Sentence | Figure | None = None
    repeats: bool = False
    # What it costs the page it prints on: measured on the rendered page when the previous
    # pass could see one, estimated from its own type step when it could not.
    height_px: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "used": self.used,
            "repeats": self.repeats,
            "reason": self.reason.as_dict(),
            "payload": None if self.payload is None else self.payload.as_dict(),
            "height_px": round(self.height_px, 1),
        }


# A figure is a number the item states. This reads a token, not a meaning: the
# clause travels with it so a reader (and a review) can check the number's context.
# One digit alone is usually an ordinal or a list number ("1 —", "Paragraph 0"),
# so a figure must have substance: two digits, or a unit.
NUMBER: Final[re.Pattern[str]] = re.compile(
    r"(?<![\w.])(?:\d[\d.,]*\s?(?:%|percent|million|billion|bn|k)?|\d{2,})(?![\w])"
)


def has_substance(token: str) -> bool:
    """A one-digit number with no unit is a label, not a quantity."""
    digits = sum(character.isdigit() for character in token)
    return digits >= 2 or any(
        word in token.lower() for word in ("%", "percent", "k", "m", "bn", "million", "billion")
    )


YEAR: Final[re.Pattern[str]] = re.compile(r"^(?:19|20)\d{2}$")

# A figure is a salience claim, not a number detector. It is printed only when the
# number's context justifies it, and otherwise withheld with a reason. The engine does
# not know what matters; it knows when it cannot say, and then it does not print 58px.
FIGURE_CONTEXT_WORDS: Final[tuple[str, ...]] = (
    "%",
    "percent",
    "million",
    "billion",
    "billion",
    "people",
    "person",
    "boats",
    "minutes",
    "hours",
    "days",
    "years",
    "states",
    "dollars",
    "pounds",
    "kilometres",
    "kilometers",
    "miles",
    "tonnes",
    "tons",
)


NOUN_WORDS: Final[tuple[str, ...]] = FIGURE_CONTEXT_WORDS


def meaning(sentence: str, match: re.Match[str]) -> tuple[str, str]:
    """The number plus the noun that gives it meaning, or a reason it has none."""
    value = match.group(0).strip()
    if any(word in value.lower() for word in ("%", "percent", "million", "billion", "bn")):
        return value, "unit-with-clause"
    rest = sentence[match.end() :].strip()
    for word in rest.split()[:2]:
        cleaned = re.sub(r"[^a-z]", "", word.lower())
        if cleaned in NOUN_WORDS:
            return f"{value} {word.strip('.,;:')}", "noun-with-clause"
    if any(word in sentence.lower() for word in NOUN_WORDS):
        # the noun is elsewhere in the clause: keep the bare value, and say how it earns it
        return value, "clause-with-noun"
    return value, "no-meaning"


def justify(sentence: str, match: re.Match[str]) -> tuple[bool, str]:
    """Can this number be shown big, with this clause, without overclaiming?"""
    before = sentence[: match.start()]
    if before.count("(") > before.count(")"):
        return False, "parenthetical"
    token = match.group(0).strip()
    has_context = any(word in sentence.lower() for word in FIGURE_CONTEXT_WORDS) or "$" in sentence
    if YEAR.match(token) and not has_context:
        return False, "year-alone"
    if not has_context:
        return False, "no-context"
    if len(sentence.split()) < 6:
        return False, "no-context"
    return True, "quantity-with-clause"


def sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_END.split(text) if part.strip()]


def figure(body: Sequence[Mapping[str, Any]], ranges: Sequence[BlockRange]) -> Device:
    """The first number the shown blocks state, if its context justifies it.

    Every number considered and refused is recorded in `params.skipped`, so the choice
    is auditable: a year in a parenthetical is visible as rejected, not invisible.
    """
    withheld: tuple[int, str, str] | None = None
    skipped: list[dict[str, Any]] = []
    for span in ranges:
        for index in range(span.start, span.end):
            block = body[index]
            if block.get("kind") != "paragraph" or not block.get("text"):
                continue
            for sentence in sentences(str(block["text"])):
                # Every number in the sentence is considered: a year can come first and
                # the quantity that earns the space can follow it.
                for match in NUMBER.finditer(sentence):
                    if not has_substance(match.group(0)):
                        continue
                    justified, why = justify(sentence, match)
                    value, salience = meaning(sentence, match)
                    if justified and salience == "no-meaning":
                        justified, why = False, "no-meaning"
                    if justified:
                        return Device(
                            used=True,
                            reason=Reason(
                                "device",
                                "figure.number-with-context",
                                {
                                    "block": index,
                                    "value": value,
                                    "why": why,
                                    "salience": salience,
                                    "skipped": skipped,
                                },
                            ),
                            payload=Figure(value, sentence, BlockRange(index, index + 1)),
                            repeats=True,
                        )
                    skipped.append({"block": index, "value": value, "why": why})
                    if withheld is None:
                        withheld = (index, value, why)
    if withheld is not None:
        index, value, why = withheld
        return Device(
            used=False,
            reason=Reason(
                "device", "figure.withheld", {"block": index, "value": value, "why": why}
            ),
        )
    return Device(used=False, reason=Reason("device", "figure.no-number-in-source", {}))


def quote(
    profile: MaterialProfile,
    *,
    item: str,
    body: Sequence[Mapping[str, Any]],
    spans: Sequence[BlockRange],
    claimed: set[int],
) -> Device:
    """The pull quote the lead item's profile chose, justified — this module searches nothing.

    `intent/quotation.py` is the one author of which sentence may be pulled: the window, the
    never-rules and the preference order arrive here already applied, best first, so a
    150-character sentence cannot be selected by one module and refused by the other.

    `claimed` is the block the page's *selected* statistic repeats. A candidate that shares it is
    skipped and the next one is taken — a page has two gestures available and one paragraph
    cannot carry both — and the skip is recorded on the device that prints. When every candidate
    is claimed the refusal says so with its own code, which is not the same answer as "nothing
    was worth pulling" (`harness-local/answers.md`, Q87.2).
    """
    candidates = profile.quotations or (
        (profile.quotation,) if profile.quotation is not None else ()
    )
    if not candidates:
        refusal = next(
            (row for row in profile.withheld if row.code == "no-quotable-sentence"), None
        )
        return Device(
            used=False,
            reason=Reason(
                "device", "no-quotable-sentence", dict(refusal.params) if refusal else {}
            ),
        )
    printed = {index for span in spans for index in range(span.start, span.end)}
    skipped: list[int] = []
    for quotation in candidates:
        inside = 0 <= quotation.block < len(body) and quotation.text in str(
            body[quotation.block].get("text") or ""
        )
        if not inside or quotation.block not in printed:
            return Device(
                used=False,
                reason=Reason(
                    "device",
                    "quote-not-in-item",
                    {
                        "item": item,
                        "block": quotation.block,
                        "chars": len(quotation.text),
                        "printed": inside,
                    },
                ),
            )
        if quotation.block in claimed:
            skipped.append(quotation.block)
            continue
        params: dict[str, Any] = {
            "block": quotation.block,
            "chars": len(quotation.text),
        }
        if skipped:
            params["skipped_claimed"] = list(skipped)
        return Device(
            used=True,
            reason=Reason("device", "quote.verbatim-sentence", params),
            payload=Sentence(quotation.text, BlockRange(quotation.block, quotation.block + 1)),
            repeats=True,
        )
    return Device(
        used=False,
        reason=Reason(
            "device",
            "quote.block-claimed",
            {"block": skipped[0], "figure": "figure", "skipped": list(skipped)},
        ),
    )


