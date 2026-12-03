"""No page carries more air under its last part than the page can defend (owner, 3 Dec 2026).

The owner's read of two real papers: a page prints a head, its body stops, and a third of the
page is empty. The pour *knew* — it records the slack it leaves (`Page.slack_px`) — and nothing
refused it, so "be smart with space" stayed a hope instead of a rule.

The rule this test states, in the owner's words: **a page never prints a head with air under it.**
A page may carry air only when it says so (`air`), which is how a cover or a deliberately quiet
page states the intent; every other page either fills its foot, fills the air with a band, or is
not opened.

Falsifier first: the two plans below are real editions, and they fail on page 3 today (46 % and
42 % air). They are pinned as `xfail(strict=True)` so the gate stays green while the pour fix
lands: the moment a page fills, this test passes and strict xfail turns red, which is the signal
to delete the marker rather than keep a defect on record.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

#: The share of a page's height that may stand empty under its last part. A designer's number,
#: so it becomes a style row with the pour fix (`page.slack_max_share`); the test names the same
#: number the fix will read, so the two cannot drift.
AIR_SHARE = 0.25

#: The page furniture that may not be counted as ink: the folio prints in the foot's own band.
FURNITURE_ROLES = frozenset({"folio"})

FIXTURES = Path(__file__).parent / "fixtures"


def air_share(page: dict[str, object]) -> float:
    """The share of this page's height that stands empty under its last part."""
    height = float(page.get("h_px") or 1056)  # type: ignore[arg-type]
    parts = [
        one
        for one in page.get("primitives") or []  # type: ignore[union-attr]
        if one.get("role") not in FURNITURE_ROLES
    ]
    deepest = max(
        (float(one.get("y_px") or 0) + float(one.get("h_px") or 0) for one in parts),
        default=0.0,
    )
    return max(0.0, (height - deepest) / height)


def pages_of(name: str) -> list[dict[str, object]]:
    return json.loads((FIXTURES / f"plan_{name}.json").read_text())["pages"]


@pytest.mark.xfail(
    strict=True,
    reason=(
        "the paper still closes pages on air: art paper p5 74 % (a 19-word tail and its"
        " 'continues in More' line), p6 45 %, p7 18 %, p10 70 %; demo p5 32 %, p9 77 %"
        " (3 Dec 2026). The cause is measured: compose_page composes a department's last page"
        " from that department's own tail and cannot borrow the next section's rows, so a page"
        " that runs out of material closes where it stands."
    ),
)
@pytest.mark.parametrize("paper", ["demo", "artpaper"])
def test_no_page_carries_more_air_than_it_defends(paper: str) -> None:
    over = [
        (page["n"], round(air_share(page), 3))
        for page in pages_of(paper)
        if not page.get("air") and air_share(page) > AIR_SHARE
    ]
    assert not over, f"{paper}: pages with air under the last part: {over}"


def test_the_measure_sees_the_defect_the_owner_saw() -> None:
    """The falsifier's own falsifier: the airy pages are measured, not excused by an empty read.

    The pour records the slack it leaves (`Page.slack_px`) and nothing spends it, so the
    measure must see the same number the plan states — otherwise the check reads a layout that
    is not the one the reader gets.
    """
    over = [
        one
        for one in pages_of("artpaper")
        if not one.get("air") and air_share(one) > AIR_SHARE
    ]
    assert over, "no page reads as airy: the measure is broken, not the rule"
    for page in over:
        assert page.get("slack_px"), f"page {page['n']} has air and records no slack"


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
    plan = json.loads((FIXTURES / f"plan_{paper}.json").read_text())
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
