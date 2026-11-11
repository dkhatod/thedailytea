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
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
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
from app.services.layouts import validate_layout, without_legacy_feed_keys
from app.services.pin_refusals import PinUnsatisfied

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
USER = uuid.uuid4()
PROFILE = uuid.uuid4()
SOURCE = uuid.uuid4()


# --- the paper the engine reads ---------------------------------------------


def _block(text: str) -> dict[str, object]:
    return {"kind": "paragraph", "text": text}


def _candidate(
    index: int, *, paragraphs: int = 3, age_hours: int = 0, item_id: uuid.UUID | None = None
) -> PoolCandidate:
    version = uuid.uuid4()
    body: list[dict[str, object]] = [
        _block(f"paragraph {n} of story {index}") for n in range(paragraphs)
    ]
    return PoolCandidate(
        ref=ItemRef(
            item_id=item_id or uuid.uuid4(),
            item_version_id=version,
            canonical_url=f"https://example.invalid/{index}",
            published_at=NOW - timedelta(hours=age_hours),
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
            layout={
                "schema": 3,
                "name": "test",
                "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
            },
            schedule={"timezone": "UTC"},
            composer=composer,
        )
        self.pool = pool
        self.reads = 0
        self.seen_ids: frozenset[uuid.UUID] = frozenset()

    async def load_seen(
        self, *, profile_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[frozenset[uuid.UUID], frozenset[str]]:
        assert profile_id == PROFILE
        return self.seen_ids, frozenset()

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
    assert composed.page_count == len(set(labels))
    # The plan's closing page states no regions, and this reader draws a page from its
    # rows: the close page is one row, so the edition ends where the plan says it does.
    closing = [page for page in pages if page.get("role") == "close"]
    assert closing, "the plan states the sheet the edition ends on"
    assert cast("Any", closing[0])["folio"]["label"] in set(labels)
    assert closing[0].get("regions") in (None, [])
    drawn = [
        str(row["section_key"])
        for row in composed.item_rows
        if row["block_start"] == 0 or row["part"] == 1
    ]
    opened = [str(page["item"]) for page in pages if isinstance(page, Mapping)]
    assert set(drawn) <= set(opened), "no story prints that the plan does not state"



# --- the owner's pin, through the writing path (TASK-DK0326) -----------------


async def _pinned_edition(
    pool: list[PoolCandidate], layout_extra: Mapping[str, object]
) -> Mapping[str, object]:
    """Compose one paper whose stored setting is `layout_extra`, as a save would store it.

    The setting is not handed to the engine directly: it goes through `validate_layout` (what the
    save calls) and `without_legacy_feed_keys` (what `set_layout` stores), so the claim is about the
    **writing** path and not about a keyword a test knows how to pass.
    """
    engine = FakeEngine("intent", pool)
    written = {**engine.reads.profile.layout, **layout_extra}
    validate_layout(written)
    engine.reads.profile = replace(
        engine.reads.profile, layout=without_legacy_feed_keys(written)
    )

    composed = await compose_intent._compose(
        cast("compose_intent.Engine", engine), engine.reads.profile, now=NOW, trigger="manual"
    )
    plan = composed.composer_plan
    assert plan is not None
    return cast("Mapping[str, object]", plan)


async def test_a_saved_pin_leads_the_paper_and_the_same_setting_without_one_does_not() -> None:
    """Falsifier 2 through the setting: the pin decides, and its absence decides nothing.

    Both runs print the same stories and go through the same save path. Only the mapping
    differs — so a pin that always won, or a save that quietly dropped it, fails here.
    """
    # **The sizes are the fixture's, not the pin's (`5791e4dd`).** A pin resolves against the
    # sequence's items (`TASK-DK0347`), so the day must place all three stories for "the pin
    # decides" to be observable at all. It stopped placing them on 3/9/12 blocks: `pages_for` now
    # counts the day's blocks, not its items, so 24 blocks earn `ceil(24 / 8) = 3` sheets, the
    # index and the close are reserved out of that, and the plan gives the day one content sheet —
    # two of the three stories are placed nowhere. 20/40/10 blocks earn
    # `ceil(70 / 8) = 9`, so eight content sheets place all three. This fixture is about the pin.
    pool = [
        _candidate(0, paragraphs=20),
        _candidate(1, paragraphs=40),
        _candidate(2, paragraphs=10),
    ]
    long = str(pool[1].ref.item_version_id)

    # The setting's own `at` is ignored: the composer binds the pin to the edition this attempt
    # writes (`TASK-DK0334`). FakeEngine's header says edition 1 on 2026-11-11. The pin names the
    # story the sequence would **not** open on (a forty-paragraph story; the sequence opens on a
    # shorter one), so "the pin decides" is observable. The third candidate is what makes the day
    # place the pinned story at all: the sequence spends sheets on the close and the index, and a
    # story is placed only if the day has a sheet for it.
    with_pin = await _pinned_edition(
        pool, {"pin": {"lead": long, "at": "hand-written"}}
    )
    without = await _pinned_edition(pool, {})

    lead = cast("Mapping[str, object]", with_pin["lead"])
    assert lead["item"] == long, "the saved pin names the story that opens the paper"
    assert lead["reason"] == {
        "kind": "owner",
        "code": "pinned-by-owner",
        "params": {"what": "lead", "value": long, "at": "1@2026-11-11"},
    }
    plain = cast("Mapping[str, object]", without["lead"])
    # The paper is the sequence's now (`TASK-DK0357`), so the opening story is the sequence's
    # answer and not the most-paragraphs heuristic: a short lead can open a `briefs` page. What
    # this test is about is the *difference* the setting makes, and that still holds: the two runs
    # name different stories, and only the pinned run says `pinned-by-owner`.
    assert plain["item"] == str(pool[0].ref.item_version_id), "the sequence opens on the short one"
    assert cast("Mapping[str, object]", plain["reason"])["code"] == "sequence"


# --- a pin is a decision, not a fallback (TASK-DK0333) ----------------------


async def test_a_pin_the_paper_cannot_honour_writes_no_paper_and_is_not_a_fallback() -> None:
    """Falsifier 1 at the decision entry point: no legacy paper, no `fell-back`, both names.

    The pin is a request for THIS paper, so an engine that cannot honour it must not answer with
    the legacy composer's paper. `legacy` is counted, not merely typed: a fallback that happened
    and was recorded would still be a paper the reader did not ask for.

    **The boundary is a number this test states, not a size it keeps nudging (`5791e4dd`).**
    `pages_for` counts the day's blocks rather than its items, so a 6-block story beside this one
    leaves the edition 14 content sheets, and a sheet holds 42 blocks: **588 blocks print, 590 do
    not.** Both sides are asserted, so the refusal is a measured edge and not a fixture that
    happens to be too big. The fixture was 400 blocks and then 1200; 400 stopped refusing when the
    day could print it in 13 of its 15 sheets.
    """

    async def attempt(blocks: int) -> tuple[int, object, str]:
        """Compose a day whose second story is `blocks` long, pinned as must-print."""
        pool = [_candidate(0, paragraphs=6), _candidate(1, paragraphs=blocks)]
        engine = FakeEngine("intent", pool)
        pinned = str(pool[1].ref.item_version_id)
        draft = {
            **engine.reads.profile.layout,
            "pin": {"must_print": [pinned], "at": "edition-1"},
        }
        fell_back = 0

        async def legacy() -> Composed:
            nonlocal fell_back
            fell_back += 1
            return await _legacy_plan()

        try:
            composed = await compose_intent.decide(
                cast("compose_intent.Engine", engine),
                profile_id=PROFILE,
                now=NOW,
                trigger="manual",
                layout=draft,
                legacy=legacy,
            )
        except PinUnsatisfied as refused:
            return fell_back, refused, pinned
        return fell_back, composed, pinned

    # The sheet below the edge: the day pays for the story, so the pin is honoured and no
    # fallback ran. Without this half, a refusal that fires on every input would pass.
    fell_back, composed, pinned = await attempt(588)
    assert fell_back == 0
    assert composed is not None, "a day that can print the pinned story prints it"
    paper = cast("Mapping[str, object]", cast("Composed", composed).composer_plan)
    printed = {str(page["item"]) for page in cast("list[dict]", paper["pages"])}
    assert len(printed) == 2, f"both stories print below the edge: {printed}"
    assert pinned in printed, "the pinned story is one of them, and it is the long one"

    # The sheet above it: refused by name, with the placement the day could not make.
    fell_back, refused, pinned = await attempt(590)
    assert fell_back == 0, "the legacy composer never ran: an unsatisfied pin is not a failure"
    assert isinstance(refused, PinUnsatisfied)
    assert not isinstance(refused, IntentRefused), "the two refusals are different types"
    assert refused.http_status == 409
    assert refused.pin == {"what": "must-print", "value": pinned, "at": "1@2026-11-11"}
    assert refused.story["title"] == "Story 1", "the story, by the name a reader knows"
    assert refused.story["source"] == "alpha"
    assert "Story 1" in str(refused), "and the refusal reads as a sentence"
    assert "does not fit whole" in str(refused), (
        "and says the day had no sheet for it, which is the boundary above"
    )


async def test_an_engine_failure_still_falls_back_and_records_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Falsifier 3, the other direction: rung 2 is unchanged. A broken engine is not a pin."""

    def explode(*_: object, **__: object) -> object:
        raise RuntimeError("the plan build broke")

    monkeypatch.setattr(compose_intent, "build_intent", explode)
    engine = FakeEngine("intent", [_candidate(0, paragraphs=6)])
    composed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )

    assert composed is not None, "an engine failure is answered with the legacy paper"
    last = cast("dict[str, Any]", composed.composer_reasons[-1])
    assert last["code"] == "fell-back"
    assert cast("dict[str, Any]", last["params"])["reason"] == "plan-failed"


async def test_the_two_refusal_types_are_disjoint() -> None:
    """The type is the contract. A subclass would be caught by `except IntentRefused` again."""
    assert not issubclass(PinUnsatisfied, IntentRefused)
    assert not issubclass(IntentRefused, PinUnsatisfied)

async def test_a_paper_does_not_print_what_it_already_printed_or_a_stale_story() -> None:
    """Two directions: the seen story is absent, and an unseen sibling prints."""
    already = uuid.uuid4()
    seen = _candidate(1, item_id=already)
    stale = _candidate(2, age_hours=72)
    fresh = _candidate(3, age_hours=2)
    engine = FakeEngine("intent", [seen, stale, fresh])
    engine.reads.seen_ids = frozenset({already})
    composed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    assert composed is not None
    printed = {row["item_version_id"] for row in composed.item_rows}
    assert seen.ref.item_version_id not in printed, "a seen story does not print again"
    assert stale.ref.item_version_id not in printed, "a story outside the window is not today's"
    assert fresh.ref.item_version_id in printed, "an unseen sibling still prints"
    assert composed.seen_cuts == 1
    assert composed.window_cuts == 1


async def test_the_preview_asks_the_same_engine_the_paper_composes_with() -> None:
    """A preview is not a second opinion about the paper (ADR-0082 §5).

    `POST /profiles/{id}/editions/preview` calls the same `decide()` a compose
    calls, with the draft layout. Same engine, same material, same page order —
    so a reader who just flipped the flag sees the paper they will get.
    """
    pool = [_candidate(index, paragraphs=6) for index in range(3)]
    engine = FakeEngine("intent", pool)
    draft = {
        "schema": 3,
        "name": "test",
        "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
    }
    composed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    previewed = await compose_intent.decide(
        cast("compose_intent.Engine", engine),
        profile_id=PROFILE,
        now=NOW,
        trigger="preview",
        layout=draft,
        legacy=_legacy_plan,
    )
    assert composed is not None and previewed is not None
    assert previewed.page_count == composed.page_count
    assert [row["section_key"] for row in previewed.item_rows] == [
        row["section_key"] for row in composed.item_rows
    ], "the reader's preview prints the stories in the order the paper will"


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
