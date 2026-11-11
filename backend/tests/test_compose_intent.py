"""The composer flag: one paper through the intent engine (TASK-DK0323, ADR-0082).

Five falsifiers, and the reason each is written the way it is:

1. **Flag off is inert** — the flag's *read* is proved here (a paper that never
   set it hands the decision back, and the legacy composer's own tests hold the
   legacy output). The byte-identical layout digest is a database compose and
   lives in `test_compose_intent_db.py` (marked `slow`).
2. **Flag on composes the new way** — the version names the intent engine, the
   plan is stored beside the layout, and the edition's rows state the plan's
   pages and its reading order. The browser probe is run by hand against the
   emitted edition (`harness-local/probe/`), because a browser is not a unit
   test; this file proves the rows the browser draws.
3. **The fallback, injected twice** — the plan build raises, and the plan build
   returns a plan that fails its audit. Both editions still write, both
   versions name the legacy engine, and both editions record `composer` /
   `fell-back` with the reason. The injection is also asserted to *reach* the
   engine (a test that cannot fail proves nothing), and the mutation check
   (delete the fallback, watch this file go red) is recorded in the task.
4. **One authority** — `composer_version` is checked against the artifact on the
   row, in both directions, by the writer.
5. **Two profiles, one run** — two papers compose in one test with different
   flags and no cross-talk in the settings read.

No database: the engine reads through a fake repository, so every claim here is
about *decisions*. The rows-to-database path is the slow file's job.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Mapping
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from app.composition.layout import PageGeometry
from app.composition.pipeline import ItemRef
from app.composition.typography import TypeSpec
from app.repositories.editions import PoolCandidate, Profile
from app.services import compose_intent
from app.services.compose import COMPOSER_VERSION, Composed
from app.services.compose_intent import IntentRefused
from app.services.composer_record import (
    ComposerBindingError,
    check_binding,
    intent_version,
)

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
USER = uuid.uuid4()
PROFILE = uuid.uuid4()
SOURCE = uuid.uuid4()


# --- the paper the engine reads ---------------------------------------------


def _block(text: str) -> dict[str, object]:
    return {"kind": "paragraph", "text": text}


def _candidate(index: int, *, paragraphs: int = 3) -> PoolCandidate:
    version = uuid.uuid4()
    body: list[dict[str, object]] = [
        _block(f"paragraph {n} of story {index}") for n in range(paragraphs)
    ]
    return PoolCandidate(
        ref=ItemRef(
            item_id=uuid.uuid4(),
            item_version_id=version,
            canonical_url=f"https://example.invalid/{index}",
            published_at=NOW,
            first_seen_at=NOW,
            source_alias="alpha",
            kind="article",
        ),
        source_id=SOURCE,
        title=f"Story {index}",
        url=f"https://example.invalid/{index}",
        payload={"body": body, "author": "A. Writer", "summary": "A day's story."},
    )


class FakeReads:
    """The compose reads, answered from memory. One profile, one pool."""

    def __init__(self, composer: str, pool: list[PoolCandidate]) -> None:
        self.profile = Profile(
            id=PROFILE,
            user_id=USER,
            name="The Test Paper",
            layout={"schema": 3, "name": "test", "sections": []},
            schedule={"timezone": "UTC"},
            composer=composer,
        )
        self.pool = pool
        self.reads = 0

    async def read_profile(self, profile_id: uuid.UUID) -> Profile:
        assert profile_id == PROFILE
        self.reads += 1
        return self.profile

    async def load_sources(self, *, profile_id: uuid.UUID, user_id: uuid.UUID) -> list[Any]:
        from app.repositories.editions import Source

        return [Source(source_id=SOURCE, name="Alpha", alias="alpha", priority=3, tags=())]

    async def load_pool(self, **_: object) -> Any:
        from app.repositories.editions import PoolRead

        return PoolRead(candidates=self.pool, refused=[], refused_counts={})


class FakeEngine:
    """Only the two things the intent engine reads: the reads and the header."""

    def __init__(self, composer: str, pool: list[PoolCandidate] | None = None) -> None:
        self.reads = FakeReads(composer, pool if pool is not None else [_candidate(0)])
        self.headers = 0

    async def header(self, **_: object) -> tuple[int, Any, dict[str, dict[str, object]]]:
        self.headers += 1
        return 1, NOW.date(), {}


def _legacy(**extra: Any) -> Composed:
    """A decided edition as the legacy engine would hand it over."""
    return Composed(
        edition_id=uuid.uuid4(),
        profile_id=PROFILE,
        user_id=USER,
        number=1,
        local_date=NOW.date(),
        composed_at=NOW,
        trigger="manual",
        frozen_layout={"schema": 3, "name": "test", "sections": []},
        frozen_sources={},
        composer_version=COMPOSER_VERSION,
        item_rows=[],
        cut_rows=[],
        seen_rows=[],
        window_cuts=0,
        seen_cuts=0,
        page_count=1,
        ceiling_cuts=0,
        geometry=PageGeometry().to_json(),
        type_spec=TypeSpec().to_json(),
        **extra,
    )


async def _legacy_plan() -> Composed:
    return _legacy()


# --- 1. a paper that never set the flag has no opinion ----------------------


async def test_a_paper_that_never_set_the_flag_hands_the_decision_back() -> None:
    engine = FakeEngine("legacy")
    assert (
        await compose_intent.decide(
            cast("compose_intent.Engine", engine),
            profile_id=PROFILE,
            now=NOW,
            trigger="manual",
            legacy=_legacy_plan,
        )
        is None
    )
    assert engine.headers == 0, "the legacy paper is not read by the new engine"


# --- 2. the flag on composes the new way ------------------------------------


async def test_the_flag_on_composes_through_the_intent_engine() -> None:
    pool = [_candidate(index, paragraphs=6) for index in range(4)]
    engine = FakeEngine("intent", pool)
    composed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    assert composed is not None
    plan = composed.composer_plan
    assert plan is not None, "the plan is stored beside the layout"
    assert composed.composer_version == intent_version(plan)
    assert composed.composer_version.startswith("intent/")
    pages = cast("list[dict[str, object]]", plan["pages"])
    assert pages
    # The edition draws the plan's pages, and the reading order is the plan's.
    labels = [str(row["page"]) for row in composed.item_rows]
    assert labels == sorted(labels, key=lambda label: (label[0], int(label[1:])))
    assert composed.page_count == len(set(labels)) == 4
    # The plan's closing page states no regions, and this reader draws a page
    # from its rows. The difference is recorded, not dropped.
    assert pages[-1].get("regions") in (None, [])
    assert composed.composer_reasons == (
        {"kind": "composer", "code": "pages-without-rows", "params": {"plan": 5, "drawn": 4}},
    )
    drawn = [
        str(row["section_key"])
        for row in composed.item_rows
        if row["block_start"] == 0 or row["part"] == 1
    ]
    opened = [str(page["item"]) for page in pages if isinstance(page, Mapping)]
    assert set(drawn) <= set(opened), "no story prints that the plan does not state"


# --- 3. the fallback, injected twice ---------------------------------------


async def test_a_plan_that_raises_falls_back_and_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def explode(*_: object, **__: object) -> Any:
        raise RuntimeError("the planner is broken")

    monkeypatch.setattr(compose_intent, "build_intent", explode)
    engine = FakeEngine("intent")
    with pytest.raises(IntentRefused) as refused:
        await compose_intent._compose(
            cast("compose_intent.Engine", engine), engine.reads.profile, now=NOW, trigger="manual"
        )
    assert refused.value.code == "plan-failed", "the injection reaches the engine"

    composed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    assert composed is not None, "the edition still writes"
    assert composed.composer_version == COMPOSER_VERSION, "the legacy engine printed it"
    assert composed.composer_plan is None
    assert composed.composer_reasons == (
        {
            "kind": "composer",
            "code": "fell-back",
            "params": {"engine": "intent", "reason": "plan-failed", "error": "RuntimeError"},
        },
    )


async def test_a_plan_that_fails_its_audit_falls_back_and_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Finding:
        code = "range.out-of-source"

    monkeypatch.setattr(compose_intent, "check_contract", lambda *_, **__: [Finding()])
    engine = FakeEngine("intent")
    with pytest.raises(IntentRefused) as refused:
        await compose_intent._compose(
            cast("compose_intent.Engine", engine), engine.reads.profile, now=NOW, trigger="manual"
        )
    assert refused.value.code == "contract-refused"

    composed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    assert composed is not None
    assert composed.composer_version == COMPOSER_VERSION
    assert composed.composer_reasons[0]["code"] == "fell-back"
    assert composed.composer_reasons[0]["params"] == {
        "engine": "intent",
        "reason": "contract-refused",
        "findings": ["range.out-of-source"],
        "count": 1,
    }, "the reason names what failed, so the record can be judged over days"


async def test_a_failure_in_the_fallback_is_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The fallback is a decision, not a `try` that hides every failure.

    Delete the fallback in `decide` and the two tests above go red; break the
    refusal and this one does. A rescue that cannot fail is not a rescue.
    """

    def explode(*_: object, **__: object) -> Any:
        raise RuntimeError("the planner is broken")

    async def broken_legacy() -> Composed:
        raise RuntimeError("legacy is broken too")

    monkeypatch.setattr(compose_intent, "build_intent", explode)
    engine = FakeEngine("intent")
    with pytest.raises(RuntimeError, match="legacy is broken too"):
        await compose_intent.decide(
            cast("compose_intent.Engine", engine),
            profile_id=PROFILE,
            now=NOW,
            trigger="manual",
            legacy=broken_legacy,
        )


# --- 4. one authority over `composer_version` ------------------------------


def test_a_version_must_name_the_artifact_that_is_stored() -> None:
    plan: Mapping[str, object] = {"schema": 1, "pages": []}
    check_binding(intent_version(plan), plan)  # the pair agrees
    check_binding(COMPOSER_VERSION, None)  # and so does the legacy pair
    with pytest.raises(ComposerBindingError):
        check_binding(intent_version(plan), None)
    with pytest.raises(ComposerBindingError):
        check_binding(COMPOSER_VERSION, plan)


def test_the_version_is_derived_from_the_stored_plan() -> None:
    assert intent_version({"schema": 1}) == "intent/1"
    assert intent_version({"schema": 2}) == "intent/2"
    assert intent_version({}) == "intent/0", "an unstated schema is stated, not dropped"


# --- 5. two profiles, one run ----------------------------------------------


async def test_two_papers_compose_in_one_run_without_cross_talk() -> None:
    intent_engine = FakeEngine("intent")
    legacy_engine = FakeEngine("legacy")
    composed_intent = await compose_intent.decide(
        cast("compose_intent.Engine", intent_engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    composed_legacy = await compose_intent.decide(
        cast("compose_intent.Engine", legacy_engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    assert composed_intent is not None
    assert composed_intent.composer_version.startswith("intent/")
    assert composed_legacy is None, "the legacy paper composes with the legacy engine"
    assert intent_engine.reads.reads == 1 and legacy_engine.reads.reads == 1


# --- the adapter, on its own ------------------------------------------------


def test_a_story_printed_in_parts_names_the_range_it_prints() -> None:
    """A split story prints its own blocks once, or the edition is refused."""
    blocks = [{"block": 0}, {"block": 1}]
    origins = {"story": [7, 9]}
    assert compose_intent._range("story", blocks, origins, parts=2, length=12) == (7, 9)
    assert compose_intent._range("story", blocks, origins, parts=1, length=12) == (0, 11)
    with pytest.raises(IntentRefused):
        compose_intent._range("story", [{"block": 40}], origins, parts=2, length=12)


@pytest.fixture()
async def _pool() -> AsyncIterator[list[PoolCandidate]]:
    yield [_candidate(0)]
