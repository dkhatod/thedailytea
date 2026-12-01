"""The curated engine in the product path: a paper's pool in, one edition's plans out.

Step 5 of `docs/curated-edition-implementation-plan.md`, and the chain the step-5 scout
mapped: the paper's pool -> `facts.build_facts` -> `editor.edit` -> `flow.book.compose`
for every frame the style declares -> `critic.critique`.

Two jobs live here and nowhere else:

- **the run** (`compose_plans`): pure. The same editorial plan and facts give the same
  bytes, so an edition can be re-cut and compared. No clock is read, no uuid is made, and
  every value in a plan comes from a fact or a measurement.
- **the paper's inputs** (`CuratedComposeService`): one pool, one history, one editorial
  plan, from reads that are all scoped by `user_id`.

The row values belong to `edition_writer`, the statements to the repositories: this module
hands the writer what the engine decided, and refuses in one shape (`CuratedFailure`) so a
caller never has to know the engine's internal error list.

A curated failure is never a legacy edition. The engines store different page models, so a
legacy row under a `curated` flag would be a label outranking evidence (ADR-0082,
ADR-0089 §2). There is no fallback here.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.critic import as_dict, critique
from app.curated.critic.checks import Judge as RhythmJudge
from app.curated.critic.sequence import bind as bind_score
from app.curated.critic.sequence import reason as sequence_reason
from app.curated.editor import (
    GROUP_ORDER,
    RUNDOWN_GROUPS,
    EditError,
    Edition,
    History,
    PreviewPresetRefused,
    edit,
)
from app.curated.editor.plan import PlanSet, PlanVariant, make_plan_set
from app.curated.errors import Refusal
from app.curated.facts import FactsError, StoredVersion, build_facts
from app.curated.facts.dividers import source_picture_posts
from app.curated.facts.source_names import names_by_host
from app.curated.flow import FlowError
from app.curated.flow import compose as compose_book
from app.curated.flow.errors import ExhibitPlateTooTall, PageUnsettable
from app.curated.flow.furniture.end import goodbye_words
from app.curated.styles import load_style
from app.repositories.curated_history import CuratedHistoryRepo
from app.repositories.editions import EditionReadRepo, PoolCandidate, Profile, Source
from app.repositories.source_plugins import SourcePluginRepo
from app.services.edition_header import edition_header

#: The value `profiles.composer` carries when this engine composes the paper (ADR-0089 §1).
CURATED = "curated"

#: The prefix `composer_version` carries when a curated plan is stored (ADR-0089 §4).
ENGINE_PREFIX = f"{CURATED}/"

#: The style a paper composes with. One style ships today; choosing one is step 6's.
STYLE_NAME = "magazine"

#: How far back the editor remembers (plan §8.0): the last week's paper and reads.
HISTORY_DAYS = 7

#: Every reason about which engine decided uses this kind (`composer_record.REASON_KIND`).
REASON_KIND = "composer"

#: The group a notice prints in: the plan's "still to come" section (`RundownGroup`).
AHEAD = "ahead"

#: Bound the work from a prolific source before building item facts.
SOURCE_POOL_CAP = 40


def cap_source_pool(
    candidates: Sequence[PoolCandidate], sources: Sequence[Source]
) -> tuple[list[PoolCandidate], list[dict[str, object]]]:
    """Keep each source's newest versions; record every excluded item without guessing its desk."""
    grouped: dict[uuid.UUID, list[PoolCandidate]] = {}
    for candidate in candidates:
        grouped.setdefault(candidate.source_id, []).append(candidate)
    kept_ids: set[uuid.UUID] = set()
    excluded: list[dict[str, object]] = []
    priorities = {source.source_id: source.priority for source in sources}
    for source_id, items in grouped.items():
        ordered = sorted(
            items,
            key=lambda item: (
                item.ref.published_at or item.ref.first_seen_at,
                priorities.get(source_id, 0),
                str(item.ref.item_id),
            ),
            reverse=True,
        )
        kept_ids.update(item.ref.item_id for item in ordered[:SOURCE_POOL_CAP])
        overflow = ordered[SOURCE_POOL_CAP:]
        excluded.extend(
            _left_out(item, "pool.source_cap", source_id=str(source_id), count=len(overflow))
            for item in overflow
        )
    return [item for item in candidates if item.ref.item_id in kept_ids], excluded


class CuratedFailure(ValueError):
    """The curated engine will not print this paper, and the job must say why.

    The engine's refusals name what they refused in a sentence written for a
    developer (`errors.Refusal` and its friends). A stored reason is `{kind, code,
    params}` and never prose (AGENTS.md), so this failure carries the stage it failed
    at and a short code for the error, and the caller records those.
    """

    code = "curated-failed"

    def __init__(self, stage: str, error: Exception) -> None:
        self.stage = stage
        self.error = error
        super().__init__(f"the curated engine refused at `{stage}`: {error}")

    @property
    def reason(self) -> dict[str, object]:
        """The failure in the shape every reason takes."""
        return {
            "kind": REASON_KIND,
            "code": self.code,
            "params": {"stage": self.stage, "error": _error_code(self.error)},
        }


@contextmanager
def _refused_at(stage: str) -> Iterator[None]:
    """Name the stage a refusal came from, so the job's reason says where.

    `ValueError` is the whole of the engine's refusal vocabulary (`Refusal`, `FlowError`,
    `FactsError`, `EditError` all descend from it), and it is also what an engine fault
    surfaces as. Both are the same answer to the reader — this paper did not print — so
    both become one `CuratedFailure`; the traceback stays in the log, and the reason stays
    codes (`params.error` says which kind).
    """
    try:
        yield
    except ValueError as error:
        raise CuratedFailure(stage, error) from error


def _error_code(error: Exception) -> str:
    """A short, stable code for the engine's error, so a reason holds no prose."""
    if isinstance(error, (ExhibitPlateTooTall, PageUnsettable)):
        return error.code
    if isinstance(error, FlowError):
        return "flow"
    if isinstance(error, FactsError):
        return "facts"
    if isinstance(error, PreviewPresetRefused):
        return error.code
    if isinstance(error, EditError):
        return "edit"
    if isinstance(error, Refusal):
        return "refused"
    # A `ValueError` that is none of the engine's own: a fault, named as one so a reader
    # and a reviewer can tell it from a refusal the engine meant.
    return "value"


@dataclass(frozen=True)
class CuratedPlans:
    """One edition's curated plans: the editorial plan, one page plan per frame, the judge.

    `facts` is what the row values are read from; it never reaches a stored plan.
    """

    editorial: EditorialPlan
    page_plans: Mapping[str, PagePlan]
    critic: Mapping[str, Mapping[str, object]]
    facts: Mapping[str, ItemFacts]

    @property
    def lead_frame(self) -> PagePlan:
        """The frame the edition counts its own pages on: the style's first (a4)."""
        return next(iter(self.page_plans.values()))

    @property
    def version(self) -> str:
        """`curated/<schema>`: the claim `composer_version` makes (ADR-0089 §4)."""
        return f"{ENGINE_PREFIX}{self.lead_frame.schema_version}"


@dataclass(frozen=True)
class CuratedRun:
    """A decided curated edition, before one row is written.

    The header (number, day, source snapshot) is the same read the legacy composer makes
    (`edition_header`): an edition is numbered and dated by the paper, not by the engine
    that printed it.
    """

    edition_id: uuid.UUID
    number: int
    local_date: date
    frozen_sources: Mapping[str, dict[str, object]]
    frozen_layout: Mapping[str, object]
    plans: CuratedPlans
    #: Every pool item the engine could not read, and why. Never silent: an edition that
    #: hides an item with no way to find it is the design's anti-goal, so the record says
    #: which items it left out and the critic's summary counts them.
    left_out: tuple[Mapping[str, object], ...] = ()

    @property
    def version(self) -> str:
        return self.plans.version

    @property
    def page_count(self) -> int:
        """The pages on the edition's own frame. A paper prints at least one."""
        return max(1, len(self.plans.lead_frame.pages))


def _refuse_unsettable(frame: Frame, page_plan: PagePlan) -> None:
    """A page never carries a block taller than itself: those words print on no page.

    The general law — no page carries ink below its foot — is a judge finding
    (`critic/art/off_page.py`), report-only until the page-shapes fit law lands (D40): before
    that law, a stack that overflows one shape would kill a whole edition over a layout.
    This boundary refuses only what no rung and no fit can print: one text block whose own
    measured height exceeds the page's. A 500-word headline set as 250 lines on a cover is
    that case (the two services reds, 1 December), and no smaller step prints it whole.

    A page whose ink merely overhangs (the form renderer's full-page ground with a numeral
    past the foot) still composes: that is a layout for the fit law, not a lost paper.
    """
    foot = frame.height_px
    for page in page_plan.pages:
        for part in page.primitives:
            if part.type == "text" and part.h_px > foot:
                raise PageUnsettable(
                    f"page {page.n} sets {part.role} {round(part.h_px)}px tall in a {foot}px page"
                )


def compose_plans(
    *,
    style: Style,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frames: Sequence[str] = (),
    goodbye: str = "",
    variants: tuple[PlanVariant, ...] = (),
) -> CuratedPlans:
    """Compose and judge every frame the style declares, or the frames named here.

    A frame is composed on its own: the phone is not a scale of the sheet, it is a second
    plan, and ADR-0089 §3 stores one row per frame. The style's order is kept, because its
    first frame is the one the edition counts its pages on.
    """
    frame_ids = tuple(frames) or tuple(frame.frame_id for frame in style.frames)
    page_plans: dict[str, PagePlan] = {}
    critic: dict[str, Mapping[str, object]] = {}
    for frame_id in frame_ids:
        with _refused_at("compose"):
            page_plan = compose_book(
                style=style,
                plan=editorial,
                facts=facts,
                frame_id=frame_id,
                # The judge states the art law too (ORDER.md Layer 2): handed the three
                # documents the critic may read, its `axis_findings` writes every
                # art-direction finding onto the plan's carrier (C2).
                judge=RhythmJudge(style.judge_axes, style=style, editorial=editorial, facts=facts),
                goodbye=goodbye,
                variants=variants,
                sequence_reason=sequence_reason,
            )
            critic[frame_id] = as_dict(critique(page_plan, editorial, facts, style))
            _refuse_unsettable(
                next(frame for frame in style.frames if frame.frame_id == frame_id), page_plan
            )
        if page_plan.score is not None:
            bound = bind_score(page_plan.score, page_plan, page_plan.score.binding)
            bound_ok = bound.measured is not None
            # On a match, the bound record's `critic.sequence` replaces the pre-binding
            # reading by the same writer. On a refusal, keep that reading and add only
            # the mismatch reason: one contour, one decision, no duplicate prose.
            previous = (
                [one for one in page_plan.findings if one.code != "critic.sequence"]
                if bound_ok
                else list(page_plan.findings)
            )
            added = (
                bound.reasons[len(page_plan.score.reasons) :]
                if bound_ok
                else [one for one in bound.reasons if one.code == "critic.score_binding_mismatch"]
            )
            page_plan = page_plan.model_copy(
                update={
                    "score": bound if bound_ok else None,
                    "findings": [*previous, *added],
                }
            )
        page_plans[frame_id] = page_plan
    winner = next(
        (
            one.params.get("variant")
            for one in next(iter(page_plans.values())).findings
            if one.code == "arrangement.chosen"
        ),
        None,
    )
    chosen = editorial
    if variants and isinstance(winner, int) and 0 <= winner < len(variants):
        chosen = variants[winner].plan
    return CuratedPlans(editorial=chosen, page_plans=page_plans, critic=critic, facts=facts)


def stored_plans(plans: CuratedPlans) -> dict[str, dict[str, object]]:
    """One stored document per frame: the contract's own JSON, nothing added."""
    return {frame_id: plan.model_dump(mode="json") for frame_id, plan in plans.page_plans.items()}


def composer_plan(
    plans: CuratedPlans, left_out: Sequence[Mapping[str, object]] = ()
) -> dict[str, object]:
    """What `editions.composer_plan` holds: the editorial plan, the judge, what it refused.

    The summary is per frame — pages, badness, finding counts by rule, and how many items
    the engine could not read — and never the finding list: the record says what the paper
    costs, and the findings stay the dev tool's (step 3).

    `left_out` is the one thing a curated edition must never swallow: an item the engine
    could not read is named with the reason it was refused, so the omission can be found
    (design, anti-goals: "the edition hides an item with no way to find it").
    """
    refused = len(left_out)
    return {
        "editorial": plans.editorial.model_dump(mode="json"),
        "critic": {
            frame_id: {**summary, "left_out": refused} for frame_id, summary in plans.critic.items()
        },
        "left_out": [dict(entry) for entry in left_out],
    }


def frozen_style(style: Style) -> dict[str, object]:
    """What `editions.frozen_layout` holds for a curated edition: the style it was cut on.

    A legacy edition freezes its layout; a curated edition has no layout to freeze, so it
    freezes the style and the frames that drew it. The record carries no `schema` key, so
    the generated `layout_schema` column stays NULL: a curated edition has no legacy
    layout, and a number there would claim one.
    """
    return {
        "engine": CURATED,
        "style": {"name": style.name, "version": style.version},
        "frames": [
            {"frame_id": frame.frame_id, "width_px": frame.width_px, "height_px": frame.height_px}
            for frame in style.frames
        ],
    }


def item_rows(
    *, edition_id: uuid.UUID, user_id: uuid.UUID, plans: CuratedPlans
) -> list[dict[str, object]]:
    """One placement-less row per printed item, so reads and the article reader work.

    The plan draws the page; the row is what `item_reads.mark` and the article reader join
    (`edition_items` + `item_versions`). It carries no page and no placement column at all,
    because a row without a page is not a placement (ADR-0089 §5).

    `section_key` is the plan's own section — the rundown group the item belongs to
    (`read`, `watch`, `listen`, `ahead`) — and `position` its order within that section on
    the edition's own frame. The reasons are the editor's, so a row still says why the
    paper gave the item room.
    """
    sections = _sections(plans.facts)
    versions = {item_id: facts.version_id for item_id, facts in plans.facts.items()}
    reasons = {
        feature.item_id: [_stored_reason(reason) for reason in feature.reasons]
        for feature in plans.editorial.features
    }
    positions: dict[str, int] = {}
    rows: list[dict[str, object]] = []
    for item_id in _printed_items(plans.lead_frame):
        section = sections[item_id]
        position = positions.get(section, 0)
        positions[section] = position + 1
        rows.append(
            {
                "edition_id": edition_id,
                "user_id": user_id,
                "section_key": section,
                "position": position,
                "item_version_id": uuid.UUID(versions[item_id]),
                "display": {},
                "reasons": reasons.get(item_id) or [printed_reason(section)],
            }
        )
    return rows


def printed_reason(section: str) -> dict[str, object]:
    """The reason a listed item carries: the plan printed it in `section`.

    The editor states a *signal* for every feature, and none for the rows it lists
    beside one — a rundown line, a pairing, a notice. `edition_items.reasons` is
    non-empty by CHECK (AGENTS.md: a composer that returns an item without a reason is
    rejected), so such a row states the fact it can prove instead of borrowing a signal
    that did not fire: this section printed it, and no signal decided it.
    """
    return {"kind": "limit", "code": "printed", "params": {"section": section}}


def _sections(facts: Mapping[str, ItemFacts]) -> dict[str, str]:
    """Every item, and the section the paper prints it in.

    The plan's sections are the editor's groups — `read`, `watch`, `listen`, and `ahead`
    for what is still to come — and an item's group is its kind's (`RUNDOWN_GROUPS`, the
    editor's own table). It is not read from `EditorialPlan.rundown`: that list holds the
    items left *over*, so a paper with no rundown row has no groups at all while its
    features still print in one.
    """
    sections: dict[str, str] = {}
    for item_id, item in facts.items():
        sections[item_id] = next(
            (group for group in GROUP_ORDER if item.kind in RUNDOWN_GROUPS[group]), AHEAD
        )
    return sections


def _printed_items(plan: PagePlan) -> list[str]:
    """The items a page plan prints, in document order, once each."""
    printed: dict[str, None] = {}
    for page in plan.pages:
        for primitive in page.primitives:
            if primitive.item_id is not None:
                printed.setdefault(primitive.item_id, None)
    return list(printed)


def _stored_reason(reason: Any) -> dict[str, object]:
    """One contract reason as the stored shape (`{kind, code, params}`)."""
    return reason.model_dump(mode="json")


def _left_out(candidate: PoolCandidate, code: str, **params: object) -> dict[str, object]:
    """One item the engine could not read, in the shape every reason takes.

    Two codes: `no_adapter` (its source's plugin states nothing this engine can read, with
    the plugin named) and `facts` (its stored version states too little to make facts, with
    the exception's class name and nothing it said). The sentence `build_facts` raises is
    written for a developer and can name item text, so it stays in the log: a stored reason
    is `{kind, code, params}` and no prose.
    """
    return {
        "item_id": str(candidate.ref.item_id),
        "reason": {"kind": "refusal", "code": code, "params": params},
    }


def _stored(
    candidate: PoolCandidate,
    *,
    outlet: str | None,
    plugin_id: str,
    stated_name: str | None = None,
) -> StoredVersion:
    """One pool candidate as the facts builder reads it: one immutable version."""
    return StoredVersion(
        item_id=str(candidate.ref.item_id),
        version_id=str(candidate.ref.item_version_id),
        source_id=str(candidate.source_id),
        plugin_id=plugin_id,
        type=candidate.item_type,
        payload=candidate.payload,
        title=candidate.title,
        url=candidate.url,
        published_at=candidate.ref.published_at,
        outlet=outlet,
        stated_name=stated_name,
    )


class CuratedComposeService:
    """The curated run for one paper. Reads only: no row is written here.

    The reader is named at construction, as every scoped repository is
    (`repositories/base.py`), so no read here can reach another reader's rows.
    """

    def __init__(
        self, session: AsyncSession, *, user_id: uuid.UUID, style_name: str = STYLE_NAME
    ) -> None:
        self._reads = EditionReadRepo(session)
        self._history = CuratedHistoryRepo(session, user_id=user_id)
        self._plugins = SourcePluginRepo(session, user_id=user_id)
        self._style_name = style_name

    async def run(self, profile: Profile, *, now: datetime) -> CuratedRun:
        """Decide one curated edition: its header, its facts, its plan, its pages."""
        sources = await self._reads.load_sources(profile_id=profile.id, user_id=profile.user_id)
        loaded = await self._reads.load_pool(
            profile_id=profile.id,
            user_id=profile.user_id,
            source_ids=[source.source_id for source in sources],
            now=now,
        )
        number, day, frozen_sources = await edition_header(
            self._reads,
            profile=profile,
            sources=sources,
            pool=loaded.candidates,
            refused=loaded.refused_counts,
            now=now,
        )
        style = load_style(self._style_name)
        candidates, capped = cap_source_pool(loaded.candidates, sources)
        facts, left_out = await self.facts(candidates, sources)
        left_out.extend(capped)
        edition_id = uuid.uuid4()
        source_by_item = {
            str(candidate.ref.item_id): str(candidate.source_id) for candidate in loaded.candidates
        }
        capped_counts: dict[str, int] = {}
        for entry in capped:
            source_id = source_by_item[str(entry["item_id"])]
            capped_counts[source_id] = capped_counts.get(source_id, 0) + 1
        variants = await self.editorial_set(
            profile=profile,
            now=now,
            day=day,
            edition_id=edition_id,
            facts=facts,
            sources=sources,
            capped=capped_counts,
            words_per_minute=style.words_per_minute,
            cut_rule=style.body_cut,
            style=style,
        )
        return CuratedRun(
            edition_id=edition_id,
            number=number,
            local_date=day,
            frozen_sources=frozen_sources,
            frozen_layout=frozen_style(style),
            plans=compose_plans(
                style=style,
                editorial=variants.variants[0].plan,
                facts=facts,
                goodbye=goodbye_words(getattr(profile, "schedule", None), now),
                variants=variants.variants,
            ),
            left_out=tuple(left_out),
        )

    async def facts(
        self, candidates: Sequence[PoolCandidate], sources: Sequence[Source]
    ) -> tuple[dict[str, ItemFacts], list[dict[str, object]]]:
        """The pool as facts, by item id, in the pool's own order.

        An item whose stored version states nothing printable — no title, a body the
        builder cannot measure — is not material: it is left out of the pool the editor
        reads, the way the paywall gate already leaves out a body the paper cannot prove
        is whole (`app.composition.paywall`). An engine that refused the whole paper for
        one unprintable item would let one source stop the paper. A plugin with no
        adapter of its own is not unprintable: the builder reads the item envelope
        (`facts.adapters.generic`), so plan §8.0's "any plugin prints" holds here too.
        """
        outlets = {source.source_id: source.name for source in sources}
        stated_names = {source.source_id: source.stated_name for source in sources}
        plugins = await self._plugins.plugins([source.source_id for source in sources])
        built: dict[str, ItemFacts] = {}
        left_out: list[dict[str, object]] = []
        versions = [
            _stored(
                candidate,
                outlet=outlets.get(candidate.source_id),
                plugin_id=plugins[candidate.source_id],
                stated_name=stated_names.get(candidate.source_id),
            )
            for candidate in candidates
        ]
        source_pictures = source_picture_posts(versions)
        named = names_by_host(versions)
        for candidate, stored in zip(candidates, versions, strict=True):
            try:
                facts = build_facts(
                    stored,
                    siblings=tuple(name for name in outlets.values() if name),
                    source_pictures=source_pictures,
                    named_hosts=named,
                )
            except FactsError as error:
                left_out.append(_left_out(candidate, "facts", error_type=type(error).__name__))
                continue
            built[facts.item_id] = facts
        return built, left_out

    async def _edition(
        self,
        *,
        profile: Profile,
        now: datetime,
        day: date,
        edition_id: uuid.UUID,
        facts: Mapping[str, ItemFacts],
        sources: Sequence[Source],
        capped: Mapping[str, int] | None = None,
    ) -> Edition:
        """The editor's input: default preset, no favourites, one week of history."""
        memory = await self._history.read(
            profile_id=profile.id, since=now - timedelta(days=HISTORY_DAYS)
        )
        source_names = {str(source.source_id): source.name for source in sources}
        return Edition(
            edition_id=str(edition_id),
            date=day,
            pool=list(facts.values()),
            reader_name=profile.name,
            facts_version=SCHEMA_VERSION,
            history=History(featured=memory.featured, opened=memory.opened),
            source_desks={str(source.source_id): source.desk for source in sources},
            source_treatment={str(source.source_id): source.treatment for source in sources},
            capped_sources={
                source: (source_names[source], count) for source, count in (capped or {}).items()
            },
        )

    async def editorial(
        self,
        *,
        profile: Profile,
        now: datetime,
        day: date,
        edition_id: uuid.UUID,
        facts: Mapping[str, ItemFacts],
        sources: Sequence[Source],
        capped: Mapping[str, int] | None = None,
        words_per_minute: int = 238,
        cut_rule: CutRule,
        style: Style | None = None,
    ) -> EditorialPlan:
        """This cut's editorial plan, for callers that need only one answer."""
        day_edition = await self._edition(
            profile=profile,
            now=now,
            day=day,
            edition_id=edition_id,
            facts=facts,
            sources=sources,
            capped=capped,
        )
        with _refused_at("edit"):
            return edit(
                day_edition,
                words_per_minute=words_per_minute,
                cut_rule=cut_rule,
                style=style,
            )

    async def editorial_set(
        self,
        *,
        profile: Profile,
        now: datetime,
        day: date,
        edition_id: uuid.UUID,
        facts: Mapping[str, ItemFacts],
        sources: Sequence[Source],
        capped: Mapping[str, int] | None = None,
        words_per_minute: int = 238,
        cut_rule: CutRule,
        style: Style | None = None,
    ) -> PlanSet:
        """The incumbent and every admissible form and lead of this one day."""
        day_edition = await self._edition(
            profile=profile,
            now=now,
            day=day,
            edition_id=edition_id,
            facts=facts,
            sources=sources,
            capped=capped,
        )
        with _refused_at("edit"):
            return make_plan_set(
                day_edition,
                words_per_minute=words_per_minute,
                cut_rule=cut_rule,
                style=style,
            )
