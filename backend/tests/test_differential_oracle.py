"""The differential oracle for the Postgres-slice migration (branch
``feat/postgres-slices-a-f``, slices A-F over ``main`` @ db5085eb).

DUALITY MAP — what "old" and "new" concretely are on this branch
------------------------------------------------------------------
Cutover already happened in the tree: there is no feature flag and no pair of
repository classes to import side by side (``backend/app/repositories/base.py``
is the one user-scoped Pg layer; ``app/config.py`` takes a ``PostgresDsn``).
The duality is therefore historical, file-to-file against ``main``:

- OLD publication writer (main): ``repositories/editions.py:
  EditionWriteRepo.insert_edition`` followed by post-insert UPDATEs
  (``set_cut_counts``, ``set_layout``); ``services/compose.py:
  ComposeService.compose`` took no publication identity.
- NEW publication writer (HEAD, slice C): ``services/edition_writer.py:
  write_edition`` — one INSERT carrying counters/geometry/type_spec, plus
  ``EditionWriteRepo.find_publication`` / ``record_publication`` (stable
  request key) and ``record_qualifications`` (slice B3 evidence, same txn).
- OLD pool ingest (main): ``repositories/pool.py: PoolRepository.
  insert_version`` with no delivery fence. NEW (slice B): ``lock_items``,
  ``head_revisions``, ``attempt_is_current`` beside it.
- Readers changed in place: ``EditionReadRepo.load_pool`` (slice F:
  read a body once, version-gated facts) keeps its signature.
- The two compose engines coexisted before and after: OLD editorial path =
  legacy layout engine (``ComposeService.plan`` non-curated branch ->
  ``services/selection.select_sections`` -> ``composition.layout.solve``);
  NEW editorial path = curated engine (``ComposeService._curated`` ->
  ``services/curated_compose.CuratedComposeService.run`` ->
  ``compose_plans``). Both hand a ``Composed`` to the same writer.

Because the old code is no longer importable, the residual oracle asserts the
invariant every slice had to preserve, at the consumer surface both engines
share: **the edition the engine decided in memory is the edition Postgres
materialized** — planned ``Composed`` rows vs stored rows read back after
``persist()``, for a legacy paper and for a curated paper on identical seeded
inputs and the same clock. A slice that drops, renumbers or re-reasons a
placement on the way into Pg fails here even if every unit test passes.

SEMANTIC EQUIVALENCE KEY (what equality means, and what it deliberately omits)
------------------------------------------------------------------------------
Compared, as sets (row order in a table is unspecified; ``position`` is the
order the reader sees, so position is *inside* the key):

- placements: one tuple per printed row — essential: ``(item_version_id,
  section_key, position, page, row, col, col_span, row_span, block_key,
  role, part, parts, block_start, block_end, continues_on_page,
  continued_from_page, lines, reasons)``; curated item rows carry no page
  columns by design (ADR-0089 §5), so curated placement is compared from the
  page plans instead: per frame, per page ``(frame_id, n, role, section,
  item_ids in first-appearance document order, feats)``, plus item rows as
  ``(item_version_id, section_key, position, reasons)``.
- cuts: ``(item_version_id, section_key, reasons)`` where a reason is the
  structured ``{kind, code, params}`` triple, canonicalized. No prose compare.
- seen rows (essential): ``(item_id, first_edition_id)``.
- counts/header: edition ``number``, ``local_date``, ``trigger``,
  ``composer_version``, ``page_count``, ``cut_window_count`` vs planned
  ``window_cuts``, ``cut_seen_count`` vs planned ``seen_cuts``, and row counts.
- left-out (curated): ``composer_plan["left_out"]`` canonicalized.

Explicitly NOT compared (legitimately unspecified or measured rendering, not
the decision): table row order; ``display`` bodies (``edition_rows.item_row``
measured text the renderer draws — its own tests cover it); full JSONB
documents (``frozen_layout``/``geometry``/``type_spec``/critic badness floats)
— for geometry/type_spec only the top-level key shape is asserted, because
Pg ``jsonb`` numeric normalization (``1`` vs ``1.0``) is not decision
evidence. Numbers that are integral floats canonicalize to int on both sides.

CORPUS SAMPLE (step 3, pure)
----------------------------
``tests/curated_fixture`` days (contract documents: facts + editorial plans)
run through the pure ``compose_plans`` and diffed against the stored-record
derivations (``stored_plans`` placements vs ``curated_record.item_rows``).
Seeding that same corpus day through Pg is *not* cheap, precisely: fixture
facts are ``ItemFacts`` contract docs with mockup ids, while the Pg path
rebuilds facts from ``item_versions`` payloads through plugin adapters
(``CuratedComposeService.facts``) and derives its own editorial plan from
desks/history (``editorial_set``) — reproducing identical facts *and* an
identical editorial plan through Pg seeding is a faithful-seeding project,
not a fixture tweak. The pure differential below covers the corpus day
through the only path that reads those documents today.

Run only this file (``uv run pytest backend/tests/test_differential_oracle.py``);
the two Pg tests are ``slow`` and skip without ``TEST_DATABASE_URL`` (a skip
is reported as such, never as a pass).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.facts import ItemFacts
from app.curated.editor import GROUP_ORDER, RUNDOWN_GROUPS
from app.curated.styles import load_style
from app.repositories.page_plans import EditionPagePlanRepo
from app.services.compose import Composed, ComposeService
from app.services.curated_compose import (
    CURATED,
    compose_plans,
    composer_plan,
    item_rows,
    stored_plans,
)
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.support import make_user

# --- Canonicalization --------------------------------------------------------


def _canon(value: object) -> object:
    """One canonical form for planned-vs-stored comparison (see module key)."""
    if isinstance(value, Mapping):
        return tuple(sorted((str(k), _canon(v)) for k, v in value.items()))
    if isinstance(value, (list, tuple)):
        return tuple(_canon(v) for v in value)
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else value
    if isinstance(value, Decimal):
        return int(value) if value == int(value) else float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _reasons_key(reasons: object) -> frozenset[tuple[str, str, str]]:
    """Structured reasons as ``(kind, code, canonical-params)`` triples."""
    if not isinstance(reasons, Sequence) or isinstance(reasons, (str, bytes)):
        return frozenset()
    out: set[tuple[str, str, str]] = set()
    for reason in reasons:
        if isinstance(reason, Mapping):
            out.add(
                (
                    str(reason.get("kind", "")),
                    str(reason.get("code", "")),
                    repr(_canon(reason.get("params"))),
                )
            )
    return frozenset(out)


def _assert_same(part: str, planned: object, stored: object) -> None:
    """Fail naming the differing field, quoting both sides' symmetric diff."""
    if planned == stored:
        return
    detail = ""
    if isinstance(planned, (set, frozenset)) and isinstance(stored, (set, frozenset)):
        only_planned = sorted(repr(one) for one in planned - stored)
        only_stored = sorted(repr(one) for one in stored - planned)
        detail = f"\nplanned-only: {only_planned}\nstored-only: {only_stored}"
    raise AssertionError(
        f"{part} diverged between the planned edition and the Pg-materialized edition:"
        f"{detail}\nplanned={planned!r}\nstored={stored!r}"
    )


async def _rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(record) for record in result.mappings().all()]


# --- Essential (legacy engine) ------------------------------------------------

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)

_PLACEMENT_FIELDS = (
    "section_key",
    "position",
    "item_version_id",
    "page",
    "row",
    "col",
    "col_span",
    "row_span",
    "block_key",
    "role",
    "part",
    "parts",
    "block_start",
    "block_end",
    "continues_on_page",
    "continued_from_page",
    "lines",
)


def _essential_placements(rows: Sequence[Mapping[str, object]]) -> frozenset[tuple]:
    return frozenset(
        (*(_canon(row.get(field)) for field in _PLACEMENT_FIELDS), _reasons_key(row.get("reasons")))
        for row in rows
    )


def _cut_key(rows: Sequence[Mapping[str, object]]) -> frozenset[tuple]:
    return frozenset(
        (
            str(row.get("item_version_id")),
            str(row.get("section_key")),
            _reasons_key(row.get("reasons")),
        )
        for row in rows
    )


async def _essential_paper(
    session: AsyncSession, user: uuid.UUID
) -> tuple[uuid.UUID, dict[str, tuple[uuid.UUID, uuid.UUID]]]:
    """One synthetic paper: alpha+beta sources, five items, one clock.

    ``dup`` shares a1's URL (duplicate-of cut rows); ``old`` is outside the
    24h window — selection counts it (``window_cuts``) but materializes no
    cut row for it, so the oracle's header-count comparison covers it. The
    non-vacuity guards in the test fail if the paper printed nothing or cut
    nothing (an equal pair of empty keys proves nothing).
    """
    profile = await seed_profile(session, user_id=user)
    seeded: dict[str, tuple[uuid.UUID, uuid.UUID]] = {}
    sources: dict[str, uuid.UUID] = {}
    for alias in ("alpha", "beta"):
        sources[alias] = await seed_source(session, user_id=user, alias=alias)
        await link_source(
            session, user_id=user, profile_id=profile, source_id=sources[alias], alias=alias
        )
    specs = [
        ("a1", "alpha", "Alpha lead rises", "https://a.example/1", 1),
        ("a2", "alpha", "Alpha second report", "https://a.example/2", 2),
        ("b1", "beta", "Beta third story", "https://b.example/1", 3),
        ("dup", "alpha", "Alpha lead rises again", "https://a.example/1", 4),
        ("old", "alpha", "Alpha old bulletin", "https://a.example/old", 30),
    ]
    for slug, alias, title, url, hours_ago in specs:
        published = NOW - timedelta(hours=hours_ago)
        seeded[slug] = await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=slug,
            title=title,
            url=url,
            published_at=published,
            created_at=published,
        )
    return profile, seeded


async def _stored_essential(
    session: AsyncSession, edition_id: uuid.UUID, profile_id: uuid.UUID
) -> dict[str, object]:
    [edition] = await _rows(
        session,
        "SELECT number, local_date, trigger, composer_version, page_count,"
        " cut_window_count, cut_seen_count, geometry, type_spec, status"
        " FROM editions WHERE id = :id",
        id=edition_id,
    )
    items = await _rows(
        session,
        "SELECT section_key, position, item_version_id, page, row, col, col_span,"
        " row_span, block_key, role, part, parts, block_start, block_end,"
        " continues_on_page, continued_from_page, lines, reasons"
        " FROM edition_items WHERE edition_id = :id",
        id=edition_id,
    )
    cuts = await _rows(
        session,
        "SELECT section_key, item_version_id, reasons FROM edition_cuts"
        " WHERE edition_id = :id",
        id=edition_id,
    )
    # Only the seen rows THIS edition wrote (first_edition_id = it): the
    # table is a cumulative per-paper watermark, planned.seen_rows is not.
    seen = await _rows(
        session,
        "SELECT item_id, first_edition_id FROM profile_item_seen"
        " WHERE profile_id = :p AND first_edition_id = :id",
        p=profile_id,
        id=edition_id,
    )
    return {"edition": edition, "items": items, "cuts": cuts, "seen": seen}


def _assert_essential_matches(planned: Composed, stored: dict[str, object]) -> None:
    """The semantic key, part by part, so a failure names its field."""
    edition = stored["edition"]
    assert isinstance(edition, dict)
    _assert_same(
        "header",
        (
            planned.number,
            planned.local_date.isoformat(),
            planned.trigger,
            planned.composer_version,
            planned.page_count,
            planned.window_cuts,
            planned.seen_cuts,
        ),
        (
            edition["number"],
            edition["local_date"].isoformat(),
            edition["trigger"],
            edition["composer_version"],
            edition["page_count"],
            edition["cut_window_count"],
            edition["cut_seen_count"],
        ),
    )
    assert edition["status"] == "ready"
    # Shape only for JSONB geometry/type_spec (numeric normalization excluded).
    for part, column in (("geometry", "geometry"), ("type_spec", "type_spec")):
        planned_doc = getattr(planned, part)
        stored_doc = edition[column]
        assert isinstance(stored_doc, Mapping), f"stored {part} must be a JSONB object"
        _assert_same(f"{part} top-level keys", set(planned_doc), set(stored_doc))
    _assert_same(
        "placements (page/look/order/reasons per item)",
        _essential_placements(planned.item_rows),
        _essential_placements(stored["items"]),  # type: ignore[arg-type]
    )
    _assert_same(
        "cuts (structured reasons per left-out item)",
        _cut_key(planned.cut_rows),
        _cut_key(stored["cuts"]),  # type: ignore[arg-type]
    )
    _assert_same(
        "seen rows",
        frozenset(
            (str(row["item_id"]), str(row["first_edition_id"])) for row in planned.seen_rows
        ),
        frozenset(
            (str(row["item_id"]), str(row["first_edition_id"]))
            for row in stored["seen"]  # type: ignore[union-attr]
        ),
    )
    _assert_same(
        "counts",
        (len(planned.item_rows), len(planned.cut_rows), len(planned.seen_rows)),
        (len(stored["items"]), len(stored["cuts"]), len(stored["seen"])),  # type: ignore[arg-type]
    )


@pytest.mark.slow
async def test_planned_legacy_edition_matches_pg_materialized_edition(
    session: AsyncSession,
) -> None:
    """OLD decision (in-memory ``Composed``) vs NEW Pg publication (slice C).

    Two composes on one clock-ladder: the second sees the first's seen rows,
    so seen/cut round-trips are compared too, not only the happy path.
    """
    user = await make_user(session)
    profile, seeded = await _essential_paper(session, user)
    service = ComposeService(session)

    planned1 = await service.plan(profile, now=NOW, trigger="manual")
    # Non-vacuity: the synthetic paper must print and cut before equality means
    # anything. a1 leads; dup (same URL as a1) earns duplicate_of cut rows;
    # old is outside the 24h window: counted, never placed, no cut row.
    assert seeded["a1"][1] in planned1.item_version_ids
    assert seeded["old"][1] not in planned1.item_version_ids
    assert planned1.window_cuts >= 1
    dup_reasons = set()
    for row in planned1.cut_rows:
        if row["item_version_id"] != seeded["dup"][1]:
            continue
        raw_reasons = row["reasons"]
        if isinstance(raw_reasons, list):
            dup_reasons.update(
                reason.get("code") for reason in raw_reasons if isinstance(reason, dict)
            )
    assert "duplicate_of" in dup_reasons, planned1.cut_rows
    assert planned1.item_rows and planned1.cut_rows

    edition1 = await service.persist(planned1)
    assert edition1 == planned1.edition_id
    _assert_essential_matches(
        planned1, await _stored_essential(session, edition1, profile)
    )

    # A fresher alpha item arrives; at NOW+3h the first paper's printed items
    # are now seen, so the second edition carries seen cuts.
    later = NOW + timedelta(hours=3)
    alpha = await _rows(
        session,
        "SELECT source_id FROM profile_sources WHERE profile_id = :p AND alias = 'alpha'",
        p=profile,
    )
    seeded["a3"] = await seed_item(
        session,
        user_id=user,
        source_id=alpha[0]["source_id"],
        external_id="a3",
        title="Alpha late bulletin",
        url="https://a.example/3",
        published_at=NOW + timedelta(hours=1),
        created_at=NOW + timedelta(hours=1),
    )
    planned2 = await service.plan(profile, now=later, trigger="manual")
    assert planned2.number == 2
    assert seeded["a3"][1] in planned2.item_version_ids
    assert planned2.seen_cuts >= 1, planned2.cut_rows
    edition2 = await service.persist(planned2)
    _assert_essential_matches(
        planned2, await _stored_essential(session, edition2, profile)
    )


@pytest.mark.slow
async def test_oracle_catches_a_tampered_stored_placement(session: AsyncSession) -> None:
    """Negative control: the falsifier fails on a known divergence.

    One stored placement is moved after publication (in this test's
    transaction only); the oracle must name the placements part. Without
    this, a green run could mean the key compares nothing.
    """
    user = await make_user(session)
    profile, seeded = await _essential_paper(session, user)
    service = ComposeService(session)
    planned = await service.plan(profile, now=NOW, trigger="manual")
    edition_id = await service.persist(planned)
    await session.execute(
        text(
            "UPDATE edition_items SET section_key = 'tampered', position = 99"
            " WHERE edition_id = :e AND item_version_id = :v"
        ),
        {"e": edition_id, "v": seeded["a2"][1]},
    )
    with pytest.raises(AssertionError, match=r"placements.*diverged"):
        _assert_essential_matches(
            planned, await _stored_essential(session, edition_id, profile)
        )


# --- Curated engine -------------------------------------------------------------


def _curated_placements(plans: Mapping[str, Mapping[str, object]]) -> frozenset[tuple]:
    """Per frame/page: role, section, item ids in document order, feats."""
    out: set[tuple] = set()
    for frame_id, plan in plans.items():
        for page in plan.get("pages", []):  # type: ignore[union-attr]
            items: list[str] = []
            seen: set[str] = set()
            for primitive in page.get("primitives", []):  # type: ignore[union-attr]
                item_id = primitive.get("item_id")
                if item_id and str(item_id) not in seen:
                    seen.add(str(item_id))
                    items.append(str(item_id))
            out.add(
                (
                    str(frame_id),
                    int(page.get("n", 0)),  # type: ignore[union-attr]
                    str(page.get("role", "")),
                    str(page.get("section") or ""),
                    tuple(items),
                    tuple(sorted(str(feat) for feat in (page.get("feats") or []))),  # type: ignore[union-attr]
                )
            )
    return frozenset(out)


def _curated_payload(title: str) -> dict[str, object]:
    """An rss-adapter payload, as test_curated_compose_db seeds it."""
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


@pytest.mark.slow
async def test_planned_curated_edition_matches_pg_materialized_edition(
    session: AsyncSession,
) -> None:
    """Same oracle, NEW engine: planned page plans vs stored ``edition_page_plans``.

    Placements live in the per-frame plans (page/role/order), item rows are
    placement-less by design, and refusals live in ``composer_plan.left_out``
    — each compared at its own consumer surface.
    """
    now = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await session.execute(
        text("UPDATE profiles SET composer = :c WHERE id = :p"), {"c": CURATED, "p": profile}
    )
    await link_source(session, user_id=user, profile_id=profile, source_id=source, alias="alpha")
    for index in range(3):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user,
            source_id=source,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=now,
            created_at=now - timedelta(hours=1),
            payload=_curated_payload(title),
        )
    await session.flush()

    service = ComposeService(session)
    planned = await service.plan(profile, now=now, trigger="manual")
    assert planned.item_rows, "curated synthetic paper must print something"
    assert planned.page_plans, "curated edition must carry per-frame plans"
    edition_id = await service.persist(planned)
    assert edition_id == planned.edition_id

    [edition] = await _rows(
        session,
        "SELECT number, local_date, trigger, composer_version, page_count, composer_plan"
        " FROM editions WHERE id = :id",
        id=edition_id,
    )
    _assert_same(
        "curated header",
        (
            planned.number,
            planned.local_date.isoformat(),
            planned.trigger,
            planned.composer_version,
            planned.page_count,
        ),
        (
            edition["number"],
            edition["local_date"].isoformat(),
            edition["trigger"],
            edition["composer_version"],
            edition["page_count"],
        ),
    )
    stored_items = await _rows(
        session,
        "SELECT section_key, position, item_version_id, reasons FROM edition_items"
        " WHERE edition_id = :id",
        id=edition_id,
    )
    _assert_same(
        "curated item rows (section/order/reasons)",
        frozenset(
            (
                str(row["item_version_id"]),
                str(row["section_key"]),
                int(str(row["position"])),
                _reasons_key(row.get("reasons")),
            )
            for row in planned.item_rows
        ),
        frozenset(
            (
                str(row["item_version_id"]),
                str(row["section_key"]),
                int(row["position"]),
                _reasons_key(row.get("reasons")),
            )
            for row in stored_items
        ),
    )
    # Legacy cuts are empty for curated editions by design (ADR-0089 §5): the
    # refusals are the left_out list, compared structurally below.
    assert planned.cut_rows == []
    _assert_same(
        "curated left_out (structured refusals)",
        _canon((planned.composer_plan or {}).get("left_out")),
        _canon((edition["composer_plan"] or {}).get("left_out")),
    )

    repo = EditionPagePlanRepo(session, user_id=user)
    stored_plans: dict[str, Mapping[str, object]] = {}
    for frame_id in planned.page_plans:
        plan = await repo.read(edition_id=edition_id, frame_id=frame_id)
        assert plan is not None, f"stored page plan missing for frame {frame_id}"
        stored_plans[frame_id] = plan
    _assert_same(
        "curated page-plan placements (frame/page/look/order)",
        _curated_placements(planned.page_plans),
        _curated_placements(stored_plans),
    )


# --- Corpus day through the pure curated path (fast, no Pg) ---------------------


def _section_of(item_id: str, facts: Mapping[str, ItemFacts]) -> str:
    facts_item = facts[item_id]
    return next(
        (group for group in GROUP_ORDER if facts_item.kind in RUNDOWN_GROUPS[group]),
        "ahead",
    )


def test_corpus_day_plan_placements_match_stored_record_derivations() -> None:
    """One real corpus day (``days-reading``): plan truth vs record derivations.

    Pure path only — see the module docstring for why seeding this corpus
    through Pg is not cheap. The diff: placements extracted from the lead
    frame's ``PagePlan`` vs ``curated_record.item_rows`` (the rows the Pg
    writer would store), including per-section order.
    """
    # Fixture version ids are mockup strings; the stored-record derivation
    # (item_rows) parses UUID version ids, as Pg rows carry. Remap each
    # fact's version id deterministically; item ids (the placement key) are
    # untouched.
    facts = {
        item_id: item.model_copy(
            update={"version_id": str(uuid.uuid5(uuid.NAMESPACE_URL, str(item.version_id)))}
        )
        for item_id, item in load_facts().items()
    }
    editions = {edition.edition_id: edition for edition in load_editions()}
    edition = editions[EDITIONS["reading"]]
    plans = compose_plans(style=load_style(), editorial=edition, facts=facts)
    lead = plans.lead_frame

    # Placements from the plan itself (lead frame, document order). Every
    # frame the style declares is stored (ADR-0089 §3): derivations must not
    # drop a frame.
    _assert_same(
        "corpus frames: composed vs stored-plan derivation",
        frozenset(plans.page_plans),
        frozenset(stored_plans(plans)),
    )
    pages = sorted(lead.model_dump(mode="json")["pages"], key=lambda p: p["n"])
    document_order: list[str] = []
    for page in pages:
        for primitive in page["primitives"]:
            item_id = primitive.get("item_id")
            if item_id and str(item_id) not in document_order:
                document_order.append(str(item_id))
    assert document_order, "corpus day must print something on its lead frame"

    # Fixture edition ids are mockup slugs, not UUIDs; item_rows only copies
    # the id into rows, which this diff ignores, so a fixed placeholder works.
    rows = item_rows(edition_id=uuid.UUID(int=1), user_id=uuid.UUID(int=2), plans=plans)
    version_to_item = {facts_item.version_id: item_id for item_id, facts_item in facts.items()}
    row_items = [version_to_item[str(row["item_version_id"])] for row in rows]
    _assert_same(
        "corpus printed set: page-plan placements vs item rows",
        frozenset(document_order),
        frozenset(row_items),
    )
    for section in {str(row["section_key"]) for row in rows}:
        in_plan = [item for item in document_order if _section_of(item, facts) == section]
        in_rows = [
            version_to_item[str(row["item_version_id"])]
            for row in sorted(
                (r for r in rows if str(r["section_key"]) == section),
                key=lambda r: int(str(r["position"])),
            )
        ]
        _assert_same(f"corpus order within section {section!r}", in_plan, in_rows)

    summary = composer_plan(plans)
    assert summary["left_out"] == []
    for frame_id, frame_summary in summary["critic"].items():  # type: ignore[union-attr]
        assert frame_summary["pages"] == len(plans.page_plans[frame_id].pages)
