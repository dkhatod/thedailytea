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
from app.composition.intent.furniture import FRONT

__all__ = [
    "MONOTONE_RUN",
    "curve_for",
    "masthead_rows",
    "monotone_runs",
    "movement_for",
    "step_for",
]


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


#: The content pages where breadth is **earned**, not quota'd (the owner's ruling, TASK-DK0341):
#: the opening and the page after it. A page deeper in the paper reads, and that is not a failure.
SHOWCASE_PAGES: Final[int] = 2


def masthead_rows(box: Any, role: str) -> int:
    """How many body rows this page's nameplate costs: what the front reserves over a reading page.

    The reader drew a page's top itself and guessed `mastheadRows: 0`, so the plan said nothing and
    the drawing invented it. One author: the box states the two furniture reserves, and this states
    the difference in the rows the body is measured in (TASK-DK0341).
    """
    if role != FRONT:
        return 0
    return max(0, round((box.furniture_front - box.furniture_reading) / box.line_px))


def movement_for(index: int, pages: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The sheet's movement, derived once, on the page row: `showcase | deeper | quiet | close`.

    A movement is a property of the **sheet** (the owner's ruling): a page that carries a lead and
    something else is a showcase; the close page is the close; a page whose own material is spent
    and states it is quiet; every other page is deeper, which is the paper reading and not a hole.
    A showcase page with one placement states **why** it carries no opening
    (`no-opening-to-carry`, with the day's own numbers) — never demoted silently, because a page
    that wanted breadth and did not get it is a fact the reader can argue with.
    """
    page = pages[index]
    if page.get("role") == "close":
        return {"movement": "close"}
    if page.get("role") == "index":
        # The index's job **is** breadth: it is the one sheet that shows the whole edition at
        # once, so it is a showcase by intent whether or not its rows are called placements
        # (TASK-DK0340, ADR-0087). Its reason is the sheet itself — one code, `page.index`, for
        # the page's own reason and for why the sheet is a showcase.
        return {
            "movement": "showcase",
            "showcase_reason": {
                "code": "page.index",
                "note": "the sheet that shows the edition: breadth is the job, not the hope",
            },
        }
    if len(page.get("placements") or ()) > 1:
        return {"movement": "showcase"}
    following = pages[index + 1] if index + 1 < len(pages) else None
    wanted = index < SHOWCASE_PAGES or (
        following is not None and following.get("item") != page.get("item")
    )
    if not wanted:
        return {"movement": _quiet_or_deeper(page)}
    said = (page.get("opening_refused") or {}).get("params")
    step = page.get("step") or {}
    if said is None and step.get("code") != "page.next-story-refused":
        return {"movement": _quiet_or_deeper(page)}
    reason = {
        "code": "no-opening-to-carry",
        "note": (said or {}).get("why") or f"the foot could not pay it: {step.get('free_px')} free",
        "free_px": (said or step).get("free_px"),
    }
    if said is not None and "needed_px" in said:
        reason["needed_px"] = said["needed_px"]
        reason["own_last_px"] = said.get("own_last_px")
    return {"movement": "showcase", "showcase_reason": reason}


def _quiet_or_deeper(page: Mapping[str, Any]) -> str:
    """A page that is not a showcase: `quiet` when its material is spent and says so.

    The page must have **stated** its hole, so this reads `page.step`, which is why the caller
    writes the step before it asks for the movement. Asked the other way round, `quiet` cannot
    fire at all — measured on the corpus: `sparse` and `long-read` phone each carry a
    `page.paced-short` page and both read `deeper` (TASK-DK0340).
    """
    return "quiet" if (page.get("step") or {}).get("code") == "page.paced-short" else "deeper"


def curve_for(pages: Sequence[Mapping[str, Any]], box: Any) -> dict[str, Any]:
    """The edition's attention curve: what each sheet asked, and the two ends of the day.

    `counts` is how many sheets of each movement the edition spent. `loudest` is the content page
    carrying the most placements — one story spread broadest — and `quietest` the content page
    whose room is least filled, with its share. Both name a page **in this plan**, read from its
    own rows: nothing is called loud because the paper hoped it would be, and an edition with no
    content page states neither (`None`), which is the honest answer rather than page one by
    default. The curve is a statement for a reader and a reviewer; it decides nothing.
    """
    counts: dict[str, int] = {}
    loudest: dict[str, Any] | None = None
    quietest: dict[str, Any] | None = None
    quiet_share = 0.0
    broadest = 0
    for page in pages:
        movement = page.get("movement")
        if movement:
            counts[str(movement)] = counts.get(str(movement), 0) + 1
        if not page.get("regions"):
            continue
        placements = len(page.get("placements") or ())
        if placements > broadest:
            broadest = placements
            loudest = {
                "page": int(page["number"]),
                "placements": placements,
                "movement": movement,
            }
        room = furniture.capacity_for(box, str(page.get("role")), int(page["number"]))
        # A page's charge is in the heights of the columns it **draws**, and the row already states
        # its grid (the same source the monotony check reads): the box's own `columns` is the
        # stance's count, not the grid this page drew, so multiplying by it read a two-column page
        # at twice its room (TASK-DK0340).
        columns = int((page.get("grid") or {}).get("columns") or 1)
        room *= max(1, columns)
        if room <= 0:
            continue
        share = round(float(page.get("used_px") or 0.0) / room, 3)
        if quietest is None or share < quiet_share:
            quiet_share = share
            quietest = {"page": int(page["number"]), "share": share, "movement": movement}
    return {"counts": counts, "loudest": loudest, "quietest": quietest}
