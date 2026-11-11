"""The intent engine composes one paper's edition (ADR-0082, rung 2).

`ComposeService.decide` asks this module first. It reads the paper's own setting:
`legacy` composes with the engine that has always printed this paper, `intent`
composes here. A profile that never sets it keeps the legacy answer, so the
column's arrival changed nothing a reader can see.

**What this module writes.** The edition keeps a `frozen_layout` and placements
the reader already draws, and the intent engine's plan is stored **beside** them
(`editions.composer_plan`). No reader change, no second production route: the
paper a reader opens is the ordinary one, and the plan is the new engine's record
of what it decided. `composer_version` names the engine, and `write_edition`
refuses the row if the plan it claims is not on it (`composer_record`).

**The adapter is honest about what it drops.** The plan's typographic design —
per-page column counts, a region's own span — is not expressible in the stored
edition: `geometry` carries one grid for the whole paper. So every region prints
at the paper's full measure, in the plan's page order, with its text range. Page
count and reading order are the plan's; the columns are the paper's. Rows are
estimated from the region's own text (`_lines`), the same arithmetic the DEV
plan route uses, and a measurement that disagrees shows as a page with air in it,
not as a claim that it was measured.

**A refusal is a result.** The plan build or its audit can fail. This module
raises `IntentRefused`; `decide` then lets the legacy engine print the paper and
records `composer` / `fell-back` with the reason on the edition, so a broken new
path is visible in the data over days instead of being restored in silence.

**Two refusals, two types.** An *engine failure* is `IntentRefused` and keeps rung
2's fallback. A *pin the paper cannot honour* is `PinUnsatisfied`, raised before
anything is written: the reader said this story must print, so the answer to "I
cannot print it" is a refusal that names the story, never a paper that quietly
lacks it (`TASK-DK0333`). The two are separate types because one `except` on a
shared type is exactly how they became one behaviour.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any, Protocol, cast

from app.composition.intent import build_intent, check_contract, surface_plan
from app.composition.intent.contract import reconciled
from app.composition.intent.pin import PinRefused, read_pin
from app.composition.layout import (
    PageGeometry,
    Placement,
    geometry_from_layout,
    type_spec_from_layout,
)
from app.composition.typography import TypeSpec
from app.core.errors import AppError
from app.repositories.editions import (
    EditionReadRepo,
    PoolCandidate,
    Profile,
    Source,
)
from app.services.compose import Composed
from app.services.composer_record import FELL_BACK, composer_reason, intent_version
from app.services.edition_writer import cut_row, item_row

INTENT_ENGINE = "intent"
"""The value of `profiles.composer` that selects this engine."""

SHAPE = "a4"
"""The page format the plan is built for. One shape, stated, not inherited."""

#: The block kinds the intent engine understands, from an item version's payload.
BLOCK_KINDS = frozenset({"paragraph", "heading", "quote", "list", "image"})


class IntentRefused(Exception):
    """The new engine will not compose this edition. The reason is data."""

    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


class PinUnsatisfied(AppError):
    """The reader's pin cannot be honoured, so this compose writes **nothing**.

    Deliberately **not** an `IntentRefused`, and that is the whole of `TASK-DK0333`. An
    `IntentRefused` is the engine saying "I cannot compose this", and `decide` answers it by
    letting the legacy composer print the paper — rung 2, unchanged. A pin is a request from the
    reader for *this* paper; answering it with a paper that quietly lacks what they said must print
    is the defect the reasons discipline exists to stop. So the two are different types, and a
    string comparison is how they would quietly become the same type again.

    The refusal names the story (`title` and `source` beside the id), the pin that named it, and
    what the material offered instead — three facts a reader can act on.
    """

    code = "pin_unsatisfied"
    http_status = 409

    def __init__(
        self,
        *,
        pin: Mapping[str, Any],
        story: Mapping[str, Any],
        offered: Mapping[str, Any],
    ) -> None:
        self.pin = dict(pin)
        self.story = dict(story)
        self.offered = dict(offered)
        where = self.story.get("title") or self.story.get("id")
        source = self.story.get("source")
        super().__init__(
            f"this edition cannot print {where!r}{f' from {source}' if source else ''}: it was "
            f"pinned as {pin.get('what')} for edition {pin.get('at')!r} and the material offered "
            f"{dict(offered)}"
        )


class Engine(Protocol):
    """The parts of `ComposeService` the new engine reads.

    Narrow on purpose: the header is the edition's number, date and source
    snapshot, and it has one author already. A second copy here is how two
    engines start disagreeing about what day it is.
    """

    @property
    def reads(self) -> EditionReadRepo: ...

    async def header(
        self,
        *,
        profile: Profile,
        sources: list[Source],
        pool: list[PoolCandidate],
        refused: Mapping[str, dict[str, int]],
        now: datetime,
    ) -> tuple[int, date, dict[str, dict[str, object]]]: ...


async def decide(
    engine: Engine,
    *,
    profile_id: uuid.UUID,
    now: datetime,
    trigger: str,
    legacy: Callable[[], Awaitable[Composed]],
    layout: Mapping[str, object] | None = None,
) -> Composed | None:
    """Compose with the engine this paper names, or say why the new one refused.

    `None` means "no opinion": the paper composes with the legacy engine, which
    is also the answer for every paper that never set the flag.
    """
    profile = await engine.reads.read_profile(profile_id)
    if profile.composer != INTENT_ENGINE:
        return None
    try:
        return await _compose(engine, profile, now=now, trigger=trigger, layout=layout)
    except IntentRefused as refused:
        fallback = await legacy()
        return replace(
            fallback,
            composer_reasons=(
                *fallback.composer_reasons,
                composer_reason(
                    FELL_BACK,
                    engine=INTENT_ENGINE,
                    reason=refused.code,
                    **refused.params,
                ),
            ),
        )


async def _compose(
    engine: Engine,
    profile: Profile,
    *,
    now: datetime,
    trigger: str,
    layout: Mapping[str, object] | None = None,
) -> Composed:
    """Plan the edition with the intent engine and write it in the reader's shape."""
    reads = engine.reads
    sources = await reads.load_sources(profile_id=profile.id, user_id=profile.user_id)
    loaded = await reads.load_pool(
        profile_id=profile.id,
        user_id=profile.user_id,
        source_ids=[s.source_id for s in sources],
        now=now,
    )
    # The day's material is what this paper has not printed yet and what its own
    # sections' window admits. A paper that repeats a story is not a surprise to
    # find in the reader: the filter is here, and the two counts the edition
    # already stores say what it dropped and why.
    if layout is None:
        layout = profile.layout
    seen_ids, seen_urls = await reads.load_seen(profile_id=profile.id, user_id=profile.user_id)
    window = _window(layout)
    pool = [
        cand
        for cand in loaded.candidates
        if cand.ref.item_id not in seen_ids
        and (cand.ref.canonical_url is None or cand.ref.canonical_url not in seen_urls)
        and (window is None or cand.ref.clock >= now - window)
    ]
    seen_cuts = len([c for c in loaded.candidates if c.ref.item_id in seen_ids])
    window_cuts = len(
        [
            c
            for c in loaded.candidates
            if c.ref.item_id not in seen_ids and window is not None and c.ref.clock < now - window
        ]
    )
    if not pool:
        raise IntentRefused("no-material", items=0, seen=seen_cuts, window=window_cuts)

    material, origins, lengths = _material(profile, pool)
    try:
        # The owner's pin for this edition, read from the paper's own setting: the story that
        # leads and the stories that must print. A paper with no pin composes as it always did.
        contract = build_intent(material, shape=SHAPE, pin=read_pin(layout))
    except PinRefused as refused:
        # Not an `IntentRefused`: `decide` turns one of those into the legacy paper, and a paper
        # that quietly lacks what the reader pinned is the defect this engine exists to stop
        # (`TASK-DK0333`). No edition is written; the refusal carries its three names.
        raise PinUnsatisfied(**refused.params) from refused
    except Exception as reason:
        # The plan build is the new engine's whole decision. Whatever it raises
        # is a refusal this module cannot repair, and the edition must say so.
        raise IntentRefused("plan-failed", error=type(reason).__name__) from reason
    plan = surface_plan(contract, shape=SHAPE)
    # A plan that does not map to its source is refused here, before it becomes
    # a paper: the audit is the gate that a plan has to pass, not a report.
    findings = [*check_contract(contract, material), *reconciled(contract, plan=plan)]
    if findings:
        raise IntentRefused(
            "contract-refused",
            findings=sorted({finding.code for finding in findings}),
            count=len(findings),
        )

    edition_id = uuid.uuid4()
    number, local_date, frozen_sources = await engine.header(
        profile=profile,
        sources=sources,
        pool=pool,
        refused=loaded.refused_counts,
        now=now,
    )
    type_spec = type_spec_from_layout(layout)
    geometry = geometry_from_layout(layout)
    geom = geometry
    frozen_layout = _layout(profile, plan)
    placements, item_rows = _placements(
        plan=plan,
        origins=origins,
        lengths=lengths,
        cand_by_version={c.ref.item_version_id: c for c in pool},
        edition_id=edition_id,
        user_id=profile.user_id,
        geometry=geom,
        type_spec=type_spec,
    )
    printed = {placement.item_version_id for placement in placements}
    # A page the plan states with no regions cannot be drawn by this reader: a
    # page exists because a row is on it. The edition prints the pages it has
    # rows for and **says** what the plan held, so a closing page is a recorded
    # difference instead of a photograph nobody was told about.
    drawn = len({placement.page for placement in placements})
    reasons: tuple[Mapping[str, object], ...] = ()
    if drawn != len(_records(plan, "pages")):
        reasons = (
            composer_reason(
                "pages-without-rows",
                plan=len(_records(plan, "pages")),
                drawn=drawn,
            ),
        )
    cut_rows = _cuts(
        plan=plan,
        cand_by_version={c.ref.item_version_id: c for c in pool},
        edition_id=edition_id,
        user_id=profile.user_id,
        printed=printed,
    )
    seen_rows = _seen(
        cand_by_version={c.ref.item_version_id: c for c in pool},
        printed=printed,
        profile_id=profile.id,
        user_id=profile.user_id,
        edition_id=edition_id,
    )
    return Composed(
        edition_id=edition_id,
        profile_id=profile.id,
        user_id=profile.user_id,
        number=number,
        local_date=local_date,
        composed_at=now,
        trigger=trigger,
        frozen_layout=frozen_layout,
        frozen_sources=frozen_sources,
        composer_version=intent_version(plan),
        composer_plan=cast("Mapping[str, object]", plan),
        composer_reasons=reasons,
        item_rows=item_rows,
        cut_rows=cut_rows,
        seen_rows=seen_rows,
        window_cuts=window_cuts,
        seen_cuts=seen_cuts,
        # The pages the reader can open: the ones this edition has rows for.
        page_count=max(1, drawn),
        ceiling_cuts=0,
        geometry=geometry.to_json(),
        type_spec=type_spec.to_json(),
    )


def _body(payload: object) -> tuple[list[dict[str, Any]], list[int], int]:
    """The item's printable blocks, and where each one sits in the stored body.

    The second list is why this is not a copy of the payload: the plan's rows
    name source block indices, and a placement's text range must point into the
    *stored* body the reader receives. An index the payload does not have (`-1`)
    is a block the plan synthesised (a plate from the item's own picture).
    """
    raw = payload.get("body") if isinstance(payload, Mapping) else None
    length = len(raw) if isinstance(raw, list) else 0
    blocks: list[dict[str, Any]] = []
    origins: list[int] = []
    for index, entry in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(entry, Mapping):
            continue
        kind = str(entry.get("kind") or "")
        if kind not in BLOCK_KINDS:
            continue
        block: dict[str, Any] = {"kind": kind}
        if kind == "list":
            entries = entry.get("items")
            block["items"] = [str(one) for one in entries] if isinstance(entries, list) else []
        elif kind == "image":
            block["url"] = str(entry.get("url") or "")
            if entry.get("alt"):
                block["alt"] = str(entry["alt"])
            # A box, or nothing: the schema refuses a zero-size picture.
            if entry.get("width") and entry.get("height"):
                block["width"] = int(cast("int", entry["width"]))
                block["height"] = int(cast("int", entry["height"]))
        else:
            block["text"] = str(entry.get("text") or "")
        blocks.append(block)
        origins.append(index)
    return blocks, origins, length


def _material(
    profile: Profile, pool: Sequence[PoolCandidate]
) -> tuple[dict[str, Any], dict[str, list[int]], dict[str, int]]:
    """The day's printable supply as the intent engine's material.

    `origins` maps a material item id to the stored-body index of each of its
    blocks, so a placement's range points at the text the reader will receive.
    """
    items: list[dict[str, Any]] = []
    origins: dict[str, list[int]] = {}
    lengths: dict[str, int] = {}
    for cand in pool:
        payload = cand.payload if isinstance(cand.payload, dict) else {}
        key = str(cand.ref.item_version_id)
        blocks, where, length = _body(payload)
        item: dict[str, Any] = {
            "id": key,
            "title": cand.title or "Untitled",
            "source": cand.ref.source_alias,
            "byline": payload.get("author") or None,
            "deck": str(payload.get("summary") or "")[:280] or None,
            "kind": _kind(cand.ref.kind),
            "url": cand.url or None,
            "body": blocks,
        }
        image = payload.get("image") or payload.get("thumbnail")
        if isinstance(image, Mapping) and image.get("url"):
            box: dict[str, Any] = {"url": str(image["url"])}
            if image.get("width") and image.get("height"):
                box["width"] = int(image["width"])
                box["height"] = int(image["height"])
            item["image"] = box
        items.append({name: value for name, value in item.items() if value is not None})
        origins[key] = where
        lengths[key] = length
    return (
        {"schema": 1, "name": profile.name, "blurb": "", "sections": [], "items": items},
        origins,
        lengths,
    )


#: Item types the intent engine's material understands, by kind.
_KIND_BY_TYPE: dict[str, str] = {
    "article": "article",
    "news": "article",
    "post": "article",
    "video": "video",
    "audio": "audio",
    "podcast": "audio",
    "picture": "picture-story",
    "photo": "picture-story",
    "data": "data-report",
    "report": "data-report",
    "listing": "listing",
    "event": "listing",
    "release": "listing",
}


def _kind(item_type: str | None) -> str:
    """The material kind for a stored item type. An unknown type is an article."""
    return _KIND_BY_TYPE.get((item_type or "article").lower(), "article")


#: The authored window units, in hours. An unknown unit is no window, not a guess.
_WINDOW_HOURS: dict[str, float] = {"h": 1.0, "d": 24.0, "w": 168.0}


def _window(layout: Mapping[str, object]) -> timedelta | None:
    """The widest window the paper's own sections author, or none.

    The intent engine has no per-section window: it plans the whole day's paper.
    The paper's authored windows still say how old "today" is, so the widest one
    is the answer, and a paper that authors none keeps everything (its old
    behaviour) instead of inheriting a number nobody chose.
    """
    sections = layout.get("sections")
    widest = None
    for section in sections if isinstance(sections, list) else []:
        raw = section.get("window") if isinstance(section, Mapping) else None
        if not isinstance(raw, str):
            continue
        unit = raw[-1:].lower()
        number = raw[:-1]
        if unit not in _WINDOW_HOURS or not number.isdigit():
            continue
        found = timedelta(hours=int(number) * _WINDOW_HOURS[unit])
        widest = found if widest is None else max(widest, found)
    return widest


def _records(plan: Mapping[str, object], key: str) -> list[Mapping[str, Any]]:
    """The plan's records under `key`, narrowed to mappings. A plan is JSON."""
    raw = plan.get(key)
    return [row for row in raw if isinstance(row, Mapping)] if isinstance(raw, list) else []


def _page_label(index: int) -> str:
    """`A1`, `A2`, … `B1` past 26 pages: the page alphabet the reader keys on."""
    return f"{chr(65 + (index // 26) % 26)}{(index % 26) + 1}"


def _layout(profile: Profile, plan: Mapping[str, object]) -> dict[str, object]:
    """The layout the reader draws: one section per story, titled by the plan.

    The plan's unit is a story; the reader's is a section. Naming each story's
    section after the plan's own running title keeps a running head and an index
    entry honest, and it is a mapping, not a second editorial decision.
    """
    sections: list[dict[str, object]] = []
    seen: set[str] = set()
    for page in _records(plan, "pages"):
        if not isinstance(page, Mapping):
            continue
        key = str(page.get("item") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        title = page.get("running_title") or page.get("section") or key
        sections.append({"key": key, "title": str(title), "span": 12, "style": "list"})
    return {"schema": 3, "name": profile.name, "sections": sections}


def _lines(block: Mapping[str, Any], *, chars: int, leading: int, width: int) -> int:
    """The rows one plan block takes at the paper's measure.

    An estimate, stated: the plan measured in its own grid, the edition draws in
    the paper's. A row that comes out short shows as a page with less air, never
    as text the reader cannot reach. A picture takes the rows its box costs, the
    same 0.66-of-the-measure rule the DEV plan route uses.
    """
    if block.get("kind") == "image":
        return max(1, round(width * 0.66 / max(1, leading)))
    if block.get("kind") == "list":
        text = " ".join(str(one) for one in block.get("items") or ())
    else:
        text = str(block.get("text") or "")
    return max(1, math.ceil(len(text) / chars))


def _placements(
    *,
    plan: Mapping[str, object],
    origins: Mapping[str, list[int]],
    lengths: Mapping[str, int],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> tuple[list[Placement], list[dict[str, object]]]:
    """The plan's pages as edition rows: the reader draws what the plan states.

    One row per region, stacked down the page at the paper's full measure, in the
    plan's own order. The body range is the region's own blocks, so a story that
    continues on the next page prints its first part once.
    """
    size = type_spec.size_px
    leading = type_spec.leading_px
    width = geometry.content_width_px
    chars = max(1, int(width / max(1.0, size * 0.5)))
    per_story: dict[str, int] = {}
    pages = _records(plan, "pages")
    for page in pages:
        key = str(page.get("item") or "")
        per_story[key] = per_story.get(key, 0) + 1

    placements: list[Placement] = []
    rows: list[dict[str, object]] = []
    positions: dict[str, int] = {}
    written: dict[str, int] = {}
    for index, page in enumerate(pages):
        label = _page_label(index)
        row = 0
        story = str(page.get("item") or "")
        for region in page.get("regions") or ():
            if not isinstance(region, Mapping):
                continue
            frame = region.get("blocks")
            body = frame.get("body") if isinstance(frame, Mapping) else None
            blocks = [entry for entry in body or () if isinstance(entry, Mapping)]
            if not blocks:
                continue
            height = sum(
                _lines(block, chars=chars, leading=leading, width=width) for block in blocks
            )
            version_id = _version_of(story, cand_by_version)
            if version_id is None:
                continue
            written[story] = written.get(story, 0) + 1
            parts = max(1, per_story.get(story, 1))
            start, end = _range(
                story,
                blocks,
                origins,
                parts=parts,
                length=lengths.get(story, 0),
            )
            placement = Placement(
                item_version_id=version_id,
                section_key=story,
                block_key=story,
                page=label,
                row=row,
                col=0,
                col_span=geometry.columns,
                row_span=max(1, height),
                role="main",
                # A story's own page count is the plan's answer to "how many
                # parts": the plan prints a long read over as many pages as it
                # needs, and each page is one part of the same story.
                lines=max(1, height),
                part=written[story],
                parts=parts,
                block_start=start,
                block_end=end,
                continued_from_page=(
                    _page_label(index - 1) if written[story] > 1 and index > 0 else None
                ),
                continues_on_page=(_page_label(index + 1) if written[story] < parts else None),
            )
            cand = cand_by_version[version_id]
            position = positions.get(story, 0)
            positions[story] = position + 1
            rows.append(
                item_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=story,
                    position=position,
                    ref=cand.ref,
                    reasons=(composer_reason("placed-by-plan", page=label, engine=INTENT_ENGINE),),
                    placement=placement,
                )
            )
            placements.append(placement)
            row += max(1, height)
    return placements, rows


def _version_of(story: str, cand_by_version: Mapping[uuid.UUID, PoolCandidate]) -> uuid.UUID | None:
    """The candidate a material id names. The material's id is its version id."""
    try:
        found = uuid.UUID(story)
    except ValueError:
        return None
    return found if found in cand_by_version else None


def _range(
    story: str,
    blocks: Sequence[Mapping[str, Any]],
    origins: Mapping[str, list[int]],
    *,
    parts: int,
    length: int,
) -> tuple[int, int]:
    """The stored-body range (inclusive) this region prints.

    A story with one placement prints its whole body. A story printed in parts
    prints the blocks this page's region names, mapped from the material's block
    indices to the stored body's. When that mapping fails the edition is refused
    rather than written with a range guessed: the alternative is a sentence the
    reader meets twice, or one they never meet (ADR-0013 §11).
    """
    if parts <= 1:
        return 0, max(0, length - 1)
    where = origins.get(story, [])
    mapped = [
        where[int(block["block"])]
        for block in blocks
        if isinstance(block.get("block"), int)
        and 0 <= cast("int", block["block"]) < len(where)
        and where[cast("int", block["block"])] >= 0
    ]
    if not mapped:
        raise IntentRefused("range-unmapped", item=story)
    return min(mapped), max(mapped)


def _cuts(
    *,
    plan: Mapping[str, object],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    printed: set[uuid.UUID],
) -> list[dict[str, object]]:
    """Every story the plan held, as a cut row the Left out page can read."""
    rows: list[dict[str, object]] = []
    for held in _records(plan, "held"):
        if not isinstance(held, Mapping):
            continue
        version_id = _version_of(str(held.get("item") or ""), cand_by_version)
        if version_id is None or version_id in printed:
            continue
        reason = held.get("reason")
        reasons = (
            (dict(reason),)
            if isinstance(reason, Mapping)
            else (composer_reason("held-by-plan", engine=INTENT_ENGINE),)
        )
        rows.append(
            cut_row(
                edition_id=edition_id,
                user_id=user_id,
                section_key=str(held.get("item") or ""),
                cand=cand_by_version[version_id],
                reasons=reasons,
            )
        )
    return rows


def _seen(
    *,
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    printed: set[uuid.UUID],
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
) -> list[dict[str, object]]:
    """The watermark for the stories this edition printed, and only those."""
    seen: dict[uuid.UUID, dict[str, object]] = {}
    for version_id in printed:
        cand = cand_by_version[version_id]
        ref = cand.ref
        seen[ref.item_id] = {
            "profile_id": profile_id,
            "item_id": ref.item_id,
            "first_edition_id": edition_id,
            "canonical_url": ref.canonical_url,
            "canonical_url_version": 1 if ref.canonical_url is not None else None,
            "user_id": user_id,
        }
    return list(seen.values())
