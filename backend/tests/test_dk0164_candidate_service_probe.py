"""Service characterization of candidate selection under a test-only tile guard."""

import inspect
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

import app.composition.plan as planner
import app.composition.walk as walk
from app.composition.page_bounds import MIN_MEASURE_CHARS
from app.composition.page_measure import measure_of, text_columns
from app.composition.page_snapshot import PageContractError
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("reject_invalid", [False, True])
async def test_tile_guard_can_expose_invalid_narrow_candidate_in_service(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, reject_invalid: bool
) -> None:
    # In this one-item fixture, simulating the proposed safety rule needs no
    # subset optimizer: cut only when an attempted new page makes no progress.
    # This patch is diagnostic, not a production recovery implementation.
    source = inspect.getsource(walk._place_tile)
    needle = "            walk.paper = opened\n            continue"
    assert source.count(needle) == 1
    replacement = """            if opened == walk.paper:
                for tile in items[index:]:
                    walk.cut(tile, CUT_MOVED_FOR_SPACE, section=section.key,
                             block=block.key, reason="grid_opening_experiment")
                return
            walk.paper = opened
            continue"""
    namespace = dict(vars(walk))
    # The source comes only from the checked-in composer, never user input.
    exec(source.replace(needle, replacement), namespace)  # noqa: S102
    monkeypatch.setattr(walk, "_place_tile", namespace["_place_tile"])

    if reject_invalid:
        # Test-only filter implements just the exact tile measure condition;
        # it does not establish that all page-contract rules are satisfied.
        solver_source = inspect.getsource(planner._solve_once)
        trial = "            trial = _fit_section(walk, section, pattern, opens_paper=index == 0)\n"
        assert solver_source.count(trial) == 1
        solver_source = solver_source.replace(
            trial,
            trial
            + """            if any(
                p.role == "tile" and measure_of(
                    p.col_span, text_columns(p.col_span), type_spec,
                    content_width_px=geometry.content_width_px,
                    columns=geometry.columns, gutter_px=geometry.gutter_px,
                ) < MIN_MEASURE_CHARS
                for p in trial.placed[len(walk.placed):]
            ):
                continue
""",
        )
        solver_source = solver_source.replace(
            "        if best_walk is not None:\n            walk = best_walk",
            "        if best_walk is None:\n"
            '            raise RuntimeError("no valid candidate")\n'
            "        walk = best_walk",
        )
        solver_namespace = dict(vars(planner)) | {
            "measure_of": measure_of,
            "text_columns": text_columns,
            "MIN_MEASURE_CHARS": MIN_MEASURE_CHARS,
        }
        # This diagnostic recompiles the checked-in solver, not user input.
        exec(solver_source, solver_namespace)  # noqa: S102
        monkeypatch.setattr(planner, "_solve_once", solver_namespace["_solve_once"])

    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Candidate progress probe",
        "sections": [
            {
                "key": "front",
                "title": "Front",
                "feed": {"aliases": ["alpha", "beta"]},
                "blocks": [
                    {"key": "lead", "selection": {"feed": {"aliases": ["alpha"]}}},
                    {
                        "key": "videos",
                        "selection": {"feed": {"aliases": ["beta"]}, "media": "video"},
                    },
                ],
            }
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="lead",
        title="Lead",
        url="https://example.com/lead",
        published_at=NOW - timedelta(minutes=1),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="video",
        title="Video",
        url="https://example.com/video",
        published_at=NOW - timedelta(minutes=1),
        item_type="video",
        payload={"image": {"url": "https://example.com/tall", "width": 1, "height": 5}},
    )

    if reject_invalid:
        edition = await _compose(session, profile)
        rows = (
            (
                await session.execute(
                    text(
                        "SELECT section_key FROM edition_items WHERE edition_id=:e AND user_id=:u"
                    ),
                    {"e": edition, "u": user},
                )
            )
            .scalars()
            .all()
        )
        cuts = (
            (
                await session.execute(
                    text("SELECT reasons FROM edition_cuts WHERE edition_id=:e AND user_id=:u"),
                    {"e": edition, "u": user},
                )
            )
            .scalars()
            .all()
        )
        assert rows == ["front"]
        assert len(cuts) == 1 and cuts[0][0]["params"]["reason"] == "grid_opening_experiment"
    else:
        with pytest.raises(PageContractError, match="measure"):
            await _compose(session, profile)
    editions = await session.scalar(
        text("SELECT count(*) FROM editions WHERE profile_id = :p AND user_id = :u"),
        {"p": profile, "u": user},
    )
    seen = await session.scalar(
        text("SELECT count(*) FROM profile_item_seen WHERE profile_id = :p AND user_id = :u"),
        {"p": profile, "u": user},
    )
    assert editions == seen == (1 if reject_invalid else 0)


@pytest.mark.parametrize("adaptive", [False, True])
async def test_pinned_narrow_grid_service_experiment(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, adaptive: bool
) -> None:
    if adaptive:
        # Test-only adaptive column count. It changes grid presentation and has
        # not been reviewed as a production behavior or checked in the browser.
        source = inspect.getsource(walk._place_tile)
        needle = "    across = 3 if span >= 9 else 2"
        assert source.count(needle) == 1
        source = source.replace(
            needle,
            """    floor = min_reading_span(
        walk.spec, content_width_px=walk.geometry.content_width_px,
        columns=walk.geometry.columns, gutter_px=walk.geometry.gutter_px)
    across = min(3 if span >= 9 else 2, max(1, span // floor))""",
        )
        namespace = dict(vars(walk))
        # This diagnostic recompiles the checked-in tile walker, not user input.
        exec(source, namespace)  # noqa: S102
        monkeypatch.setattr(walk, "_place_tile", namespace["_place_tile"])

    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Narrow tile probe",
        "sections": [
            {
                "key": "watch",
                "title": "Watch",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "videos", "width": "narrow", "selection": {"media": "video"}}],
            }
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="video",
        title="Video",
        url="https://example.com/video",
        published_at=NOW - timedelta(minutes=1),
        item_type="video",
    )
    if adaptive:
        edition = await _compose(session, profile)
        rows = await session.scalar(
            text("SELECT count(*) FROM edition_items WHERE edition_id=:e AND user_id=:u"),
            {"e": edition, "u": user},
        )
        assert rows == 1
    else:
        with pytest.raises(PageContractError, match="measure"):
            await _compose(session, profile)
    editions = await session.scalar(
        text("SELECT count(*) FROM editions WHERE profile_id=:p AND user_id=:u"),
        {"p": profile, "u": user},
    )
    seen = await session.scalar(
        text("SELECT count(*) FROM profile_item_seen WHERE profile_id=:p AND user_id=:u"),
        {"p": profile, "u": user},
    )
    assert editions == seen == (1 if adaptive else 0)
