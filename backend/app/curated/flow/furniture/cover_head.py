"""The cover's masthead: one line for the paper's name, one for its extent.

The head chooses the narrow frame's own block when the masthead cannot stand on one line.
The extent has the same law: a spelled figure that wraps at its own hyphen falls back to its
numeral form, which still carries `edition.read` and still agrees with the footer. The limit
is stated as a reason when the cover collects reasons.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, format_minutes, spelled_extent
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..keyed import keyed
from .page_build import render
from .page_words import cover_words

#: The cover head a narrow frame sets its masthead smaller in (plan §8.0, the owner's decision).
NARROW_COVER_HEAD = "cover-head-phone"


def compose(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    findings: list[Reason] | None = None,
) -> list[Part]:
    """The masthead block, at the frame's own step and with a one-line extent."""
    words = cover_words(style, plan)
    block = "cover-head"
    head = render(style, block, words, frame.content_px, cuts, type_scale=frame.type_scale)
    if style.blocks.get(NARROW_COVER_HEAD) is not None and head and len(head[0].lines) > 1:
        block = NARROW_COVER_HEAD
        head = render(style, block, words, frame.content_px, cuts, type_scale=frame.type_scale)
    written = str(words["edition.sitting"])
    expected = "".join(written.split()).casefold()
    wrapped = any(
        "".join(" ".join(line.text for line in part.lines).split()).casefold() == expected
        and len(part.lines) > 1
        for part in head
    )
    number = plan.ledger.numbers.get("edition.read") if plan.ledger else None
    if wrapped and number is not None and format_minutes(number.value):
        words = {
            **words,
            "edition.sitting": keyed(number, f"{format_minutes(number.value)} min"),
        }
        head = render(style, block, words, frame.content_px, cuts, type_scale=frame.type_scale)
        if findings is not None:
            findings.append(
                Reason(
                    kind="limit",
                    code="cover.extent_numeral",
                    params={"words": spelled_extent(number.value)},
                )
            )
    return head
