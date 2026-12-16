"""Which measure of "empty" owns which question: the sheet, the foot's slack, the band's window.

Three numbers in this tree answer *is this page empty*, and until this module no page said which
one owned **a hole in the spread** — so a lane read `66.0 %`, `637 px` and `263 px` off three
instruments and had to reconcile them by hand. Each measures a different box, and each has one
job. The name says the box:

- **the law — `sheet_air_share`, over the sheet.** `page.slack_max_share` (this style's row) is
  the share of the *page* that may stand empty under its deepest ink. It is the only number that
  judges a page: a page over it must state its air or be a finding, whoever poured it and
  whatever the ladder could offer it.
- **the pour's trigger — `pour.max_trailing_slack_px`, over the working area.** 220 px on the
  a4 frame: above it the next section is pulled into the foot rather than a new page opened. A
  trigger, never a verdict — it decides where the next thing goes. It also fires *later* than
  the law: 0.25 of a 1123 px sheet is 281 px from the page's bottom, which is 177 px below the
  foot, so a page can stand 178–220 px of trailing slack and be over the law with the pour
  silent. That 43 px band is why the two guards disagreed in one direction.
- **the band's window — `band_min_share`, over the working area.** The share of room a band
  needs to be worth offering at page end (`flow/page_end_hole.py`). An offer floor: a page under
  it is never named to the ladder, because no band could bid on it.

The critic's `art.air_share` (0.2 of the **content box**, `ma.unplanned`) is a fourth window and
one rule's own — a page with pictures and air. It reads its own row and is not this measure; it
names content-box air, not the sheet.

The three are the same number in three boxes: `220 px / 912 px = 0.241` of the working area and
`0.25` of the 1123 px sheet with its 104 px foot. When they disagree it is because a box differs,
never because a rule differs — and this module is the one that says so.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.curated.contracts.style import Style

#: The style row: the share of a sheet that may stand empty under its deepest ink. A designer's
#: number, so it is data, and this is the only place code reads it.
SLACK_LABEL = "page.slack_max_share"

#: The row a style that states none is read as: the contract's number, not a silent zero.
FALLBACK_AIR_SHARE = 0.25

#: The page furniture that may not be counted as ink: the folio prints in the foot's own band.
FURNITURE_ROLES = frozenset({"folio"})

#: The page the law exempts: a back cover has no foot to fill (`critic.geometry.BACK_ROLE`).
BACK_ROLE = "back-cover"

#: The pages that state their own air in their role: a colophon's continuation page names its
#: own field (`fit.colophon_page {units, field_px}`). A page that states its air is a decision
#: the record explains; every other page must fill its foot.
STATED_ROLES = frozenset({"colophon"})


def law_share(style: Style | None = None) -> float:
    """The share of a sheet that may stand empty: the style's own row, and no second copy.

    The air test names this function rather than a literal, so the number the check reds on is
    the number the style states — a style that moves the row moves the check with it. No style
    given reads the stock one, the same style a fixture plan was built on.
    """
    if style is None:
        from app.curated.styles import load_style

        style = load_style()
    stated = style.labels.get(SLACK_LABEL)
    return FALLBACK_AIR_SHARE if stated is None else float(stated)


def deepest_ink(page: dict[str, Any]) -> float:
    """The depth this page's ink reaches: its deepest part's bottom, furniture not counted."""
    return max(
        (
            float(one.get("y_px") or 0) + float(one.get("h_px") or 0)
            for one in page.get("primitives") or []
            if one.get("role") not in FURNITURE_ROLES
        ),
        default=0.0,
    )


def sheet_air_share(page: dict[str, Any], height: int) -> float:
    """The share of a `height`-px sheet that stands empty under this page's last part."""
    return max(0.0, (height - deepest_ink(page)) / height)


def judged(pages: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The pages the law judges: every page but the stated ones, the back and the paper's last.

    One predicate, so the share and the page list a reader is given can never come from two
    different walks of the paper.
    """
    return [
        page
        for page in pages
        if not page.get("air")
        and page.get("role") not in STATED_ROLES
        and page.get("role") != BACK_ROLE
        and page["n"] != pages[-1]["n"]
    ]


def unstated_air(
    pages: Sequence[dict[str, Any]], height: int, max_share: float
) -> dict[int, tuple[float, int]]:
    """The pages over the law that state nothing, as page -> (share of the sheet, slack px).

    Two numbers, one answer: the share this measure reads off the ink, and the slack the *pour*
    recorded on the page (`Page.slack_px`) and then did not spend. The second is the one the
    record already carries and never spent — a page the ladder cannot serve keeps it silently,
    which is the hole this owner exists to name. A page here is a page that must state its air
    or be a finding.
    """
    return {
        page["n"]: (round(sheet_air_share(page, height), 3), int(page.get("slack_px") or 0))
        for page in judged(pages)
        if sheet_air_share(page, height) > max_share
    }
