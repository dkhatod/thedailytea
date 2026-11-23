"""A printed value that carries its ledger key (ADR amendment 10 §1).

The composer never formats a number and then re-parses the text to find its key: a
builder takes the ledger value, formats the words once, and passes both as a `Keyed`.
A block's slots accept a `Keyed` where they accept a string, so the key travels with
the words into the measured `Part` and from there into the page plan's primitive.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.curated.contracts.editorial import LedgerNumber

__all__ = ["Keyed", "joined", "keyed"]


@dataclass(frozen=True)
class Keyed:
    """Words the paper prints, and the ledger numbers those words state."""

    text: str
    numbers: tuple[LedgerNumber, ...] = ()

    def __str__(self) -> str:
        return self.text

    def __bool__(self) -> bool:
        return bool(self.text)


def keyed(number: LedgerNumber | None, text: str) -> Keyed:
    """Words plus the one number they print, or plain words when the ledger has no key."""
    return Keyed(text, (number,) if number is not None else ())


def joined(parts: Iterable[str | Keyed], separator: str = " · ") -> Keyed:
    """Join labelled pieces, keeping every number a piece states."""
    kept = [part for part in parts if str(part)]
    text = separator.join(str(part) for part in kept)
    numbers: list[LedgerNumber] = []
    for part in kept:
        if isinstance(part, Keyed):
            numbers.extend(part.numbers)
    return Keyed(text, tuple(numbers))
