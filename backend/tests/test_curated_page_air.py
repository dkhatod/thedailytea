"""No page carries more air under its last part than the page can defend (owner, 3 Dec 2026).

The owner's read of two real papers: a page prints a head, its body stops, and a third of the
page is empty. The pour *knew* — it records the slack it leaves (`Page.slack_px`) — and nothing
refused it, so "be smart with space" stayed a hope instead of a rule.

The rule this test states, in the owner's words: **a page never prints a head with air under it.**
A page may carry air only when it says so (`air`), which is how a cover or a deliberately quiet
page states the intent; every other page either fills its foot, fills the air with a band, or is
not opened.

The measure is `app.curated.flow.pages.page_air` (`tests.page_air` re-reads it), one instrument for
these fixture arms, the frame arm and the two measured nights: a share of the page the style's
own frame says it is, never of a literal, and the style's own `page.slack_max_share` row as the
floor. A page the ladder cannot serve is this measure's, not the ladder's — `page_end_hole`
names those pages (`unserved`) and the air test below holds the law to them.

Falsifier first: the two plans below are real editions, and they fail on page 3 today (46 % and
42 % air). The pour's fill and the foot's preview grid closed them: both papers now print no body
page over the floor, and the check keeps only the pages that state their own air. The signal
to delete the marker rather than keep a defect on record.
"""

from __future__ import annotations

import pytest

from tests.page_air import (
    STATED_ROLES,
    height_of,
    law_share,
    plan_of,
    sheet_air_share,
    unstated_air,
)


@pytest.mark.parametrize("paper", ["demo", "artpaper"])
def test_no_page_carries_more_air_than_it_defends(paper: str) -> None:
    plan = plan_of(paper)
    over = unstated_air(plan["pages"], height_of(plan), law_share())
    assert not over, f"{paper}: pages with air under the last part: {sorted(over)}"


def test_the_measure_sees_the_defect_the_owner_saw() -> None:
    """The falsifier's own falsifier: the airy pages are measured, not excused by an empty read.

    The pour records the slack it leaves (`Page.slack_px`) and nothing spends it, so the
    measure must see the same number the plan states — otherwise the check reads a layout that
    is not the one the reader gets.
    """
    plan = plan_of("artpaper")
    height = height_of(plan)
    stated = [
        one
        for one in plan["pages"]
        if sheet_air_share(one, height) > law_share() and one["role"] in STATED_ROLES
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
