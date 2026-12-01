"""A placed page's shape, as one string: what the eye meets before it reads a word.

ADR-0113 §4, built on ADR-0112's primitives. A page's shape is its structure, not its
content: whether it reads or is furniture, how many columns its type is set in, whether it
opens a piece, and what the first picture does. Two neighbouring pages with one signature
are one page printed twice, and the judge says so (`rhythm.repeat`).

The signature is stated on the plan, so a flatplan can prefer a different fitting shape and
say why when it cannot. It is derived from the primitives the flow already placed: nothing
here decides anything, and adding a treatment to the vocabulary changes no arithmetic.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .page_plan import Page

#: A page that prints a piece's body, as opposed to the cover, contents and closing pages.
READING = "reading"
FURNITURE = "furniture"

#: A picture that spans the type's measure is a plate; the rest sit in a column.
PLATE_SHARE = 0.9


def signature_of(page: Page) -> str:
    """`primitive|columns|opener|detail`, the page's shape as data.

    `columns` is how many distinct x positions the body type is set at, so a page whose
    measure changes mid-page states the change rather than hiding it. `detail` is the first
    picture's treatment: a page that opens with a plate differs from one that opens with a
    column, and that difference is the variety a reader feels.
    """
    primitive = READING if page.role == "body" else FURNITURE
    columns = len(
        {one.x_px for one in page.primitives if one.type == "text" and one.role == "body"}
    )
    opener = "head" if any(one.role == "title" for one in page.primitives) else "none"
    return f"{primitive}|{max(columns, 1)}|{opener}|{_detail(page)}"


def _detail(page: Page) -> str:
    """The treatment of the page's first picture, or `none` when it prints no picture."""
    pictures = [one for one in page.primitives if one.type == "picture"]
    if not pictures:
        return "none"
    first = pictures[0]
    if first.picture_scale is not None and first.picture_scale.treatment != "none":
        return str(first.picture_scale.treatment)
    body = [one.w_px for one in page.primitives if one.type == "text" and one.role == "body"]
    return "plate" if body and first.w_px >= PLATE_SHARE * max(body) else "column"


__all__ = ["FURNITURE", "PLATE_SHARE", "READING", "signature_of"]
