"""Draw the contract: the plan an intermediate renderer reads (S1, not F5).

The real reader has no seam for a stance page yet (F5 is a proposal, `paper-surface`
is the intermediate renderer), so this module emits the plan that surface already
knows how to draw: pages, regions, blocks. It adds nothing the surface cannot show
and it invents no text: every string comes from the contract's source ranges.

Two shapes, one plan: the width decides the measure, not the page's contents.
"""

from __future__ import annotations

from typing import Any, Final

from app.composition.intent.contract import BlockRange, Contract, Device, Page, Sentence

RENDERER: Final[dict[str, Any]] = {
    "name": "paper-surface",
    "kind": "intermediate",
    "label": "intermediate renderer: harness-local/paper-surface, not the reader",
}


def _shape(shape: str) -> dict[str, Any]:
    if shape == "phone":
        return {"label": "phone paper", "wide": False, "span": 12, "plate": False}
    if shape == "a4":
        return {"label": "a4 paper", "wide": True, "span": 12, "plate": True}
    raise ValueError(f"unknown shape {shape!r}: this slice draws a4 and phone only")


def _claimed(devices: dict[str, Device]) -> dict[int, str]:
    """Which blocks a device prints, so the body does not print them again."""
    claimed: dict[int, str] = {}
    for name in ("figure", "pull_quote"):
        device = devices.get(name)
        if device and device.used and device.payload is not None:
            claimed[device.payload.range.start] = name
    return claimed


def _blocks(page: Page, contract: Contract, claimed: dict[int, str]) -> list[dict[str, Any]]:
    """The blocks this page draws, minus the blocks a device prints instead."""
    body = contract.source["items"][
        [i["id"] for i in contract.source["items"]].index(contract.lead.item)
    ]["body"]
    drawn: list[dict[str, Any]] = []
    starts = dict(claimed)
    for span in page.ranges:
        for index in range(span.start, span.end):
            if index in starts:
                continue
            block = body[index]
            kind = block.get("kind")
            if kind == "paragraph" and block.get("text"):
                drawn.append({"kind": "paragraph", "text": block["text"], "block": index})
            elif kind == "image" and block.get("url"):
                drawn.append({"kind": "image", "url": block["url"], "block": index})
            elif kind == "heading" and block.get("text"):
                drawn.append({"kind": "heading", "text": block["text"], "block": index})
    return drawn


def _figure_region(device: Device, span: int) -> dict[str, Any]:
    payload = device.payload
    return {
        "role": "stat",
        "span": span,
        "value": getattr(payload, "value", ""),
        "clause": getattr(payload, "clause", ""),
        "range": payload.range.as_dict() if payload else None,
        "reason": device.reason.as_dict(),
    }


def _story(
    page: Page, contract: Contract, shape: dict[str, Any], claimed: dict[int, str]
) -> dict[str, Any]:
    envelope = next(i for i in contract.source["items"] if i["id"] == contract.lead.item)
    device = contract.devices.get("pull_quote")
    pull = None
    payload = device.payload if device else None
    if isinstance(payload, Sentence):
        span = page.ranges[0] if page.ranges else BlockRange(0, 0)
        if span.start <= payload.range.start < span.end:
            pull = payload.text

    plate = contract.devices.get("plate")
    image = None
    if page.role == "front" and shape["plate"] and plate and plate.used and envelope.get("image"):
        image = {"url": envelope["image"]["url"], "alt": str(envelope.get("title") or "")}

    regions: list[dict[str, Any]] = [
        {
            "role": "lead" if page.role == "front" else "continuation",
            "span": shape["span"],
            "blocks": {
                "title": str(envelope.get("title") or ""),
                "deck": str(envelope.get("deck") or ""),
                "byline": str(envelope.get("byline") or ""),
                "source": str(envelope.get("source") or ""),
                "body": _blocks(page, contract, claimed),
                "image": image,
            },
            "pull_quote": pull,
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
    claimed = _claimed(dict(contract.devices))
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
        }
        if page.role == "close":
            row["note"] = page.note
            row["list"] = [
                {
                    "title": held.title,
                    "url": "",
                    "blocks": held.reason.params.get("blocks", 0),
                    "code": held.reason.code,
                }
                for held in contract.held
            ]
            pages.append(row)
            continue
        story = _story(page, contract, chosen, claimed)
        row["regions"] = story["regions"]
        row["wide"] = story["wide"]
        pages.append(row)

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
        "pages": pages,
    }
