"""The curated engine: a paper's pool in, one edition's plans out.

Row values belong to `edition_publish` and statements to the repositories; nothing commits.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.compose_families import OnStage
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
from app.curated.flow import FlowError
from app.curated.flow import compose as compose_book
from app.curated.flow.book import printed_cut_ends
from app.curated.flow.picture_binding import require_proven_pictures
from app.curated.flow.placement_errors import ExhibitPlateTooTall, PageUnsettable, unsettable_block
from app.curated.flow.stage_timer import StageTotals, timed
from app.curated.runtime import fanout as fanout_mod
from app.repositories.curated_history import CuratedHistoryRepo, CuratedMemory
from app.repositories.editions import EditionReadRepo, PoolCandidate, Profile, Source
from app.repositories.profile_desks import DeskChoice, ProfileDeskRepository
from app.repositories.source_plugins import SourcePluginRepo

# The record this engine writes is derived in its own module; these names stay importable here
# because the service's callers (and the API) reach them through it (moved, not copied).
from app.services.curated_record import (
    composer_plan,
    item_rows,
    printed_reason,
    stored_plans,
)
from app.services.paper_desks import editor_choices
from thedailytea_sdk.manifest import PluginDeclarations

if TYPE_CHECKING:
    from app.services.curated_recipe import EditorialRecipeBasis
from app.services.source_cap import SOURCE_POOL_CAP as SOURCE_POOL_CAP
from app.services.source_cap import cap_source_pool as cap_source_pool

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
        return str(getattr(error, "code", "flow"))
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
    font_records: tuple[dict[str, object], ...] = ()
    #: Every pool item the engine could not read, and why. Never silent: an edition that
    #: hides an item with no way to find it is the design's anti-goal, so the record says
    #: which items it left out and the critic's summary counts them.
    left_out: tuple[Mapping[str, object], ...] = ()
    replay_basis: EditorialRecipeBasis | None = None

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
    """Compose and judge every frame the style declares, or the frames named here."""
    page_plans: dict[str, PagePlan] = {}
    critic: dict[str, Mapping[str, object]] = {}
    words: dict[str, int] = {}
    with StageTotals(on_stage) as stages:
        with timed(stages.sink, "compose.setup"):
            frame_ids = tuple(frames) or tuple(frame.frame_id for frame in style.frames)
        for frame_id in frame_ids:
            with _refused_at("compose"):
                page_plan = compose_book(
                    style=style,
                    plan=editorial,
                    facts=facts,
                    frame_id=frame_id,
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
                require_proven_pictures(page_plan, facts)
                with timed(stages.sink, "compose.critic"):
                    critic[frame_id] = as_dict(critique(page_plan, editorial, facts, style))
                with timed(stages.sink, "compose.finish"):
                    if not words:
                        words = printed_cut_ends(page_plan)
                    _refuse_unsettable(
                        next(frame for frame in style.frames if frame.frame_id == frame_id),
                        page_plan,
                    )
            if page_plan.score is not None:
                with timed(stages.sink, "compose.finish"):
                    bound = bind_score(page_plan.score, page_plan, page_plan.score.binding)
                    bound_ok = bound.measured is not None
                    previous = (
                        [one for one in page_plan.findings if one.code != "critic.sequence"]
                        if bound_ok
                        else list(page_plan.findings)
                    )
                    added = (
                        bound.reasons[len(page_plan.score.reasons) :]
                        if bound_ok
                        else [
                            one
                            for one in bound.reasons
                            if one.code == "critic.score_binding_mismatch"
                        ]
                    )
                    page_plan = page_plan.model_copy(
                        update={
                            "score": bound if bound_ok else None,
                            "findings": [*previous, *added],
                        }
                    )
            page_plans[frame_id] = page_plan
        with timed(stages.sink, "compose.setup"):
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
        followed: Style | None = None,
        trigger: str = "manual",
        slot: datetime | None = None,
        pinned_timezone: str | None = None,
    ) -> CuratedRun:
        """Decide one curated edition: its header, its facts, its plan, its pages."""
        from app.services.curated_inputs import capture_inputs, compose_run

        inputs = await capture_inputs(
            self,
            profile=profile,
            now=now,
            trigger=trigger,
            slot=slot,
            pinned_timezone=pinned_timezone,
        )
        return await compose_run(
            self,
            inputs,
            now=now,
            fullest_desk=fullest_desk,
            followed=followed,
            on_stage=on_stage,
        )

    async def facts(
        self,
        candidates: Sequence[PoolCandidate],
        sources: Sequence[Source],
        *,
        plugin_ids: Mapping[uuid.UUID, str] | None = None,
        declarations: Mapping[str, PluginDeclarations] | None = None,
        frozen_picture_facts: Mapping[str, str] | None = None,
    ) -> tuple[dict[str, ItemFacts], list[dict[str, object]]]:
        """The pool as facts, by item id, in the pool's own order."""
        from app.services.curated_inputs import build_facts

        return await build_facts(
            self,
            candidates,
            sources,
            plugin_ids=plugin_ids,
            declarations=declarations,
            frozen_picture_facts=frozen_picture_facts,
        )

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
        memory: CuratedMemory | None = None,
        choices: Sequence[DeskChoice] | None = None,
    ) -> Edition:
        """The editor's input: default preset, no favourites, one week of history."""
        if memory is None:
            memory = await self._history.read(
                profile_id=profile.id, since=now - timedelta(days=HISTORY_DAYS)
            )
        source_names = {str(source.source_id): source.name for source in sources}
        source_desks = {str(source.source_id): source.desk for source in sources}
        listed = await self._desks.list(profile.id) if choices is None else choices
        chosen = editor_choices(listed, style)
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
                reader_desks=chosen.reader_desks,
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
            desk_reader=chosen.reader_desks,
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
            style=style,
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
        memory: CuratedMemory | None = None,
        choices: Sequence[DeskChoice] | None = None,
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
            memory=memory,
            choices=choices,
        )
        with _refused_at("edit"):
            return make_plan_set(
                day_edition,
                words_per_minute=words_per_minute,
                cut_rule=cut_rule,
                style=style,
                executor=executor,
            )
