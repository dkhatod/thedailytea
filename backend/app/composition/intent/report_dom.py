"""Reading the drawn page: the numbers a browser measured, in the shapes the findings ask for.

`report.py` reconciles a plan against a rendered surface; this module is the half that *reads* that
surface, so a change in what the DOM records is read here and a change in what counts as a finding
is decided beside it (`TASK-DK0258`). Nothing here judges: it returns evidence.

`page_costs_from_dom` answers the authored reserve with the chrome the page actually drew, which is
why the tolerance that compares them lives with the finding and not here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.composition.intent.identity import asset_identity


def shape_evidence_from_dom(drawn: Mapping[str, Any]) -> dict[str, list[int]]:
    """Picture sizes by asset identity, as the browser measured them.

    Keyed by identity, not by position or block: evidence must survive a page being redrawn
    without that picture. A pass that excludes a picture stops drawing it, and a per-pass
    measurement would then lose the very evidence that justified the exclusion.
    """
    evidence: dict[str, list[int]] = {}
    for page in drawn.get("pages") or ():
        for picture in page.get("pictures") or ():
            width, height = picture.get("w"), picture.get("h")
            src = picture.get("src") or ""
            if width and height and src:
                evidence.setdefault(asset_identity(src), [int(width), int(height)])
    return evidence


def image_shapes_from_evidence(
    material: Mapping[str, Any], evidence: Mapping[str, Sequence[int]]
) -> dict[str, dict[int, tuple[int, int]]]:
    """Map the evidence onto this material's items and blocks."""
    shapes: dict[str, dict[int, tuple[int, int]]] = {}
    for envelope in material.get("items") or ():
        item_id = str(envelope.get("id") or "")
        for index, block in enumerate(envelope.get("body") or ()):
            if block.get("kind") != "image" or not block.get("url"):
                continue
            size = evidence.get(asset_identity(str(block["url"])))
            if size and len(size) == 2:
                shapes.setdefault(item_id, {})[index] = (int(size[0]), int(size[1]))
    return shapes


def page_costs_from_dom(drawn: Mapping[str, Any]) -> dict[str, Any]:
    """What the rendered pages say the page's own words cost, per role and per repeat.

    Two numbers come from one walk, because both are furniture the plan must reserve:

    * `repeats` — what a display repeat costs the page it prints on (its box, its margins and
      the row it opens), keyed by device name and maximised across pages;
    * `furniture` — the kicker, head, deck, byline and jump: the source's own words above and
      below the blocks. Maximised per role, because a reserve that is too big only leaves a
      page less full, while one that is too small prints a page taller than its box.
    """
    repeats: dict[str, float] = {}
    furniture: dict[str, float] = {}
    for page in drawn.get("pages") or ():
        for name, cost in (page.get("repeat_cost") or {}).items():
            if isinstance(cost, (int, float)) and cost > 0:
                repeats[str(name)] = max(repeats.get(str(name), 0.0), float(cost))
        role = "front" if page.get("role") == "front" else "reading"
        chrome = page.get("chrome_px")
        if isinstance(chrome, (int, float)) and chrome > 0:
            furniture[role] = max(furniture.get(role, 0.0), float(chrome))
    return {"repeats": repeats, "furniture": furniture}
