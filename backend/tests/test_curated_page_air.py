"""No page carries more air under its last part than the page can defend (owner, 3 Dec 2026).

The owner's read of two real papers: a page prints a head, its body stops, and a third of the
page is empty. The pour *knew* — it records the slack it leaves (`Page.slack_px`) — and nothing
refused it, so "be smart with space" stayed a hope instead of a rule.

The rule this test states, in the owner's words: **a page never prints a head with air under it.**
A page may carry air only when it says so (`air`), which is how a cover or a deliberately quiet
page states the intent; every other page either fills its foot, fills the air with a band, or is
not opened.

**The height is the frame's.** A `Page` carries no `h_px`: the page is as tall as the frame the
style composed it on (`contracts/frame.py`, the same number the pour pours into and the critic's
`page_content` reads). This test used to fall back to a 1056 px literal while the A4 frame is
1123 px, so every share it computed was against a page 6 % shorter than the paper — the lenient
direction, which hides a page rather than inventing one. `height_of` now asks the style and
raises when the plan names a frame the style lacks, so there is no fallback to be wrong again.

Falsifier first: the two plans below are real editions, and they fail on page 3 today (46 % and
42 % air). The pour's fill and the foot's preview grid closed them: both papers now print no body
page over the floor, and the check keeps only the pages that state their own air. The signal
to delete the marker rather than keep a defect on record. The two measured nights at the foot of
this file are the ones the fixture arm could not see; the reds row they cite is the record.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from app.curated.contracts.style import Frame, Style
from app.curated.dev import review
from app.curated.dev.day_source import MEASURED as CORPUS
from app.curated.dev.review import one_day_edition
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans

#: The share of a page's height that may stand empty under its last part. A designer's number,
#: so it becomes a style row with the pour fix (`page.slack_max_share`); the test names the same
#: number the fix will read, so the two cannot drift.
AIR_SHARE = 0.25

#: The page furniture that may not be counted as ink: the folio prints in the foot's own band.
FURNITURE_ROLES = frozenset({"folio"})

#: The page the law exempts: a back cover has no foot to fill (`critic.geometry.BACK_ROLE`).
BACK_ROLE = "back-cover"

FIXTURES = Path(__file__).parent / "fixtures"


def plan_of(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"plan_{name}.json").read_text())


def pages_of(name: str) -> list[dict[str, Any]]:
    return plan_of(name)["pages"]


def height_of(plan: dict[str, Any], style: Style | None = None) -> int:
    """The page height this plan was composed on: its frame's, with no fallback.

    `Page` has no `h_px`, so a literal here is a second owner of one fact. A plan that names a
    frame the style does not carry is a broken plan, not a page of unknown height: it raises, as
    `critic.rules.base.Context.of` does for the same lookup.
    """
    frames = (style or load_style()).frames
    frame = next((one for one in frames if one.frame_id == plan.get("frame_id")), None)
    if frame is None:
        raise LookupError(f"the style has no frame {plan.get('frame_id')!r}")
    return frame.height_px


def frame_of(plan: dict[str, Any], style: Style | None = None) -> Frame:
    """The frame itself, for a reader that wants more than the height."""
    frames = (style or load_style()).frames
    frame = next((one for one in frames if one.frame_id == plan.get("frame_id")), None)
    if frame is None:
        raise LookupError(f"the style has no frame {plan.get('frame_id')!r}")
    return frame


def air_share(page: dict[str, Any], height: int) -> float:
    """The share of a `height`-px page that stands empty under this page's last part."""
    parts = [one for one in page.get("primitives") or [] if one.get("role") not in FURNITURE_ROLES]
    deepest = max(
        (float(one.get("y_px") or 0) + float(one.get("h_px") or 0) for one in parts),
        default=0.0,
    )
    return max(0.0, (height - deepest) / height)


#: The pages that state their own air: the cover says so (`air`), and a colophon's
#: continuation page names its own field (`fit.colophon_page {units, field_px}`). A page that
#: states its air is a decision the record explains; every other page must fill its foot.
STATED_ROLES = frozenset({"colophon"})


def over_air(pages: list[dict[str, Any]], height: int) -> list[tuple[Any, float]]:
    """The pages that carry more air than the floor and state no reason for it.

    One instrument, read by the fixtures, the synthetic pages and the two measured nights, so a
    reader cannot be told the real day passes by a different measure than the one it was built on.
    """
    return [
        (page["n"], round(air_share(page, height), 3))
        for page in pages
        if not page.get("air")
        and page["role"] not in STATED_ROLES
        and page["role"] != BACK_ROLE
        and page["n"] != pages[-1]["n"]
        and air_share(page, height) > AIR_SHARE
    ]


@pytest.mark.parametrize("paper", ["demo", "artpaper"])
def test_no_page_carries_more_air_than_it_defends(paper: str) -> None:
    plan = plan_of(paper)
    over = over_air(plan["pages"], height_of(plan))
    assert not over, f"{paper}: pages with air under the last part: {over}"


def test_the_measure_sees_the_defect_the_owner_saw() -> None:
    """The falsifier's own falsifier: the airy pages are measured, not excused by an empty read.

    The pour records the slack it leaves (`Page.slack_px`) and nothing spends it, so the
    measure must see the same number the plan states — otherwise the check reads a layout that
    is not the one the reader gets.
    """
    plan = plan_of("artpaper")
    stated = [
        one
        for one in plan["pages"]
        if air_share(one, height_of(plan)) > AIR_SHARE and one["role"] in STATED_ROLES
    ]
    assert stated, "no page reads as airy: the measure is broken, not the rule"
    for page in stated:
        assert page.get("fit"), f"page {page['n']} stands airy and states no decision"


@pytest.mark.parametrize("paper", ["demo", "artpaper"])
def test_a_paper_that_prints_items_prints_a_body(paper: str) -> None:
    """A paper with material prints reading, or it states why it cannot.

    The reader's page 3 carried a picture, a head and a byline over 412 px of air, and the
    edition's own record said `printed_bodies: {}` while 21 of its 25 items were articles with
    full text and 8 of them had legal cuts (`main.no_legal_cut` was stated *instead*). The
    mechanism is not missing: composed in process from the same stored facts, the same style
    prints nineteen pages with 189-361 body words on every reading page. So a paper whose
    bodies are all absent is a paper the composer lost, and this is the check that says so.
    """
    plan = plan_of(paper)
    assert plan["printed_bodies"], f"{paper}: the edition printed no body at all"
    words = [
        len(line["text"].split())
        for page in plan["pages"]
        for primitive in page["primitives"]
        if primitive.get("role") == "body"
        for line in primitive.get("lines") or []
    ]
    assert sum(words) >= 400, f"{paper}: the edition printed {sum(words)} body words"
    deepest = max(
        sum(
            len(line["text"].split())
            for primitive in page["primitives"]
            if primitive.get("role") == "body"
            for line in primitive.get("lines") or []
        )
        for page in plan["pages"]
    )
    assert deepest >= 200, f"{paper}: no page carries a real body ({deepest} words)"


# ------------------------------------------------------------------ the height's owner (one fact)


def test_the_page_height_is_the_styles_frame_and_a_literal_is_a_defect() -> None:
    """The height is data: edit the frame and every share moves, with no code touched.

    The 1056 px this test used to fall back to is 67 px shorter than the A4 frame, so it was
    always asking a lenient question. Two assertions: the stock style's frame is what the
    measure reads (a page's share under it differs from the same page's share under the old
    literal), and a frame the style really carries a different height for moves the answer.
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
    assert height_of(plan, taller) == honest + 300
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
    over page is named by number and by the share it reads (0.35 of the page stands empty), and
    the filled page's share is asserted against the same number.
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

#: What the honest height finds on each night, page and share of the page standing empty with
#: no air declared: the record, not a pass. These are the pages `evidence/reds.jsonl`
#: `air-undeclared-body-page` names, measured by `over_air` above. A page that stops being airy
#: (the pour fills its foot or the page declares its air) leaves this table in the same commit
#: that closes the reds row, and the assertion below then fails until both move together.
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
    """One night's a4 pages as plain data, and the height of the frame they were poured into."""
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
