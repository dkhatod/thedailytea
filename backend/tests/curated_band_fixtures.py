"""Fixtures for the From More band integration proofs."""

from __future__ import annotations

from app.curated.contracts.facts import BodyBlock
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.pages import page_end
from app.curated.flow.printed import PrintedIds
from tests.curated_editor_fixtures import facts


def band_spares(spares: int):
    clean = (
        "The pier is rebuilt. "
        "The fleet came home to a quay that no longer leaked, and the town counted its boats."
    )
    return [
        facts(
            f"m{index}",
            minutes=2,
            words=200,
            ways=2,
            source=f"m{index}",
            title=f"A spare story {index}",
        ).model_copy(
            update={"body": (BodyBlock(kind="paragraph", text=clean, words=len(clean.split())),)}
        )
        for index in range(spares)
    ]


def band_paper(style, plan, item_facts):
    unprinted = {item_id for item_id in item_facts if item_id.startswith("m")}
    poured = {item_id: item for item_id, item in item_facts.items() if item_id not in unprinted}
    real = page_end.fill_last_page
    page_end.fill_last_page = lambda paper, *args, **kwargs: paper
    try:
        paper = compose(style=style, plan=plan, facts=poured, frame_id="a4")
    finally:
        page_end.fill_last_page = real
    assert unprinted.isdisjoint(PrintedIds.of_pages(paper.pages).ids)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    filled = real(paper, plan, style, item_facts, cuts_for(style), type_scale=frame.type_scale)
    stray = [
        primitive.item_id
        for page in filled.pages
        for primitive in page.primitives
        if primitive.item_id in unprinted
        and not (primitive.group_id or "").startswith("preview:band:")
    ]
    assert not stray, stray
    assert unprinted.isdisjoint(item_id for page in filled.pages for item_id in page.rids)
    assert unprinted.isdisjoint(item_id for page in filled.pages for item_id in page.feats)
    return filled
