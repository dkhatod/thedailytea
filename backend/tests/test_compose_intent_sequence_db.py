"""The paper the worker writes is the paper the slice builds (TASK-DK0344).

`compose_intent` passed no sequence to `build_intent`, so the engine printed one story per
edition: no index sheet, no movement, no second placement on a page, no briefs page. Everything
the paper gained since ADR-0087 needed a sequence, and the production path supplied none.

The falsifier here is an **equivalence, field by field**: for the same material, shape and
stance, the plan the worker writes (read back out of `editions.composer_plan`) and the plan the
slice's own call chain builds must agree — page count, the items printed on each page, the held
records, the index sheet, the movements and the priced refusals. A page count that matches while
the movements differ is a different paper, so this compares everything and names the paths that
differ.

The comparison is not by construction: this file re-reads the pool, re-derives the material with
the same input helper, and plans the sequence with the slice's documented call
(`plan_shapes`, one shape). A change to how the worker plans — a stance it hard-codes, a page
allowance it invents, a second call to `build_intent` — makes the two plans diverge here.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose_intent import SHAPE
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
LAYOUT: dict[str, Any] = {
    "schema": 3,
    "name": "The Equivalence Paper",
    "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
}
#: A day with a long read, two middling stories and two short ones: enough for a front, a turn,
#: an index sheet and a close. `(alias, external, paragraphs)`.
DAY: tuple[tuple[str, str, int], ...] = (
    ("alpha", "long-read", 60),
    ("alpha", "report", 14),
    ("beta", "feature", 18),
    ("beta", "note", 3),
    ("alpha", "reply", 2),
)


async def _day(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[uuid.UUID, int]:
    """A profile that composes with the intent engine, and the day it reads."""
    profile = await seed_profile(session, user_id=user_id, layout=LAYOUT)
    sources: dict[str, uuid.UUID] = {}
    for alias in {row[0] for row in DAY}:
        source = await seed_source(session, user_id=user_id, alias=alias, tags=())
        await link_source(
            session, user_id=user_id, profile_id=profile, source_id=source, alias=alias
        )
        sources[alias] = source
    for alias, external, paragraphs in DAY:
        await seed_item(
            session,
            user_id=user_id,
            source_id=sources[alias],
            external_id=external,
            title=f"The {external} story",
            url=f"https://example.invalid/{external}",
            published_at=NOW,
            payload={
                "body": [
                    {
                        "kind": "paragraph",
                        "text": f"{external} paragraph {block}: enough words to be a real "
                        "paragraph of prose on a printed page, long enough to wrap a line or "
                        "three of the measure the engine sets.",
                    }
                    for block in range(paragraphs)
                ]
            },
        )
    await session.execute(
        text("UPDATE profiles SET composer = 'intent' WHERE id = :p"), {"p": profile}
    )
    return profile, len(DAY)


def _flat(value: Any, path: str = "") -> dict[str, Any]:
    """Every leaf of a plan, keyed by its path: what "field by field" has to mean."""
    if isinstance(value, dict):
        found: dict[str, Any] = {}
        for key, entry in value.items():
            found.update(_flat(entry, f"{path}.{key}"))
        return found
    if isinstance(value, list):
        found = {}
        for index, entry in enumerate(value):
            found.update(_flat(entry, f"{path}[{index}]"))
        return found
    return {path: value}


def _differences(stored: dict[str, Any], rebuilt: dict[str, Any]) -> list[str]:
    """The paths where the written plan and the slice's plan disagree, with both values."""
    left, right = _flat(stored), _flat(rebuilt)
    return [
        f"{path}: written {left.get(path)!r}, rebuilt {right.get(path)!r}"
        for path in sorted(set(left) | set(right))
        if left.get(path) != right.get(path)
    ]


async def test_the_plan_the_worker_writes_is_the_plan_the_slice_builds(
    session: AsyncSession,
) -> None:
    """The equivalence the brief asks for, on a stored edition: no field is exempt."""
    from app.api.v1.editions import get_edition
    from app.composition.intent import build_intent, surface_plan
    from app.composition.intent.voice import plan_shapes
    from app.core.auth.service import AuthenticatedUser
    from app.repositories.editions import EditionReadRepo
    from app.services import plan_material
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, stories = await _day(session, user_id=user)
    composed = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    row = (
        await session.execute(
            text("SELECT composer_plan, composer_version FROM editions WHERE id = :e"),
            {"e": composed},
        )
    ).mappings().one()
    stored = cast("dict[str, Any]", row["composer_plan"])
    assert row["composer_version"].startswith("intent/"), "the paper under test is the engine's"

    # The slice's own chain, over the material this paper was cut from.
    pool = await EditionReadRepo(session).load_pool(
        profile_id=profile,
        user_id=user,
        source_ids=list(
            (
                await session.execute(
                    text("SELECT source_id FROM profile_sources WHERE profile_id = :p"),
                    {"p": profile},
                )
            ).scalars()
        ),
        now=NOW,
    )
    reads = await EditionReadRepo(session).read_profile(profile)
    supply, _, _ = plan_material.material(reads, pool.candidates)
    sequence = plan_shapes(supply, (SHAPE,))[SHAPE]
    rebuilt = surface_plan(
        build_intent(supply, shape=SHAPE, sequence=sequence), shape=SHAPE
    )
    assert rebuilt["label"] == stored["label"]

    # Field by field, with the paths named. A count that agrees while the movements differ is a
    # different paper, so this does not stop at the page count.
    differences = _differences(stored, rebuilt)
    assert not differences, (
        f"{len(differences)} field(s) the worker and the slice disagree on:\n  "
        + "\n  ".join(differences[:20])
    )

    # The facts the equivalence is made of, named so the report can cite them.
    pages = cast("list[dict[str, Any]]", stored["pages"])
    print(
        "plan: pages", len(pages),
        "roles", [page.get("role") for page in pages],
        "movements", [page.get("movement") for page in pages],
        "held", len(stored["held"]),
        "index", [page.get("index") for page in pages if page.get("index")],
        "stories", stories,
    )
    assert len(pages) > 1, "a sequence plans more than one sheet"
    assert any(page.get("role") == "index" for page in pages), "the index sheet is planned"

    # Falsifier: `plan_index_rows` is now non-null on the worker's own edition.
    answer = json.loads(
        bytes(
            (
                await get_edition(
                    edition_id=composed,
                    session=session,
                    user=AuthenticatedUser(id=user, username="sequence", role="user"),
                )
            ).body
        )
    )
    index_page = next(page for page in pages if page.get("role") == "index")
    assert answer["plan_index_rows"] == index_page["index"]["rows"]
    assert answer["plan_index_rows"] is not None, "the caveat this task closes"
