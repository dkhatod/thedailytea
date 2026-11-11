"""The doorway to the stories an edition could not fit (TASK-DK0297).

The owner's ruling: *"if a story is that long and will never be shown otherwise, it can be shown in
a brief to showcase it - and can be clicked and opened in the reader."* So a story held for length
is not silence: it is one brief on the page that states what the edition did not print - its own
title, the deck the source states, and its own link.

Three rules keep it honest, and they are the reason this is not a teaser:

* **the source's words or nothing.** The title is the item's, the summary is the deck the source
  states (a substring, asserted), and when the source states none the brief says so instead of
  writing one. No invented copy, ever - the same rule as the publisher label (`DK0288`) and the
  video description.
* **a brief is not a print.** The item stays `held` for accounting; the brief is how a reader meets
  it, not a claim that the paper carried it.
* **the existing shapes.** One index line, in the briefs page's or the close page's own list
  (`ADR-0053`'s pointer), opening the reader's article view by the item's URL.

Doc: `docs/paper-pages.md` (the briefs and close roles). ADR: `ADR-0071` §2.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from typing import Any, Final

#: The reason codes that mean a story was held for **length**: the story does not fit whole in the
#: pages this edition may print. A brief is for that story, not for one the edition chose not to
#: print (a budget hold is the lead's, and a story held whole already prints its own held record).
LENGTH_HELD: Final[frozenset[str]] = frozenset({"held.needs-block"})


def held_briefs(held: Sequence[Any], material: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One brief per story held for length: its own title, the deck the source states, its own link.

    The story the paper could not fit still reaches the reader (TASK-DK0297): a brief is the
    doorway, not a claim that the story printed. Nothing is invented - the title and the summary
    are the source's own words, and when it states no summary the brief says so instead of writing
    one (`summary` is null). The link is the item's own URL; a brief without one would be a
    decoration, so it carries the row shape `ADR-0053`'s pointer already has.
    """
    items = {
        str(row.get("id")): row
        for row in material.get("items") or ()
        if isinstance(row, Mapping)
    }
    briefs: list[dict[str, Any]] = []
    for row in held:
        if row.reason.code not in LENGTH_HELD:
            continue
        item = items.get(str(row.item)) or {}
        # The deck is the source's own words with the feed's HTML entities decoded: `West&#8217;s`
        # and `West's` are the same word, and printing the entity would be a rendering bug wearing
        # the source's authority. Decoding is the only change the text undergoes.
        deck = html.unescape(item["deck"]) if isinstance(item.get("deck"), str) else ""
        summary = deck.strip() or None
        url = item.get("url")
        briefs.append(
            {
                "item": str(row.item),
                "title": str(row.title),
                "summary": summary,
                # The absent case is stated, not filled: a brief never writes the summary.
                "summary_absent": summary is None,
                "url": url if isinstance(url, str) and url.startswith("http") else None,
                "source": str(item.get("source") or ""),
                "reason": row.reason.as_dict(),
            }
        )
    return briefs


#: What one door costs the page that prints it, per format, measured on the rendered page:
#: `image-heavy` phone, 2026-11-11, three doors on the close page drew 903.3px of a 965.0px page
#: with 61.7px of chrome — 301.1px a door. A4's close page draws its doors inside the box, and the
#: number is the same shape of measurement; a human re-records both after a round.
BRIEF_PX: Final[dict[str, float]] = {"a4": 220.0, "phone": 301.1}


def briefs_height(box: Any, briefs: Sequence[Mapping[str, Any]]) -> float:
    """What these doors cost the page, in the box's own points: content, charged like a block."""
    return round(len(briefs) * BRIEF_PX.get(box.format, 0.0), 1)


def briefs_that_fit(box: Any, briefs: Sequence[Mapping[str, Any]], room: float) -> list[Any]:
    """The doors this page can hold, in order. The rest are stated by the page's `list` instead.

    A door is about 301px on the phone and the close page has 570px after its own reserve, so one
    door fits and two do not; printing them anyway drew a 965px page in an 844px box. The `list`
    names every held story whether or not its door printed, so a capped door hides nothing
    (TASK-DK0339).
    """
    each = BRIEF_PX.get(box.format, 0.0)
    if each <= 0:
        return list(briefs)
    return list(briefs[: int(room // each)])


def held_rows(held: Sequence[Any]) -> list[dict[str, Any]]:
    """The close page's list of what the edition did not print: one line per held story.

    No link here: this is the accounting line, and `held_briefs` is the door. Keeping them apart
    lets the list stay a ledger while the brief stays a row a reader can open.
    """
    return [
        {
            "title": row.title,
            "url": None,
            "blocks": row.reason.params.get("blocks", 0),
            "code": row.reason.code,
            "reason": row.reason.as_dict(),
        }
        for row in held
    ]
