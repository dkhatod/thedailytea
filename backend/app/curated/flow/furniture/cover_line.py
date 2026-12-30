"""The cover's lead line: the story's standfirst when its headline prints inside too."""

from __future__ import annotations

from typing import Any


def line(values: dict[str, Any], inside: bool) -> bool:
    """Swap the cover lead title for the story's own brief when the headline prints inside.

    Returns whether the title was swapped, so the cover's lead text keeps the title role and is
    not read as a body column by the critic's measure reading.
    """
    title_text = str(values.get("item.title") or "").strip()
    deck_text = str(values.get("item.deck") or "").strip()
    short_title = len(title_text) <= 200 and len(title_text.split()) <= 30
    swapped = False
    if (
        inside
        and short_title
        and deck_text
        and deck_text.casefold() != title_text.casefold()
        and len(deck_text) <= 90
        and len(deck_text.split()) <= 15
    ):
        values["item.title"] = deck_text
        values["item.deck"] = ""
        swapped = True
    elif inside and short_title:
        brief_text = " ".join(str(values.get("item.brief") or "").split())
        first = brief_text.split(". ", 1)[0].rstrip(".") + "." if brief_text else ""
        if (
            first
            and first.casefold() != title_text.casefold()
            and len(first) <= 90
            and len(first.split()) <= 15
        ):
            values["item.title"] = first
            swapped = True
    return swapped
