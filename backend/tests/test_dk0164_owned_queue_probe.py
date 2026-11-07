"""Test-only section-local scheduling and ordering experiments.

This dynamically reuses the production walker with isolated experimental code.
It does not propose a production implementation or a new reading-order rule.
"""

import inspect
import uuid
from collections.abc import Callable
from dataclasses import replace

import pytest

from app.composition import plan, sheet, walk
from app.composition.errors import EditionPageLimitError
from app.composition.facets import facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.plan import solve
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec


def _install_scheduler(monkeypatch: pytest.MonkeyPatch, *, grid_first: bool, hooks: dict) -> list:
    """Give every section walk a fresh namespace and queue, even when reentered."""
    original_new_page = Paper.new_page
    original_section_source = inspect.getsource(walk._walk_section)
    calls = 0
    attempts = []

    def guard(paper):
        nonlocal calls
        calls += 1
        if calls > 200:
            raise RuntimeError("page guard exceeded")
        return original_new_page(paper)

    monkeypatch.setattr(Paper, "new_page", guard)

    def section_walk(paper_walk, section, pattern, *, opens_paper):
        parked = []
        state: dict[str, object] = {
            "parked": parked,
            "resume": None,
            "draining": False,
            "section": section,
        }
        namespace = dict(vars(walk))
        namespace["_experiment_state"] = state
        source = inspect.getsource(walk._place_tile)
        substitutions = {
            "across = 3 if span >= 9 else 2": "across = 3 if span >= 9 else 1",
            "max(1, (budget - spent) // tile_rows)": (
                "max(1 if spent == 0 else 0, (budget - spent) // tile_rows)"
            ),
            "    index = 0\n    while index < len(items):": (
                "    index = 0\n"
                "    if _experiment_state['resume'] is not None:\n"
                "        index, spent = _experiment_state['resume']\n"
                "    while index < len(items):"
            ),
            "        if fits < 1 and budget is not None and spent > 0:": (
                "        if fits < 1 and budget is not None and spent > 0 "
                "and spent + tile_rows > budget:"
            ),
            "        if fits < 1:\n            opened = walk.paper.new_page()": (
                "        if fits < 1:\n"
                "            if index and not _experiment_state['draining']:\n"
                "                _experiment_state['parked'].append("
                "(block, section, span, look, index, spent))\n"
                "                return\n"
                "            opened = walk.paper.new_page()"
            ),
        }
        for old, new in substitutions.items():
            assert source.count(old) == 1
            source = source.replace(old, new)
        exec(source, namespace)  # noqa: S102 — isolated test experiment

        def drain(active):
            if not grid_first and state.get("tail_drained") and parked:
                active.paper = active.paper.next_band()
            while parked:
                block, owner, span, look, index, spent = parked.pop(0)
                if active.paper.page.col + span > active.geometry.columns:
                    active.paper = active.paper.next_band()
                active.paper = active.paper.new_block()
                state["resume"] = (index, spent)
                state["draining"] = True
                try:
                    hook: Callable | None = hooks.pop("on_resume", None)
                    if hook:
                        hook(parked)
                    namespace["_place_tile"](active, block, section=owner, span=span, look=look)
                finally:
                    state["resume"] = None
                    state["draining"] = False
                active.paper = active.paper.move_col(span)

        def record_tails(active, parts, *, section):
            walk._drain_parts(active, parts, section=section)
            state["tail_drained"] = True

        namespace["_experiment_drain"] = drain
        namespace["_drain_parts"] = record_tails
        section_source = original_section_source
        marker = "    if deferred:" if grid_first else "    walk.presented(started_at, presented)"
        assert section_source.count(marker) == 1
        section_source = section_source.replace(marker, "    _experiment_drain(walk)\n" + marker)
        exec(section_source, namespace)  # noqa: S102 — isolated test experiment
        attempts.append(state)
        outcome = namespace["_walk_section"](paper_walk, section, pattern, opens_paper=opens_paper)
        state["outcome"] = outcome
        return outcome

    monkeypatch.setattr(walk, "_walk_section", section_walk)
    monkeypatch.setattr(plan, "_walk_section", section_walk)
    return attempts


def _sample() -> list[Section]:
    def videos(prefix):
        return tuple(
            BlockItem(
                item_version_id=uuid.uuid4(),
                text="",
                title=f"{prefix} {i}",
                item_type="video",
                facets=facets_of("video", f"{prefix} {i}", {"channel": "Channel"}),
            )
            for i in range(30)
        )

    story = BlockItem(
        item_version_id=uuid.uuid4(),
        text="harbour council " * 200,
        title="Story",
        item_type="article",
        blocks=tuple(
            {"kind": "paragraph", "text": "harbour council budget transit report residents " * 12}
            for _ in range(12)
        ),
    )
    return [
        Section(
            "watch",
            (
                Block("video", videos("First"), media="video", height="page"),
                Block("video2", videos("Second"), media="video", height="page"),
                Block("news", (story,), look="story"),
            ),
            pages=None,
        )
    ]


@pytest.mark.parametrize("overflow", [False, True])
@pytest.mark.parametrize("grid_first", [False, True])
def test_ordering_with_owned_queues(monkeypatch, overflow, grid_first):
    attempts = _install_scheduler(monkeypatch, grid_first=grid_first, hooks={})
    sections = _sample()
    result = solve(
        sections=sections, geometry=PageGeometry(), type_spec=TypeSpec(), overflow=overflow
    )
    news = [p.page for p in result.placements if p.block_key == "news"]
    video = {p.page for p in result.placements if p.block_key == "video"}
    assert news == (["A3", "A5", "A6"] if grid_first else ["A3", "A4", "A5"])
    assert video == ({"A1", "A4"} if grid_first else {"A1", "A6"})
    for block in sections[0].blocks[:2]:
        placed = [p for p in result.placements if p.block_key == block.key]
        assert [p.item_version_id for p in placed] == [
            item.item_version_id for item in block.items[:12]
        ]
        assert all(p.display["aspect"] == placed[0].display["aspect"] for p in placed)
        assert {
            cut.item_version_id for cut in result.cuts if cut.params.get("block") == block.key
        } == {item.item_version_id for item in block.items[12:]}
    repeated = solve(
        sections=sections, geometry=PageGeometry(), type_spec=TypeSpec(), overflow=overflow
    )
    assert result.placements == repeated.placements
    assert result.cuts == repeated.cuts
    assert all(not a["parked"] and a["resume"] is None for a in attempts)


@pytest.mark.parametrize("overflow", [False, True])
def test_failure_does_not_contaminate_a_fresh_section_attempt(monkeypatch, overflow):
    def fail(_parked):
        raise RuntimeError("injected resume failure")

    attempts = _install_scheduler(monkeypatch, grid_first=False, hooks={"on_resume": fail})
    sections = _sample()

    def fixed():
        return place(
            sections=sections,
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[4, 4, 4]],
            masthead=True,
            overflow=overflow,
        )

    with pytest.raises(RuntimeError, match="injected resume failure"):
        fixed()
    failed = attempts[-1]
    assert len(failed["parked"]) == 1
    assert failed["resume"] is None and not failed["draining"]
    retry = fixed()
    fresh = fixed()
    assert retry.placements == fresh.placements
    assert retry.cuts == fresh.cuts
    assert attempts[-1]["parked"] is not failed["parked"]
    assert len(failed["parked"]) == 1  # The abandoned state was not reused.


@pytest.mark.parametrize("overflow", [False, True])
def test_page_budget_retries_own_their_queue(monkeypatch, overflow):
    attempts = _install_scheduler(monkeypatch, grid_first=False, hooks={})
    sections = [replace(_sample()[0], pages=1)]
    result = place(
        sections=sections,
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[4, 4, 4]],
        masthead=True,
        overflow=overflow,
    )
    assert len(attempts) == (29 if overflow else 28)
    assert len({id(a["parked"]) for a in attempts}) == len(attempts)
    assert all(not a["parked"] and a["resume"] is None for a in attempts)
    assert not (
        {p.item_version_id for p in result.placements} & {c.item_version_id for c in result.cuts}
    )
    repeated = place(
        sections=sections,
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[4, 4, 4]],
        masthead=True,
        overflow=overflow,
    )
    assert result.placements == repeated.placements
    assert result.cuts == repeated.cuts


@pytest.mark.parametrize("overflow", [False, True])
@pytest.mark.parametrize("automatic", [False, True])
def test_parked_grids_at_a_test_only_one_page_ceiling_fail_atomically(
    monkeypatch, overflow, automatic
):
    monkeypatch.setattr(sheet, "EDITION_PAGES_MAX", 1)
    attempts = _install_scheduler(monkeypatch, grid_first=False, hooks={})
    sections = _sample()
    with pytest.raises(EditionPageLimitError):
        if automatic:
            solve(
                sections=sections,
                geometry=PageGeometry(),
                type_spec=TypeSpec(),
                overflow=overflow,
            )
        else:
            place(
                sections=sections,
                geometry=PageGeometry(),
                type_spec=TypeSpec(),
                spans=[[4, 4, 4]],
                masthead=True,
                overflow=overflow,
            )
    assert attempts
    assert all(not a["parked"] and a["resume"] is None for a in attempts)
    assert any(
        cut.params.get("reason") == "ceiling" and cut.params.get("block") in {"video", "video2"}
        for attempt in attempts
        for cut in attempt["outcome"].cuts
    )


@pytest.mark.parametrize("overflow", [False, True])
def test_reentrant_section_has_its_own_queue(monkeypatch, overflow):
    sections = _sample()
    observed = []

    def nested(outer_queue):
        before = list(outer_queue)
        nested_result = place(
            sections=sections,
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[4, 4, 4]],
            masthead=True,
            overflow=overflow,
        )
        observed.append((before, list(outer_queue), nested_result))

    attempts = _install_scheduler(monkeypatch, grid_first=False, hooks={"on_resume": nested})
    outer = place(
        sections=sections,
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[4, 4, 4]],
        masthead=True,
        overflow=overflow,
    )
    assert len(observed) == 1 and observed[0][0] == observed[0][1]
    assert observed[0][0]  # Another outer grid was parked during the nested walk.
    assert observed[0][2].placements == outer.placements
    assert observed[0][2].cuts == outer.cuts
    assert len(attempts) >= 2 and attempts[0]["parked"] is not attempts[1]["parked"]
