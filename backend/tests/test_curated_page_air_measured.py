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
from app.curated.dev import review
from app.curated.dev.day_source import MEASURED as CORPUS
from app.curated.dev.review import one_day_edition
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans
from tests.page_air import BACK_ROLE, air_share, frame_of, height_of, over_air, plan_of


def test_the_page_height_is_the_styles_frame_and_a_literal_is_a_defect() -> None:
    """The height is data: edit the frame and every share moves, with no code touched.

    The 1056 px this test used to fall back to is 67 px shorter than the A4 frame, so it was
    always asking a lenient question. Two assertions: the measure reads the stock style's frame
    (a page's share under it differs from the same page's share under the old literal), and a
    frame the style really states a different height for moves the answer.
    """
    plan = plan_of("artpaper")
    honest = height_of(plan)
    page = max(plan["pages"], key=lambda one: air_share(one, honest))
    assert air_share(page, honest) != air_share(page, 1056), (
        f"page {page['n']} reads the same at {honest} px and at the old 1056 px literal: the "
        "height is not being read from the frame"
    )

    document = style_document()
    frame = next(one for one in document["frames"] if one["frame_id"] == plan["frame_id"])
    frame["height_px"] = honest + 300
    taller = Style.model_validate(document)
    assert frame_of(plan, taller).height_px == honest + 300
    assert air_share(page, height_of(plan, taller)) > air_share(page, honest)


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

    assert air_share(airy, height) == pytest.approx(0.35)
    assert over_air([filled, airy, tail], height) == [(2, 0.35)]
    assert over_air([filled, tail], height) == []


def test_a_page_that_declares_its_air_is_not_a_finding_and_the_back_cover_is_exempt() -> None:
    """The two stated exemptions, each on its own page: the cover's breath and the back."""
    height = 1000
    declared = _synthetic(1, ink_to=0.60, height=height, air=True)
    back = {**_synthetic(2, ink_to=0.60, height=height), "role": BACK_ROLE}
    assert over_air([declared, back], height) == []


# ------------------------------------------------------------------- the two measured nights

#: The two real nights, the pair `test_curated_page_compositions.py` reads for the same reason.
NIGHTS = ("day-2026-12-01-refetched", "day-2026-11-30-refetched")

#: The one stated reason. A machine without the owner's corpus skips, not reds —
#: `harness-local/` is the owner's scratch and is not carried by every worktree.
REASON = "the measured corpus is absent; harness-local/corpus/measured is not carried by a worktree"

#: What the honest height finds on each night, page and share of the page standing empty with no
#: air declared: the record, not a pass. These are the pages `evidence/reds.jsonl`
#: `air-undeclared-body-page` names, measured by `over_air` above. A page that stops being airy
#: (the pour fills its foot or the page declares its air) leaves this table in the same commit
#: that closes the reds row, so the assertion below reds until both move together.
MEASURED = {
    "day-2026-12-01-refetched": ((14, 0.278), (21, 0.519), (22, 0.332), (29, 0.66)),
    "day-2026-11-30-refetched": ((6, 0.503), (15, 0.346), (23, 0.264), (29, 0.573), (30, 0.66)),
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

    This is the arm the fixture plans could not be. Both nights print body pages over the floor
    with no air declared, and one page on each night is *only* over the floor at the frame's own
    height: page 14 reads 0.232 at the old 1056 px literal and 0.278 at the real 1123 px, so the
    fallback was the difference between a page and no page.
    """
    plan, height = _night(night)
    found = over_air(plan["pages"], height)
    at_literal = over_air(plan["pages"], 1056)
    assert found == list(MEASURED[night]), f"{night}: {found} at {height} px"
    assert len(found) > len(at_literal), (
        f"{night}: a {height} px page and the old 1056 px literal find the same pages "
        f"({found}): the height is not the fact this test reads"
    )
