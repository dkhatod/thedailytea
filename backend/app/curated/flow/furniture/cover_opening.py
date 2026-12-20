"""The type cover's opening: the lead's own first paragraphs, never invented words.

A paragraph is a break the source already made (ADR a10 §3). A type front prints whole
paragraphs under its headline, and **how many** is the negotiation ADR-0121 asks for: the
material offers its paragraphs and the page keeps the largest run of them its room still holds,
so the same rows print two paragraphs on a page with a deep cast and six on a page with a short
one. A list-like body has no honest opening and keeps the Statement cover instead.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..makeup_row import _sentences as sentences_of
from .page_build import render

#: The shortest paragraph that opens a story: a caption, a credit line or a label is not one.
OPENING_MIN_CHARS = 80

#: The smallest printed width a cover picture is worth: below it the cover prints in type.
COVER_PICTURE_MIN_PX = 200


def compose(
    style: Style,
    lead: ItemFacts,
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    fits: Callable[[list[Part]], bool] | None = None,
) -> list[Part]:
    """The opening band: the lead's whole paragraphs, as many as `fits` still holds.

    `fits` is the page's own room, asked once per paragraph and then once per sentence: the
    caller measures the stack it would print, so this module never guesses a budget and the
    front never prints a paragraph it had to cut. Without it the band is the one paragraph that
    makes a standfirst.
    """
    paragraphs = [
        block.text.strip()
        for block in lead.body
        if block.kind == "paragraph" and len(block.text.strip()) >= OPENING_MIN_CHARS
    ]
    lead_picture = _lead_picture(style, lead, cuts, frame)

    def printed(text: list[str]) -> list[Part]:
        return lead_picture + _band(style, cuts, frame, text)

    chosen: list[str] = []
    refused: str | None = None
    for paragraph in paragraphs:
        trial = [*chosen, paragraph]
        if fits is not None and not fits(printed(trial)):
            refused = paragraph
            break
        chosen = trial
        if fits is None:
            break
    # A whole paragraph is coarser than the room a front has left, and a front prints no half
    # paragraph: it prints whole *sentences* of the one it could not take, which is the copyfit
    # a printed page uses for a standfirst (§15 rule 10: it ends on a full stop, never in an
    # ellipsis). On `2026-12-01` this is what turns a 168 px band under the masthead into the
    # room for the lead's own next sentences.
    if fits is not None and refused:
        for sentence in sentences_of(refused):
            trial = [*chosen, sentence]
            if not fits(printed(trial)):
                break
            chosen = trial
    if not chosen:
        return lead_picture
    return printed(chosen)


def _band(style: Style, cuts: Mapping[str, Cut], frame: Frame, paragraphs: list[str]) -> list[Part]:
    """The printed band for these paragraphs: one block, so its rule and its glue print once."""
    return render(
        style,
        "cover-opening-text",
        {"cover.opening": " ".join(paragraphs)},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )


def _lead_picture(
    style: Style, lead: ItemFacts, cuts: Mapping[str, Cut], frame: Frame
) -> list[Part]:
    """The lead's own picture over the opening, at the largest size its file holds.

    A type cover printed type only, so a day whose lead carried a picture printed a cover with no
    picture at all: the cast route skips the lead by design, and this route asked for none. The
    picture is offered here at the size it can honest print — the box is the material's, never the
    reverse — and a picture too small to read is left out rather than stretched.
    """
    if lead.picture is None or not (lead.picture.url or "").strip():
        return []
    measured = of(lead.picture)
    if not measured.affordance.usable_work_art:
        return []
    held = (measured.capacity.px_w or 0) / max(1.0, style.picture_density)
    if held < COVER_PICTURE_MIN_PX:
        return []
    width = int(min(frame.content_px, held))
    return render(
        style,
        "column-picture",
        {"item.title": lead.title},
        width,
        cuts,
        item=lead,
        type_scale=frame.type_scale,
    )
