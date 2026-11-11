"""Figures: the numbers a story already states.

A number panel quotes a figure the story prints. It never invents one: the value
comes from the item's own text, and the label is the sentence around it, so a
reader can find the number where it is argued. The panel is an event, so it costs
rows like any other furniture and the drift probe can check it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..model import Item

DIGITS = re.compile(r"\b\d[\d,.]*\b")

CLOCK = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
"""A timetable is not a statistic. `07:10` printed as a number panel turned a ferry
notice into a page that shouted "07", which is an emphasis the material did not
argue for. A figure is a quantity the story uses, not a clock reading."""


def _is_figure(text: str, start: int, end: int) -> bool:
    """Whether a numeral is a quantity this story argues with.

    The test is the text around it, not the numeral: a value followed by a minute
    reading is a time, and a value with a leading zero is a code or a timetable
    ("07"), not a count.
    """
    value = text[start:end]
    if any(span.start() <= start and end <= span.end() for span in CLOCK.finditer(text)):
        # Inside a clock reading, either half: 07 and 10 of 07:10 are one thing.
        return False
    return not (len(value) > 1 and value.startswith("0") and not value.startswith("0."))


@dataclass(frozen=True, slots=True)
class Figure:
    """A value the story states, and the sentence that states it."""

    value: str
    label: str
    block: int
    """The body block the value appears in, so the plan can show its source."""

    def to_json(self) -> dict[str, object]:
        return {"value": self.value, "label": self.label, "block": self.block}

    @classmethod
    def from_json(cls, raw: dict[str, object]) -> Figure:
        return cls(
            value=str(raw["value"]),
            label=str(raw.get("label", "")),
            block=int(raw.get("block", 0)),
        )


MAX_LABEL_CHARS = 96


def _clause_around(text: str, start: int, end: int) -> str:
    """The clause the figure sits in, capped so the label stays a label.

    A figure set beside a paragraph is an invitation, not the paragraph again.
    The clause is cut on a comma, semicolon or full stop where one is close.
    """
    left = max(text.rfind(". ", 0, start), text.rfind("; ", 0, start), text.rfind(", ", 0, start))
    right = min(
        (
            index
            for index in (text.find(". ", end), text.find("; ", end), text.find(", ", end))
            if index >= 0
        ),
        default=len(text),
    )
    clause = text[left + 2 if left >= 0 else 0 : right + 1 if right < len(text) else len(text)]
    clause = clause.strip()
    if len(clause) > MAX_LABEL_CHARS:
        clause = clause[:MAX_LABEL_CHARS].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return clause


def find(item: Item, *, start: int = 0, most: int = 2) -> Figure | None:
    """The first figure this part of the story states.

    A story with no figure gets no panel. `most` caps the numerals taken from one
    item, so a page cannot become a table.
    """
    taken = 0
    for index in range(start, len(item.body)):
        text = str(item.body[index].get("text") or "")
        match = next(
            (
                found
                for found in DIGITS.finditer(text)
                if _is_figure(text, found.start(), found.end())
            ),
            None,
        )
        if match is None:
            continue
        taken += 1
        if taken > most:
            return None
        return Figure(match.group(0), _clause_around(text, match.start(), match.end()), index)
    return None


MAX_BARS = 4
"""A panel draws bars, not a table. Beyond four the page reads as a spreadsheet."""


def all(item: Item, *, most: int = MAX_BARS) -> tuple[Figure, ...]:
    """Every figure the item states, in reading order, at most `most` of them.

    A chart panel needs more than one value to draw a comparison, and it must not
    invent one. An item whose paragraphs state three numbers yields three bars.
    """
    found: list[Figure] = []
    seen: set[int] = set()
    for index, block in enumerate(item.body):
        text = str(block.get("text") or "")
        candidates = [
            found for found in DIGITS.finditer(text) if _is_figure(text, found.start(), found.end())
        ]
        for match in candidates:
            if index in seen:
                break
            seen.add(index)
            found.append(
                Figure(
                    match.group(0),
                    _clause_around(text, match.start(), match.end()),
                    index,
                )
            )
            break
        if len(found) >= most:
            break
    return tuple(found)


__all__ = ["MAX_BARS", "Figure", "all", "find"]
