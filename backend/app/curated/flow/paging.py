"""The pour's seam: how a composed page is placed, and what a sheet already carries (§15).

`compose_page` makes one page; this hands it to the pour. The seam is separate because the two
have different readers: the compositor answers "what stands on this page", and this answers "is
there room for it, and does the sheet it lands on already carry its spread's dominant". A page
that faces a still across the measure opens light (§15 rule 3), and only the pour knows which
page the reader will see beside it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from app.curated.contracts.facts import recorded_refusal
from app.curated.contracts.page_plan import Primitive

from .compose_page import DOMINANT_SHARE, PageFiller
from .page_primitives import item_primitives


def carries_a_dominant(parts: Sequence[Primitive], content_px: int, body_px: int) -> bool:
    """Whether a page already carries its spread's dominant: a still across the measure.

    The measure is the content width and the share is `DOMINANT_SHARE` of the body box: a
    picture that wide and that deep is the mass a reader's eye lands on first, wherever the
    page stands it. A page of rows and tiles never answers yes. It reads the *printed*
    primitives, which is what the pour keeps of a page it has closed.
    """
    return any(
        part.role == "picture"
        and part.w_px >= content_px - 1
        and part.h_px >= body_px * DOMINANT_SHARE
        for part in parts
    )


def sheet_carries_a_dominant(pour, body_px: int) -> bool:
    """Whether the sheet this page prints on already carries the spread's dominant.

    A sheet is the page in hand and, while that page is still empty, the page it faces. A
    page that prints on a half-printed page is not the page's dominant: its top band stands
    under the desk's opener or another section's rows.
    """
    content_px = pour.frame.content_px
    sheets = [pour.page.primitives]
    if pour.page.y <= pour.top and pour.pages:
        sheets.append(pour.pages[-1].primitives)
    return any(carries_a_dominant(one, content_px, body_px) for one in sheets)


def place(pour, section, *, last: bool = False) -> None:
    """Compose a department's pages into the pour, one page at a time.

    The pour owns the page number, the running head and the folio; this owns the page's own
    make-up. `pour` is the pour's own state object (the caller passes `self`), and the only
    things this reads from it are the page it stands on, the body box and the room the end
    panel keeps. A composed page is written whole and never split: the next page opens fresh.

    A page that has less than half its body box left opens a fresh one, because a band needs
    room to make a page, and a section that starts on the last third of a page prints a page
    of air (the owner's rule 2 still holds: a *short* department shares what it can).
    """
    filler: PageFiller = section.pages
    reserve = pour.reserve if last else 0
    body_px = pour.bottom - pour.top
    # §15 rule 2: a section opens where it starts and a short one shares its spread with the
    # next. A page is opened only when less than half the body box is left *and* the department's
    # opening band does not fit what is left: asking the half-box question alone left 79-454 px
    # of air on the last page of seven departments (`rhythm.underfill`).
    #
    # Round 5 measured the *continuation* here: a department that starts on another section's
    # half-filled page prints its opener line and one small stride band there instead of opening
    # a fresh page. It moved underfill only 41 -> 40, and cost heavy-desks 0.571 -> 0.429,
    # live-desks 0.250 -> 0.222, dominance rows 20 -> 22 and run rows 18 -> 20: the shared page
    # breaks the heavy/light alternation the spreads were measured for. Measured, not wired;
    # the numbers are in `harness-local/agent-workflow/evidence/dk0406/handoff.md`.
    deepest = max((one.y_px + one.h_px for one in pour.page.primitives), default=pour.top)
    hollow = (pour.bottom - deepest) / body_px > 0.25
    if (
        not hollow
        and pour.page.y > pour.top
        and pour.bottom - pour.page.y - reserve < body_px * 0.5
    ):
        pour.open_page()
    pour._begin(section)
    tries = 0
    while not filler.done:
        # §15 rule 3: one dominant a spread, so each page is told whether its sheet already
        # carries it. The page in hand is already printed, so this asks the sheet, not the
        # department: a long department alternates heavy and light pages.
        filler.light = sheet_carries_a_dominant(pour, body_px)
        room_px = pour.bottom - pour.page.y - reserve
        item = filler.next(room_px)
        if item is None:
            # No room on this page for a band: give the filler a fresh one, once or twice.
            tries += 1
            if tries > 2:
                return
            pour.open_page()
            continue
        tries = 0
        primitives, bottom = item_primitives(
            item, pour.frame.margin_left_px, pour.page.y, section.width_px or pour.frame.content_px
        )
        pour.page.primitives.extend(primitives)
        pour._collect((item,))
        pour.page.y = bottom
        if filler.still_refused:
            # One record per refusal, so the page says *why* it printed type: a headshot, a
            # void, a beacon and a file past the decode ceiling are four different treatments.
            refused = Counter(
                one
                for one in (recorded_refusal(filler.facts[key]) for key in filler.still_refused)
                if one is not None
            )
            for why, count in sorted(refused.items()):
                pour.page.fit.append(
                    {
                        "step": 3,
                        "code": "fit.still_refused",
                        "params": {"items": count, "why": why},
                    }
                )
            filler.still_refused = []
        if filler.done:
            return
        pour.open_page()
