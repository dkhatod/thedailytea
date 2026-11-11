"""The reader's fixture: a stored edition with a shared page and a close page (TASK-DK0342).

The reviewer's first condition was *"compose a real two-item shared page, **persist** the
edition, reopen it through the production reader, and assert each region's own title,
source, item-version identity, text and continuation."* SQL rows are not that artifact: the
reader's own test runs on the API's body. So this test composes a paper through
`ComposeService.compose`, reads it back through `GET /v1/editions/{id}` — the endpoint
function itself, not a re-implementation — and writes the body to

    frontend/src/lib/layout/fixtures/edition-shared-page.json

**A fixture is evidence, so it is written by this test and never by hand.** On every later
run the file is compared, not rewritten, so a change in what the reader receives is a red
test. Rewrite it with `DTT_WRITE_FIXTURE=1` and read the diff.

**What the dump gives up, and why (rule 4: normalise and say so).** A compose invents
uuids and a clock, so the raw body differs on every run. The dump therefore names each
identity by the *marker the seeded item prints* (`version-story-a#1`), each source by its
alias (`source-alpha`), and the edition's id, profile id and `composed_at` by fixed
strings. Text is invented markers only (`alpha 01`), never a real article: the fixture
needs to identify a range, not to publish a story. `_source` records the test, the
normalised plan digest and the composer version, so a reader of the file can tell which
plan it came from.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

TEST_NAME = "backend/tests/test_compose_intent_fixture.py::test_the_reader_fixture_is_the_api_body"
FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "src"
    / "lib"
    / "layout"
    / "fixtures"
    / "edition-shared-page.json"
)
NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
LAYOUT: dict[str, Any] = {
    "schema": 3,
    "name": "The Fixture Paper",
    # One section, so the day's material is the whole paper and the plan can share a sheet.
    "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
}
#: The seeded stories: two sources, so a placement's source is evidence of *whose* text it
#: prints. The bodies are markers, not prose. `blocks` and `age` are distinct on purpose: the
#: plan's lead and the pool's order both have a tie-break, and a fixture must not depend on
#: which uuid won a tie.
STORIES: tuple[tuple[str, str, int, int], ...] = (
    ("alpha", "story-a", 6, 0),
    ("beta", "story-b", 4, 1),
)


async def _paper(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, dict[str, uuid.UUID]]:
    """A profile that composes with the intent engine, and its two sources."""
    profile = await seed_profile(session, user_id=user_id, layout=LAYOUT)
    sources: dict[str, uuid.UUID] = {}
    for alias, _, _, _ in STORIES:
        source = await seed_source(session, user_id=user_id, alias=alias, tags=())
        await link_source(
            session, user_id=user_id, profile_id=profile, source_id=source, alias=alias
        )
        sources[alias] = source
    await session.execute(
        text("UPDATE profiles SET composer = 'intent' WHERE id = :p"), {"p": profile}
    )
    return profile, sources


async def _seed(
    session: AsyncSession, *, user_id: uuid.UUID, sources: dict[str, uuid.UUID]
) -> dict:
    """Two stories in two sources, each a page of its own before it is shared."""
    seeded: dict[str, dict[str, str]] = {}
    for index, (alias, external, blocks, age) in enumerate(STORIES):
        payload: dict[str, object] = {
            "body": [
                {"kind": "paragraph", "text": f"{alias} {block:02d} marker of the shared page"}
                for block in range(blocks)
            ],
            "summary": f"{alias} deck",
        }
        item, version = await seed_item(
            session,
            user_id=user_id,
            source_id=sources[alias],
            external_id=external,
            title=f"{alias} story {index}",
            url=f"https://example.invalid/{external}",
            published_at=NOW - timedelta(hours=age),
            payload=payload,
        )
        seeded[alias] = {"item_id": str(item), "version": str(version)}
    return seeded


#: The plan's keys that name the run rather than the plan. `material_sha256` is a hash over
#: the ids a compose invents; `order` is a rank inside the pool, whose own query orders by
#: item uuid (`EditionReadRepo.load_pool`), so it moves between two runs of the same paper.
_UNSTABLE = frozenset({"material_sha256", "order"})


def _names(seeded: dict) -> dict[str, str]:
    """The run's ids, named by the marker each one prints.

    A stated sheet's unit is `<item>#<kind>` — a suffix, not a bare id — so each kind needs its
    own name or the uuid in front of it survives into the fixture: the close row and the index
    sheet both print on a paper whose ids were invented by the run.
    """
    table: dict[str, str] = {}
    for alias, value in seeded.items():
        table[value["version"]] = f"version-{alias}"
        table[value["item_id"]] = f"item-{alias}"
        for kind in ("close", "index"):
            table[f"{value['version']}#{kind}"] = f"version-{alias}#{kind}"
    return table


def _named(value: Any, table: dict[str, str]) -> Any:
    """Every id in the structure, replaced by its name."""
    if isinstance(value, str):
        return table.get(value, value)
    if isinstance(value, list):
        return [_named(entry, table) for entry in value]
    if isinstance(value, dict):
        return {key: _named(entry, table) for key, entry in value.items()}
    return value


def _normalised(body: dict[str, Any], *, plan: dict[str, Any], seeded: dict) -> dict[str, Any]:
    """The API body with the run's randomness named by the marker each one prints.

    Every uuid and timestamp is replaced, so two runs of the same compose produce the same
    bytes. `_source` says what was replaced and which plan produced it.
    """
    table = _names(seeded)
    table.update(
        {
            cast("str", value): f"source-{alias}"
            for alias, value in _source_ids(body).items()
        }
    )
    dump = cast("dict[str, Any]", _named(body, table))
    dump["id"] = "edition-1"
    dump["profile_id"] = "profile-1"
    dump["composed_at"] = "2026-11-11T12:00:00+00:00"
    # The reader's own order: the pages it turns, top to bottom. Not the query's, which is
    # ordered by a uuid and would move between runs.
    dump["items"] = sorted(dump["items"], key=lambda row: (str(row["page"]), row["row"]))
    dump["_source"] = {
        "test": TEST_NAME,
        "plan_sha256": _plan_digest(plan, table),
        "composer_version": body["composer_version"],
        "normalised": (
            "every uuid is named by the marker it prints (version-/item-/source-<alias>); "
            "the edition id, profile id and composed_at are fixed strings; items are sorted "
            "by (page, row) and not by section uuid; the plan digest drops `material_sha256` "
            "and `params.order`, which name the run"
        ),
    }
    return dump


def _source_ids(body: dict[str, Any]) -> dict[str, str]:
    """The frozen snapshot's source ids, by the alias the snapshot keys them under."""
    return {
        alias: str(entry["source_id"])
        for alias, entry in cast("dict[str, dict[str, Any]]", body["frozen_sources"]).items()
    }


def _stabilised(value: Any, table: dict[str, str]) -> Any:
    """The plan as the reader meets it: ids named, and the keys that name the run dropped."""
    if isinstance(value, list):
        return [_stabilised(entry, table) for entry in value]
    if isinstance(value, dict):
        return {
            key: _stabilised(entry, table)
            for key, entry in value.items()
            if key not in _UNSTABLE
        }
    return table.get(value, value) if isinstance(value, str) else value


def _plan_digest(plan: dict[str, Any], table: dict[str, str]) -> str:
    """A digest of the plan's decisions, not of the run that produced it.

    Two runs of one paper plan the same sheets and produce different ids, and the pool's
    order is a uuid's, so the raw plan hashes differently every time. Drop those two facts
    and the digest names the plan: its pages, roles, items, ranges, counts and reasons.
    """
    stable = json.dumps(_stabilised(plan, table), sort_keys=True, default=str)
    return hashlib.sha256(stable.encode()).hexdigest()[:16]


def _text(block: Any) -> str:
    """The block's own words, if it is a block and it has any."""
    return str(block["text"]) if isinstance(block, dict) and block.get("text") else ""


def _printed(row: dict[str, Any]) -> list[str]:
    """The words the reader prints for one placement: its body, sliced by its range.

    `body` on the wire is the item's whole body (the reader slices it), so the dump carries
    both and the slice is what proves a range belongs to the story the row names
    (`partBlocks`, frontend/src/lib/layout/page.ts).
    """
    body = row["body"] or []
    start = row["block_start"]
    if start is None:
        return [text for text in map(_text, body) if text]
    end = row["block_end"]
    return [
        text
        for text in map(_text, body[start : None if end is None else end + 1])
        if text
    ]


async def test_the_reader_fixture_is_the_api_body(session: AsyncSession) -> None:
    """Compose, persist, reopen through the endpoint, and write what a reader receives."""
    from app.api.v1.editions import get_edition
    from app.core.auth.service import AuthenticatedUser
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user)
    seeded = await _seed(session, user_id=user, sources=sources)
    composed = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    # The two facts this fixture exists for, asserted on the plan that was really written.
    stored = (
        await session.execute(
            text("SELECT composer_plan FROM editions WHERE id = :e"), {"e": composed}
        )
    ).scalar_one()
    plan = cast("dict[str, Any]", stored)
    shared = next(page for page in plan["pages"] if len(page.get("regions") or ()) > 1)
    close = next(page for page in plan["pages"] if page.get("role") == "close")

    response = await get_edition(
        edition_id=composed,
        session=session,
        user=AuthenticatedUser(id=user, username="fixture", role="user"),
    )
    body = cast("dict[str, Any]", json.loads(bytes(response.body)))
    dump = _normalised(body, plan=plan, seeded=seeded)

    # 1 · the dump carries what the render half must draw: two placements on one page, and
    # a close page with its one row. Without these the file is not the fixture it claims.
    label = cast("str", shared["folio"]["label"])
    on_shared = [row for row in dump["items"] if row["page"] == label]
    assert len(on_shared) == 2, f"one page, two placements: {label}"
    assert {row["item_version_id"] for row in on_shared} == {
        "version-alpha",
        "version-beta",
    }, "each region's own item version, and not the page's for both"
    assert {row["source"] for row in on_shared} == {"alpha", "beta"}, (
        "each region's own source line, which the reader names from its matched_feed reason"
    )
    for row in on_shared:
        assert row["section_key"] == row["item_version_id"], "the row's own story, not the page's"
        assert row["block_start"] is not None and row["block_end"] is not None, (
            "a placement that prints a range states it"
        )
        # The boundary class, as the reader meets it: the reader slices the body by the
        # range, so the words that print are the words of the story the row names. The seeded
        # markers carry their source's alias, so a range resolved against the other story's
        # body is visible in the dump and not only in SQL.
        printed = _printed(row)
        assert printed, "the range resolves to text"
        assert all(row["source"] in text for text in printed), (
            f"{row['item_version_id']} prints text that is not its own: {printed[:1]}"
        )

    # The story that opens on the shared page is one unit of two parts: the sheet it opens
    # on, then the sheet it continues on, and neither claims the other's text.
    own, opener = on_shared[0], on_shared[1]
    assert own["continued_from_page"] is None
    after = [
        row
        for row in dump["items"]
        if row["item_version_id"] == opener["item_version_id"] and row["page"] != label
    ]
    assert after, "the story that opens on a shared page continues on a sheet of its own"
    assert opener["continues_on_page"] == after[0]["page"]
    assert after[0]["continued_from_page"] == label
    assert after[0]["part"] == opener["part"] + 1, "the continuation is numbered after the opening"
    assert opener["block_end"] < after[0]["block_start"], (
        "the opening's range stops before the continuation's: the text prints once"
    )

    # The close page: one row, on the last sheet, carrying no story text.
    end = [row for row in dump["items"] if row["page"] == close["folio"]["label"]]
    assert len(end) == 1 and str(end[0]["block_key"]).endswith("#close")
    assert end[0]["display"]["brief"]["headline"] == "This edition"
    assert _printed(end[0]) == [], "the edition's last page prints its counts, not a story"

    # 2 · the rest of the paper is the marker text, and nothing else: a fixture that carried
    # real prose would be a copy of someone's article inside the repo.
    every = [text for row in dump["items"] for text in map(_text, row["body"] or []) if text]
    assert every, "the fixture prints text, or it proves no range"
    assert all("marker" in text for text in every), "invented markers only, never an article"

    written = json.dumps(dump, indent="\t", sort_keys=True, ensure_ascii=False) + "\n"
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    if os.environ.get("DTT_WRITE_FIXTURE") == "1" or not FIXTURE.exists():
        FIXTURE.write_text(written, encoding="utf-8")
    # 4 · re-running must produce the same bytes: a difference is a change in what the
    # reader receives, and that is a test that should fail until someone reads the diff.
    stored = FIXTURE.read_text(encoding="utf-8")
    assert stored == written, (
        f"{FIXTURE.name} is not what this compose produces. Read the diff, then "
        "DTT_WRITE_FIXTURE=1 to accept it.\n"
        + "\n".join(
            line
            for line in difflib.unified_diff(
                stored.splitlines(), written.splitlines(), "fixture", "compose", lineterm="", n=1
            )
        )[:4000]
    )
