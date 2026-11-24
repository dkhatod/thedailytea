"""Restate one desk line after More is cut: how many of its rows the back page prints.

The front and the desk heads are composed before More exists, so their detail line states
no such count at first. This pass reads the back page's own ledger key and re-measures the
same words in the same face. One owner, one phrase; the unprinted rest is never named.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import ceil

from app.curated.contracts.editorial import Ledger
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Style
from app.curated.typeset import Cut, break_lines

from .errors import FlowError


def restated_details(
    pages: Sequence[Page],
    style: Style,
    ledger: Ledger,
    cuts: Mapping[str, Cut],
) -> list[Page]:
    """Add More's count to the desk lines that carry a `desk.<id>.left` ledger number.

    A desk with no rows in More keeps its line without a trailing phrase; a line with no
    such marker (the cover's own desk line) is left alone.
    """
    words = style.labels.get("desk.in_more", " · {n} in More")
    out: list[Page] = []
    for page in pages:
        parts: list[Primitive] = []
        for part in page.primitives:
            ids = [
                number.key[len("desk.") : -len(".left")]
                for number in part.numbers
                if number.key.startswith("desk.") and number.key.endswith(".left")
            ]
            counts = [
                number
                for desk_id in ids
                if (number := ledger.numbers.get(f"more.desk.{desk_id}")) is not None
                and number.value
            ]
            if not counts or part.type != "text" or not part.size_px or not part.line_px:
                parts.append(part)
                continue
            cut = cuts.get(part.cut or "")
            if cut is None:
                raise FlowError(f"the desk line states an unknown cut `{part.cut}`")
            text = " ".join(line.text for line in part.lines) + "".join(
                words.replace("{n}", str(int(number.value))) for number in counts
            )
            lines = break_lines(
                text,
                cut,
                part.size_px,
                part.w_px,
                tracking_px=part.tracking_px or 0.0,
            )
            parts.append(
                part.model_copy(
                    update={
                        "lines": [
                            TextLine(text=line.text, width_px=ceil(line.width_px)) for line in lines
                        ],
                        "height_px": len(lines) * part.line_px,
                        "numbers": [*part.numbers, *counts],
                    }
                )
            )
        out.append(page.model_copy(update={"primitives": parts}))
    return out
