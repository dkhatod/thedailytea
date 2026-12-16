"""The air measure: how much of a page stands empty under its last part.

One instrument, read by the fixture arms, the frame arm and the two measured nights, so a
reader is never told a real day passes by a different measure than the one it was built on.

**The height is the frame's.** A `Page` carries no `h_px`: the page is as tall as the frame the
style composed it on (`contracts/frame.py`, the same number the pour pours into and the critic's
`page_content` reads). The test this instrument was written for used to fall back to a 1056 px
literal while the A4 frame is 1123 px, so every share it computed was against a page 6 % shorter
than the paper — the lenient direction, which hides a page rather than inventing one. There is
no fallback here: a plan naming a frame the style lacks raises, as `critic.rules.base.Context.of`
does for the same lookup.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.curated.contracts.style import Frame, Style
from app.curated.styles import load_style

#: The share of a page's height that may stand empty under its last part. A designer's number,
#: so it becomes a style row with the pour fix (`page.slack_max_share`); the test names the same
#: number the fix will read, so the two cannot drift.
AIR_SHARE = 0.25

#: The page furniture that may not be counted as ink: the folio prints in the foot's own band.
FURNITURE_ROLES = frozenset({"folio"})

#: The page the law exempts: a back cover has no foot to fill (`critic.geometry.BACK_ROLE`).
BACK_ROLE = "back-cover"

#: The pages that state their own air: the cover says so (`air`), and a colophon's
#: continuation page names its own field (`fit.colophon_page {units, field_px}`). A page that
#: states its air is a decision the record explains; every other page must fill its foot.
STATED_ROLES = frozenset({"colophon"})

FIXTURES = Path(__file__).parent / "fixtures"


def plan_of(name: str) -> dict[str, Any]:
    """One recorded fixture plan, whole: the pages and the frame they were poured into."""
    return json.loads((FIXTURES / f"plan_{name}.json").read_text())


def frame_of(plan: dict[str, Any], style: Style | None = None) -> Frame:
    """The style's frame this plan was composed on. No match is a broken plan, not a default."""
    frames = (style or load_style()).frames
    frame = next((one for one in frames if one.frame_id == plan.get("frame_id")), None)
    if frame is None:
        raise LookupError(f"the style has no frame {plan.get('frame_id')!r}")
    return frame


def height_of(plan: dict[str, Any], style: Style | None = None) -> int:
    """The page height this plan was composed on: its frame's, with no fallback."""
    return frame_of(plan, style).height_px


def air_share(page: dict[str, Any], height: int) -> float:
    """The share of a `height`-px page that stands empty under this page's last part."""
    parts = [one for one in page.get("primitives") or [] if one.get("role") not in FURNITURE_ROLES]
    deepest = max(
        (float(one.get("y_px") or 0) + float(one.get("h_px") or 0) for one in parts),
        default=0.0,
    )
    return max(0.0, (height - deepest) / height)


def over_air(pages: list[dict[str, Any]], height: int) -> list[tuple[Any, float]]:
    """The pages over the floor that state no reason for it, as (page, share)."""
    return [
        (page["n"], round(air_share(page, height), 3))
        for page in pages
        if not page.get("air")
        and page["role"] not in STATED_ROLES
        and page["role"] != BACK_ROLE
        and page["n"] != pages[-1]["n"]
        and air_share(page, height) > AIR_SHARE
    ]
