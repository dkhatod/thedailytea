"""ComposeService (docs/composition.md §2, §6; TASK-0003).

**Written before the implementation** (TDD, TASK-DK0003). Marked `slow`:
the guarantees under test — one transaction, `FOR UPDATE` serialisation,
unique `(profile_id, number)` — are Postgres behaviour (TASK-0006 rules E
and L, which `test_composition_pending.py` handed to this task).

The service is the I/O wrapper around the pure pipeline: it loads the
profile (locked), layout, linked sources, pool and seen set, runs the
sections in layout order, and writes the edition, its items, its cuts and
the new seen rows in ONE transaction. It does not move `next_compose_at`: the
scheduler owns it (TASK-U0003).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.errors import EditionPageLimitError
from app.composition.layout import INSIDE_ROWS, MASTHEAD_ROWS
from app.db import Database
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user
from tests.test_pictures_api import _no_committed_row_leaks  # noqa: F401 - autouse fixture

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


async def _paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    aliases: list[str] | None = None,
    layout: dict | None = None,
    tags: dict[str, tuple[str, ...]] | None = None,
) -> tuple[uuid.UUID, dict[str, uuid.UUID]]:
    """A profile plus one enabled source per alias. Returns (profile_id, {alias: source_id})."""
    profile = await seed_profile(session, user_id=user_id, layout=layout)
    sources: dict[str, uuid.UUID] = {}
    for alias in aliases or ["alpha"]:
        source_id = await seed_source(
            session, user_id=user_id, alias=alias, tags=(tags or {}).get(alias, ())
        )
        await link_source(
            session, user_id=user_id, profile_id=profile, source_id=source_id, alias=alias
        )
        sources[alias] = source_id
    return profile, sources


async def _compose(
    session: AsyncSession, profile_id: uuid.UUID, *, now: datetime = NOW
) -> uuid.UUID:
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile_id, now=now, trigger="manual")
    await session.commit()
    return edition_id


async def _rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(r) for r in result.mappings().all()]


# --- The happy path ---------------------------------------------------------


async def test_compose_writes_an_edition_with_included_items(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    a, _ = await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    assert a is not None
    edition = await _compose(session, profile)

    editions = await _rows(session, "SELECT * FROM editions WHERE id = :id", id=edition)
    assert len(editions) == 1
    assert editions[0]["number"] == 1
    assert editions[0]["trigger"] == "manual"
    assert editions[0]["status"] == "ready"

    items = await _rows(
        session,
        "SELECT section_key, position FROM edition_items"
        " WHERE edition_id = :id ORDER BY section_key, position",
        id=edition,
    )
    assert len(items) == 1
    assert items[0]["section_key"] == "lead"
    assert items[0]["position"] == 0


async def test_compose_never_updates_the_edition_row(session: AsyncSession) -> None:
    """`editions` is append-only: publication is a single INSERT.

    A test-only BEFORE UPDATE trigger stands in for a future database-level
    append-only guard. Composing must succeed under it — cut counters and
    layout geometry are part of the insert, not post-insert UPDATEs.
    """
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    await session.execute(
        text(
            "CREATE OR REPLACE FUNCTION _no_edition_update() RETURNS trigger"
            " LANGUAGE plpgsql AS $$ BEGIN"
            " RAISE EXCEPTION 'editions are append-only'; END $$"
        )
    )
    await session.execute(
        text(
            "CREATE TRIGGER _no_edition_update BEFORE UPDATE ON editions"
            " FOR EACH ROW EXECUTE FUNCTION _no_edition_update()"
        )
    )
    await session.commit()
    try:
        edition = await _compose(session, profile)
    finally:
        await session.rollback()
        await session.execute(text("DROP TRIGGER IF EXISTS _no_edition_update ON editions"))
        await session.execute(text("DROP FUNCTION IF EXISTS _no_edition_update()"))
        await session.commit()
    rows = await _rows(
        session,
        "SELECT page_count, geometry, type_spec FROM editions WHERE id = :id",
        id=edition,
    )
    assert len(rows) == 1
    assert rows[0]["page_count"] >= 1
    assert rows[0]["geometry"] is not None
    assert rows[0]["type_spec"] is not None


async def test_included_item_carries_structured_reasons(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    edition = await _compose(session, profile)

    rows = await _rows(
        session, "SELECT reasons FROM edition_items WHERE edition_id = :id", id=edition
    )
    codes = {r["code"] for reason in rows[0]["reasons"] for r in [reason]}
    assert {"matched_feed", "within_window", "unseen", "rank_newest"} <= codes


# --- Edition numbers (rule E) -----------------------------------------------


async def test_edition_numbers_are_sequential_and_never_reused(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="One",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    first = await _compose(session, profile)
    # New material, so the second edition is not a quiet day.
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a2",
        title="Two",
        url="https://a.example/2",
        published_at=NOW - timedelta(minutes=30),
    )
    await session.commit()
    second = await _compose(session, profile)

    numbers = await _rows(
        session,
        "SELECT number FROM editions WHERE profile_id = :p ORDER BY number",
        p=profile,
    )
    assert [n["number"] for n in numbers] == [1, 2]
    assert first != second


async def test_concurrent_composes_of_one_profile_do_not_reuse_an_edition_number(
    session: AsyncSession, database: Database
) -> None:
    """Rule E: `FOR UPDATE` on the profile row serialises composes per paper."""
    import asyncio

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    for i in range(3):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"a{i}",
            title=f"Item {i}",
            url=f"https://a.example/{i}",
            published_at=NOW - timedelta(hours=i),
        )
    await session.commit()

    async def one_compose() -> None:
        async with database.session_factory() as s:
            from app.services.compose import ComposeService

            await ComposeService(s).compose(profile, now=NOW, trigger="manual")
            await s.commit()

    await asyncio.gather(one_compose(), one_compose())

    numbers = await _rows(
        session,
        "SELECT number FROM editions WHERE profile_id = :p ORDER BY number",
        p=profile,
    )
    assert [n["number"] for n in numbers] == [1, 2]


async def test_publication_retry_with_same_request_key_returns_prior_edition(
    session: AsyncSession,
) -> None:
    """Slice C: retrying one publication act (same request key) after its
    commit returns the prior edition and writes no second issue."""
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()

    first = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="job:1"
    )
    await session.commit()
    retried = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="job:1"
    )
    await session.commit()

    assert retried == first
    rows = await _rows(
        session, "SELECT id FROM editions WHERE profile_id = :p", p=profile
    )
    assert [str(r["id"]) for r in rows] == [str(first)]


async def test_concurrent_publishers_with_same_request_key_write_one_issue(
    session: AsyncSession, database: Database
) -> None:
    """Slice C: two publishers racing one act (same request key, separate
    sessions) produce exactly one edition; the loser returns the winner's."""
    import asyncio

    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()

    async def publish() -> uuid.UUID:
        async with database.session_factory() as s:
            edition_id = await ComposeService(s).compose(
                profile, now=NOW, trigger="manual", request_key="job:1"
            )
            await s.commit()
            return edition_id

    first, second = await asyncio.gather(publish(), publish())
    assert first == second
    rows = await _rows(
        session, "SELECT id FROM editions WHERE profile_id = :p", p=profile
    )
    assert len(rows) == 1


# --- Seen filter: the second edition shows only what is new ------------------


async def test_second_edition_shows_only_new_items(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="old",
        title="Old",
        url="https://a.example/old",
        published_at=NOW - timedelta(hours=5),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="new",
        title="New",
        url="https://a.example/new",
        published_at=NOW - timedelta(minutes=10),
    )
    first = await _compose(session, profile)
    # The second compose sees `new` (already in the pool); `old` must be cut.
    second = await _compose(session, profile)

    assert first != second
    items = await _rows(
        session,
        "SELECT e.section_key, i.external_id FROM edition_items e"
        " JOIN item_versions v ON v.id = e.item_version_id"
        " JOIN items i ON i.id = v.item_id"
        " WHERE e.edition_id = :id ORDER BY e.section_key, e.position",
        id=second,
    )
    # `new` was included in edition 1 (lead), so edition 2 is a quiet day:
    # nothing new, nothing repeated.
    assert items == []


async def test_seen_rows_are_written_for_included_items(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    item_id, _ = await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="One",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    edition = await _compose(session, profile)

    seen = await _rows(
        session,
        "SELECT item_id, first_edition_id FROM profile_item_seen WHERE profile_id = :p",
        p=profile,
    )
    assert len(seen) == 1
    assert seen[0]["item_id"] == item_id
    assert seen[0]["first_edition_id"] == edition


async def test_seen_match_uses_canonical_url_not_item_identity(session: AsyncSession) -> None:
    """An item reappearing under a new external id (same canonical URL) is still seen."""
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="v1",
        title="Same article",
        url="https://a.example/old-path",
        canonical_url="https://a.example/canonical",
        published_at=NOW - timedelta(hours=2),
    )
    first = await _compose(session, profile)
    # The feed re-emits the same article under a new external id and URL.
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="v2",
        title="Same article",
        url="https://a.example/new-path",
        canonical_url="https://a.example/canonical",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    second = await _compose(session, profile)

    assert first != second
    items = await _rows(session, "SELECT 1 FROM edition_items WHERE edition_id = :id", id=second)
    assert items == []


# --- Duplicate check ---------------------------------------------------------


async def test_same_canonical_url_from_two_sources_is_included_once_and_cut(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"])
    for alias in ("alpha", "beta"):
        await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=f"{alias}-1",
            title="Shared article",
            url=f"https://{alias}.example/1",
            canonical_url="https://canonical.example/1",
            published_at=NOW - timedelta(hours=1),
        )
    edition = await _compose(session, profile)

    included = await _rows(
        session, "SELECT 1 FROM edition_items WHERE edition_id = :id", id=edition
    )
    cuts = await _rows(
        session,
        "SELECT reasons FROM edition_cuts WHERE edition_id = :id",
        id=edition,
    )
    assert len(included) == 1
    assert any(any(r["code"] == "duplicate_of" for r in row["reasons"]) for row in cuts)


# --- Claim mechanics ----------------------------------------------------------


async def test_item_included_in_earlier_section_is_cut_in_later_one(session: AsyncSession) -> None:
    # Layout: `lead` (cap 1, alias alpha) then `more` (both aliases, no cap).
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="top",
        title="Top",
        url="https://a.example/top",
        published_at=NOW - timedelta(minutes=5),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="lower",
        title="Lower",
        url="https://a.example/lower",
        published_at=NOW - timedelta(minutes=30),
    )
    edition = await _compose(session, profile)

    included = await _rows(
        session,
        "SELECT e.section_key, i.external_id FROM edition_items e"
        " JOIN item_versions v ON v.id = e.item_version_id"
        " JOIN items i ON i.id = v.item_id WHERE e.edition_id = :id",
        id=edition,
    )
    by_section = {r["section_key"]: r["external_id"] for r in included}
    assert by_section == {"lead": "top", "more": "lower"}

    cuts = await _rows(
        session,
        "SELECT reasons, section_key FROM edition_cuts WHERE edition_id = :id",
        id=edition,
    )
    claimed = [c for c in cuts if any(r["code"] == "cut_claimed_by_section" for r in c["reasons"])]
    assert len(claimed) == 1
    assert claimed[0]["section_key"] == "more"


async def test_item_cut_by_cap_stays_eligible_for_later_sections(session: AsyncSession) -> None:
    # `lead` caps at 1; the item it drops must be claimable by `more`.
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a",
        title="A",
        url="https://a.example/a",
        published_at=NOW - timedelta(minutes=5),
    )
    edition = await _compose(session, profile)

    included = await _rows(
        session,
        "SELECT section_key, position FROM edition_items WHERE edition_id = :id"
        " ORDER BY section_key, position",
        id=edition,
    )
    # Only one item exists: `lead` includes it; `more` must not re-include it
    # (claim check), so the edition has exactly one row.
    assert [r["section_key"] for r in included] == ["lead"]


# --- A contents block (ADR-0045) ------------------------------------------------


def _contents_layout(**block: object) -> dict:
    """Two schema-3 sections: a front page with a contents block, then the news.

    Schema 3 because a contents block is a block, and a schema-1 section is one
    implied block with no keys to name it (ADR-0045 §2).
    """
    return {
        "schema": 3,
        "name": "Contents paper",
        "sections": [
            {
                "key": "front",
                "title": "Front",
                "pages": 1,
                "feed": {"aliases": ["alpha"]},
                # The front page takes one story: the rest belong to the news
                # section, which is what the contents block points at.
                "cap": 1,
                "blocks": [
                    {"key": "lead", "max": 1, "style": "lead"},
                    {"key": "inside", "look": "contents", "max": 2, **block},
                ],
            },
            {
                "key": "latest",
                "title": "Latest",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "main", "max": 5}],
            },
        ],
    }


async def test_a_contents_block_names_the_pages_its_stories_print_on(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=_contents_layout(**{"from": ["latest"]})
    )
    for index, tag in enumerate(["tech", "money", "tech"]):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"a{index}",
            title=f"Story {index}",
            url=f"https://a.example/{index}",
            published_at=NOW - timedelta(minutes=index + 1),
            payload={"tags": [tag], "body": [{"kind": "paragraph", "text": "Body text."}]},
        )
    edition = await _compose(session, profile)

    rows = await _rows(
        session,
        "SELECT section_key, block_key, page, display FROM edition_items"
        " WHERE edition_id = :id ORDER BY section_key, position",
        id=edition,
    )
    # The story the front page prints in full is the lead, not a pointer.
    full_page = {row["page"] for row in rows if row["block_key"] in (None, "lead", "main")}
    pointers = [row for row in rows if row["block_key"] == "inside"]
    assert pointers, "the contents block printed no pointer"
    for pointer in pointers:
        named = (pointer["display"] or {}).get("pointer")
        # Every pointer names a page the paper really prints on.
        assert named in full_page, f"{named} is not a page this paper prints"
    # The newest two stories are the newest item's section's: the lead takes
    # one, so at most `max` pointers print.
    assert len(pointers) <= 2


async def test_a_contents_block_keeps_only_the_tags_it_names(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha"],
        layout=_contents_layout(**{"from": ["latest"], "tags": ["tech"]}),
    )
    for index, (external, title, tag) in enumerate(
        [
            ("money", "Money story", "money"),
            ("food", "Food story", "food"),
            ("tech", "Tech story", "tech"),
        ]
    ):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=external,
            title=title,
            url=f"https://a.example/{external}",
            # The front page's cap takes the newest, so the newest is the lead
            # and the other two are what the news section prints.
            published_at=NOW - timedelta(minutes=index + 1),
            payload={"tags": [tag], "body": [{"kind": "paragraph", "text": "Body."}]},
        )
    edition = await _compose(session, profile)

    rows = await _rows(
        session,
        "SELECT block_key, display FROM edition_items WHERE edition_id = :id",
        id=edition,
    )
    pointed = [row for row in rows if row["block_key"] == "inside"]
    # Two stories print in the news section, and only the tech one is named.
    assert len(pointed) == 1
    title = ((pointed[0]["display"] or {}).get("facets") or {}).get("title")
    assert title == "Tech story"


# --- One transaction (no half-written editions) --------------------------------


async def test_failed_compose_writes_nothing(session: AsyncSession) -> None:
    """A crash mid-compose rolls back: no edition, no items, no seen rows."""
    user = await make_user(session)
    from app.services.compose import ComposeService

    service = ComposeService(session)
    # Force a failure inside the write: the layout names a ranker that does not
    # exist. The service must raise, and nothing may be committed.
    bad_profile = await seed_profile(
        session,
        user_id=user,
        layout={
            "schema": 1,
            "name": "Bad",
            "sections": [
                {
                    "key": "lead",
                    "title": "Lead",
                    "span": 12,
                    "style": "list",
                    "feed": {"aliases": ["alpha"]},
                    "window": "24h",
                    "rank": "decision_model",
                }
            ],
        },
    )
    with pytest.raises(KeyError):
        await service.compose(bad_profile, now=NOW, trigger="manual")
    await session.rollback()

    editions = await _rows(session, "SELECT 1 FROM editions WHERE profile_id = :p", p=bad_profile)
    assert editions == []


# --- Quiet day ------------------------------------------------------------------


async def test_quiet_day_writes_an_empty_ready_edition(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, _sources = await _paper(session, user_id=user, aliases=["alpha"])
    edition = await _compose(session, profile)

    row = (await _rows(session, "SELECT * FROM editions WHERE id = :id", id=edition))[0]
    assert row["status"] == "ready"
    items = await _rows(session, "SELECT 1 FROM edition_items WHERE edition_id = :id", id=edition)
    assert items == []


# --- next_compose_at (rule L; TASK-U0003) ------------------------------------------


async def test_compose_leaves_next_compose_at_to_the_scheduler(session: AsyncSession) -> None:
    """Compose must not move the slot; the scheduler owns it (rule L, docs/composition.md).

    The test asked compose to fill a NULL slot, which is the scheduler's job and
    contradicts compose.py's own contract. Seed a slot instead and assert compose
    left it exactly where it was — that is what "leaves it to the scheduler"
    means.
    """

    user = await make_user(session)
    profile, _sources = await _paper(session, user_id=user, aliases=["alpha"])
    slot = NOW + timedelta(days=2)
    await session.execute(
        text("UPDATE profiles SET next_compose_at = :at WHERE id = :p"),
        {"at": slot, "p": profile},
    )
    await _compose(session, profile)

    row = (await _rows(session, "SELECT next_compose_at FROM profiles WHERE id = :p", p=profile))[0]
    assert row["next_compose_at"] == slot


# --- The placement (TASK-DK0018) -------------------------------------------

_PLACEMENT = (
    "SELECT page, row, col, col_span, row_span, block_key, role, part, parts,"
    " block_start, block_end, lines, reasons, display FROM edition_items"
    " WHERE edition_id = :id ORDER BY section_key, position"
)


async def test_compose_stores_where_each_item_sits(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
        payload={"body": [{"kind": "paragraph", "text": "The whole story."}]},
    )
    edition = await _compose(session, profile)

    edition_row = (
        await _rows(
            session,
            "SELECT page_count, geometry, type_spec, layout_schema FROM editions WHERE id = :id",
            id=edition,
        )
    )[0]
    assert edition_row["page_count"] >= 1
    assert edition_row["geometry"]["page"] == "a4"
    assert edition_row["geometry"]["columns"] == 12
    # The whole page box is frozen, so the renderer needs no page-size table.
    assert edition_row["geometry"]["content_width_px"] > 0
    assert edition_row["geometry"]["content_height_px"] > 0
    assert edition_row["type_spec"]["leading_px"] > 0
    # Derived from the frozen layout, so it cannot drift from it.
    assert edition_row["layout_schema"] == 1

    items = await _rows(session, _PLACEMENT, id=edition)
    assert len(items) == 1
    item = items[0]
    assert item["page"] == "A1"
    # Rows are page rows: the nameplate and the index line are drawn above the
    # first block, and the paper's first page carries no section band
    # (docs/page-contract.md §7). The fixture paper has two sections, so the
    # index row is charged.
    assert (item["row"], item["col"]) == (MASTHEAD_ROWS + INSIDE_ROWS, 0)
    assert item["col_span"] == 12
    assert item["row_span"] == item["lines"] >= 1
    assert item["block_key"] == "lead"
    assert item["role"] == "main"
    # The reading unit is stored with the placement; `role` is the drawing role
    # the schema allows (main, filler, pull_quote).
    assert item["display"]["unit"] == "lead"
    assert (item["part"], item["parts"]) == (1, 1)
    # A whole story prints every block of its text, and says so.
    assert (item["block_start"], item["block_end"]) == (0, 0)
    assert "placed_by_block" in {reason["code"] for reason in item["reasons"]}


async def test_the_edition_freezes_each_placements_look_and_facets(
    session: AsyncSession,
) -> None:
    """A past edition prints from what it froze (ADR-0039 D3, TASK-DK0093)."""
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="One",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
        # A body, because a story sets one: a headline-only item prints as a line
        # under the capability gate (TASK-DK0234).
        payload={
            "summary": "Preview.",
            "author": "Ada",
            "body": [{"kind": "paragraph", "text": "Text."}],
        },
    )
    edition = await _compose(session, profile)

    rows = await _rows(
        session, "SELECT display FROM edition_items WHERE edition_id = :id", id=edition
    )
    frozen = [row["display"] for row in rows if isinstance(row["display"], dict)]
    assert frozen, "the edition placed at least one item"
    display = frozen[0]
    assert display["look"] in {"story", "brief"}
    facets = display["facets"]
    assert facets["title"] == "One"
    assert facets["subtitle"] == "Ada"
    assert facets["when"]


async def test_unplaceable_story_is_cut_truthfully_not_as_a_cap(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="huge",
        title="A short opening and an unsplittable block",
        url="https://a.example/huge",
        published_at=NOW - timedelta(hours=1),
        payload={
            "body": [
                {"kind": "paragraph", "text": "short"},
                {"kind": "paragraph", "text": "unbroken " * 5000},
            ]
        },
    )
    edition = await _compose(session, profile)
    assert await _rows(session, _PLACEMENT, id=edition) == []
    cuts = await _rows(
        session, "SELECT reasons FROM edition_cuts WHERE edition_id = :id", id=edition
    )
    assert len(cuts) == 1
    assert cuts[0]["reasons"][0]["code"] == "cut_unplaceable"


async def test_page_limit_fails_without_storing_an_edition_or_seen_items(
    session: AsyncSession, page_ceiling
) -> None:
    """A paper that cannot fit does not store a partial edition or mark items seen.

    The ceiling is pinned to 2 pages for this test: at the default (100) the
    seeded paper fits and nothing is refused.
    """
    page_ceiling(2)
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    body = [{"kind": "paragraph", "text": " ".join(["harbour"] * 30)} for _ in range(4)]
    for index in range(40):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"n{index}",
            title=f"The harbour report, part {index}",
            url=f"https://a.example/{index}",
            published_at=NOW - timedelta(minutes=index),
            payload={"body": body},
        )
    with pytest.raises(EditionPageLimitError):
        await _compose(session, profile)
    assert not await _rows(session, "SELECT id FROM editions WHERE profile_id = :id", id=profile)
    assert not await _rows(
        session, "SELECT item_id FROM profile_item_seen WHERE profile_id = :id", id=profile
    )


async def test_a_short_section_opens_a_fresh_sheet(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"])
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a1",
        title="Alpha one",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="b1",
        title="Beta one",
        url="https://b.example/1",
        published_at=NOW - timedelta(hours=1),
    )
    edition = await _compose(session, profile)

    items = await _rows(session, _PLACEMENT, id=edition)
    placed = {item["block_key"]: (item["page"], item["row"]) for item in items}
    assert {key: page for key, (page, _) in placed.items()} == {"lead": "A1", "more": "B1"}
    edition_row = (
        await _rows(session, "SELECT page_count FROM editions WHERE id = :id", id=edition)
    )[0]
    assert edition_row["page_count"] == 2


# --- The pool ---------------------------------------------------------------


async def test_the_pool_keeps_live_events_and_excludes_over_ones(
    session: AsyncSession,
) -> None:
    """An ended event must not re-surface from an old ingest row: the pool drops
    event items whose start is past the grace buffer, whatever the ranker would
    do with them. The rule is the composition layer's and reads the injected
    clock (ADR-0037), not `now()` in SQL."""
    from datetime import timedelta as _td

    from app.repositories.editions import EditionReadRepo

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    now = datetime.now(tz=UTC)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-over",
        title="Over event",
        url="https://a.example/over",
        published_at=None,
        item_type="event",
        payload={"starts_at": (now - _td(hours=24)).isoformat()},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-live",
        title="Live event",
        url="https://a.example/live",
        published_at=None,
        item_type="event",
        payload={"starts_at": (now + _td(hours=3)).isoformat()},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a-plain",
        title="A plain article",
        url="https://a.example/1",
        published_at=now - _td(hours=1),
    )
    pool = (
        await EditionReadRepo(session).load_pool(
            profile_id=profile, user_id=user, source_ids=[sources["alpha"]], now=now
        )
    ).candidates
    titles = {c.title for c in pool}
    assert titles == {"Live event", "A plain article"}
    live = next(c for c in pool if c.title == "Live event")
    # The event carries its own time axis, so the window and the rankers read
    # the start, not the ingest time.
    assert live.ref.event_at is not None
    assert live.ref.clock == live.ref.event_at


async def test_a_drifted_event_payload_does_not_break_the_pool(
    session: AsyncSession,
) -> None:
    """A payload that is not a timestamp must not fail the read (the old SQL
    cast did): the item simply has no time axis."""
    from app.repositories.editions import EditionReadRepo

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    now = datetime.now(tz=UTC)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-drift",
        title="Drifted event",
        url="https://a.example/drift",
        published_at=None,
        item_type="event",
        payload={"starts_at": "soon"},
    )
    pool = (
        await EditionReadRepo(session).load_pool(
            profile_id=profile, user_id=user, source_ids=[sources["alpha"]], now=now
        )
    ).candidates
    assert [c.title for c in pool] == ["Drifted event"]
    assert pool[0].ref.event_at is None


async def test_an_upcoming_event_is_still_selectable_a_week_later(
    session: AsyncSession,
) -> None:
    """The review's finding 2: with an article clock, an upcoming event printed
    once and then fell out of every window forever. Its own start keeps it
    eligible until it happens (ADR-0037)."""
    from app.repositories.editions import EditionReadRepo

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    first_seen = datetime.now(tz=UTC) - timedelta(days=7)
    starts = datetime.now(tz=UTC) + timedelta(days=14)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-upcoming",
        title="Upcoming event",
        url="https://a.example/upcoming",
        published_at=None,
        item_type="event",
        payload={"starts_at": starts.isoformat()},
        created_at=first_seen,
    )
    pool = (
        await EditionReadRepo(session).load_pool(
            profile_id=profile,
            user_id=user,
            source_ids=[sources["alpha"]],
            now=datetime.now(tz=UTC),
        )
    ).candidates
    assert [c.title for c in pool] == ["Upcoming event"]


# --- Feed matching (TASK-DK0096; design §2 finding 3) -----------------------

_KINDS = (
    "SELECT e.section_key AS section, v.type FROM edition_items e"
    " JOIN item_versions v ON v.id = e.item_version_id"
    " WHERE e.edition_id = :id ORDER BY e.section_key, e.position"
)


async def test_the_front_page_takes_every_kind(
    session: AsyncSession,
) -> None:
    """Kinds are not a facet: a section prints what its sources carry.

    The preset used to write `feed.types: ["article"]` to keep a video out of
    the lead module. That is gone: a source's tags decide, so a paper that does
    not want a video on the front page does not tag it there.
    """
    from app.core.papers import layout_preset

    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=layout_preset("front_page")
    )
    for external_id, kind in (("a1", "article"), ("v1", "video")):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=external_id,
            title=f"Alpha {kind}",
            url=f"https://a.example/{external_id}",
            published_at=NOW - timedelta(hours=1),
            item_type=kind,
        )
    edition = await _compose(session, profile)

    rows = await _rows(session, _KINDS, id=edition)
    # Every kind prints: no facet narrows a section to articles any more, so
    # both kinds reach the front page's own blocks. Which one lands in the lead
    # depends on the ranking, not on the kind, so the claim is the set.
    front = {row["type"] for row in rows if row["section"] == "front"}
    assert front == {"article", "video"}
    assert {row["type"] for row in rows} == {"article", "video"}


async def test_feed_tags_route_a_source_to_a_section(session: AsyncSession) -> None:
    """A tag matches the source's own tags, so a reader can route a source."""
    layout = {
        "schema": 3,
        "name": "Tagged",
        "sections": [
            {
                "key": "tech",
                "title": "Tech",
                "span": 12,
                "style": "list",
                "feed": {"tags": ["tech"]},
                "window": "24h",
                "rank": "newest_first",
            }
        ],
    }
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha", "beta"],
        layout=layout,
        tags={"alpha": ("tech",)},
    )
    for alias in ("alpha", "beta"):
        await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=f"{alias}-1",
            title=f"{alias} one",
            url=f"https://{alias}.example/1",
            published_at=NOW - timedelta(hours=1),
        )
    edition = await _compose(session, profile)

    aliases = await _rows(
        session,
        "SELECT s.name FROM edition_items e"
        " JOIN item_versions v ON v.id = e.item_version_id"
        " JOIN items i ON i.id = v.item_id"
        " JOIN sources s ON s.id = i.source_id"
        " WHERE e.edition_id = :id",
        id=edition,
    )
    assert [row["name"] for row in aliases] == ["alpha"]


@pytest.mark.parametrize("cap", [1, 2, None])
async def test_section_assigns_outside_source_only_to_its_block(
    session: AsyncSession,
    cap: int | None,
) -> None:
    layout = {
        "schema": 3,
        "name": "Two sources",
        "sections": [
            {
                "key": "news",
                "title": "News",
                "feed": {"aliases": ["alpha"]},
                "cap": cap,
                "blocks": [
                    {"key": "main", "max": 2},
                    {"key": "special", "selection": {"aliases": ["beta"]}, "max": 2},
                ],
            }
        ],
    }
    from app.services.layouts import validate_layout

    validate_layout(layout)
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    for alias, minute in (("alpha", 1), ("alpha", 2), ("beta", 3)):
        await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=f"{alias}-{minute}",
            title=f"{alias} {minute}",
            url=f"https://{alias}.example/{minute}",
            published_at=NOW - timedelta(minutes=minute),
        )
    edition = await _compose(session, profile)
    rows = await _rows(
        session,
        "SELECT e.block_key, s.name, e.reasons FROM edition_items e"
        " JOIN item_versions v ON v.id = e.item_version_id"
        " JOIN items i ON i.id = v.item_id"
        " JOIN sources s ON s.id = i.source_id"
        " WHERE e.edition_id = :id",
        id=edition,
    )
    assert len(rows) == (cap if cap is not None else 3)
    expected = {("main", "alpha")}
    if cap != 1:
        expected.add(("special", "beta"))
        special = next(row for row in rows if row["block_key"] == "special")
        assert {
            "kind": "rule",
            "code": "matched_feed",
            "params": {"alias": "beta", "block": "special"},
        } in special["reasons"]
    assert {(row["block_key"], row["name"]) for row in rows} == expected


async def test_capped_existing_blocks_each_get_an_item_before_filling(
    session: AsyncSession,
) -> None:
    layout = {
        "schema": 3,
        "name": "Existing blocks",
        "sections": [
            {
                "key": "news",
                "title": "News",
                "feed": {"aliases": ["alpha"]},
                "cap": 2,
                "blocks": [{"key": "first", "max": 2}, {"key": "second", "max": 2}],
            }
        ],
    }
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, layout=layout)
    for minute in (1, 2, 3):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=str(minute),
            title=f"Story {minute}",
            url=f"https://alpha.example/{minute}",
            published_at=NOW - timedelta(minutes=minute),
        )
    edition = await _compose(session, profile)
    rows = await _rows(
        session, "SELECT block_key FROM edition_items WHERE edition_id = :id", id=edition
    )
    assert sorted(row["block_key"] for row in rows) == ["first", "second"]


async def test_explicit_block_source_does_not_override_section_order(
    session: AsyncSession,
) -> None:
    layout = {
        "schema": 3,
        "name": "Ordered sections",
        "sections": [
            {
                "key": "first",
                "title": "First",
                "feed": {"aliases": ["beta"]},
                "blocks": [{"key": "first_main"}],
            },
            {
                "key": "second",
                "title": "Second",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "special", "selection": {"aliases": ["beta"]}}],
            },
        ],
    }
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="b",
        title="Beta story",
        url="https://beta.example/b",
        published_at=NOW,
    )
    edition = await _compose(session, profile)
    rows = await _rows(
        session,
        "SELECT section_key, block_key FROM edition_items WHERE edition_id = :id",
        id=edition,
    )
    assert rows == [{"section_key": "first", "block_key": "first_main"}]


async def test_explicit_block_source_does_not_read_another_users_source(
    session: AsyncSession,
) -> None:
    layout = {
        "schema": 3,
        "name": "Scoped sources",
        "sections": [
            {
                "key": "news",
                "title": "News",
                "feed": {"aliases": ["alpha"]},
                "blocks": [
                    {"key": "main"},
                    {"key": "special", "selection": {"aliases": ["beta"]}},
                ],
            }
        ],
    }
    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a",
        title="Own story",
        url="https://alpha.example/a",
        published_at=NOW,
    )
    other_user = await make_user(session)
    _, other_sources = await _paper(session, user_id=other_user, aliases=["beta"])
    await seed_item(
        session,
        user_id=other_user,
        source_id=other_sources["beta"],
        external_id="b",
        title="Private story",
        url="https://beta.example/b",
        published_at=NOW,
    )
    edition = await _compose(session, profile)
    rows = await _rows(
        session,
        "SELECT e.block_key, v.title FROM edition_items e"
        " JOIN item_versions v ON v.id = e.item_version_id WHERE e.edition_id = :id",
        id=edition,
    )
    assert rows == [{"block_key": "main", "title": "Own story"}]


async def test_the_front_page_preset_still_fills(session: AsyncSession) -> None:
    """The golden: the default layout prints the default paper's items."""
    from app.core.papers import layout_preset

    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=layout_preset("front_page")
    )
    for index in (1, 2):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"a{index}",
            title=f"Alpha {index}",
            url=f"https://a.example/{index}",
            published_at=NOW - timedelta(hours=index),
        )
    edition = await _compose(session, profile)

    rows = await _rows(
        session,
        "SELECT section_key FROM edition_items WHERE edition_id = :id",
        id=edition,
    )
    front = [row for row in rows if row["section_key"] == "front"]
    assert len(front) == 2
