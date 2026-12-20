"""The curated engine in the product path: a paper's pool in, one edition's plans out.

Step 5 of `docs/archive/curated-edition-implementation-plan-2026-11.md`; the chain the
step-5 scout mapped: the pool -> `facts.build_facts` -> `editor.edit` -> `flow.book.compose`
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
legacy row under a `curated` flag would be a label outranking evidence (ADR-0089 §2).
There is no fallback here.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.compose_families import OnStage, compose_workers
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
    EditError,
    Edition,
    History,
    PreviewPresetRefused,
    edit,
)
from app.curated.editor.desks import desk_items, stated_rooms
from app.curated.editor.edition_plan import PlanSet, PlanVariant, make_plan_set
from app.curated.errors import Refusal
from app.curated.facts import FactsError
from app.curated.facts.dividers import source_picture_posts
from app.curated.facts.source_names import names_by_host
from app.curated.flow import FlowError
from app.curated.flow import compose as compose_book
from app.curated.flow.book import printed_cut_ends
from app.curated.flow.furniture.end import goodbye_words
from app.curated.flow.placement_errors import ExhibitPlateTooTall, PageUnsettable, unsettable_block
from app.curated.flow.stage_timer import StageTotals, timed
from app.curated.runtime import fanout as fanout_mod
from app.curated.styles import load_style
from app.repositories.curated_history import CuratedHistoryRepo
from app.repositories.editions import EditionReadRepo, PoolCandidate, Profile, Source
from app.repositories.profile_desks import ProfileDeskRepository
from app.repositories.source_plugins import SourcePluginRepo
from app.services.curated_facts import _left_out as _left_out
from app.services.curated_facts import _stored as _stored
from app.services.curated_facts import facts_context_key, facts_with_memo

# The record this engine writes is derived in its own module; these names stay importable here
# because the service's callers (and the API) reach them through it (moved, not copied).
from app.services.curated_record import (
    composer_plan,
    frozen_style,
    item_rows,
    printed_reason,
    stored_plans,
)
from app.services.edition_header import edition_header
from app.services.paper_desks import editor_choices, followed_style
from app.services.picture_facts_resolve import with_stored_facts

#: The record's own derivations stay importable from here: callers reach them through the
#: service that writes the row (the API and `test_curated_order_independence` do).
__all__ = [
    "CuratedComposeService",
    "CuratedFailure",
    "CuratedPlans",
    "CuratedQuestionRefused",
    "CuratedRun",
    "cap_source_pool",
    "compose_plans",
    "composer_plan",
    "frozen_style",
    "item_rows",
    "printed_reason",
    "stored_plans",
]

#: The value `profiles.composer` carries when this engine composes the paper (ADR-0089 §1).
CURATED = "curated"

#: The prefix `composer_version` carries when a curated plan is stored (ADR-0089 §4).
ENGINE_PREFIX = f"{CURATED}/"

#: The style a paper composes with. One style ships today; choosing one is step 6's.
STYLE_NAME = "magazine"

#: How far back the editor remembers (plan §8.0): the last week's paper and reads.
HISTORY_DAYS = 7

#: Every reason about which engine decided uses this kind.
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


class CuratedQuestionRefused(ValueError):
    """A preview question the curated engine cannot answer without giving the wrong answer.

    `fullest` is answered one desk at a time — that desk's own history is dropped and every
    other desk prints what it prints today — so a question that names no desk has no answer:
    drawing today's paper under the fullest name is the one thing a preview must never do.
    `sketch` and a draft `layout` were the legacy engine's questions: the curated engine
    composes the reader's own supply and never draws an unsaved layout, so it refuses them.
    """

    code = "curated-question-refused"

    def __init__(self, question: str) -> None:
        self.question = question
        super().__init__(f"the curated engine cannot answer the `{question}` question")

    @property
    def reason(self) -> dict[str, object]:
        """The refusal in the shape every reason takes (`{kind, code, params}`)."""
        return {"kind": REASON_KIND, "code": self.code, "params": {"question": self.question}}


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

    The general law — no page carries ink below its foot — is the report-only judge finding
    `critic/art/off_page.py` until the page-shapes fit law lands (D40). This boundary refuses
    only what no rung and no fit can print, and `unsettable_block` is its one reader.
    """
    found = unsettable_block(page_plan.pages, frame.height_px)
    if found is None:
        return
    page, role, height = found
    if page.section in ("exhibit", "cover") or any(
        str(one.group_id or "").startswith(("exhibit:", "plate:")) for one in page.primitives
    ):
        # ADR-0088 amendment 08: a keyed exhibit plate that cannot fit a fresh page is its
        # own refusal, not the generic page-unsettable fault.
        raise ExhibitPlateTooTall(
            f"page {page.n} sets the exhibit {role} {round(height)}px tall in a "
            f"{frame.height_px}px page"
        )
    raise PageUnsettable(
        f"page {page.n} sets {role} {round(height)}px tall in a {frame.height_px}px page"
    )


def compose_plans(
    *,
    style: Style,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frames: Sequence[str] = (),
    goodbye: str = "",
    variants: tuple[PlanVariant, ...] = (),
    on_stage: OnStage | None = None,
    executor: fanout_mod.Executor | None = None,
) -> CuratedPlans:
    """Compose and judge every frame the style declares, or the frames named here.

    A frame is composed on its own: the phone is not a scale of the sheet, it is a second
    plan, and ADR-0089 §3 stores one row per frame. The style's order is kept, because its
    first frame is the one the edition counts its pages on — so that frame decides the words
    (each cut story's printed end, `cut_ends`) and every later frame lays the same words out
    (rulings D128/D134).
    """
    frame_ids = tuple(frames) or tuple(frame.frame_id for frame in style.frames)
    page_plans: dict[str, PagePlan] = {}
    critic: dict[str, Mapping[str, object]] = {}
    #: The print frame's decision: empty until its own plan is composed.
    words: dict[str, int] = {}
    with StageTotals(on_stage) as stages:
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
                    judge=RhythmJudge(
                        style.judge_axes, style=style, editorial=editorial, facts=facts
                    ),
                    goodbye=goodbye,
                    variants=variants,
                    sequence_reason=sequence_reason,
                    cut_ends=words or None,
                    on_stage=stages.sink,
                    executor=executor,
                )
                if not words:
                    words = printed_cut_ends(page_plan)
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
                    else [
                        one for one in bound.reasons if one.code == "critic.score_binding_mismatch"
                    ]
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


class CuratedComposeService:
    """The curated run for one paper. Reads only: no row is written here.

    The reader is named at construction, as every scoped repository is
    (`repositories/base.py`), so no read here can reach another reader's rows.
    """

    def __init__(
        self, session: AsyncSession, *, user_id: uuid.UUID, style_name: str = STYLE_NAME
    ) -> None:
        self._session = session
        self._reads = EditionReadRepo(session)
        self._history = CuratedHistoryRepo(session, user_id=user_id)
        self._plugins = SourcePluginRepo(session, user_id=user_id)
        self._desks = ProfileDeskRepository(session, user_id=user_id)
        self._style_name = style_name

    async def run(
        self,
        profile: Profile,
        *,
        now: datetime,
        fullest_desk: str | None = None,
        on_stage: OnStage | None = None,
    ) -> CuratedRun:
        """Decide one curated edition: its header, its facts, its plan, its pages.

        `fullest_desk` is the preview's second question (composition-engine.md §5): one desk
        shown without the paper's memory of it. It is the only desk whose history is dropped;
        every other desk, and the 7-day carry-over rule itself, print what they print today.
        """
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
        with timed(on_stage, "compose.facts"):
            facts, left_out = await self.facts(candidates, sources)
        left_out.extend(capped)
        style = await followed_style(
            self._session, user_id=profile.user_id, profile_id=profile.id, style=style
        )
        edition_id = uuid.uuid4()
        source_by_item = {
            str(candidate.ref.item_id): str(candidate.source_id) for candidate in loaded.candidates
        }
        capped_counts: dict[str, int] = {}
        for entry in capped:
            source_id = source_by_item[str(entry["item_id"])]
            capped_counts[source_id] = capped_counts.get(source_id, 0) + 1
        executor = fanout_mod.executor(compose_workers())
        with timed(on_stage, "compose.editorial"):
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
                fullest_desk=fullest_desk,
                executor=executor,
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
                on_stage=on_stage,
                executor=executor,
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
        is whole (`app.core.paywall`). An engine that refused the whole paper for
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
        # A version whose picture a spent allowance never measured is not a version without a
        # picture: the facts belong to the address (ADR-0127), so the store answers for it here,
        # in the service, and the builder stays a function of the payload.
        versions = [
            replace(stored, payload=with_stored_facts(stored.payload)) for stored in versions
        ]
        source_pictures = source_picture_posts(versions)
        named = names_by_host(versions)
        siblings = tuple(name for name in outlets.values() if name)
        context_key = facts_context_key(source_pictures, named, siblings)
        for candidate, stored in zip(candidates, versions, strict=True):
            try:
                facts = facts_with_memo(
                    stored,
                    siblings=siblings,
                    source_pictures=source_pictures,
                    named_hosts=named,
                    context_key=context_key,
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
        fullest_desk: str | None = None,
        cut_rule: CutRule | None = None,
        style: Style | None = None,
    ) -> Edition:
        """The editor's input: default preset, no favourites, one week of history.

        `fullest_desk` is the preview's second question: that desk's own items lose the
        paper's memory of them, and every other desk keeps it. Only `featured` and `opened`
        are dropped, so the carry-over rule still applies — history off is not a window
        opened.
        """
        memory = await self._history.read(
            profile_id=profile.id, since=now - timedelta(days=HISTORY_DAYS)
        )
        source_names = {str(source.source_id): source.name for source in sources}
        source_desks = {str(source.source_id): source.desk for source in sources}
        chosen = editor_choices(await self._desks.list(profile.id))
        rooms = {**stated_rooms(source_desks), **chosen.rooms}
        history = History(featured=memory.featured, opened=memory.opened)
        if fullest_desk is not None:
            forgotten = desk_items(
                facts.values(),
                desk=fullest_desk,
                source_desks=source_desks,
                cut_rule=cut_rule,
                style=style,
                rooms=rooms,
                hidden=chosen.hidden,
                order=chosen.order,
            )
            history = History(
                featured={k: v for k, v in memory.featured.items() if k not in forgotten},
                opened=frozenset(one for one in memory.opened if one not in forgotten),
            )
        return Edition(
            edition_id=str(edition_id),
            date=day,
            pool=list(facts.values()),
            reader_name=profile.name,
            facts_version=SCHEMA_VERSION,
            history=history,
            source_desks=source_desks,
            desk_rooms=rooms,
            desk_hidden=chosen.hidden,
            desk_order=chosen.order,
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
        fullest_desk: str | None = None,
        executor: fanout_mod.Executor | None = None,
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
            fullest_desk=fullest_desk,
            cut_rule=cut_rule,
            style=style,
        )
        with _refused_at("edit"):
            return make_plan_set(
                day_edition,
                words_per_minute=words_per_minute,
                cut_rule=cut_rule,
                style=style,
                executor=executor,
            )
