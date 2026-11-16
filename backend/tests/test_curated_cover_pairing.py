"""A video lead's pairing prints on the cover, beneath the still (plan §8.0, 16 November).

Under a video that leads, the cover prints `Also from <source>` and its items. When the cover
cannot fit them they become rundown rows; they never open page 2 (the body's first page).
"""

from __future__ import annotations

from app.curated.contracts.editorial import EditorialPlan, Pairing
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.test_curated_video import video_lead

STYLE = load_style()


def _paired() -> tuple[EditorialPlan, dict[str, ItemFacts], list[str]]:
    """The video-lead day with an editor's pairing: two rundown items under the lead."""
    plan, facts = video_lead()
    listed = [item for group in plan.rundown for item in group.item_ids]
    ids = listed[:2]
    pairing = Pairing(feature_id=str(plan.lead), heading_kind="kind_day", item_ids=ids)
    return plan.model_copy(update={"pairings": [pairing]}), facts, ids


def _words(page: Page) -> list[str]:
    return [line.text for p in page.primitives for line in p.lines]


def _printed_on(composed: PagePlan, item_id: str, role: str) -> list[int]:
    """The pages of one role whose primitives name the item."""
    return [
        page.n
        for page in composed.pages
        if page.role == role and any(p.item_id == item_id for p in page.primitives)
    ]


def test_the_cover_prints_the_pairing_under_the_still() -> None:
    plan, facts, ids = _paired()
    composed = compose(style=STYLE, plan=plan, facts=facts)
    cover = composed.pages[0]
    text = " | ".join(_words(cover))
    for item_id in ids:
        assert facts[item_id].title[:20] in text, item_id
    # the paired items are on the cover, so the back of the paper does not print them again
    assert not [p for p in composed.pages[1:] if any(i.item_id in ids for i in p.primitives)]
    # the pairing's rows, in the cover, are the paired items' own (a reader can open them)
    assert {p.item_id for p in cover.primitives} >= set(ids)


def test_a_cover_that_cannot_fit_the_pairing_sends_its_items_to_the_rundown() -> None:
    plan, facts, ids = _paired()
    composed = compose(style=STYLE, plan=plan, facts=facts, frame_id="phone")
    cover = composed.pages[0]
    body = [p for p in composed.pages if p.role == "body"]
    cover_ids = {p.item_id for p in cover.primitives}
    assert not cover_ids & set(ids), "the phone's cover held the pairing: pick a tighter case"
    # not on the cover, not on the body's first page, and printed once, as rundown rows
    assert not any(p.item_id in ids for p in body[0].primitives)
    for item_id in ids:
        rows = [
            page.n
            for page in body
            if any(
                p.item_id == item_id and (p.group_id or "").startswith("rundown")
                for p in page.primitives
            )
        ]
        assert len(rows) == 1, (item_id, rows)
    assert not any(
        p.item_id in ids and (p.group_id or "").startswith("pairing") for p in body[0].primitives
    )


def test_the_flow_groups_a_returned_item_as_the_editor_does() -> None:
    from app.curated.editor.constants import RUNDOWN_GROUPS
    from app.curated.flow.returned import GROUP_OF_KIND

    assert {kind: group for group, kinds in RUNDOWN_GROUPS.items() for kind in kinds} == (
        GROUP_OF_KIND
    )
