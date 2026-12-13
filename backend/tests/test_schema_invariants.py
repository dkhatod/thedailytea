"""Baseline schema invariants from the long-term review (`docs/adr/0005`).

Each test proves one fix landed as a *database* rule, not a code promise:

- F1  `invites` no longer blocks account deletion; the pairing CHECK is
      tombstone-safe.
- F2  the three retention edges are composite FKs with a column-list
      `ON DELETE SET NULL`, so the pointer is nulled while `user_id` survives.
- F4  `sources` config-hash uniqueness is total, not partial on `archived_at`.
- F5  derived values carry a version: `schedule_schema`,
      `canonical_url_version`, `content_hash_version`.
- F6  `updated_at` is maintained by a trigger, not by convention.
- F7  an item version appears at most once per edition.
- F8  `reasons` must hold `{kind, code, params}` objects.
- JSON columns are `jsonb`, never `json` (`ADR-0003`: `jobs.result jsonb`).

Every expected failure runs inside a SAVEPOINT (`session.begin_nested()`), so
the rows seeded earlier in the same transaction survive the rollback. A plain
`session.rollback()` would discard them and the next statement would fail on a
missing parent instead of on the rule under test.

Marked `slow`: these are Postgres behaviours, excluded from `verify-fast` (§13).
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tests.support import make_user

pytestmark = pytest.mark.slow

_REASONS = '[{"kind": "rule", "code": "matched_feed", "params": {}}]'


async def _expect_violation(session: AsyncSession, statement: Any, params: dict[str, Any]) -> None:
    """Run a statement that must fail, without poisoning the outer transaction."""
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(statement, params)


async def _seed_paper(session: AsyncSession, user_id: uuid.UUID) -> dict[str, uuid.UUID]:
    """One paper with a source, an item, a version and an edition.

    Every value that must be unique across seeds (`config_hash`, `external_id`)
    is randomised, so a test can seed twice in one transaction.
    """
    suffix = uuid.uuid4().hex
    # composer named, never inherited: this fixture tests schema invariants,
    # not the creation default (step 1b flipped the server_default).
    profile_id = await session.scalar(
        text(
            "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
            " VALUES (:u, 'P', '{\"schema\": 1}', '{\"schema\": 1}', 'curated') RETURNING id"
        ),
        {"u": user_id},
    )
    source_id = await session.scalar(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config_hash)"
            " VALUES (:u, 'rss', 'S', :h) RETURNING id"
        ),
        {"u": user_id, "h": suffix},
    )
    item_id = await session.scalar(
        text(
            "INSERT INTO items (source_id, external_id, user_id) VALUES (:s, :e, :u) RETURNING id"
        ),
        {"s": source_id, "e": suffix, "u": user_id},
    )
    version_id = await session.scalar(
        text(
            "INSERT INTO item_versions"
            " (item_id, type, schema_version, payload, content_hash,"
            "  content_hash_version, user_id, revision)"
            " VALUES (:i, 'article', 1, '{}', :h, 1, :u, 1) RETURNING id"
        ),
        {"i": item_id, "h": b"\x00" + suffix.encode(), "u": user_id},
    )
    edition_id = await session.scalar(
        text(
            "INSERT INTO editions"
            " (profile_id, number, local_date, composed_at, trigger, status,"
            "  frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:p, 1, current_date, now(), 'manual', 'ready',"
            "  '{\"schema\": 1}', '{}', 'v1', :u) RETURNING id"
        ),
        {"p": profile_id, "u": user_id},
    )
    assert all((profile_id, source_id, item_id, version_id, edition_id))
    return {
        "profile_id": profile_id,
        "source_id": source_id,
        "item_id": item_id,
        "version_id": version_id,
        "edition_id": edition_id,
    }


async def _insert_cut(
    session: AsyncSession,
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    version_id: uuid.UUID | None = None,
    source_id: uuid.UUID | None = None,
) -> uuid.UUID:
    return await session.scalar(
        text(
            "INSERT INTO edition_cuts"
            " (edition_id, section_key, item_version_id, source_id, reasons, user_id)"
            " VALUES (:e, 's', :v, :s, CAST(:r AS jsonb), :u) RETURNING id"
        ),
        {"e": edition_id, "v": version_id, "s": source_id, "r": _REASONS, "u": user_id},
    )


# --- F1: invites ------------------------------------------------------------


async def test_account_deletion_survives_invites(session: AsyncSession) -> None:
    """A user who created and redeemed an invite can still be deleted."""
    user_id = await make_user(session)
    await session.execute(
        text(
            "INSERT INTO invites (token_hash, created_by, expires_at, used_by, used_at)"
            " VALUES (:h, :u, now() + interval '1 day', :u, now())"
        ),
        {"h": b"invite-token", "u": user_id},
    )
    await session.flush()

    await session.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})
    await session.flush()

    row = await session.execute(
        text("SELECT used_by, used_at, created_by FROM invites WHERE token_hash = :h"),
        {"h": b"invite-token"},
    )
    used_by, used_at, created_by = row.one()
    assert used_by is None, "used_by must be nulled, not block the delete"
    assert used_at is not None, "used_at is the durable 'was used' record"
    assert created_by is None, "created_by must be nulled too"


async def test_invite_used_by_requires_used_at(session: AsyncSession) -> None:
    """`used_by` set with `used_at` NULL is still forbidden."""
    user_id = await make_user(session)
    await _expect_violation(
        session,
        text(
            "INSERT INTO invites (token_hash, created_by, expires_at, used_by, used_at)"
            " VALUES (:h, :u, now() + interval '1 day', :u, NULL)"
        ),
        {"h": b"bad-invite", "u": user_id},
    )


# --- F2: composite retention edges -----------------------------------------


async def test_cut_item_pointer_survives_prune_with_user_id(session: AsyncSession) -> None:
    """Pruning the version nulls the cut pointer and keeps the tenant."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    cut_id = await _insert_cut(
        session, edition_id=ids["edition_id"], user_id=user_id, version_id=ids["version_id"]
    )
    await session.flush()

    await session.execute(text("DELETE FROM item_versions WHERE id = :v"), {"v": ids["version_id"]})
    await session.flush()

    row = await session.execute(
        text("SELECT item_version_id, user_id FROM edition_cuts WHERE id = :c"), {"c": cut_id}
    )
    version_id, cut_user_id = row.one()
    assert version_id is None
    assert cut_user_id == user_id, "user_id must not be nulled by SET NULL"


async def test_cut_source_pointer_survives_delete_with_user_id(session: AsyncSession) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    cut_id = await _insert_cut(
        session, edition_id=ids["edition_id"], user_id=user_id, source_id=ids["source_id"]
    )
    await session.flush()

    await session.execute(
        text("DELETE FROM item_versions WHERE item_id = :i"), {"i": ids["item_id"]}
    )
    await session.execute(text("DELETE FROM items WHERE id = :i"), {"i": ids["item_id"]})
    await session.execute(text("DELETE FROM sources WHERE id = :s"), {"s": ids["source_id"]})
    await session.flush()

    row = await session.execute(
        text("SELECT source_id, user_id FROM edition_cuts WHERE id = :c"), {"c": cut_id}
    )
    source_id, cut_user_id = row.one()
    assert source_id is None
    assert cut_user_id == user_id


async def test_seen_first_edition_pointer_survives_delete_with_user_id(
    session: AsyncSession,
) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await session.execute(
        text(
            "INSERT INTO profile_item_seen (profile_id, item_id, first_edition_id, user_id)"
            " VALUES (:p, :i, :e, :u)"
        ),
        {"p": ids["profile_id"], "i": ids["item_id"], "e": ids["edition_id"], "u": user_id},
    )
    await session.flush()

    await session.execute(text("DELETE FROM editions WHERE id = :e"), {"e": ids["edition_id"]})
    await session.flush()

    row = await session.execute(
        text("SELECT first_edition_id, user_id FROM profile_item_seen WHERE profile_id = :p"),
        {"p": ids["profile_id"]},
    )
    edition_id, seen_user_id = row.one()
    assert edition_id is None
    assert seen_user_id == user_id


async def test_cross_tenant_cut_reference_is_rejected(session: AsyncSession) -> None:
    """B's edition cannot reference A's item version, even by id."""
    alice = await make_user(session)
    bob = await make_user(session)
    a_ids = await _seed_paper(session, alice)
    b_ids = await _seed_paper(session, bob)

    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_cuts"
            " (edition_id, section_key, item_version_id, reasons, user_id)"
            " VALUES (:e, 's', :v, CAST(:r AS jsonb), :u)"
        ),
        {"e": b_ids["edition_id"], "v": a_ids["version_id"], "r": _REASONS, "u": bob},
    )


# --- F4: sources config-hash uniqueness ------------------------------------


async def test_sources_config_hash_unique_is_total(session: AsyncSession) -> None:
    """An archived duplicate still collides, so refollow restores one row."""
    user_id = await make_user(session)
    await session.execute(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config_hash)"
            " VALUES (:u, 'rss', 'S', 'same')"
        ),
        {"u": user_id},
    )
    await _expect_violation(
        session,
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config_hash, archived_at)"
            " VALUES (:u, 'rss', 'S', 'same', now())"
        ),
        {"u": user_id},
    )


# --- F5: derived versions ---------------------------------------------------


async def test_schedule_requires_a_schema_version(session: AsyncSession) -> None:
    user_id = await make_user(session)
    await _expect_violation(
        session,
        text(
            "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
            " VALUES (:u, 'P', '{\"days\": [\"mon\"]}', '{\"schema\": 1}', 'curated')"
        ),
        {"u": user_id},
    )

    computed = await session.scalar(
        text(
            "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
            " VALUES (:u, 'P', '{\"schema\": 2}', '{\"schema\": 1}', 'curated')"
            " RETURNING schedule_schema"
        ),
        {"u": user_id},
    )
    assert computed == 2
    layout_schema = await session.scalar(
        text("SELECT layout_schema FROM profiles WHERE user_id = :u"), {"u": user_id}
    )
    assert layout_schema == 1


async def test_canonical_url_requires_a_version(session: AsyncSession) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO item_versions"
            " (item_id, type, schema_version, payload, content_hash,"
            "  content_hash_version, canonical_url, user_id, revision)"
            " VALUES (:i, 'article', 1, '{}', :h, 1, 'https://x/1', :u,"
            "  (SELECT COALESCE(MAX(revision), 0) + 1 FROM item_versions"
            "   WHERE item_id = :i AND user_id = :u))"
        ),
        {"i": ids["item_id"], "h": b"\x01", "u": user_id},
    )


# --- F6: updated_at trigger -------------------------------------------------


async def test_updated_at_is_maintained_by_a_trigger(session: AsyncSession) -> None:
    """An INSERT with an old `updated_at` is corrected by the next UPDATE.

    The INSERT does not fire the BEFORE UPDATE trigger, so the stored value
    stays 2000-01-01. The following UPDATE does fire it, and the trigger sets
    `now()`. Without the trigger the value would stay 2000-01-01.
    """
    user_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO users (id, username, password_hash, updated_at)"
            " VALUES (:id, :u, 'x', '2000-01-01T00:00:00Z')"
        ),
        {"id": user_id, "u": f"u{uuid.uuid4().hex[:12]}"},
    )
    await session.execute(text("UPDATE users SET timezone = 'UTC' WHERE id = :id"), {"id": user_id})
    updated = await session.scalar(
        text("SELECT updated_at FROM users WHERE id = :id"), {"id": user_id}
    )
    assert updated is not None
    assert updated.year > 2000, "UPDATE must advance updated_at via the trigger"


# --- F7: one appearance per edition ----------------------------------------


async def test_item_version_appears_once_per_edition(session: AsyncSession) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await session.execute(
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id)"
            " VALUES (:e, 'a', 0, :v, CAST(:r AS jsonb), :u)"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id)"
            " VALUES (:e, 'b', 0, :v, CAST(:r AS jsonb), :u)"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )


# --- F8: reasons shape ------------------------------------------------------


@pytest.mark.parametrize(
    "reasons",
    [
        '[{"kind": "rule", "params": {}}]',  # missing code
        '[{"code": "x", "params": {}}]',  # missing kind
        '[{"kind": "rule", "code": "x"}]',  # missing params
        '[{"kind": 3, "code": "x", "params": {}}]',  # non-string kind
        "[]",  # empty
        "[{}]",  # empty object
    ],
)
async def test_reasons_must_hold_structured_objects(session: AsyncSession, reasons: str) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id)"
            " VALUES (:e, 'a', 0, :v, CAST(:r AS jsonb), :u)"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": reasons, "u": user_id},
    )


async def test_valid_reasons_are_accepted(session: AsyncSession) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    inserted = await session.scalar(
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id)"
            " VALUES (:e, 'a', 0, :v, CAST(:r AS jsonb), :u) RETURNING id"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )
    assert inserted is not None, "valid reasons must be accepted"


async def test_json_columns_are_jsonb(session: AsyncSession) -> None:
    """No column is the `json` type. `jsonb` is the project convention.

    `sa.JSON()` renders a plain `json` column, which does not support the
    `jsonb` operators or GIN indexes. Both `jobs.result` and `jobs.payload` are
    read back and queried, so `json` is never the intent here.
    """
    offenders = (
        (
            await session.execute(
                text(
                    "SELECT table_name || '.' || column_name"
                    " FROM information_schema.columns"
                    " WHERE table_schema = 'public' AND data_type = 'json'"
                    " ORDER BY 1"
                )
            )
        )
        .scalars()
        .all()
    )
    assert offenders == [], f"columns must be jsonb, not json: {offenders}"


# --- Schema 3: the edition row is the page (ADR-0013) -----------------------


async def _insert_placement(
    session: AsyncSession,
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    version_id: uuid.UUID,
    position: int = 0,
    page: str | None = "A1",
    row: int | None = 0,
    col: int | None = 0,
    col_span: int | None = 4,
    row_span: int | None = 3,
    block_key: str | None = "lead",
    role: str | None = "main",
    part: int | None = None,
    parts: int | None = None,
    continues_on_page: str | None = None,
    continued_from_page: str | None = None,
    block_start: int | None = None,
    block_end: int | None = None,
) -> uuid.UUID | None:
    return await session.scalar(
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  page, row, col, col_span, row_span, block_key, role, part, parts,"
            "  continues_on_page, continued_from_page, block_start, block_end, lines)"
            " VALUES (:e, 'front', :p, :v, CAST(:r AS jsonb), :u,"
            "  :page, :row, :col, :cs, :rs, :bk, :role, :part, :parts, :cont,"
            "  :cfrom, :bs, :be, 42)"
            " RETURNING id"
        ),
        {
            "e": edition_id,
            "p": position,
            "v": version_id,
            "r": _REASONS,
            "u": user_id,
            "page": page,
            "row": row,
            "col": col,
            "cs": col_span,
            "rs": row_span,
            "bk": block_key,
            "role": role,
            "part": part,
            "parts": parts,
            "cont": continues_on_page,
            "cfrom": continued_from_page,
            "bs": block_start,
            "be": block_end,
        },
    )


async def test_a_complete_placement_is_accepted(session: AsyncSession) -> None:
    """The normal schema-3 row: a cell, a block, a role."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    inserted = await _insert_placement(
        session, edition_id=ids["edition_id"], user_id=user_id, version_id=ids["version_id"]
    )
    assert inserted is not None


async def test_a_schema_2_row_with_no_placement_is_accepted(session: AsyncSession) -> None:
    """Editions composed before pagination existed must keep working.

    This is why every placement column is nullable: a `NOT NULL` would have
    forced coordinates onto history that was never composed with any.
    """
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    inserted = await _insert_placement(
        session,
        edition_id=ids["edition_id"],
        user_id=user_id,
        version_id=ids["version_id"],
        page=None,
        row=None,
        col=None,
        col_span=None,
        row_span=None,
        block_key=None,
        role=None,
    )
    assert inserted is not None


async def test_a_half_placement_is_rejected(session: AsyncSession) -> None:
    """A page with no cell would be drawn by guessing. The CHECK forbids it."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id, page)"
            " VALUES (:e, 'front', 0, :v, CAST(:r AS jsonb), :u, 'A1')"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )


@pytest.mark.parametrize("bad_page", ["A", "a1", "1A", "AAAA1", "A1234", "A 1"])
async def test_page_references_have_one_shape(session: AsyncSession, bad_page: str) -> None:
    """The jump line prints this string, so its shape is a database rule."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  page, row, col, col_span, row_span, block_key, role)"
            " VALUES (:e, 'front', 0, :v, CAST(:r AS jsonb), :u, :p, 0, 0, 4, 3,"
            "  'lead', 'main')"
        ),
        {
            "e": ids["edition_id"],
            "v": ids["version_id"],
            "r": _REASONS,
            "u": user_id,
            "p": bad_page,
        },
    )


async def test_a_split_must_be_numbered_within_itself(session: AsyncSession) -> None:
    """`2 of 3` must not become `4 of 3`: the reader would look for a page."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  page, row, col, col_span, row_span, block_key, role, part, parts)"
            " VALUES (:e, 'front', 0, :v, CAST(:r AS jsonb), :u, 'A1', 0, 0, 4, 3,"
            "  'lead', 'main', 4, 3)"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )


async def test_the_role_set_is_closed(session: AsyncSession) -> None:
    """`role` says why a piece is on the page, so new values need a decision."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  page, row, col, col_span, row_span, block_key, role)"
            " VALUES (:e, 'front', 0, :v, CAST(:r AS jsonb), :u, 'A1', 0, 0, 4, 3,"
            "  'lead', 'sidebar')"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )


async def test_layout_schema_is_derived_from_the_frozen_layout(session: AsyncSession) -> None:
    """No writer can set it, so it cannot disagree with the JSON it describes."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)  # seeds frozen_layout '{"schema": 1}'
    derived = await session.scalar(
        text("SELECT layout_schema FROM editions WHERE id = :e"), {"e": ids["edition_id"]}
    )
    assert derived == 1

    profile_id = await session.scalar(
        text(
            "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
            " VALUES (:u, 'P2', '{\"schema\": 1}', '{\"schema\": 3}', 'curated') RETURNING id"
        ),
        {"u": user_id},
    )
    edition_id = await session.scalar(
        text(
            "INSERT INTO editions"
            " (profile_id, number, local_date, composed_at, trigger, status,"
            "  frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:p, 1, current_date, now(), 'manual', 'ready',"
            "  '{\"schema\": 3}', '{}', 'v2', :u) RETURNING id"
        ),
        {"p": profile_id, "u": user_id},
    )
    derived = await session.scalar(
        text("SELECT layout_schema FROM editions WHERE id = :e"), {"e": edition_id}
    )
    assert derived == 3


async def test_a_story_split_between_pages_is_two_rows(session: AsyncSession) -> None:
    """A story that continues is one row per part (ADR-0013, TASK-DK0019).

    The unique key includes `part`, because "one row per item" and "the row is
    the placement" cannot both be true: the first says a story never continues.
    """
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    first = await _insert_placement(
        session,
        edition_id=ids["edition_id"],
        user_id=user_id,
        version_id=ids["version_id"],
        position=0,
        part=1,
        parts=2,
        block_start=0,
        block_end=2,
    )
    second = await _insert_placement(
        session,
        edition_id=ids["edition_id"],
        user_id=user_id,
        version_id=ids["version_id"],
        position=1,
        page="A2",
        continued_from_page="A1",
        block_start=3,
        block_end=5,
        part=2,
        parts=2,
    )
    assert first is not None
    assert second is not None


async def test_the_same_part_twice_is_rejected(session: AsyncSession) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _insert_placement(
        session,
        edition_id=ids["edition_id"],
        user_id=user_id,
        version_id=ids["version_id"],
        position=0,
        part=1,
        parts=2,
        block_start=0,
        block_end=2,
    )
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  part, parts, block_start, block_end, block_key)"
            " VALUES (:e, 'front', 1, :v, CAST(:r AS jsonb), :u, 1, 2, 0, 2, 'lead')"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )


async def test_one_part_in_two_blocks_is_the_teaser_and_its_story(
    session: AsyncSession,
) -> None:
    """A front-page teaser and the full story it points at are two placements of
    one item, each part 1, in different blocks (docs/page-contract.md §3)."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    first_row = await _insert_placement(
        session,
        edition_id=ids["edition_id"],
        user_id=user_id,
        version_id=ids["version_id"],
        position=0,
        block_key="rail",
        part=1,
        parts=1,
        block_start=0,
        block_end=0,
    )
    second_row = await _insert_placement(
        session,
        edition_id=ids["edition_id"],
        user_id=user_id,
        version_id=ids["version_id"],
        position=1,
        page="B1",
        block_key="latest",
        part=1,
        parts=1,
        block_start=0,
        block_end=2,
    )
    assert first_row is not None
    assert second_row is not None


async def test_a_split_part_must_name_its_blocks(session: AsyncSession) -> None:
    """A part that cannot say which text it prints cannot be drawn."""
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  part, parts)"
            " VALUES (:e, 'front', 0, :v, CAST(:r AS jsonb), :u, 1, 2)"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )


async def test_a_block_range_cannot_run_backwards(session: AsyncSession) -> None:
    user_id = await make_user(session)
    ids = await _seed_paper(session, user_id)
    await _expect_violation(
        session,
        text(
            "INSERT INTO edition_items"
            " (edition_id, section_key, position, item_version_id, reasons, user_id,"
            "  block_start, block_end)"
            " VALUES (:e, 'front', 0, :v, CAST(:r AS jsonb), :u, 4, 1)"
        ),
        {"e": ids["edition_id"], "v": ids["version_id"], "r": _REASONS, "u": user_id},
    )
