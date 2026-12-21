"""The page end's field: the coda and calm field a closing page draws.

`page_end.fill_last_page` decides what the hole below a cut story takes; this
module draws the pieces that fill it: the coda line set under the end mark,
and the calm field that centres a story's tail in a page that keeps more air
than the floor. Moved from `page_end` — the decision stays there, the drawing
stands on its own.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.style import Style


def _coda_parts(style: Style, body: object, x_px: int, y_px: int, width: int) -> list[Primitive]:
    """The read's one coda line, under the mark, in the paper's own tail voice (D170).

    A page form that already printed the tail (a mixed piece, a lead) keeps it: this draws the
    line only where the pour left it out, so one read never states its close twice.
    """
    from ..printed_body import label as cut_label

    printed_number = getattr(body, "printed_number", None)
    total_number = getattr(body, "total_number", None)
    if printed_number is None or total_number is None:
        return []
    keyed = cut_label(style, "labels.body_cut.tail", printed_number, total_number)
    if not keyed.text:
        return []
    type_row = style.types["meta"]
    line = TextLine(text=keyed.text, width_px=min(width, max(40, len(keyed.text) * 7)))
    return [
        Primitive(
            type="text",
            role="credit",
            x_px=x_px,
            y_px=y_px,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[line],
            item_id=getattr(body, "item_id", None),
            group_id="tail",
            tone="ink",
            numbers=list(keyed.numbers),
        )
    ]


def _calm_field(
    style: Style, body: object, frame: object, top_px: int, foot: int
) -> list[Primitive]:
    """The end mark and coda set in a stated calm field: a book's last page, centred optically.

    A page that keeps more air than the floor is not left as a silent hole: its coda moves into
    the field at the optical centre (a little above the middle), under a short centred rule, so
    the white reads as the page's rest and not as a page that failed to fill (owner, D221/D224).
    """
    from ..printed_body import label as cut_label

    printed_number = getattr(body, "printed_number", None)
    total_number = getattr(body, "total_number", None)
    if printed_number is None or total_number is None:
        return []
    keyed = cut_label(style, "labels.body_cut.tail", printed_number, total_number)
    if not keyed.text:
        return []
    type_row = style.types["meta"]
    width = max(40, len(keyed.text) * 7)
    field = max(0, foot - top_px)
    mid = top_px + int(field * 0.42)
    centre = int(getattr(frame, "width_px", 0) // 2)
    cut = style.fonts[type_row.cut].metrics_id
    return [
        Primitive(
            type="rule",
            role="rule",
            tone="soft",
            x_px=centre - 60,
            y_px=mid,
            w_px=120,
            h_px=1,
            cut=cut,
            size_px=1,
            line_px=1,
        ),
        Primitive(
            type="text",
            role="credit",
            x_px=centre - width // 2,
            y_px=mid + 16,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=cut,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[TextLine(text=keyed.text, width_px=width)],
            item_id=getattr(body, "item_id", None),
            group_id="tail",
            tone="ink",
            numbers=list(keyed.numbers),
        ),
    ]


def _rationed(story: str, page: int, share: float, shape: object, reason: str, name: str) -> Reason:
    """Why one band did not print: the fact that refused it, never prose (owner, D183)."""
    return Reason(
        kind="editor",
        code="page_end.band_rationed",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "shape": name,
            "cause": reason,
            "band_min_share": getattr(shape, "band_min_share", 0),
            "band_max_share": getattr(shape, "band_max_share", 0),
            "band_max_per_edition": getattr(shape, "band_max_per_edition", 0),
        },
    )
