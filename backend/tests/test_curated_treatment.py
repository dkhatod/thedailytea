"""A paper's treatment of one source: feature it always, or list it only.

The owner's decision (plan §8.0, "Settings at scale", migration 0022): the reader sets
one treatment on **the paper's link to a source** (`profile_sources.treatment`), so the
same source can be featured in one paper and listed in another. Two values, and each is
a rule the editor must keep:

- **`list_only`** — never a feature and never the lead. The item still prints, as a
  rundown row that says why (`treatment.list_only`).
- **`always_feature`** — a feature candidate before the rest, within its desk's share and
  never past the sitting's minutes. It states `treatment.always_feature`.

Both editor paths are tested: the legacy plan and the desk plan.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.editorial import EditorialPlan, Preset
from app.curated.editor import PRESETS
from app.repositories.editions import EditionReadRepo
from app.services import curated_compose
from tests.compose_fixtures import link_source, seed_profile, seed_source
from tests.curated_editor_fixtures import WHEN, edit, edition, facts, featured
from tests.support import make_user
from tests.test_curated_compose_db import compose, paper

pytestmark = pytest.mark.slow


def codes(plan: EditorialPlan, item_id: str) -> list[str]:
    """Every reason code stated for one item, wherever the plan states it."""
    codes: list[str] = []
    for feature in plan.features:
        if feature.item_id == item_id:
            codes.extend(reason.code for reason in feature.reasons)
    if item_id in plan.rundown_reasons:
        codes.append(plan.rundown_reasons[item_id].code)
    return codes


def rows(plan: EditorialPlan) -> list[str]:
    """Every rundown row id, in the plan's order."""
    return [item_id for group in plan.rundown for item_id in group.item_ids]


# --- The legacy path -----------------------------------------------------------


def test_a_list_only_source_is_never_featured_and_says_why() -> None:
    """The reader asked for it listed: it is a row, not a story."""
    plan = edit(
        edition(
            facts("kept", minutes=10),
            facts("listed", minutes=10, source="src2", creator="Bea", outlet="Market"),
            source_treatment={"src2": "list_only"},
        )
    )
    assert "listed" not in featured(plan)
    assert plan.lead != "listed"
    assert "listed" in rows(plan)
    assert "treatment.list_only" in codes(plan, "listed")


def test_a_list_only_source_is_a_row_even_when_it_is_the_only_item() -> None:
    """Negative control on the fallback: `_one_brief` must not reach a list-only item."""
    plan = edit(
        edition(
            facts("listed", minutes=10, source="src2"),
            facts("brief", minutes=1, source="src3", creator="Cy"),
            source_treatment={"src2": "list_only"},
        )
    )
    assert featured(plan) == ["brief"]
    assert "listed" in rows(plan)


def test_an_always_feature_source_is_picked_before_a_fresher_item() -> None:
    """The reader's instruction outranks freshness: it is the first candidate."""
    plan = edit(
        edition(
            facts("star", minutes=4, source="src2", published=WHEN - timedelta(days=2)),
            facts("newer", minutes=4, source="src3", creator="Cy"),
            preset=PRESETS["Morning tea"],
            source_treatment={"src2": "always_feature"},
        )
    )
    assert featured(plan) == ["star"]
    assert "treatment.always_feature" in codes(plan, "star")


def test_an_always_feature_item_never_goes_past_the_sitting() -> None:
    """Negative control: the instruction is a preference, not a bigger sitting.

    Since ADR-0088 amendment 13 (one honest cut) a long article prints as an edited
    cut, priced at what it shows (`editor/modes.read_cost`, owner ruling 30 November),
    never at its whole stated length. So the sixty-minute always-feature item is the
    first candidate and does feature — cut at a break to the featured window, a few
    minutes — and the five-minute sitting still holds what it prints. It never spends
    the sitting whole, however much the reader wants it featured. The fixture states
    the words its minutes claim (60 min at the house reading speed), so the stated
    length and the printed body agree as they do in real facts.
    """
    plan = edit(
        edition(
            facts("long", minutes=60, words=60 * 238, source="src2"),
            facts("plain", minutes=4, source="src4", creator="Di"),
            preset=Preset(time="short", lean="read", articles="full", medium="screen"),
            source_treatment={"src2": "always_feature"},
        )
    )
    assert featured(plan)[0] == "long"
    assert "treatment.always_feature" in codes(plan, "long")
    long_feature = next(feature for feature in plan.features if feature.item_id == "long")
    assert long_feature.cut is not None and long_feature.cut.kind == "at_break"
    # The priced print fits the five-minute (`short`) sitting, with room to spare.
    assert long_feature.cut.body_words <= 5 * 238


def test_a_source_with_no_treatment_keeps_the_ordinary_order() -> None:
    """Negative control: silence is not a treatment."""
    plan = edit(
        edition(
            facts("star", minutes=4, source="src2", published=WHEN - timedelta(days=2)),
            facts("newer", minutes=4, source="src3", creator="Cy"),
            preset=PRESETS["Morning tea"],
        )
    )
    assert featured(plan) == ["newer"]
    assert plan.rundown_reasons == {}


# --- The desk path -------------------------------------------------------------


def test_a_treatment_holds_on_the_desk_path_too() -> None:
    """Both paths obey the reader: a list-only row, and an always-first feature."""
    plan = edit(
        edition(
            facts("news", minutes=4, source="src1", published=WHEN, outlet="News"),
            facts("listed", minutes=6, source="src2", creator="Bea", outlet="Market"),
            facts("star", minutes=4, source="src3", creator="Cy", outlet="Town hall"),
            preset=PRESETS["Weekend"],
            source_desks={"src1": "news", "src2": "more", "src3": "local"},
            source_treatment={"src2": "list_only", "src3": "always_feature"},
        )
    )
    assert "listed" not in featured(plan)
    assert "treatment.list_only" in codes(plan, "listed")
    assert "star" in featured(plan)
    assert "treatment.always_feature" in codes(plan, "star")


# --- The store -----------------------------------------------------------------


async def test_source_treatment_is_read_per_paper_and_user(session: AsyncSession) -> None:
    """The treatment lives on the paper's link, not on the source."""
    user = await make_user(session)
    other = await make_user(session)
    paper_a = await seed_profile(session, user_id=user)
    paper_b = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="market")
    for profile_id in (paper_a, paper_b):
        await link_source(
            session, user_id=user, profile_id=profile_id, source_id=source, alias="market"
        )
    await session.execute(
        text(
            "UPDATE profile_sources SET treatment = 'list_only'"
            " WHERE profile_id = :p AND user_id = :u"
        ),
        {"p": paper_a, "u": user},
    )
    repo = EditionReadRepo(session)
    assert (await repo.load_sources(profile_id=paper_a, user_id=user))[0].treatment == "list_only"
    assert (await repo.load_sources(profile_id=paper_b, user_id=user))[0].treatment is None
    assert await repo.load_sources(profile_id=paper_a, user_id=other) == []


async def test_compose_passes_the_paper_treatment_to_the_editor(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The service reads it in the same scoped query as the desk, and hands it over."""
    user = await make_user(session)
    profile = await paper(session, user_id=user)
    result = await session.execute(
        text(
            "UPDATE profile_sources SET treatment = 'list_only'"
            " WHERE profile_id = :p RETURNING source_id"
        ),
        {"p": profile},
    )
    source_id = result.scalar_one()
    # As in test_curated_desk_source_db: the service hands the Edition to
    # `make_plan_set` via `editorial_set` (ADR-0088 amendment 16), the current seam.
    real_edit = curated_compose.make_plan_set
    received = []

    def observe(edition, **kwargs):
        received.append(dict(edition.source_treatment))
        return real_edit(edition, **kwargs)

    monkeypatch.setattr(curated_compose, "make_plan_set", observe)
    await compose(session, profile)
    assert received == [{str(source_id): "list_only"}]
