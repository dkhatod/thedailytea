"""A1/C4: content-addressed block/page caches answer equal content and miss every changed read.

The block render memo and the pour prefix cache key on content, not object identity: an
equal copy of a fact or type scale hits, a changed value the producer reads misses, a slot
the block never names does not disturb the key, and the pour key names every field its
producer reads (style, frame, cuts, edition, offset, reserve, page bound and section content).
The LRU bound drops the oldest entry instead of clearing the whole store.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from app.curated.contracts.page_plan import TextLine
from app.curated.contracts.style import Style, TypeScale
from app.curated.flow import memo as memo_mod
from app.curated.flow import pour_cached
from app.curated.flow.blocks import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.columns import Item
from app.curated.flow.plan import Edition
from app.curated.flow.render_memo import _render_key, render
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from tests.curated_fixture import load_editions, load_facts


def _edition_and_facts():
    style = load_style()
    edition = load_editions()[0]
    facts = load_facts()
    return style, edition, facts, cuts_for(style)


def test_the_render_key_uses_content_for_the_type_scale_and_item() -> None:
    style, _plan, facts, cuts = _edition_and_facts()
    item = next(iter(facts.values()))
    ctx = BlockContext(values={"item.brief": "A brief"}, item=item, type_scale=TypeScale())
    base = _render_key(style, "row-cell-brief", ctx, 220, cuts, None)
    assert base is not None
    equal_copy = item.model_copy(deep=True)
    equal_ctx = BlockContext(
        values={"item.brief": "A brief"}, item=equal_copy, type_scale=TypeScale(text=1.0)
    )
    assert _render_key(style, "row-cell-brief", equal_ctx, 220, cuts, None) == base
    # A read slot, a changed item, and a changed type scale all miss.
    for changed in (
        BlockContext(values={"item.brief": "Another"}, item=item, type_scale=TypeScale()),
        BlockContext(values={"item.brief": "A brief"}, item=None, type_scale=TypeScale()),
        BlockContext(values={"item.brief": "A brief"}, item=item, type_scale=TypeScale(text=0.9)),
        BlockContext(values={"item.brief": "A brief"}, item=item, type_scale=TypeScale()),
    ):
        if (
            changed.values == ctx.values
            and changed.item is ctx.item
            and changed.type_scale == ctx.type_scale
        ):
            continue
        assert _render_key(style, "row-cell-brief", changed, 220, cuts, None) != base
    changed_item = item.model_copy(update={"title": (item.title or "") + "!"})
    changed = BlockContext(
        values={"item.brief": "A brief"}, item=changed_item, type_scale=TypeScale()
    )
    # row-cell-brief reads only item.brief; the item is still part of the block context key
    # because `_text_role` reads `ctx.item.title` for title slots.
    assert _render_key(style, "row-cell-brief", changed, 220, cuts, None) != base


def test_equal_content_is_a_render_hit_and_a_changed_read_is_a_miss() -> None:
    style, _plan, facts, cuts = _edition_and_facts()
    item = next(iter(facts.values()))
    ctx = BlockContext(
        values={"item.brief": "A brief", "item.title": "A title"}, item=item, type_scale=TypeScale()
    )
    with memo_mod.use_memo() as memo:
        first = render(style, "row-cell-brief", ctx, 220, cuts)
        copy = item.model_copy(deep=True)
        second = render(
            style,
            "row-cell-brief",
            BlockContext(
                values={"item.brief": "A brief", "item.title": "ignored by this block"},
                item=copy,
                type_scale=TypeScale(),
            ),
            220,
            cuts,
        )
        assert first == second
        assert memo.misses["render"] == 1 and memo.hits["render"] == 1
        render(
            style,
            "row-cell-brief",
            BlockContext(
                values={"item.brief": "Another brief", "item.title": "A title"},
                item=item,
                type_scale=TypeScale(),
            ),
            220,
            cuts,
        )
        assert memo.misses["render"] == 2


def _section(style: Style, text: str = "Hello world") -> Section:
    item = Item(
        kind="line",
        height_px=12,
        role="body",
        lines=(TextLine(text=text, width_px=60),),
        item_id="i1",
        group_id="body:0",
        cut="text",
        size_px=10.0,
        line_px=12.0,
    )
    return Section(name="body", section_id="body", items=(item,))


def test_the_pour_cache_answers_equal_content_and_misses_every_read_field() -> None:
    style, _plan, _facts, cuts = _edition_and_facts()
    frame = style.frames[0]
    edition = Edition(edition_id="ed-1", section="body", item_id="i1")
    section = _section(style)
    with memo_mod.use_memo() as memo:
        first = pour_cached.pour(
            [section], style=style, frame=frame, cuts=cuts, edition=edition, offset=1
        )
        again = pour_cached.pour(
            [section], style=style, frame=frame, cuts=cuts, edition=edition, offset=1
        )
        assert first.pages[0].n == again.pages[0].n == 2
        assert [one.model_dump_json() for one in first.pages] == [
            one.model_dump_json() for one in again.pages
        ]
        assert memo.misses["pour"] == 1 and memo.hits["pour"] == 1
        # The returned lists are fresh copies; mutating one cannot alter the cached result.
        first.pages.clear()
        third = pour_cached.pour(
            [section], style=style, frame=frame, cuts=cuts, edition=edition, offset=1
        )
        assert third.pages and third.pages[0].n == 2
        # Every field the producer reads moves the key or the page: offset, reserve,
        # max_pages, edition, style, frame, cuts and section content.
        changed = [
            {"offset": 2},
            {"reserve_px": 40},
            {"max_pages": 3},
            {"edition": Edition(edition_id="ed-2", section="body", item_id="i1")},
            {"style": style.model_copy(update={"name": "other-style"})},
            {"frame": frame.model_copy(update={"frame_id": "phone-other"})},
            {"cuts": {**cuts, "other-cut": next(iter(cuts.values()))}},
            {"sections": [_section(style, text="Different words")]},
        ]
        for override in changed:
            args: dict[str, Any] = {
                "sections": [section],
                "style": style,
                "frame": frame,
                "cuts": cuts,
                "edition": edition,
                "offset": 1,
            }
            args.update(override)
            misses = memo.misses["pour"]
            poured = pour_cached.pour(
                args.pop("sections"),
                style=args["style"],
                frame=args["frame"],
                cuts=args["cuts"],
                edition=args["edition"],
                offset=args["offset"],
                reserve_px=args.get("reserve_px", 0),
                max_pages=args.get("max_pages"),
            )
            assert poured.pages, override
            assert memo.misses["pour"] == misses + 1, f"{override} did not miss the pour cache"
        # A section that carries a callable/live object is not cached at all.
        live = dataclasses.replace(_section(style), head_of=lambda count: ())
        before = dict(memo.hits), dict(memo.misses)
        pour_cached.pour([live], style=style, frame=frame, cuts=cuts, edition=edition, offset=1)
        assert (dict(memo.hits), dict(memo.misses)) == before


def test_the_measured_stores_evict_the_oldest_entry_not_the_whole_store(monkeypatch) -> None:
    monkeypatch.setattr(memo_mod, "MAX_MEASURED", 2)
    store = memo_mod.OrderedDict([("a", 1), ("b", 2), ("c", 3)])
    memo_mod.MeasureMemo._bounded(store)
    assert list(store) == ["b", "c"], "LRU drops the oldest entry, never clears the store"
    memo = memo_mod.MeasureMemo()
    memo.renders[("k1",)] = (None, None, None, None, ())
    memo.renders[("k2",)] = (None, None, None, None, ())
    memo.renders.move_to_end(("k1",))
    memo.renders[("k3",)] = (None, None, None, None, ())
    memo_mod.MeasureMemo._bounded(memo.renders)
    assert list(memo.renders) == [("k1",), ("k3",)], "a hit refreshes a key's place in the LRU"
