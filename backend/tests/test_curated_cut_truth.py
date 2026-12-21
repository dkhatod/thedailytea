"""Cut truth F1-F5: the page chooses among the editor's ordered good endings.

Falsifiers run on the tracked real 16-minute extract and the house style. No owner
label is read here; owner marks are an outside judge in the evidence folder.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow import book as flow_book
from app.curated.flow import cut_trace
from app.curated.flow.plan_assemble import page_plan
from tests.curated_editor_fixtures import edition, facts, make_plan

FIXTURE = Path(__file__).parent / "fixtures" / "body_cut" / "corpus.json"
#: The real extract's legal breaks sit in the old 4-6 minute window.
TEST_RULE = HOUSE_RULE.model_copy(
    update={
        "min_printed_minutes": 4,
        "max_printed_minutes": 6,
        "lead_min_printed_minutes": 4,
        "lead_max_printed_minutes": 6,
        "min_printed_words": 100,
        "min_printed_paragraphs": 2,
    }
)


def _version(raw: dict[str, Any]) -> StoredVersion:
    return StoredVersion(
        item_id=raw["item_id"],
        version_id=raw["version_id"],
        source_id=f"src-{raw['source']}",
        plugin_id=raw["plugin"],
        type=raw["kind"],
        payload=raw["payload"],
        title=raw["title"],
        url=raw.get("url"),
        published_at=datetime.fromisoformat(raw["published_at"])
        if raw.get("published_at")
        else None,
        outlet=raw.get("source"),
    )


def real_item(minutes: int = 16):
    """One real article from the tracked 16 November extract."""
    corpus = json.loads(FIXTURE.read_text())
    found = {
        str(item.length.value): item
        for item in (build_facts(_version(raw)) for raw in corpus["items"])
        if item.length
    }
    return found[str(minutes)]


def _plan(item):
    return make_plan(edition(item), cut_rule=TEST_RULE)  # type: ignore[arg-type]


def _body_page(item_id: str, end: int, *, n: int = 1) -> Page:
    return Page(
        n=n,
        role="body",
        slack_px=0,
        primitives=[
            Primitive(
                type="text",
                x_px=0,
                y_px=0,
                w_px=100,
                h_px=20,
                role="body",
                kind="paragraph",
                cut="body",
                group_id=f"body:{end}",
                item_id=item_id,
                block_index=end,
                lines=[{"text": "word", "width_px": 20}],
            )
        ],
    )


def _paper(plan, item, style, frame, end: int, *, second_page: bool = False):
    facts_by_id = {item.item_id: item}
    bound = cut_trace.bind_numbers(plan, facts_by_id, style, frame.frame_id)
    pages = [_body_page(item.item_id, end)]
    if second_page:
        pages.append(_body_page(item.item_id, end, n=2))
    paper = page_plan(style, frame, pages, flow_book._edition(plan, style), bound.ledger)
    return paper.model_copy(
        update={
            "printed_bodies": cut_trace.records(bound, facts_by_id, style, frame.frame_id, pages)
        }
    )


def test_f1_the_editor_states_ordered_good_endings() -> None:
    """The real long article yields several endings, latest first, all legal and above the floor."""
    from app.curated.contracts.breaks import state_breaks
    from app.curated.editor import cut as editor_cut

    item = real_item()
    candidates = editor_cut.cut_candidates(item, TEST_RULE, 238, role="lead")  # type: ignore[arg-type]
    legal = {one.after_block for one in state_breaks(item.body, words_per_minute=238)}
    ends = [int(one.end_block or 0) for one in candidates]
    assert len(ends) >= 2
    assert ends == sorted(ends, reverse=True)
    assert set(ends) <= legal
    assert all(one.body_words >= TEST_RULE.min_printed_words for one in candidates)  # type: ignore[attr-defined]
    assert all(
        sum(block.kind == "paragraph" for block in one.blocks) >= TEST_RULE.min_printed_paragraphs  # type: ignore[attr-defined]
        for one in candidates
    )


def test_f2_the_composer_takes_the_first_ending_that_fits(monkeypatch: pytest.MonkeyPatch) -> None:
    """A forced fit to the second ending emits cut.page_fit with its rank."""
    from app.curated.styles import load_style

    item = real_item()
    plan = _plan(item)
    chosen = next(feature.cut for feature in plan.features if feature.item_id == item.item_id)
    assert chosen is not None and len(chosen.endings) >= 2  # type: ignore[attr-defined]
    second = int(chosen.endings[1])  # type: ignore[attr-defined]
    style = load_style()
    frame = style.frames[0]
    calls: list[int] = []

    def fake_compose_at(*args: Any, **kwargs: Any):
        end = int(chosen.end_block or 0) if not calls else second
        calls.append(end)
        paper = _paper(plan, item, style, frame, end)
        return paper.model_copy(update={"scale_step": kwargs.get("step", 1.0)})

    monkeypatch.setattr(flow_book, "_compose_at", fake_compose_at)
    winner = flow_book.compose(
        style=style, plan=plan, facts={item.item_id: item}, frame_id=frame.frame_id
    )
    body = winner.printed_bodies[item.item_id]
    assert body.end_block == second
    assert body.reason.code == "cut.page_fit"
    assert body.reason.params["rank"] == 1
    assert body.reason.params["ending"] == second


def test_f3_an_off_list_end_is_refused() -> None:
    """A printed end outside the editor's ordered list fails the cut rule."""
    from app.curated.critic import rules
    from app.curated.styles import load_style

    item = real_item()
    plan = _plan(item)
    style = load_style()
    frame = style.frames[0]
    paper = _paper(plan, item, style, frame, 0)
    body = paper.printed_bodies[item.item_id].model_copy(update={"end_block": 0})
    ctx = SimpleNamespace(
        editorial=plan,
        plan=paper.model_copy(update={"printed_bodies": {item.item_id: body}}),
        facts={item.item_id: item},
        style=style,
    )
    found = rules.RULES["cut"](ctx)  # type: ignore[attr-defined]
    assert any(one.code == "cut.at_non_good_end" for one in found)


def test_f4_a_stubby_or_hopping_body_is_refused() -> None:
    """A body below the floor or across two pages fails the cut rule."""
    from app.curated.critic import rules
    from app.curated.styles import load_style

    item = real_item()
    plan = _plan(item)
    style = load_style()
    frame = style.frames[0]
    paper = _paper(plan, item, style, frame, 1, second_page=True)
    editorial = plan.model_copy(update={"lead": "another-item"})
    ctx = SimpleNamespace(editorial=editorial, plan=paper, facts={item.item_id: item}, style=style)
    found = [one.code for one in rules.RULES["cut"](ctx)]  # type: ignore[attr-defined]
    assert "cut.too_many_pages" in found
    assert "cut.below_floor" in found


def test_f5_one_uniform_preview_grid_has_no_picture() -> None:
    """An early end is followed by one grid: same blocks, same height, no orphan art."""
    from app.curated.flow import book as flow_book
    from app.curated.flow import makeup_row
    from app.curated.styles import load_style

    style = load_style()
    cuts = flow_book.cuts_for(style)
    ids = ["a", "b", "c"]
    items = [facts(identifier, minutes=5, words=200, ways=4) for identifier in ids]
    grid = makeup_row.preview_grid(
        style,
        cuts,
        {item.item_id: item for item in items},
        ids,
        [200, 200, 200],
        grid=style.body_cut.preview,  # type: ignore[attr-defined]
    )
    parts = tuple(grid.parts)
    assert parts and all(part.type != "picture" for part in parts)
    assert len({grid.height_px}) == 1
    assert len({part.group_id for part in parts if part.group_id}) == 1
