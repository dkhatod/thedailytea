"""Characterize block-height forwarding with a test-only service patch."""

from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.arrange import blocks_of
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec
from app.services.compose import ComposeService
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("restore", [False, True])
@pytest.mark.parametrize("height", [None, "quarter"])
@pytest.mark.parametrize("overflow", ["cut", "continue"])
async def test_video_grid_block_height_forwarding(
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    restore: bool,
    height: str | None,
    overflow: str,
) -> None:
    if restore:
        # Test-only: preserve all current assignment and add the missing field.
        original = ComposeService._blocks_for_section

        def with_height(
            cls, *, section, schema, items, cand_by_version, sources, reservations=None
        ):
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

        monkeypatch.setattr(ComposeService, "_blocks_for_section", classmethod(with_height))
    user = await make_user(session)
    block: dict[str, object] = {"key": "videos", "selection": {"media": "video"}}
    if height:
        block["height"] = height
    layout = {
        "schema": 3,
        "name": "Height behavior probe",
        "overflow": overflow,
        "sections": [
            {"key": "watch", "title": "Watch", "feed": {"aliases": ["alpha"]}, "blocks": [block]}
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"], layout=layout)
    for index in range(10):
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
    printed = await session.scalar(
        text("SELECT count(*) FROM edition_items WHERE edition_id=:e AND user_id=:u"),
        {"e": edition, "u": user},
    )
    reasons = (
        (
            await session.execute(
                text("SELECT reasons FROM edition_cuts WHERE edition_id=:e AND user_id=:u"),
                {"e": edition, "u": user},
            )
        )
        .scalars()
        .all()
    )
    seen = await session.scalar(
        text("SELECT count(*) FROM profile_item_seen WHERE profile_id=:p AND user_id=:u"),
        {"p": profile, "u": user},
    )
    rows = (
        (
            await session.execute(
                text(
                    "SELECT page, min(row) AS start, max(row + row_span) AS end "
                    "FROM edition_items WHERE edition_id=:e AND user_id=:u GROUP BY page"
                ),
                {"e": edition, "u": user},
            )
        )
        .mappings()
        .all()
    )
    assert printed == seen
    assert printed + len(reasons) == 10
    if restore and height == "quarter":
        # A test-only forwarding patch activates the current tile walker. It
        # prints two seven-row tile rows against a ten-row target: the second
        # row is allowed past the budget, although the first already fit.
        budget = round(PageGeometry().rows_per_page(TypeSpec().leading_px) * 0.25)
        assert printed == 6 and len(reasons) == 4
        assert all(r[0]["params"]["reason"] == "height" for r in reasons)
        assert len(rows) == 1 and rows[0]["end"] - rows[0]["start"] == 16 > budget
        tile_rows = (
            (
                await session.execute(
                    text(
                        "SELECT DISTINCT row, row_span FROM edition_items "
                        "WHERE edition_id=:e AND user_id=:u ORDER BY row"
                    ),
                    {"e": edition, "u": user},
                )
            )
            .mappings()
            .all()
        )
        assert len(tile_rows) == 2 and all(row["row_span"] == 7 for row in tile_rows)
        assert tile_rows[1]["row"] - tile_rows[0]["row"] == 9
    else:
        assert printed == 10 and not reasons
