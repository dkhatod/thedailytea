"""Compare height and page boundaries through the service, with test-only forwarding."""

import inspect
from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition import walk, walk_tiles
from app.composition.arrange import blocks_of
from app.composition.sheet import Paper
from app.services import selection as selection_module
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("continue_within_budget", [False, True])
@pytest.mark.parametrize("height", [None, "page"])
@pytest.mark.parametrize("overflow", ["cut", "continue"])
async def test_dynamic_section_height_boundary(
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    height: str | None,
    overflow: str,
    continue_within_budget: bool,
) -> None:
    # Isolated policy experiment, not production code or a complete tile fix.
    if continue_within_budget:
        source = inspect.getsource(walk_tiles.place_tile)
        old_limit = "max(1, (budget - spent) // tile_rows)"
        old_cut = "if fits < 1 and budget is not None and spent > 0:"
        assert source.count(old_limit) == source.count(old_cut) == 1
        source = source.replace(
            old_limit, "max(1 if spent == 0 else 0, (budget - spent) // tile_rows)"
        ).replace(
            old_cut,
            "if fits < 1 and budget is not None and spent > 0 and spent + tile_rows > budget:",
        )
        namespace: dict[str, object] = {}
        exec(source, vars(walk_tiles), namespace)  # noqa: S102 — test-only experiment
        monkeypatch.setattr(walk, "place_tile", namespace["place_tile"])

    original_new_page = Paper.new_page
    page_calls = 0

    def guarded_new_page(paper: Paper) -> Paper | None:
        nonlocal page_calls
        page_calls += 1
        if page_calls > 100:
            raise RuntimeError("page guard exceeded")
        return original_new_page(paper)

    monkeypatch.setattr(Paper, "new_page", guarded_new_page)
    original = selection_module.blocks_for_section

    def with_height(*, section, schema, items, cand_by_version, sources, reservations=None):
        blocks = original(
            section=section,
            schema=schema,
            items=items,
            cand_by_version=cand_by_version,
            sources=sources,
            reservations=reservations,
        )
        return [
            replace(block, height=spec.height)
            for block, spec in zip(blocks, blocks_of(section, schema), strict=True)
        ]

    monkeypatch.setattr(selection_module, "blocks_for_section", with_height)
    user = await make_user(session)
    block: dict[str, object] = {"key": "videos", "selection": {"media": "video"}}
    if height:
        block["height"] = height
    layout = {
        "schema": 3,
        "name": "Height boundary probe",
        "overflow": overflow,
        "sections": [
            {"key": "watch", "title": "Watch", "feed": {"aliases": ["alpha"]}, "blocks": [block]}
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"], layout=layout)
    for index in range(30):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"video-{index}",
            title=f"Video {index}",
            url=f"https://example.com/{index}",
            published_at=NOW - timedelta(minutes=index + 1),
            item_type="video",
        )
    edition = await _compose(session, profile)
    placements = (
        (
            await session.execute(
                text(
                    "SELECT page, row, row_span FROM edition_items "
                    "WHERE edition_id=:e AND user_id=:u ORDER BY page, row"
                ),
                {"e": edition, "u": user},
            )
        )
        .mappings()
        .all()
    )
    cuts = (
        (
            await session.execute(
                text("SELECT reasons FROM edition_cuts WHERE edition_id=:e AND user_id=:u"),
                {"e": edition, "u": user},
            )
        )
        .scalars()
        .all()
    )
    expected = 30 if height is None else (15 if continue_within_budget else 12)
    assert len(placements) == expected
    assert len(cuts) == 30 - expected
    assert all(reason[0]["params"]["reason"] == "height" for reason in cuts)
    rows = sorted({(row["page"], row["row"], row["row_span"]) for row in placements})
    assert all(row[2] == 7 for row in rows)
    assert {row[0] for row in rows} == (
        {"A1", "A2", "A3"}
        if height is None
        else ({"A1", "A2"} if continue_within_budget else {"A1"})
    )
