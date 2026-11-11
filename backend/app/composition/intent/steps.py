"""Which of the four steps a page's foot reached, and the runs a reader feels as monotony.

`ADR-0071` amendment 01 §3's order is a statement about a **page**, not about a drawing: step 1 is
the paginator's own work, step 2 the next story's opening, step 3 a device, step 4 the honest short
page. `plan.py` writes these rows into the surface it draws, and this module is the one place they
are decided — extracted unmoved from `plan.py` when the producer landed (TASK-DK0341), because a
file near its ceiling gains no responsibility.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from app.composition.intent import furniture

__all__ = ["MONOTONE_RUN", "monotone_runs", "step_for"]


def step_for(index: int, pages: Sequence[Mapping[str, Any]], box: Any, contract: Any) -> dict:
    """Which of the four steps this page's foot reached, with the numbers (TASK-DK0330).

    The order is `ADR-0071` amendment 01 §3 and it is not a menu. This answers it at the only
    place that can see the whole edition: a page whose story ended and whose *next page* opens
    another story is a step-2 hole — the opening is what the room was for — and it states what the
    opening needed and what the room was. Every other conspicuous hole is step 4: the material is
    spent, the page is short on purpose, and the paper says so (`ADR-0060`).

    Step 1 has nothing to say: the paginator already placed everything that fit. Step 3, a device,
    is **never** the answer to a hole — a repeat needs a job, and "it balances the column" is not
    one — so no branch here can reach for a quote.
    """
    from app.composition.intent.opening import OPENING_LINES, opening_price
    from app.composition.intent.placement import SHORT_SHARE

    page = pages[index]
    grid = page.get("grid")
    if not page.get("regions") or not grid:
        return {}
    room = furniture.capacity_for(box, page["role"], page["number"])
    free = room - float(page.get("used_px") or 0.0)
    if room <= 0 or free < room * SHORT_SHARE:
        return {}
    following = pages[index + 1] if index + 1 < len(pages) else None
    opens = following is not None and following.get("item") != page.get("item")
    params = {
        "page": page["number"],
        "used_px": round(float(page.get("used_px") or 0.0), 1),
        "room_px": round(room, 1),
        "free_px": round(free, 1),
        "share": round(free / room, 3),
        "why": (page.get("reason") or {}).get("code", ""),
    }
    if len(page.get("placements") or ()) > 1:
        # Step 2 is answered: the foot below the opening is step 4's honest short page.
        opened = page["placements"][1]["item"]
        return {**params, "step": 4, "code": "page.opening-carried", "next_item": opened}
    if opens:
        blocks = (following.get("regions") or [{}])[0].get("blocks", {})
        head = next(iter(blocks.get("body") or ()), None)
        return {
            "step": 2,
            "code": "page.next-story-refused",
            **params,
            "next_item": following.get("item"),
            "needed_px": round(opening_price(box), 1),
            "lines": OPENING_LINES,
            "head": None
            if head is None
            else {"block": head.get("block"), "kind": head.get("kind")},
        }
    why = params["why"]
    if why == "break.source-exhausted":
        return {"step": 4, "code": "page.paced-short", **params}
    # A hole the paginator made — a section boundary that moved, a paragraph that would not split —
    # is step 1's question and the boundary rule's answer. The page states which break decided it,
    # so a reviewer can argue with the rule instead of the page (TASK-DK0330).
    return {"step": 1, "code": "page.laid-out-short", **params}


#: How many consecutive content pages of one shape a reader feels as monotony.
MONOTONE_RUN: Final[int] = 3


def monotone_runs(pages: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The runs of same-shape content pages, as page numbers. Named, never refused.

    A page's shape is the grid it draws (its columns and its span), which is what a reader sees
    when they turn: three pages of two columns of one story is not a variation of pace.
    """
    runs: list[dict[str, Any]] = []
    shape: tuple[int, int] | None = None
    numbers: list[int] = []
    for page in pages:
        grid = page.get("grid")
        if not page.get("regions") or not grid:
            continue
        this = (int(grid["columns"]), int(grid["span"]))
        if this != shape:
            if len(numbers) >= MONOTONE_RUN:
                runs.append({"shape": list(shape or ()), "pages": numbers})
            shape, numbers = this, []
        numbers.append(int(page["number"]))
    if len(numbers) >= MONOTONE_RUN:
        runs.append({"shape": list(shape or ()), "pages": numbers})
    return runs


