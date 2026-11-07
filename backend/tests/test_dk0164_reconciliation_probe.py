"""Isolated reconciliation experiment; this is not production composition."""

from dataclasses import dataclass

import pytest

from app.composition.arrange import Block, BlockItem, Section
from app.composition.errors import EditionPageLimitError
from app.composition.layout import PageGeometry
from app.composition.plan import solve
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec
from tests.test_layout_pages import _story


@dataclass(frozen=True)
class ProbeResult:
    states: tuple[bool, ...]
    blocks: tuple[str, ...]
    solver_calls: int
    later_printed: bool


def reconcile(
    story: BlockItem,
    *,
    include_later: bool,
    companion: BlockItem | None = None,
    contents: bool = True,
) -> ProbeResult:
    """Solve a two-state model, not the service's selection algorithm.

    The front always attempts the story. The single state bit controls both a
    tentative later attempt and its Contents entry. If the front prints, the
    next state removes the later attempt; otherwise it includes it.
    """
    states: list[bool] = []
    while include_later not in states:
        states.append(include_later)
        later_items = (story,) if include_later else ()
        front_items = (story, companion) if companion is not None else (story,)
        front_blocks = [Block("main", front_items, style="lead")]
        if contents:
            front_blocks.append(
                Block("contents", later_items, look="contents", from_sections=("later",))
            )
        sections = [
            Section("front", tuple(front_blocks)),
            Section("later", (Block("news", later_items, style="story"),)),
        ]
        result = solve(sections=sections, geometry=PageGeometry(), type_spec=TypeSpec())
        blocks = tuple(p.block_key for p in result.placements)
        next_state = not any(
            p.block_key == "main" and p.item_version_id == story.item_version_id
            for p in result.placements
        )
        if next_state == include_later:
            later_printed = any(
                p.block_key == "news" and p.item_version_id == story.item_version_id
                for p in result.placements
            )
            return ProbeResult(tuple(states), blocks, len(states), later_printed)
        include_later = next_state
    raise RuntimeError(f"repeated state: {states!r} -> {include_later!r}")


def test_two_initial_guesses_can_produce_distinct_stable_papers() -> None:
    story = _story(250)
    front_first = reconcile(story, include_later=False)
    later_first = reconcile(story, include_later=True)

    assert front_first.states == (False,)
    assert later_first.states == (True,)
    assert front_first.blocks == ("main",)
    assert later_first.blocks == ("contents", "news")
    assert front_first.solver_calls == later_first.solver_calls == 1


def test_front_failure_retries_in_later_section_without_contents() -> None:
    big, small = _story(250), _story(1)
    result = reconcile(big, include_later=False, companion=small, contents=False)

    assert result.states == (False, True)
    assert result.blocks == ("main", "news")
    assert result.solver_calls == 2


def test_stable_later_selection_does_not_prove_a_later_placement() -> None:
    result = reconcile(_story(350), include_later=False)

    assert result.states == (False, True)
    assert result.blocks == ()
    assert not result.later_printed


def test_conditional_input_can_retry_the_same_empty_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stop a repeated state safely; this characterizes a hang, not a fix."""

    class RepeatedPageState(Exception):
        pass

    original = Paper.new_page
    previous: Paper | None = None

    def stop_repeat(paper: Paper) -> Paper | None:
        nonlocal previous
        if paper == previous:
            raise RepeatedPageState
        previous = paper
        return original(paper)

    monkeypatch.setattr(Paper, "new_page", stop_repeat)
    with pytest.raises(RepeatedPageState):
        reconcile(_story(330), include_later=True)


def test_treating_no_progress_as_ceiling_reports_the_wrong_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = Paper.new_page
    previous: Paper | None = None

    def false_ceiling(paper: Paper) -> Paper | None:
        nonlocal previous
        if paper == previous:
            return None
        previous = paper
        return original(paper)

    monkeypatch.setattr(Paper, "new_page", false_ceiling)
    with pytest.raises(EditionPageLimitError):
        reconcile(_story(330), include_later=True)
