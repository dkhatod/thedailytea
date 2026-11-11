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

import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from datetime import date, datetime
from typing import Any, Protocol, cast

from app.composition.intent import PageSequence, build_intent, check_contract, surface_plan
from app.composition.intent.contract import reconciled
from app.composition.intent.pages import SequenceError
from app.composition.intent.pin import PinRefused, read_pin
from app.composition.intent.voice import plan_shapes
from app.composition.layout import (
    geometry_from_layout,
    type_spec_from_layout,
)
from app.repositories.editions import (
    EditionReadRepo,
    PoolCandidate,
    Profile,
    Source,
)
from app.services.compose import Composed
from app.services.composer_record import FELL_BACK, composer_reason, intent_version
from app.services.pin_refusals import PinUnsatisfied
from app.services.plan_material import material, reader_layout, records, window
from app.services.plan_rows import (
    RangeUnmapped,
    cuts,
    placements_and_rows,
    seen,
)

INTENT_ENGINE = "intent"
"""The value of `profiles.composer` that selects this engine."""

SHAPE = "a4"
"""The page format the plan is built for. One shape, stated, not inherited."""


class IntentRefused(Exception):
    """The new engine will not compose this edition. The reason is data."""

    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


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
    age_limit = window(layout)
    pool = [
        cand
        for cand in loaded.candidates
        if cand.ref.item_id not in seen_ids
        and (cand.ref.canonical_url is None or cand.ref.canonical_url not in seen_urls)
        and (age_limit is None or cand.ref.clock >= now - age_limit)
    ]
    seen_cuts = len([c for c in loaded.candidates if c.ref.item_id in seen_ids])
    window_cuts = len(
        [
            c
            for c in loaded.candidates
            if c.ref.item_id not in seen_ids
            and age_limit is not None
            and c.ref.clock < now - age_limit
        ]
    )
    if not pool:
        raise IntentRefused("no-material", items=0, seen=seen_cuts, window=window_cuts)

    supply, origins, lengths = material(profile, pool)
    # The edition this attempt writes: its number and its local date, before the plan is built.
    # `header` reads only (`next_edition_number`), so asking it here costs nothing and binds the
    # pin's `at` to the paper it will actually decide (`TASK-DK0334`), not to a string a setting
    # happened to carry.
    number, local_date, frozen_sources = await engine.header(
        profile=profile,
        sources=sources,
        pool=pool,
        refused=loaded.refused_counts,
        now=now,
    )
    pin = read_pin(layout)
    if pin is not None:
        pin = replace(pin, at=f"{number}@{local_date.isoformat()}")
    # What each sheet is for, from the paper's own material. Without this the engine printed one
    # story per edition: an index sheet, a movement, two placements on a page and a briefs page
    # all need a sequence, and the production path passed none (`TASK-DK0344`).
    sequence = _sequence(supply)
    try:
        # The owner's pin for this edition, read from the paper's own setting: the story that
        # leads and the stories that must print. A paper with no pin composes as it always did.
        contract = build_intent(supply, shape=SHAPE, sequence=sequence, pin=pin)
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
    findings = [*check_contract(contract, supply), *reconciled(contract, plan=plan)]
    if findings:
        raise IntentRefused(
            "contract-refused",
            findings=sorted({finding.code for finding in findings}),
            count=len(findings),
        )

    edition_id = uuid.uuid4()
    type_spec = type_spec_from_layout(layout)
    geometry = geometry_from_layout(layout)
    geom = geometry
    frozen_layout = reader_layout(profile, plan)
    try:
        placements, item_rows = placements_and_rows(
            engine=INTENT_ENGINE,
            plan=plan,
            origins=origins,
            lengths=lengths,
            cand_by_version={c.ref.item_version_id: c for c in pool},
            edition_id=edition_id,
            user_id=profile.user_id,
            geometry=geom,
            type_spec=type_spec,
        )
    except RangeUnmapped as unmapped:
        # A region whose blocks do not map into its story's stored body: the edition is refused
        # rather than written with a range guessed (ADR-0013 §11). The type is the rows module's
        # and the refusal is the engine's, so the translation happens here.
        raise IntentRefused("range-unmapped", item=unmapped.item) from unmapped
    printed = {placement.item_version_id for placement in placements}
    # A page the plan states with no regions cannot be drawn by this reader: a
    # page exists because a row is on it. The edition prints the pages it has
    # rows for and **says** what the plan held, so a closing page is a recorded
    # difference instead of a photograph nobody was told about.
    drawn = len({placement.page for placement in placements})
    reasons: tuple[Mapping[str, object], ...] = ()
    if drawn != len(records(plan, "pages")):
        reasons = (
            composer_reason(
                "pages-without-rows",
                plan=len(records(plan, "pages")),
                drawn=drawn,
            ),
        )
    cut_rows = cuts(
        engine=INTENT_ENGINE,
        plan=plan,
        cand_by_version={c.ref.item_version_id: c for c in pool},
        edition_id=edition_id,
        user_id=profile.user_id,
        printed=printed,
    )
    seen_rows = seen(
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
        pin=None if pin is None else pin.as_dict(),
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


def _sequence(supply: Mapping[str, Any]) -> PageSequence:
    """The day's sequence: what each sheet is for, planned from the paper's own material.

    The same call the slice makes (`plan_shapes`: one shape, one stance), so the paper this
    module writes and the paper the workbench draws are one computation and not two
    (`TASK-DK0344`).

    **What the sequence reads from the profile, and what it does not.**

    - the **window**: applied before the pool is built (`_window`), so the material the sequence
      sees is already the day the paper admits;
    - the **stance**: no layout key names one (`layouts.LAYOUT_KEYS`), so the material chooses
      (`plan_shapes` with no stance calls `choose_stance`): the paper's own record, not a
      constant copied from the slice's fixture;
    - the **page budget**: the allowance is what the day can fill (`pages_for`), capped by
      `EDITION_PAGES_MAX`. The layout's per-section `pages` allowance is the legacy composer's
      and is **not** modelled here;
    - the **sections** and **mutes**: not modelled at all. This engine plans the whole day as one
      paper (`_window` says so), and a section is a routing decision the legacy engine owns.

    A day whose material cannot earn a page is a refusal, and the reason is data.
    """
    try:
        return plan_shapes(supply, (SHAPE,))[SHAPE]
    except SequenceError as refused:
        raise IntentRefused(
            "sequence-refused", sequence=refused.code, **dict(refused.params)
        ) from refused


