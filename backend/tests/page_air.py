"""The air measures a fixture arm reads, from the owner: `app.curated.flow.pages.page_air`.

The measure itself lives in the app, not here, so a lane cannot read one number in a test and
another in the paper: `sheet_air_share` (the law, over the sheet), `unstated_air` (the pages
over it that state nothing, by page and the pour's slack) and `law_share` (the style's own
`page.slack_max_share` row) are that module's. What stays here is the fixture plumbing — how a
recorded plan names its frame and how tall that frame is — because only a test reads a fixture.

**The height is the frame's.** A `Page` carries no `h_px`: the page is as tall as the frame the
style composed it on (`contracts/frame.py`, the same number the pour pours into and the critic's
`page_content` reads). The test this instrument was written for used to fall back to a 1056 px
literal while the A4 frame is 1123 px, so every share it computed was against a page 6 % shorter
than the paper — the lenient direction, which hides a page rather than inventing one. There is
no fallback here: a plan naming a frame the style lacks raises, as
`critic.rules.rule_finding.Context.of` does for the same lookup.

The three measures of "empty", and which box each owns, are named in `page_air`'s docstring:
the sheet (the law, this module's import), the working area's trailing slack (the pour's
trigger, `pour.max_trailing_slack_px`) and the working area's band window (`band_min_share`).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

from app.curated.contracts.style import Frame, Style
from app.curated.flow.pages.page_air import (
    BACK_ROLE,
    FURNITURE_ROLES,
    STATED_ROLES,
    deepest_ink,
    judged,
    sheet_air_share,
    unstated_air,
)
from app.curated.flow.pages.page_air import (
    law_share as _law_share,
)
from app.curated.styles import load_style

__all__ = [
    "BACK_ROLE",
    "FIXTURES",
    "FURNITURE_ROLES",
    "STATED_ROLES",
    "deepest_ink",
    "frame_of",
    "height_of",
    "judged",
    "law_share",
    "plan_of",
    "sheet_air_share",
    "unstated_air",
]

FIXTURES = Path(__file__).parent / "fixtures"


def plan_of(name: str) -> dict[str, Any]:
    """One recorded fixture plan, whole: the pages and the frame they were poured into."""
    return json.loads(gzip.decompress((FIXTURES / f"plan_{name}.json.gz").read_bytes()))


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


def law_share(style: Style | None = None) -> float:
    """The law's share: the caller's style, or the stock one where a fixture arm names none."""
    return _law_share(load_style() if style is None else style)
