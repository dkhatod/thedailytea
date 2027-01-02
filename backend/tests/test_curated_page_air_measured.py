"""The arms a fixture plan cannot falsify: the frame's height, and two measured nights.

A fixture is a layout someone chose, so it passes whatever the measure reads. These arms read
material instead: a style document edited to a different frame height, a synthetic pair whose
only difference is ink, and the two real nights the corpus carries. Between them they answer the
three ways the fixture arm could be lying — a constant in place of the frame, an instrument that
reports a page it likes, and a share computed against a page shorter than the paper.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.style import Style
from app.curated.probes import review
from app.curated.probes.day_source import MEASURED as CORPUS
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans
from tests.page_air import (
    BACK_ROLE,
    frame_of,
    height_of,
    law_share,
    plan_of,
    sheet_air_share,
    unstated_air,
)


def test_the_page_height_is_the_styles_frame_and_a_literal_is_a_defect() -> None:
    """The height is data: edit the frame and every share moves, with no code touched.

    The 1056 px this test used to fall back to is 67 px shorter than the A4 frame, so it was
    always asking a lenient question. Two assertions: the measure reads the stock style's frame
    (a page's share under it differs from the same page's share under the old literal), and a
    frame the style really states a different height for moves the answer.
    """
    plan = plan_of("artpaper")
    honest = height_of(plan)
    page = max(plan["pages"], key=lambda one: sheet_air_share(one, honest))
    assert sheet_air_share(page, honest) != sheet_air_share(page, 1056), (
        f"page {page['n']} reads the same at {honest} px and at the old 1056 px literal: the "
        "height is not being read from the frame"
    )

    document = style_document()
    frame = next(one for one in document["frames"] if one["frame_id"] == plan["frame_id"])
    frame["height_px"] = honest + 300
    taller = Style.model_validate(document)
    assert frame_of(plan, taller).height_px == honest + 300
    assert sheet_air_share(page, height_of(plan, taller)) > sheet_air_share(page, honest)


def _synthetic(n: int, *, ink_to: float, height: int, air: bool = False) -> dict[str, Any]:
    """A page whose one part stops at `ink_to` of the page, in the plan's own vocabulary."""
    return {
        "n": n,
        "role": "body",
        "air": air,
        "primitives": [{"role": "body", "y_px": 56, "h_px": round(ink_to * height) - 56}],
    }


def test_an_over_airy_page_reds_by_page_and_share_and_a_filled_one_passes() -> None:
    """A forgery-resistant pair: the same instrument reds one page and clears the other.

    Both pages are built the same way and only the ink differs, so a measure that reads a
    constant, counts a running head as ink or reports the page it likes cannot pass this: the
    over page is named by number and by the share it reads (0.35 of the page stands empty).
    """
    height = 1000
    filled = _synthetic(1, ink_to=0.90, height=height)
    airy = _synthetic(2, ink_to=0.65, height=height)
    tail = _synthetic(3, ink_to=0.99, height=height)

    assert sheet_air_share(airy, height) == pytest.approx(0.35)
    assert unstated_air([filled, airy, tail], height, law_share()) == {2: (0.35, 0)}
    assert unstated_air([filled, tail], height, law_share()) == {}


def test_a_page_that_declares_its_air_is_not_a_finding_and_the_back_cover_is_exempt() -> None:
    """The two stated exemptions, each on its own page: the cover's breath and the back."""
    height = 1000
    declared = _synthetic(1, ink_to=0.60, height=height, air=True)
    back = {**_synthetic(2, ink_to=0.60, height=height), "role": BACK_ROLE}
    assert unstated_air([declared, back], height, law_share()) == {}


# ------------------------------------------------------------------- the two measured nights

#: The two real nights, the pair `test_curated_page_compositions.py` reads for the same reason.
NIGHTS = ("day-2026-12-01-refetched", "day-2026-11-30-refetched")

#: The one stated reason. A machine without the owner's corpus skips, not reds —
#: `harness-local/` is the owner's scratch and is not carried by every worktree.
REASON = "the measured corpus is absent; harness-local/corpus/measured is not carried by a worktree"

#: What the honest height finds on each night, page, share of the page standing empty with no air
#: declared, and the slack the pour recorded there and did not spend (`Page.slack_px`): the
#: record, not a pass. Both numbers are read, so a page that keeps its share and spends its
#: slack — or the reverse — moves this table in the same commit. These are the pages
#: `evidence/reds.jsonl` `air-undeclared-body-page` names, measured by `unstated_air` above. A
#: page that stops being airy
#: (the pour fills its foot or the page declares its air) leaves this table in the same commit
#: that closes the reds row, so the assertion below reds until both move together.
MEASURED = {
    # why: PR #510 band fill closed all but one undeclared-air body page on this night · owner captain-pr510
    # why: before the fill pages 14, 21, 22 and 29 stood over the floor · owner captain-pr510
    "day-2026-12-01-refetched": ((34, 0.262, 190),),
    # why: before the fill pages 6, 15, 23, 29 and 30 stood over the floor · owner captain-pr510
    "day-2026-11-30-refetched": ((7, 0.398, 343),),
}


def _require_corpus() -> None:
    """Skip when a named night is not on disk: the real-night oracle needs the owner's corpus."""
    if any(not (CORPUS / f"{name}.json").is_file() for name in NIGHTS):
        pytest.skip(REASON)


@cache
def _night(name: str) -> tuple[dict[str, Any], int]:
    """One night's a4 plan as plain data, and the height of the frame it was poured into."""
    _require_corpus()
    review.MEASURED = CORPUS
    one = one_day_edition(name, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    style = load_style()
    composed = compose_plans(style=style, editorial=one.plan, facts=facts, frames=("a4",))
    pages = composed.page_plans["a4"].model_dump(mode="json")
    return pages, height_of(pages, style)


@pytest.mark.slow
@pytest.mark.parametrize("night", NIGHTS)
def test_the_measure_reads_the_real_night_and_names_the_pages_the_floor_finds(night: str) -> None:
    """The guard on material, not on a fixture: which pages the floor finds, by page and share.

    This is the arm the fixture plans could not be. The band fill closed all but one
    undeclared-air body page on each night; the surviving page's share still differs between
    the real 1123 px frame and the old 1056 px literal, so the height remains the fact read.
    """
    plan, height = _night(night)
    found = unstated_air(plan["pages"], height, law_share())
    at_literal = unstated_air(plan["pages"], 1056, law_share())
    found_rows = [(n, share, slack) for n, (share, slack) in found.items()]
    assert found_rows == list(MEASURED[night]), f"{night}: {found_rows} at {height} px"
    literal_rows = [(n, share, slack) for n, (share, slack) in at_literal.items()]
    assert found_rows != literal_rows, (
        f"{night}: the {height} px frame and the old 1056 px literal find the same rows "
        f"({found_rows}): the height is not the fact this test reads"
    )
