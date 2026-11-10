"""Draw the contract: the plan an intermediate renderer reads (S1, not F5).

The real reader has no seam for a stance page yet (F5 is a proposal, `paper-surface`
is the intermediate renderer), so this module emits the plan that surface already
knows how to draw: pages, regions, blocks. It adds nothing the surface cannot show
and it invents no text: every string comes from the contract's source ranges.

Two shapes, one plan: the width decides the measure, not the page's contents.
"""

from __future__ import annotations

from typing import Any, Final

from app.composition.intent.contract import (
    BlockRange,
    Contract,
    Device,
    Page,
    Sentence,
    build_intent,
)
from app.composition.intent.geometry import box as page_box
from app.composition.intent.pagination import is_stub

RENDERER: Final[dict[str, Any]] = {
    "name": "paper-surface",
    "kind": "intermediate",
    "label": "intermediate renderer: harness-local/paper-surface, not the reader",
}

#: A kind of material that has no title of its own gets a label, not the lead's title.
#: A label names the material ("closing matter"), the way `REPEAT_LABEL` names a repeat;
#: it never claims to be the source's words.
LABELS: Final[dict[str, str]] = {
    "closing": "closing matter",
    "other": "another item",
    "sponsor": "sponsor copy",
}


def _own_title(segment: Any) -> str:
    """The title a piece of material prints under: its own, or an explicit label.

    The lead's title is never borrowed by another piece: that is how promo copy came to
    look like part of the story it followed.
    """
    if segment is None:
        return ""
    return str(segment.title or LABELS.get(str(segment.kind), ""))


def _own_headline(segment: Any) -> str:
    """The story head for a page: only the material's own words, never a label.

    A label is page furniture, not a headline: closing matter prints with its running
    head naming what it is, and with no story title above it to borrow.
    """
    return "" if segment is None else str(segment.title or "")


def _remainder_use_for_regions(regions: list[dict[str, Any]]) -> str | None:
    for region in regions:
        if region.get("role") == "stat" or region.get("pull_quote"):
            return "margin-column"
    return None


def _remainder_use(page: Page) -> str | None:
    """What uses the space beside the body column, or None when the body fills the box.

    A margin column is a designed element only when something is printed in it: a stat, a
    repeated quote, or a picture. Otherwise the leftover is dead air, and the page says so.
    """
    has_device = any(region.get("role") == "stat" or region.get("pull_quote") for region in ())
    return "margin-column" if has_device else None


def _page_label(shape: str, number: int) -> str:
    """A4 paper names its pages A1..; the phone names screens S1.. — no scrolling implied."""
    return f"A{number}" if shape == "a4" else f"S{number}"


def _shape(shape: str) -> dict[str, Any]:
    if shape == "phone":
        # The phone keeps the lead plate: a front page without its photograph is a different
        # front page, and the phone is not a lesser edition.
        return {"label": "phone paper", "wide": False, "span": 12, "plate": True}
    if shape == "a4":
        return {"label": "a4 paper", "wide": True, "span": 12, "plate": True}
    raise ValueError(f"unknown shape {shape!r}: this slice draws a4 and phone only")


def _split_notes(
    rows: list[dict[str, Any]], *, front: bool
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The front page's credit line is a note, not the opening paragraph.

    A disclosure or a numeral takes lines without giving the reader a start. It keeps its place
    on the page (a small note under the byline) and the body begins at the first substantive
    paragraph, which is where the drop cap belongs.
    """
    if not front:
        return [], rows
    notes: list[dict[str, Any]] = []
    body: list[dict[str, Any]] = []
    for row in rows:
        if row["kind"] in ("paragraph", "heading") and is_stub(row["kind"], row.get("text")):
            notes.append(row)
        else:
            body.append(row)
    return notes, body


def _page_limits(page: Page) -> dict[int, float]:
    return {block: max_px for block, _factor, max_px in page.shrunk}


def _blocks(page: Page, contract: Contract) -> list[dict[str, Any]]:
    """Every block this page draws, whole, in source order.

    Nothing is skipped because a device repeats it: a pull quote and a figure are
    display text *on top of* the reading flow, and the ledger checks that both them
    and the paragraph they came from are accounted for.
    """
    body = contract.source["items"][
        [i["id"] for i in contract.source["items"]].index(contract.lead.item)
    ]["body"]
    drawn: list[dict[str, Any]] = []
    drawn_indices = _drawn_indices(page)
    # An excluded picture never draws and never takes an occurrence number: the ledger
    # counts the pictures that print, and a number spent on paid placement is a lie.
    excluded = {index for row in contract.exclusions for index in range(row.start, row.end)}
    occurrence = 0
    for index, block in enumerate(body):
        if index in excluded:
            continue
        if block.get("kind") == "image" and block.get("url"):
            if index in drawn_indices:
                drawn.append(
                    {
                        "kind": "image",
                        "url": block["url"],
                        "block": index,
                        "occurrence": occurrence,
                        "max_height_px": _page_limits(page).get(index),
                    }
                )
            occurrence += 1
        elif index in drawn_indices:
            kind = str(block.get("kind") or "")
            if kind in ("paragraph", "heading", "quote") and block.get("text"):
                drawn.append({"kind": kind, "text": block["text"], "block": index})
            elif kind == "list" and block.get("items"):
                drawn.append(
                    {
                        "kind": "list",
                        "items": [str(row) for row in block["items"]],
                        "block": index,
                    }
                )
            else:
                # Name it on the page as well as in the ledger: a block kind the engine
                # cannot render must not leave a gap that reads as normal typography.
                drawn.append(
                    {"kind": "unsupported", "source_kind": kind or "unknown", "block": index}
                )
    return drawn


def _drawn_indices(page: Page) -> frozenset[int]:
    return frozenset(index for span in page.ranges for index in range(span.start, span.end))


def _figure_region(device: Device, span: int) -> dict[str, Any]:
    payload = device.payload
    return {
        "role": "stat",
        "span": span,
        "repeat": device.repeats,
        "value": getattr(payload, "value", ""),
        "clause": getattr(payload, "clause", ""),
        "range": payload.range.as_dict() if payload else None,
        "reason": device.reason.as_dict(),
    }


def _story(page: Page, contract: Contract, shape: dict[str, Any]) -> dict[str, Any]:
    envelope = next(i for i in contract.source["items"] if i["id"] == contract.lead.item)
    device = contract.devices.get("pull_quote")
    pull = None
    payload = device.payload if device else None
    if isinstance(payload, Sentence):
        span = page.ranges[0] if page.ranges else BlockRange(0, 0)
        if span.start <= payload.range.start < span.end:
            pull = payload.text

    rows = _blocks(page, contract)
    # The plate is chosen from the plan's own image rows — never from `item.image`, which is
    # metadata and may be a block this plan excluded (an advertisement at the head, say).
    plate_block: int | None = None
    if page.role == "front" and shape["plate"]:
        plate_block = next(
            (
                row["block"]
                for row in rows
                if row["kind"] == "image" and row.get("occurrence") is not None
            ),
            None,
        )
    plate_url = next((row.get("url") for row in rows if row["block"] == plate_block), None)
    note_rows, body_rows = _split_notes(rows, front=page.role == "front")
    drop_cap_block = next((row["block"] for row in body_rows if row["kind"] == "paragraph"), None)

    regions: list[dict[str, Any]] = [
        {
            "role": "lead" if page.role == "front" else "continuation",
            "span": shape["span"],
            "blocks": {
                "title": _own_headline(page.segment),
                "label": LABELS.get(str(page.segment.kind)) if page.segment else None,
                "kind": str(page.segment.kind) if page.segment else None,
                "deck": str(envelope.get("deck") or ""),
                "byline": str(envelope.get("byline") or ""),
                "source": str(envelope.get("source") or ""),
                "body": body_rows,
                "note": [
                    {"block": row["block"], "text": row.get("text") or ""} for row in note_rows
                ],
                "plate": plate_url,
                "plate_block": plate_block,
                "drop_cap_block": drop_cap_block,
            },
            "pull_quote": pull,
            # The plate and the drop cap are page decisions: the renderer reads them here, not
            # from the item's metadata.
            "plate_block": plate_block,
            "drop_cap_block": drop_cap_block,
            "repeat": bool(pull) and device.repeats if device else False,
            "continued": page.role != "front",
            "jump": page.jump_head,
            "range": page.ranges[0].as_dict() if page.ranges else None,
            "ranges": [r.as_dict() for r in page.ranges],
        }
    ]

    figure = contract.devices.get("figure")
    if figure and figure.used:
        owner = page.ranges[0] if page.ranges else BlockRange(0, 0)
        if figure.payload and owner.start <= figure.payload.range.start < owner.end:
            regions.append(_figure_region(figure, shape["span"]))
    return {"regions": regions, "wide": shape["wide"]}


def surface_plan(contract: Contract, *, shape: str = "a4") -> dict[str, Any]:
    """The plan the intermediate surface draws. Deterministic for a given shape."""
    chosen = _shape(shape)
    chosen_box = page_box(shape)
    if contract.box is not None and contract.box.format != shape:
        # Heights belong to a format. A different page format gets its own estimate-driven
        # pagination; the caller re-measures it (measure → place → re-measure).
        contract = build_intent(contract.source, shape=shape)
    envelope = next(i for i in contract.source["items"] if i["id"] == contract.lead.item)

    pages: list[dict[str, Any]] = []
    for page in contract.pages:
        row: dict[str, Any] = {
            "number": page.number,
            "role": page.role,
            "section": str(
                envelope.get("source") or contract.source.get("name") or "The Daily Tea"
            ),
            "reason": page.reason.as_dict(),
            "devices": {name: device.reason.as_dict() for name, device in contract.devices.items()},
            "structure": {
                name: device.reason.as_dict() for name, device in contract.structure.items()
            },
            "ranges": [r.as_dict() for r in page.ranges],
            "passages": [p.as_dict() for p in page.passages],
            "pictures": list(page.pictures),
            "used_px": round(page.used_px, 1),
            "overflow_px": round(page.overflow_px, 1),
            "fits": page.fits,
            "shrunk": [list(row) for row in page.shrunk],
            # A page prints under its own piece's title, never another story's: the
            # material's title when it has one, an explicit label when it has none.
            "running_title": _own_title(page.segment),
            "segment": page.segment.as_dict() if page.segment else None,
            "text_w": round(chosen_box.text_w, 1),
            "remainder_px": round(max(0.0, chosen_box.content_w - chosen_box.text_w), 1),
            "remainder_use": None,
            "unresolved": [
                gap.as_dict()
                for gap in contract.segmentation.gaps
                if any(span.start <= gap.at < span.end for span in page.ranges)
            ],
        }
        if page.role == "close":
            content_pages = [p for p in contract.pages if p.role != "close"]
            row["counts"] = {
                "edition_pages": len(content_pages),
                "blocks": sum(span.end - span.start for p in content_pages for span in p.ranges),
                "pictures": sum(len(p.pictures) for p in content_pages),
                "held": len(contract.held),
                "excluded": [excluded.as_dict() for excluded in contract.exclusions],
            }
            row["archive"] = [
                {"label": "earlier editions", "detail": "kept, not reprinted here"},
            ]
            row["note"] = None
            row["list"] = [
                {
                    "title": held.title,
                    "url": None,
                    "blocks": held.reason.params.get("blocks", 0),
                    "code": held.reason.code,
                    "reason": held.reason.as_dict(),
                }
                for held in contract.held
            ]
            pages.append(row)
            continue
        story = _story(page, contract, chosen)
        row["regions"] = story["regions"]
        row["wide"] = story["wide"]
        row["remainder_use"] = _remainder_use_for_regions(story["regions"])
        pages.append(row)

    # Orientation names the destination, and the final segment names nothing: a cue that
    # points nowhere (or implies scrolling) is worse than no cue.
    content = [page for page in pages if page.get("role") in ("front", "reading")]
    for position, page in enumerate(content):
        page["jump_in"] = (
            None if position == 0 else f"continued from {_page_label(shape, page['number'] - 1)}"
        )
        page["jump_out"] = (
            None
            if position == len(content) - 1
            else f"Continued on {_page_label(shape, page['number'] + 1)}"
        )

    return {
        "schema": 1,
        "title": "The Daily Tea",
        "label": chosen["label"],
        "renderer": RENDERER,
        "lead": contract.lead.as_dict(),
        "devices": {name: device.as_dict() for name, device in contract.devices.items()},
        "structure": {name: device.as_dict() for name, device in contract.structure.items()},
        "constraints": [rule.as_dict() for rule in contract.constraints],
        "held": [row.as_dict() for row in contract.held],
        "held_omitted": [
            row.params.get("rows", [])
            for row in contract.findings
            if row.code == "held.omitted-for-space"
        ],
        # The seams this plan could establish, the ones it could not, and what it left out.
        "segments": [row.as_dict() for row in contract.segmentation.segments],
        "unresolved": [gap.as_dict() for gap in contract.segmentation.gaps],
        "exclusions": [row.as_dict() for row in contract.exclusions],
        "accounting": {kind: dict(row) for kind, row in contract.accounting.items()},
        "geometry": chosen_box.as_dict(),
        "pagination": {
            "method": "capacity + reading boundary",
            "content_h": round(chosen_box.content_h, 1),
            "pages": [
                {
                    "number": page["number"],
                    "blocks": [
                        row.get("block")
                        for region in page.get("regions", ())
                        for row in region.get("blocks", {}).get("body", [])
                    ],
                    "used_px": page.get("used_px"),
                    "overflow_px": page.get("overflow_px"),
                    "fits": page.get("fits"),
                }
                for page in pages
                if page.get("regions")
            ],
        },
        "pages": pages,
    }
